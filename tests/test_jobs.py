import pytest

from app.db import Store, make_engine
from app.jobs import run_scan
from app.schemas import ScanRequest
from app.security import UnsafeTarget
from tests.helpers import make_ev


@pytest.fixture
def store():
    s = Store(make_engine("sqlite://"))
    s.init_db()
    return s


def new(store):
    return store.create_scan("http://localhost:8001/"), ScanRequest(url="http://localhost:8001/",
                                                                  audience_includes_children=False)


def test_success_stores_report_and_uses_job_id(store, monkeypatch):
    monkeypatch.setattr("app.jobs.collect", lambda url, fp: make_ev())
    monkeypatch.setattr("app.jobs.run_consent_tests", lambda url, fp: [])
    sid, req = new(store)
    run_scan(store, sid, req)
    rec = store.get(sid)
    assert rec.status == "done" and rec.evidence["scan_id"] == sid
    ids = {f["requirement_id"] for f in rec.report["findings"]}
    assert "REQ-CONSENT-06" in ids and "CTX-CHILDREN" not in ids and "CTX-CONSENT-BASIS" in ids


def test_refused_target_is_stored_as_refusal(store, monkeypatch):
    def boom(url, fp):
        raise UnsafeTarget("navigation to http://127.0.0.1/: blocked")
    monkeypatch.setattr("app.jobs.collect", boom)
    sid, req = new(store)
    run_scan(store, sid, req)
    rec = store.get(sid)
    assert rec.status == "failed" and rec.error.startswith("refused:")


def test_unexpected_error_is_sanitized(store, monkeypatch):
    def boom(url, fp):
        raise RuntimeError("password=secret at C:\\internal\\path")
    monkeypatch.setattr("app.jobs.collect", boom)
    sid, req = new(store)
    run_scan(store, sid, req)
    rec = store.get(sid)
    assert rec.status == "failed" and "secret" not in rec.error and "internal error" in rec.error