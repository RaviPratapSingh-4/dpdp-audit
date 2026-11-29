from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest

from app.findings import ScanContext
from app.rules.engine import evaluate
from tests.helpers import make_ev, req, run
from ui.client import ApiClient

APP = Path(__file__).resolve().parent.parent / "ui" / "main.py"
REPORT = evaluate(make_ev(requests=[req()], runs=[run("none", banner=False)]),
                  ScanContext()).model_dump(mode="json")


class Fake:
    base_url = "http://fake"
    created = None

    def health(self):
        return True

    def create_scan(self, payload):
        Fake.created = payload
        return {"id": "a" * 32, "status": "queued"}

    def list_scans(self, limit=50):
        return [{"id": "a" * 32, "target_url": "http://localhost:8001/", "status": "done",
                 "created_at": "2026-11-29T10:00:00", "finished_at": "2026-11-29T10:00:05"}]

    def get_scan(self, sid):
        return {"id": sid, "target_url": "http://localhost:8001/", "status": "done", "report": REPORT,
                "context": {}, "created_at": "2026-11-29T10:00:00", "finished_at": None, "error": None}


def test_ui_renders_report_and_submits_scan(monkeypatch):
    st.cache_resource.clear()
    monkeypatch.setattr(ApiClient, "from_env", classmethod(lambda cls: Fake()))
    at = AppTest.from_file(str(APP), default_timeout=20).run()
    assert not at.exception
    at.text_input[0].set_value("http://localhost:8001/")
    at.selectbox[0].select("Yes")
    at.button[0].click().run()
    assert not at.exception and Fake.created["consent_is_basis"] is True
    assert Fake.created["audience_includes_children"] is None and Fake.created["analyze_policy"] is False
