import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.db import Store, make_engine
from app.ratelimit import RateLimiter
from ui.client import ApiClient, ApiError

KEY = "k" * 32
H = {"X-API-Key": KEY}
BODY = {"url": "http://localhost:8001/"}


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_limiter_blocks_after_limit_and_reports_wait():
    clock = Clock()
    rl = RateLimiter(2, 60, clock)
    assert rl.hit("a") == 0 and rl.hit("a") == 0
    assert rl.hit("a") == 60
    clock.t += 45
    assert rl.hit("a") == 15


def test_limiter_window_slides_and_keys_are_independent():
    clock = Clock()
    rl = RateLimiter(1, 60, clock)
    assert rl.hit("a") == 0 and rl.hit("b") == 0 and rl.hit("a") > 0
    clock.t += 61
    assert rl.hit("a") == 0


def test_limiter_check_does_not_record_and_zero_disables():
    rl = RateLimiter(1, 60, Clock())
    assert rl.check("a") == 0 and rl.check("a") == 0
    rl.record("a")
    assert rl.check("a") > 0
    off = RateLimiter(0)
    assert [off.hit("a") for _ in range(100)] == [0] * 100


def test_limiter_prunes_idle_keys():
    clock = Clock()
    rl = RateLimiter(1, 10, clock, max_keys=3)
    for k in "abc":
        rl.hit(k)
    clock.t += 11
    rl.hit("d")
    assert len(rl._events) <= 3


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("SCAN_ALLOWED_HOSTS", "localhost:8001")
    monkeypatch.setattr("app.api.load_dotenv", lambda: None)


def make_client(**limits):
    store = Store(make_engine("sqlite://"))
    store.init_db()

    def runner(st, sid, req):
        st.mark_running(sid)
        st.save_result(sid, {}, {"findings": [], "disclaimer": "d"})

    return TestClient(create_app(store=store, api_key=KEY, runner=runner, workers=1, **limits))


def test_scan_creation_is_limited_but_reads_are_not():
    with make_client(scan_limit=2) as c:
        assert [c.post("/scans", json=BODY, headers=H).status_code for _ in range(2)] == [202, 202]
        r = c.post("/scans", json=BODY, headers=H)
        assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
        assert "too many" in r.json()["detail"]
        assert all(c.get("/scans", headers=H).status_code == 200 for _ in range(5))


def test_repeated_wrong_keys_are_locked_out_even_for_the_right_key():
    with make_client(auth_fail_limit=3) as c:
        wrong = {"X-API-Key": "wrong"}
        assert [c.get("/scans", headers=wrong).status_code for _ in range(3)] == [401, 401, 401]
        r = c.get("/scans", headers=wrong)
        assert r.status_code == 429 and "Retry-After" in r.headers
        assert c.get("/scans", headers=H).status_code == 429


def test_correct_key_never_counts_as_a_failure():
    with make_client(auth_fail_limit=2) as c:
        assert all(c.get("/scans", headers=H).status_code == 200 for _ in range(10))


def test_health_is_never_limited():
    with make_client(auth_fail_limit=1, scan_limit=1) as c:
        assert all(c.get("/health").status_code == 200 for _ in range(20))


def test_ui_client_429_message_uses_retry_after():
    def handler(request):
        return httpx.Response(429, json={"detail": "x"}, headers={"Retry-After": "42"})

    client = ApiClient("http://api.test", "k" * 32, transport=httpx.MockTransport(handler))
    with pytest.raises(ApiError, match="wait 42 seconds"):
        client.create_scan({"url": "http://localhost:8001/"})
