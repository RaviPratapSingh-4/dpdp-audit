"""Render a stored report (the dict the API returns) as Markdown, HTML or JSON. Pure functions, no I/O."""
import html
import json
from collections import Counter

from app.findings import Finding, Report, Status

STATUS_TITLES = {
    Status.POTENTIAL: "Potential issues",
    Status.VERIFIED: "Verified observations",
    Status.MANUAL: "Needs manual verification",
    Status.ASSUMPTION: "Assumptions",
}
_FLAGS = (("consent_is_basis", "Consent is the legal basis"),
          ("audience_includes_children", "Audience includes children"),
          ("ecommerce_ge_2cr_users", "E-commerce with at least 2 crore registered users"))


def _flag(v: bool | None) -> str:
    return "unknown" if v is None else "yes" if v else "no"


def _line(s: str) -> str:
    return " ".join(str(s).split())


def _code(s: str) -> str:
    return "`" + _line(s).replace("`", "'") + "`"


def _groups(report: Report):
    for status, title in STATUS_TITLES.items():
        items = [f for f in report.findings if f.status == status]
        if items:
            yield title, items


def _ev(e) -> str:
    return f"{e.kind}: {e.ref}" + (f" ({e.detail})" if e.detail else "")


def to_json(report: dict) -> str:
    return json.dumps(Report.model_validate(report).model_dump(mode="json"), indent=2, ensure_ascii=False)


def _md_finding(f: Finding) -> list[str]:
    out = [f"### {_line(f.title)} ({f.requirement_id})", "",
           f"Severity: {f.severity.value} | Confidence: {f.confidence.value}", "", _line(f.summary), ""]
    if f.evidence:
        out += ["Evidence:"] + [f"- {_code(_ev(e))}" for e in f.evidence] + [""]
    if f.legal_refs:
        out += ["Legal references: " + "; ".join(_line(r) for r in f.legal_refs), ""]
    if f.recommendation:
        out += [f"Recommendation: {_line(f.recommendation)}", ""]
    if f.limitations:
        out += [f"Limitations: {_line(f.limitations)}", ""]
    return out


def to_markdown(report: dict) -> str:
    r = Report.model_validate(report)
    counts = Counter(f.status for f in r.findings)
    out = ["# DPDP readiness report", "", f"> {r.disclaimer}", "",
           f"- Target: {_line(r.target_url)}", f"- Scan ID: {r.scan_id}",
           f"- Generated: {r.generated_at:%Y-%m-%d %H:%M UTC}", ""]
    out += ["## Context provided", ""] + [f"- {label}: {_flag(getattr(r.context, key))}" for key, label in _FLAGS] + [""]
    out += ["## Summary", ""] + [f"- {t}: {counts[s]}" for s, t in STATUS_TITLES.items()] + [""]
    for title, items in _groups(r):
        out += [f"## {title}", ""]
        for f in items:
            out += _md_finding(f)
    if r.not_evaluated:
        out += ["## Not evaluated in this scan", ""] + [f"- {_line(x)}" for x in r.not_evaluated] + [""]
    return "\n".join(out).rstrip() + "\n"


_CSS = ("body{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;"
        "line-height:1.5;color:#1a1a1a}h1,h2,h3{line-height:1.25}.disc{background:#f3f4f6;border-left:4px solid #6b7280;"
        "padding:.6rem 1rem}.f{border:1px solid #d1d5db;border-radius:6px;padding:.2rem 1rem;margin:1rem 0}"
        ".meta{color:#4b5563;font-size:.9rem}code{background:#f3f4f6;padding:0 .25rem;word-break:break-all}")


def _h(s) -> str:
    return html.escape(str(s))


def _html_finding(f: Finding) -> list[str]:
    out = [f'<div class="f"><h3>{_h(f.title)} <small>({_h(f.requirement_id)})</small></h3>',
           f'<p class="meta">Severity: {_h(f.severity.value)} | Confidence: {_h(f.confidence.value)}</p>',
           f"<p>{_h(f.summary)}</p>"]
    if f.evidence:
        out += ["<p>Evidence:</p><ul>"] + [f"<li><code>{_h(_line(_ev(e)))}</code></li>" for e in f.evidence] + ["</ul>"]
    if f.legal_refs:
        out.append("<p>Legal references: " + "; ".join(_h(x) for x in f.legal_refs) + "</p>")
    if f.recommendation:
        out.append(f"<p>Recommendation: {_h(f.recommendation)}</p>")
    if f.limitations:
        out.append(f'<p class="meta">Limitations: {_h(f.limitations)}</p>')
    return out + ["</div>"]


def to_html(report: dict) -> str:
    r = Report.model_validate(report)
    counts = Counter(f.status for f in r.findings)
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           f"<title>DPDP readiness report - {_h(r.target_url)}</title><style>{_CSS}</style></head><body>",
           "<h1>DPDP readiness report</h1>", f'<p class="disc">{_h(r.disclaimer)}</p>',
           f"<p>Target: {_h(r.target_url)}<br>Scan ID: {_h(r.scan_id)}<br>Generated: {r.generated_at:%Y-%m-%d %H:%M UTC}</p>",
           "<h2>Context provided</h2><ul>"]
    out += [f"<li>{_h(label)}: {_flag(getattr(r.context, key))}</li>" for key, label in _FLAGS] + ["</ul>"]
    out += ["<h2>Summary</h2><ul>"] + [f"<li>{_h(t)}: {counts[s]}</li>" for s, t in STATUS_TITLES.items()] + ["</ul>"]
    for title, items in _groups(r):
        out.append(f"<h2>{_h(title)}</h2>")
        for f in items:
            out += _html_finding(f)
    if r.not_evaluated:
        out += ["<h2>Not evaluated in this scan</h2><ul>"] + [f"<li>{_h(x)}</li>" for x in r.not_evaluated] + ["</ul>"]
    return "\n".join(out + ["</body></html>"]) + "\n"
