import httpx
import pytest

from app.llm.client import LLMClient, LLMUnavailable, Settings


def groq_ok(content='{"ok": true}'):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 10}})


def gemini_ok(text='{"ok": true}'):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})


def make(handler, **kw):
    s = Settings(groq_key="g", gemini_key="m", **kw)
    return LLMClient(s, transport=httpx.MockTransport(handler), sleep=lambda _: None)


def call(c):
    return c.complete_json("sys", "user", {"type": "object"}, "t")


def test_groq_success():
    r = call(make(lambda req: groq_ok()))
    assert r.provider == "groq" and r.data == {"ok": True}


def test_rate_limit_falls_back_to_gemini():
    def h(req):
        return httpx.Response(429, headers={"retry-after": "1"}) if "groq" in req.url.host else gemini_ok()
    assert call(make(h)).provider == "gemini"


def test_daily_limit_wait_too_long_falls_back_immediately():
    waits = []
    def h(req):
        return httpx.Response(429, headers={"retry-after": "3600"}) if "groq" in req.url.host else gemini_ok()
    c = LLMClient(Settings(groq_key="g", gemini_key="m"), transport=httpx.MockTransport(h), sleep=waits.append)
    assert call(c).provider == "gemini" and waits == []


def test_retry_recovers_on_second_attempt():
    n = {"i": 0}
    def h(req):
        n["i"] += 1
        return httpx.Response(429) if n["i"] == 1 else groq_ok()
    assert call(make(h)).provider == "groq"


def test_invalid_json_falls_back():
    def h(req):
        return groq_ok("not json") if "groq" in req.url.host else gemini_ok()
    assert call(make(h)).provider == "gemini"


def test_all_providers_failing_raises():
    with pytest.raises(LLMUnavailable):
        call(make(lambda req: httpx.Response(500)))


def test_no_keys_raises():
    c = LLMClient(Settings(), transport=httpx.MockTransport(lambda r: groq_ok()), sleep=lambda _: None)
    with pytest.raises(LLMUnavailable):
        call(c)