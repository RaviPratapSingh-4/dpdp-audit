import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from app.db import ALEMBIC_INI, Base, Store, make_engine


@pytest.fixture
def engine():
    return make_engine("sqlite://")


def alembic_cfg(conn) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["connection"] = conn
    return cfg


def test_single_head():
    heads = ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_heads()
    assert heads == ["0001"]


def test_upgrade_matches_models(engine):
    with engine.begin() as conn:
        command.upgrade(alembic_cfg(conn), "head")
        tables = set(inspect(conn).get_table_names())
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    assert {"scans", "alembic_version"} <= tables
    assert diff == []


def test_downgrade_removes_table(engine):
    with engine.begin() as conn:
        cfg = alembic_cfg(conn)
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "base")
        assert "scans" not in inspect(conn).get_table_names()


def test_schema_problem_before_and_after_upgrade(engine):
    store = Store(engine)
    assert "run: python -m alembic upgrade head" in store.schema_problem()
    with engine.begin() as conn:
        command.upgrade(alembic_cfg(conn), "head")
    assert store.schema_problem() is None


def test_init_db_refuses_non_sqlite():
    store = Store(create_engine("postgresql+psycopg://u:p@localhost:1/x"))
    with pytest.raises(RuntimeError, match="alembic upgrade head"):
        store.init_db()
