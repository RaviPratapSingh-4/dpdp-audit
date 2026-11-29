import json

import pytest

from app.export import to_html, to_json, to_markdown
from app.findings import EvidenceRef, ScanContext
from app.rules.engine import evaluate
from tests.helpers import make_ev, req, run


@pytest.fixture
def report() -> dict:
    ev = make_ev(requests=[req()], runs=[run("none", banner=False)])
    rep = evaluate(ev, ScanContext(consent_is_basis=True))
    rep.findings[0].evidence.append(EvidenceRef(kind="label", ref='<script>alert(1)</script> `x`', detail="a\nb"))
    return rep.model_dump(mode="json")


def test_markdown_has_disclaimer_context_and_every_finding(report):
    md = to_markdown(report)
    assert report["disclaimer"] in md and "Consent is the legal basis: yes" in md
    assert "Audience includes children: unknown" in md
    for f in report["findings"]:
        assert f"({f['requirement_id']})" in md
    assert "`label: <script>alert(1)</script> 'x' (a b)`" in md


def test_html_escapes_untrusted_text_and_has_no_scripts(report):
    out = to_html(report)
    assert "<script>" not in out and "&lt;script&gt;alert(1)&lt;/script&gt;" in out
    assert out.startswith("<!doctype html>") and report["disclaimer"] in out


def test_json_round_trips(report):
    back = json.loads(to_json(report))
    assert back["scan_id"] == report["scan_id"] and len(back["findings"]) == len(report["findings"])


def test_malformed_report_raises(report):
    with pytest.raises(ValueError):
        to_markdown({"findings": "nope"})
