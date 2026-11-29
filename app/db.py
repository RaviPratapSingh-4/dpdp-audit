import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import JSON, DateTime, String, Text, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, defer, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

Json = JSON().with_variant(JSONB(), "postgresql")
ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class ScanRecord(Base):
    """One scan job: status queued -> running -> done | failed, with the evidence and report as JSON."""
    __tablename__ = "scans"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    target_url: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), index=True, default="queued")
    context: Mapped[dict] = mapped_column(Json, default=dict)
    evidence: Mapped[dict | None] = mapped_column(Json, nullable=True)
    report: Mapped[dict | None] = mapped_column(Json, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def make_engine(url: str | None = None):
    if url is None:
        load_dotenv()
        url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    if url.startswith("sqlite"):
        return create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    return create_engine(url, pool_pre_ping=True)


class Store:
    def __init__(self, engine):
        self.engine = engine
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @property
    def is_sqlite(self) -> bool:
        return self.engine.dialect.name == "sqlite"

    def init_db(self) -> None:
        """Test helper: create the tables directly on SQLite. Real databases are managed by Alembic."""
        if not self.is_sqlite:
            raise RuntimeError("init_db is for SQLite tests only; run: python -m alembic upgrade head")
        Base.metadata.create_all(self.engine)

    def schema_problem(self) -> str | None:
        """None when the database is at the newest Alembic revision, otherwise a message saying what to run."""
        from alembic.config import Config
        from alembic.runtime.migration import MigrationContext
        from alembic.script import ScriptDirectory

        head = ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()
        with self.engine.connect() as conn:
            current = MigrationContext.configure(conn).get_current_revision()
        if current == head:
            return None
        return (f"database schema is at revision {current or 'none'} but the code expects {head}; "
                "run: python -m alembic upgrade head")

    def check_schema(self) -> None:
        """Startup check. Fails fast instead of creating or altering tables. SQLite (tests) is skipped."""
        if self.is_sqlite:
            return
        problem = self.schema_problem()
        if problem:
            raise RuntimeError(problem)

    def create_scan(self, target_url: str, context: dict | None = None) -> str:
        sid = uuid.uuid4().hex[:12]
        with self._sessions.begin() as s:
            s.add(ScanRecord(id=sid, target_url=target_url, context=context or {}, status="queued"))
        return sid

    def _update(self, sid: str, **fields) -> None:
        with self._sessions.begin() as s:
            rec = s.get(ScanRecord, sid)
            if rec is None:
                raise KeyError(sid)
            for k, v in fields.items():
                setattr(rec, k, v)

    def mark_running(self, sid: str) -> None:
        self._update(sid, status="running")

    def save_result(self, sid: str, evidence: dict, report: dict) -> None:
        self._update(sid, status="done", evidence=evidence, report=report, error=None, finished_at=_now())

    def save_failure(self, sid: str, error: str) -> None:
        self._update(sid, status="failed", error=error[:1000], finished_at=_now())

    def get(self, sid: str) -> ScanRecord | None:
        with self._sessions() as s:
            return s.get(ScanRecord, sid)

    def list(self, limit: int = 50) -> list[ScanRecord]:
        """Newest first, without the heavy evidence and report columns (do not read them on these rows)."""
        q = (select(ScanRecord).options(defer(ScanRecord.evidence), defer(ScanRecord.report))
             .order_by(ScanRecord.created_at.desc()).limit(limit))
        with self._sessions() as s:
            return list(s.scalars(q))

    def fail_interrupted(self) -> int:
        """At startup: scans left queued or running by a previous process can never finish. Single-process only."""
        with self._sessions.begin() as s:
            rows = list(s.scalars(select(ScanRecord).where(ScanRecord.status.in_(("queued", "running")))))
            for r in rows:
                r.status, r.error, r.finished_at = "failed", "interrupted by a server restart", _now()
            return len(rows)