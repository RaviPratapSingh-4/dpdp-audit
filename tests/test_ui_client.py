import httpx
import pytest

from ui.client import ApiClient, ApiError


def make(handler) -> ApiClient:
    return ApiClient("http://api.test/", "k" * 32, transport=httpx.MockTransport(handler))


def test_sends_key_header_and_parses_json():
    seen = {}

    def h(request):
        seen["key"], seen["path"] = request.headers["X-API-Key"], request.url.path
        return httpx.Response(200, json=[{"id": "a"}])

    assert make(h).list_scans() == [{"id": "a"}]
    assert seen == {"key": "k" * 32, "path": "/scans"}


def test_401_message_does_not_leak_key():
    with pytest.raises(ApiError) as e:
        make(lambda r: httpx.Response(401, json={"detail": "x"})).list_scans()
    assert "API_KEY" in str(e.value) and "k" * 32 not in str(e.value)


def test_400_detail_is_shown():
    with pytest.raises(ApiError, match="refused: not allowed"):
        make(lambda r: httpx.Response(400, json={"detail": "refused: not allowed"})).create_scan({"url": "x"})


def test_unreachable_api_gives_friendly_error_and_health_false():
    def boom(request):
        raise httpx.ConnectError("down")

    c = make(boom)
    assert c.health() is False
    with pytest.raises(ApiError, match="cannot reach"):
        c.get_scan("abc")
