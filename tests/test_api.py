import time

import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.db import Store, make_engine

KEY = "k" * 32
H = {"X-API-Key": KEY}
BODY = {"url": "http://localhost:8001/", "consent_is_basis": True}


def fake_runner(store, sid, req):
    store.mark_running(sid)
    store.save_result(sid, {"scan_id": sid}, {"findings": [], "disclaimer": "d"})


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("SCAN_ALLOWED_HOSTS", "localhost:8001")
    monkeypatch.setattr("app.api.load_dotenv", lambda: None)


@pytest.fixture
def store():
    s = Store(make_engine("sqlite://"))
    s.init_db()
    return s


@pytest.fixture
def client(store):
    with TestClient(create_app(store=store, api_key=KEY, runner=fake_runner, workers=1)) as c:
        yield c


def wait_done(client, sid):
    for _ in range(100):
        r = client.get(f"/scans/{sid}", headers=H).json()
        if r["status"] in ("done", "failed"):
            return r
        time.sleep(0.05)
    raise AssertionError("scan did not finish")


def test_health_needs_no_key(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_missing_or_wrong_key_is_401(client):
    assert client.get("/scans").status_code == 401
    assert client.get("/scans", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/scans", json=BODY).status_code == 401


def test_app_refuses_to_start_without_a_strong_key(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app()
    with pytest.raises(RuntimeError):
        create_app(api_key="short")


def test_scan_flow(client):
    r = client.post("/scans", json=BODY, headers=H)
    assert r.status_code == 202 and r.json()["status"] == "queued"
    done = wait_done(client, r.json()["id"])
    assert done["status"] == "done" and done["report"]["disclaimer"] == "d"
    assert done["context"]["consent_is_basis"] is True and "url" not in done["context"]
    listed = client.get("/scans", headers=H).json()
    assert [x["id"] for x in listed] == [r.json()["id"]] and "report" not in listed[0]


def test_disallowed_target_is_400_and_nothing_is_stored(client, store):
    r = client.post("/scans", json={"url": "http://example.com/"}, headers=H)
    assert r.status_code == 400 and "SCAN_ALLOWED_HOSTS" in r.json()["detail"]
    assert store.list() == []


def test_invalid_input_is_422(client):
    assert client.post("/scans", json={}, headers=H).status_code == 422
    assert client.post("/scans", json={"url": "http://localhost:8001/" + "a" * 3000}, headers=H).status_code == 422
    assert client.get("/scans/not-hex!", headers=H).status_code == 422
    assert client.get("/scans?limit=0", headers=H).status_code == 422


def test_unknown_scan_is_404(client):
    assert client.get("/scans/abcdef012345", headers=H).status_code == 404


def test_interrupted_scans_are_failed_at_startup(store):
    q, run = store.create_scan("http://localhost:8001/"), store.create_scan("http://localhost:8001/")
    store.mark_running(run)
    with TestClient(create_app(store=store, api_key=KEY, runner=fake_runner)) as c:
        for sid in (q, run):
            r = c.get(f"/scans/{sid}", headers=H).json()
            assert r["status"] == "failed" and "restart" in r["error"]