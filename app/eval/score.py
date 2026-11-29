from collections import defaultdict

from app.findings import Report, Status


def potential_ids(report: Report) -> set[str]:
    return {f.requirement_id for f in report.findings if f.status == Status.POTENTIAL}


def prf(tp: int, fp: int, fn: int) -> tuple[float | None, float | None]:
    """Precision and recall; None when undefined (no predictions or no expected positives)."""
    return (tp / (tp + fp) if tp + fp else None), (tp / (tp + fn) if tp + fn else None)


def score(rows: list[tuple[str, set, set]], ignore=frozenset()) -> dict:
    """rows: (scenario, expected ids, predicted ids), all about potential_issue. Ids in `ignore` are dropped."""
    per = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    mismatches = []
    for name, expected, predicted in rows:
        exp, pred = set(expected) - set(ignore), set(predicted) - set(ignore)
        for rid in exp & pred:
            per[rid]["tp"] += 1
        for rid in sorted(pred - exp):
            per[rid]["fp"] += 1
            mismatches.append((name, rid, "false positive"))
        for rid in sorted(exp - pred):
            per[rid]["fn"] += 1
            mismatches.append((name, rid, "missed"))
    out = {}
    for rid, c in sorted(per.items()):
        p, r = prf(c["tp"], c["fp"], c["fn"])
        out[rid] = {**c, "precision": p, "recall": r}
    tot = {k: sum(c[k] for c in per.values()) for k in ("tp", "fp", "fn")}
    p, r = prf(tot["tp"], tot["fp"], tot["fn"])
    return {"per_requirement": out, "overall": {**tot, "precision": p, "recall": r}, "mismatches": mismatches}


def fmt(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def render_markdown(metrics: dict, rows: list[tuple[str, set, set]], mode: str, models: list[str]) -> str:
    o = metrics["overall"]
    lines = ["# Evaluation results", "",
             f"Mode: {mode}. LLM: {', '.join(models) or 'not used'}. Target: potential_issue findings on the seeded demo store.",
             "", f"Overall: precision {fmt(o['precision'])}, recall {fmt(o['recall'])} "
             f"(TP {o['tp']}, FP {o['fp']}, FN {o['fn']}).", "",
             "| Requirement | TP | FP | FN | Precision | Recall |", "|---|---|---|---|---|---|"]
    for rid, c in metrics["per_requirement"].items():
        lines.append(f"| {rid} | {c['tp']} | {c['fp']} | {c['fn']} | {fmt(c['precision'])} | {fmt(c['recall'])} |")
    lines += ["", "## Scenarios", "", "| Scenario | Expected | Predicted | Match |", "|---|---|---|---|"]
    for name, exp, pred in rows:
        lines.append(f"| {name} | {', '.join(sorted(exp)) or '-'} | {', '.join(sorted(pred)) or '-'} | "
                     f"{'yes' if exp == pred else 'NO'} |")
    if metrics["mismatches"]:
        lines += ["", "## Mismatches", ""] + [f"- {n}: {rid} ({kind})" for n, rid, kind in metrics["mismatches"]]
    lines += ["", "Limits: seeded violations on one synthetic store; scores show the checks behave as designed on these "
              "cases, not accuracy on real sites. Labels were written by the same author as the checks.", ""]
    return "\n".join(lines)