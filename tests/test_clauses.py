from app.llm.client import LLMResult, LLMUnavailable, Settings
from app.llm.clauses import (SCHEMA, analyze_policy, chunk_text, days_in_quote, normalise, verify)

POLICY = ("We collect your email address and phone number.\n"
          "We use it to send offers.\n"
          "Grievances are answered within \u201cthirty (30) days\u201d of receipt.")


class FakeClient:
    def __init__(self, replies):
        self.s = Settings()
        self.replies = list(replies)
        self.calls = 0

    def complete_json(self, system, user, schema, name="result", order=None):
        self.calls += 1
        r = self.replies.pop(0) if self.replies else {"statements": []}
        if isinstance(r, Exception):
            raise r
        return LLMResult(data=r, provider="groq", model="m", latency_s=0.0)


def st(topic, quote, days=0):
    return {"topic": topic, "quote": quote, "days": days}


def test_schema_is_flat_and_strict():
    item = SCHEMA["properties"]["statements"]["items"]
    assert item["additionalProperties"] is False and set(item["required"]) == set(item["properties"])
    assert "$ref" not in str(SCHEMA)


def test_chunks_respect_limit_and_keep_all_text():
    text = "\n".join(f"Sentence number {i} is here. " * 5 for i in range(100))
    chunks = chunk_text(text, 500)
    assert all(len(c) <= 500 for c in chunks) and len(chunks) > 1
    assert normalise(" ".join(chunks)) == normalise(text)


def test_overlong_paragraph_is_split():
    assert all(len(c) <= 300 for c in chunk_text("Word. " * 500, 300))


def test_verify_normalises_quotes_case_and_whitespace():
    n = normalise(POLICY)
    assert verify(st("grievance_period_days", 'within "thirty (30) days" of receipt', 30), n, 0).days == 30
    assert verify(st("purposes", "WE USE IT   to send offers."), n, 0) is not None


def test_verify_drops_fabricated_short_and_other():
    n = normalise(POLICY)
    assert verify(st("purposes", "We never sell your data to anyone."), n, 0) is None
    assert verify(st("purposes", "offers"), n, 0) is None
    assert verify(st("other", "We use it to send offers."), n, 0) is None
    assert verify(st("bogus", "We use it to send offers."), n, 0) is None


def test_days_must_appear_in_quote():
    assert days_in_quote(30, "within thirty days") and days_in_quote(15, "within 15 days")
    assert not days_in_quote(30, "within 15 days")
    n = normalise(POLICY)
    assert verify(st("grievance_period_days", "Grievances are answered within", 45), n, 0).days == 0
    assert verify(st("purposes", "We use it to send offers.", 30), n, 0).days == 0


def test_analyze_drops_unverified_dedupes_and_caches(tmp_path):
    good = st("data_collected", "We collect your email address and phone number.")
    reply = {"statements": [good, good, st("purposes", "We sell everything to everyone.")]}
    c = FakeClient([reply])
    a = analyze_policy(POLICY, c, cache_dir=tmp_path)
    assert [s.topic for s in a.statements] == ["data_collected"]
    assert a.dropped == 1 and a.complete and not a.cached and a.models == ["groq:m"]
    b = analyze_policy(POLICY, c, cache_dir=tmp_path)
    assert c.calls == 1 and b.cached and len(b.statements) == 1


def test_failed_chunk_is_incomplete_and_not_cached(tmp_path):
    c = FakeClient([LLMUnavailable("down")])
    a = analyze_policy(POLICY, c, cache_dir=tmp_path)
    assert a.failed_chunks == 1 and not a.complete and not list(tmp_path.glob("*.json"))


def test_empty_policy_returns_none(tmp_path):
    assert analyze_policy("  \n ", FakeClient([]), cache_dir=tmp_path) is None