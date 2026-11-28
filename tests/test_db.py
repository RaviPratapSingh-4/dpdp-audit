import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.db import ScanRecord, Store, make_engine


@pytest.fixture
def store():
    s = Store(make_engine("sqlite://"))
    s.init_db()
    return s


def test_lifecycle_done(store):
    sid = store.create_scan("http://localhost:8001/", {"children": None})
    assert store.get(sid).status == "queued" and store.get(sid).context == {"children": None}
    store.mark_running(sid)
    assert store.get(sid).status == "running"
    store.save_result(sid, {"requests": [{"url": "u"}]}, {"findings": [1, 2, 3]})
    rec = store.get(sid)
    assert rec.status == "done" and rec.evidence["requests"][0]["url"] == "u"
    assert len(rec.report["findings"]) == 3 and rec.finished_at is not None and rec.error is None


def test_failure_keeps_error_and_truncates(store):
    sid = store.create_scan("http://localhost:8001/")
    store.save_failure(sid, "x" * 5000)
    rec = store.get(sid)
    assert rec.status == "failed" and len(rec.error) == 1000 and rec.report is None


def test_unknown_id(store):
    assert store.get("nope") is None
    with pytest.raises(KeyError):
        store.mark_running("nope")


def test_list_respects_limit(store):
    ids = [store.create_scan(f"http://localhost:8001/?n={i}") for i in range(3)]
    got = [r.id for r in store.list(limit=2)]
    assert len(got) == 2 and set(got) <= set(ids)


def test_missing_database_url_is_an_error(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr("app.db.load_dotenv", lambda: None)
    with pytest.raises(RuntimeError):
        make_engine()


def test_postgres_ddl_uses_jsonb():
    ddl = str(CreateTable(ScanRecord.__table__).compile(dialect=postgresql.dialect()))
    assert "JSONB" in ddl and "TIMESTAMP WITH TIME ZONE" in ddl