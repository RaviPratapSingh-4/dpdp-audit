import argparse
import pathlib

from app.findings import ScanContext
from app.models import ScanEvidence
from app.rules.engine import evaluate


def tri(v: str):
    return {"yes": True, "no": False}.get(v)


ap = argparse.ArgumentParser()
ap.add_argument("scan_json")
ap.add_argument("--consent-basis", choices=["yes", "no", "unknown"], default="unknown")
ap.add_argument("--children", choices=["yes", "no", "unknown"], default="unknown")
ap.add_argument("--ecommerce-2cr", choices=["yes", "no", "unknown"], default="unknown")
a = ap.parse_args()

path = pathlib.Path(a.scan_json)
ev = ScanEvidence.model_validate_json(path.read_text(encoding="utf-8"))
ctx = ScanContext(consent_is_basis=tri(a.consent_basis), audience_includes_children=tri(a.children),
                  ecommerce_ge_2cr_users=tri(a.ecommerce_2cr))
rep = evaluate(ev, ctx)
out = path.with_suffix(".report.json")
out.write_text(rep.model_dump_json(indent=2), encoding="utf-8")
for f in rep.findings:
    print(f"[{f.status.value}/{f.severity.value}] {f.requirement_id}: {f.summary[:140]}")
print("not yet evaluated (needs policy analysis):", ", ".join(rep.not_evaluated))
print("wrote", out)