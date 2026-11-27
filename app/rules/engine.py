from app.findings import Confidence as C, Finding, Report, ScanContext, Severity as S, Status as T
from app.models import ScanEvidence
from app.rules.checks import CHECKS, PENDING_LLM
from app.rules.loader import load_requirements

STATUS_ORDER = {T.POTENTIAL: 0, T.MANUAL: 1, T.ASSUMPTION: 2, T.VERIFIED: 3}
SEV_ORDER = {S.HIGH: 0, S.MEDIUM: 1, S.LOW: 2, S.INFO: 3}

CONTEXT_ITEMS = [
    ("consent_is_basis", "CTX-CONSENT-BASIS", "Lawful basis",
     "Assumed that consent (s.6) is the lawful basis for the data collected. Other bases, such as s.7(a) for data "
     "voluntarily provided for a specified purpose, may apply and would change the notice and consent findings.",
     ["Act s.4", "Act s.6", "Act s.7(a)"]),
    ("audience_includes_children", "CTX-CHILDREN", "Audience age",
     "The audience's age was not assessed. If under-18 users are likely, the s.9 duties apply.",
     ["Act s.9", "Rules r.10"]),
    ("ecommerce_ge_2cr_users", "CTX-ECOM-THRESHOLD", "Third Schedule applicability",
     "It is not known whether this is an e-commerce entity with at least two crore registered users in India, "
     "which decides whether the three-year erasure rule applies.",
     ["Rules r.8", "Third Schedule"]),
]


def context_findings(ctx: ScanContext) -> list[Finding]:
    return [Finding(requirement_id=rid, title=title, status=T.ASSUMPTION, severity=S.INFO, confidence=C.LOW,
                    summary=text, legal_refs=refs,
                    recommendation="Set this context flag to yes or no to remove the assumption.")
            for attr, rid, title, text, refs in CONTEXT_ITEMS if getattr(ctx, attr) is None]


def evaluate(ev: ScanEvidence, ctx: ScanContext | None = None, requirements=None) -> Report:
    ctx = ctx or ScanContext()
    reqs = requirements or load_requirements()
    findings: list[Finding] = []
    for rid, fn in CHECKS.items():
        findings.extend(fn(ev, ctx, reqs[rid]))
    findings.extend(context_findings(ctx))
    findings.sort(key=lambda f: (STATUS_ORDER[f.status], SEV_ORDER[f.severity], f.requirement_id))
    return Report(scan_id=ev.scan_id, target_url=ev.target_url, context=ctx,
                  findings=findings, not_evaluated=list(PENDING_LLM))