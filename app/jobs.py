import logging

from app.collector.collect import collect
from app.collector.consent import run_consent_tests
from app.db import Store
from app.findings import ScanContext
from app.llm.client import LLMClient
from app.llm.clauses import analyze_policy
from app.rules.engine import evaluate
from app.schemas import ScanRequest
from app.security import UnsafeTarget

log = logging.getLogger("jobs")


def run_scan(store: Store, sid: str, req: ScanRequest) -> None:
    """Run one scan to completion and store the result. Errors stored in the database are sanitized."""
    try:
        store.mark_running(sid)
        first_party = tuple(req.first_party)
        ev = collect(req.url, first_party)
        ev.consent_runs = run_consent_tests(req.url, first_party)
        ev.scan_id = sid
        clauses = None
        if req.analyze_policy and ev.policy and ev.policy.text.strip():
            client = LLMClient()
            try:
                clauses = analyze_policy(ev.policy.text, client, url=ev.policy.url)
            finally:
                client.close()
        ctx = ScanContext(consent_is_basis=req.consent_is_basis,
                          audience_includes_children=req.audience_includes_children,
                          ecommerce_ge_2cr_users=req.ecommerce_ge_2cr_users)
        report = evaluate(ev, ctx, clauses=clauses)
        store.save_result(sid, ev.model_dump(mode="json"), report.model_dump(mode="json"))
    except UnsafeTarget as e:
        store.save_failure(sid, f"refused: {e}")
    except Exception:
        log.exception("scan %s failed", sid)
        store.save_failure(sid, "scan failed with an internal error; check the server log")