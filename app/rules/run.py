import argparse
import pathlib

from app.findings import ScanContext
from app.llm.clauses import analyze_policy
from app.llm.client import LLMClient
from app.models import ScanEvidence
from app.rules.engine import evaluate


def tri(v: str):
    return {"yes": True, "no": False}.get(v)


ap = argparse.ArgumentParser()
ap.add_argument("scan_json")
ap.add_argument("--consent-basis", choices=["yes", "no", "unknown"], default="unknown")
ap.add_argument("--children", choices=["yes", "no", "unknown"], default="unknown")
ap.add_argument("--ecommerce-2cr", choices=["yes", "no", "unknown"], default="unknown")
ap.add_argument("--analyze-policy", action="store_true", help="run LLM clause analysis on the policy text")
ap.add_argument("--no-cache", action="store_true", help="ignore the clause cache")
a = ap.parse_args()

path = pathlib.Path(a.scan_json)
ev = ScanEvidence.model_validate_json(path.read_text(encoding="utf-8"))
ctx = ScanContext(consent_is_basis=tri(a.consent_basis), audience_includes_children=tri(a.children),
                  ecommerce_ge_2cr_users=tri(a.ecommerce_2cr))

clauses = None
if a.analyze_policy:
    if ev.policy is None or not ev.policy.text.strip():
        print("no policy text in this scan; clause analysis skipped")
    else:
        client = LLMClient()
        try:
            clauses = analyze_policy(ev.policy.text, client, url=ev.policy.url, use_cache=not a.no_cache)
        finally:
            client.close()
        print(f"clause analysis: {len(clauses.statements)} verified statements, {clauses.dropped} dropped, "
              f"{clauses.failed_chunks}/{clauses.chunks} chunks failed, cached={clauses.cached}, "
              f"models={','.join(clauses.models) or 'none'}")

rep = evaluate(ev, ctx, clauses=clauses)
out = path.with_suffix(".report.json")
out.write_text(rep.model_dump_json(indent=2), encoding="utf-8")
for f in rep.findings:
    print(f"[{f.status.value}/{f.severity.value}] {f.requirement_id}: {f.summary[:140]}")
if rep.not_evaluated:
    print("not evaluated:")
    for item in rep.not_evaluated:
        print(" -", item)
print("wrote", out)