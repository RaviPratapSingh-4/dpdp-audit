import argparse
import json
import pathlib

from app.collector.collect import collect
from app.collector.consent import run_consent_tests
from app.eval.scenarios import LLM_DEPENDENT, SCENARIOS
from app.eval.score import fmt, potential_ids, render_markdown, score
from app.findings import ScanContext
from app.models import ScanEvidence
from app.rules.engine import evaluate

EVAL_DIR = pathlib.Path("data") / "eval"


def load_or_scan(sc, base: str, rescan: bool) -> ScanEvidence:
    path = EVAL_DIR / f"{sc.name}.json"
    if path.exists() and not rescan:
        return ScanEvidence.model_validate_json(path.read_text(encoding="utf-8"))
    url = f"{base.rstrip('/')}/?{sc.query}"
    print(f"scanning {sc.name} ...", flush=True)
    ev = collect(url)
    ev.consent_runs = run_consent_tests(url)
    path.write_text(ev.model_dump_json(indent=2), encoding="utf-8")
    return ev


def main() -> None:
    ap = argparse.ArgumentParser(description="Score the rule engine on seeded demo-store violations")
    ap.add_argument("--base", default="http://localhost:8001")
    ap.add_argument("--no-llm", action="store_true", help="skip clause analysis; score only non-policy requirements")
    ap.add_argument("--rescan", action="store_true", help="ignore saved evidence in data/eval and scan again")
    ap.add_argument("--only", default="", help="comma separated scenario names")
    a = ap.parse_args()

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    chosen = [s for s in SCENARIOS if not a.only or s.name in a.only.split(",")]
    client = None
    if not a.no_llm:
        from app.llm.client import LLMClient
        from app.llm.clauses import analyze_policy
        client = LLMClient()

    rows, models, incomplete = [], set(), 0
    try:
        for sc in chosen:
            ev = load_or_scan(sc, a.base, a.rescan)
            clauses = None
            if client and ev.policy and ev.policy.text.strip():
                clauses = analyze_policy(ev.policy.text, client, url=ev.policy.url)
                models.update(clauses.models)
                incomplete += 0 if clauses.complete else 1
            ctx = ScanContext(consent_is_basis=True, audience_includes_children=sc.children,
                              ecommerce_ge_2cr_users=False)
            rows.append((sc.name, set(sc.expected), potential_ids(evaluate(ev, ctx, clauses=clauses))))
    finally:
        if client:
            client.close()

    ignore = LLM_DEPENDENT if a.no_llm else frozenset()
    metrics = score(rows, ignore)
    mode = "deterministic checks only" if a.no_llm else "full pipeline with LLM clause analysis"
    md = render_markdown(metrics, [(n, e - ignore, p - ignore) for n, e, p in rows], mode, sorted(models))
    (EVAL_DIR / "results.md").write_text(md, encoding="utf-8")
    (EVAL_DIR / "results.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    for name, exp, pred in rows:
        e, p = exp - ignore, pred - ignore
        print(f"{'ok  ' if e == p else 'MISS'} {name}: expected={sorted(e)} predicted={sorted(p)}")
    o = metrics["overall"]
    print(f"overall precision={fmt(o['precision'])} recall={fmt(o['recall'])} (TP {o['tp']}, FP {o['fp']}, FN {o['fn']})")
    if incomplete:
        print(f"warning: clause analysis was incomplete for {incomplete} scenario(s); rerun to retry")
    print("wrote", EVAL_DIR / "results.md")


if __name__ == "__main__":
    main()