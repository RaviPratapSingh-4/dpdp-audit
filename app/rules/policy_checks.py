from app.findings import Confidence as C, EvidenceRef, Finding, ScanContext, Severity as S, Status as T
from app.llm.clauses import ClauseAnalysis, Statement
from app.rules.checks import links_of, mk, tracker_evidence, tracker_reqs
from app.rules.loader import Requirement


def quotes(stmts: list[Statement], limit: int = 2) -> list[EvidenceRef]:
    return [EvidenceRef(kind="policy_quote", ref=s.quote, detail=s.topic) for s in stmts[:limit]]


def gap(req: Requirement, a: ClauseAnalysis, sev, summary: str, evidence=None, rec: str = "") -> Finding:
    """Absence is only a potential issue when every policy chunk was analysed."""
    if a.complete:
        return mk(req, T.POTENTIAL, sev, C.MEDIUM, summary, evidence, rec)
    return mk(req, T.MANUAL, S.LOW, C.LOW,
              summary + " Some policy chunks could not be analysed, so absence is unconfirmed.", evidence, rec)


def notice_02(ev, ctx, req, a):
    data, purp = a.of("data_collected"), a.of("purposes")
    refs = quotes(data) + quotes(purp)
    if data and purp:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   "The policy text states what data is collected and what it is used for (quotes attached). "
                   "Whether the description is itemised and complete, or matches real processing, is not assessed.", refs)]
    missing = " and ".join(n for n, got in (("the data collected", data), ("the purposes", purp)) if not got)
    return [gap(req, a, S.MEDIUM, f"No policy statement was found on {missing}.", refs,
                "State each category of data and each purpose in the notice.")]


def notice_03(ev, ctx, req, a):
    parts = {"how to withdraw consent": a.of("withdrawal"), "how to exercise rights": a.of("rights_process"),
             "how to complain to the Board": a.of("board_complaint")}
    link = links_of(ev, "data_rights", "contact", "grievance")
    contact = a.of("grievance_contact", "dpo_contact")
    missing = [k for k, v in parts.items() if not v]
    if not link and not contact:
        missing.append("a communication link or contact")
    refs = [r for v in parts.values() for r in quotes(v, 1)] + quotes(contact, 1)
    refs += [EvidenceRef(kind="link", ref=link[0].href, detail=link[0].text)] if link else []
    if not missing:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   "The policy text describes how to withdraw consent, exercise rights and complain to the Board, and a "
                   "contact route exists (quotes attached). Whether these channels work is not observable.", refs)]
    return [gap(req, a, S.MEDIUM, "The policy text does not state: " + "; ".join(missing) + ".", refs,
                "Describe withdrawal, rights requests and the Board complaint route, with a communication link.")]


def griev_01(ev, ctx, req, a):
    per = [s for s in a.of("grievance_period_days") if s.days > 0]
    if per:
        worst = max(per, key=lambda s: s.days)
        if worst.days <= 90:
            return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                       f"The policy states a grievance response period of {worst.days} days, within the ninety-day "
                       "limit. Whether it is met is not observable.", quotes([worst]))]
        return [mk(req, T.POTENTIAL, S.MEDIUM, C.MEDIUM,
                   f"The policy states a grievance response period of {worst.days} days, above the ninety-day limit "
                   "in Rule 14(3).", quotes([worst]), "State a response period of at most ninety days.")]
    return [gap(req, a, S.MEDIUM, "No grievance response period stated in days was found in the policy text.",
                quotes(a.of("grievance_contact")), "Publish the grievance response period (at most ninety days).")]


def rights_01(ev, ctx, req, a):
    got = a.of("rights_process")
    if got:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   "The policy text describes how to make rights requests (quote attached).", quotes(got))]
    if links_of(ev, "data_rights"):
        return []
    return [gap(req, a, S.MEDIUM, "No rights-request link or policy statement on how to make requests was found.",
                rec="Publish how to request access, correction, erasure and nomination.")]


def contact_01(ev, ctx, req, a):
    got = a.of("dpo_contact", "grievance_contact")
    if got:
        return [mk(req, T.VERIFIED, S.INFO, C.LOW,
                   "The policy text gives a contact route (quote attached). This does not confirm DPO or "
                   "responsible-person details.", quotes(got))]
    if links_of(ev, "contact", "grievance"):
        return []
    return [gap(req, a, S.LOW, "No contact link or policy statement giving DPO or contact details was found.",
                rec="Publish the DPO or responsible person's business contact details prominently.")]


def retain_01(ev, ctx, req, a):
    got = a.of("retention")
    if not got:
        return []
    return [mk(req, T.VERIFIED, S.INFO, C.LOW,
               "The policy states its retention approach (quote attached). Actual retention and erasure cannot be "
               "observed externally.", quotes(got))]


def transp_01(ev, ctx, req, a):
    trk = tracker_reqs(ev.requests)
    if not trk:
        return []
    deny, share = a.of("no_third_party_sharing"), a.of("third_party_sharing")
    n = len({r.registrable_domain for r in trk})
    refs = tracker_evidence(trk) + quotes(deny or share)
    if deny and not share:
        return [mk(req, T.POTENTIAL, S.MEDIUM, C.MEDIUM,
                   f"The policy says data is not shared with third parties, yet {n} third-party tracker domains were "
                   "observed. Check whether personal data reaches them.", refs,
                   "Align the policy with the third-party tools in use, or remove the trackers.")]
    if deny and share:
        msg = "The policy contains both a no-sharing statement and a sharing statement; review them against the observed trackers."
    elif share:
        msg = (f"{n} third-party tracker domains were observed and the policy mentions sharing with third parties "
               "(quote attached). No contradiction was detected; this does not confirm the policy is accurate.")
    else:
        msg = (f"{n} third-party tracker domains were observed and no sharing statement was found in the policy text. "
               "The Act does not require recipients to be named in the notice.")
    return [mk(req, T.MANUAL, S.LOW, C.MEDIUM if a.complete else C.LOW, msg, refs)]


POLICY_CHECKS = {
    "REQ-NOTICE-02": notice_02, "REQ-NOTICE-03": notice_03, "REQ-GRIEV-01": griev_01,
    "REQ-RIGHTS-01": rights_01, "REQ-CONTACT-01": contact_01, "REQ-RETAIN-01": retain_01,
    "REQ-TRANSP-01": transp_01,
}


def policy_findings(ev, ctx: ScanContext, reqs: dict[str, Requirement], a: ClauseAnalysis) -> list[Finding]:
    out: list[Finding] = []
    for rid, fn in POLICY_CHECKS.items():
        out.extend(fn(ev, ctx, reqs[rid], a))
    return out