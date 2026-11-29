import ipaddress
import re
from collections import Counter
from urllib.parse import urlparse

from app.findings import Confidence as C, EvidenceRef, Finding, Severity as S, Status as T
from app.models import FormEvidence, RequestEvidence, ScanEvidence
from app.rules.loader import Requirement

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
PERSONAL_RE = re.compile(r"e-?mail|phone|mobile|first.?name|last.?name|full.?name|address|dob|birth", re.I)


def is_local_host(host: str) -> bool:
    """Loopback names and private, loopback or link-local IP literals (for example a Docker network address)."""
    if host in LOCAL_HOSTS:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


def mk(req: Requirement, status, sev, conf, summary, evidence=None, rec="") -> Finding:
    return Finding(requirement_id=req.id, title=req.title, status=status, severity=sev,
                   confidence=conf, summary=summary, evidence=evidence or [],
                   legal_refs=req.refs, recommendation=rec, limitations=req.not_observable)


def tracker_reqs(reqs: list[RequestEvidence]) -> list[RequestEvidence]:
    return [r for r in reqs if r.third_party and r.tracker_category]


def tracker_evidence(reqs: list[RequestEvidence], limit: int = 10) -> list[EvidenceRef]:
    c = Counter((r.registrable_domain, r.tracker_category) for r in reqs)
    return [EvidenceRef(kind="request", ref=d, detail=f"{cat} x{n}") for (d, cat), n in c.most_common(limit)]


def run_of(ev: ScanEvidence, action: str):
    return next((r for r in ev.consent_runs if r.action == action), None)


def banner_seen(ev: ScanEvidence) -> bool:
    return any(r.banner_found for r in ev.consent_runs)


def personal_fields(form: FormEvidence):
    return [f for f in form.fields if f.type in ("email", "tel") or PERSONAL_RE.search(f.name)]


def links_of(ev: ScanEvidence, *kinds: str):
    return [l for l in ev.links if l.kind in kinds]


def notice_01(ev, ctx, req):
    ls = links_of(ev, "privacy_policy")
    if ls:
        return [mk(req, T.VERIFIED, S.INFO, C.HIGH,
                   f"A privacy policy link was found on the landing page: {ls[0].href}",
                   [EvidenceRef(kind="link", ref=ls[0].href, detail=ls[0].text)])]
    return [mk(req, T.POTENTIAL, S.HIGH, C.MEDIUM,
               "No privacy policy link was found on the landing page. It may exist elsewhere on the site.",
               [], "Link the privacy notice from every page and next to each consent request.")]


def notice_04(ev, ctx, req):
    langs = sorted({h for h in ev.signals.hreflang if h})
    if langs:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   f"Alternate language versions are declared: {', '.join(langs[:10])}.",
                   [EvidenceRef(kind="signal", ref="hreflang", detail=", ".join(langs[:10]))])]
    return [mk(req, T.MANUAL, S.LOW, C.LOW,
               f"No alternate language links were detected (page language: {ev.signals.html_lang or 'not declared'}). "
               "Confirm the notice and consent request can be accessed in English or an Eighth Schedule language.",
               [], "Offer the notice in English and in Eighth Schedule languages.")]


def consent_01(ev, ctx, req):
    out = []
    for f in ev.forms:
        pf = personal_fields(f)
        if not pf:
            continue
        base = [EvidenceRef(kind="form", ref=f.action, detail="fields: " + ", ".join(x.name for x in pf))]
        boxes = [x for x in f.fields if x.type == "checkbox"]
        ticked = [b for b in boxes if b.checked]
        if ticked:
            name = ticked[0].label or ticked[0].name
            out.append(mk(req, T.POTENTIAL, S.MEDIUM, C.HIGH,
                          f"A checkbox is pre-ticked in a form that collects personal data: \"{name}\". "
                          "Consent needs a clear affirmative action.",
                          base + [EvidenceRef(kind="form", ref=f.action, detail=f"pre-ticked: {name}")],
                          "Leave consent boxes unticked by default."))
        elif boxes:
            name = boxes[0].label or boxes[0].name
            out.append(mk(req, T.VERIFIED, S.INFO, C.HIGH,
                          f"An unticked consent checkbox is present in a form that collects personal data: \"{name}\".",
                          base))
        else:
            out.append(mk(req, T.MANUAL, S.LOW, C.MEDIUM,
                          "A form collects personal data with no consent control. This can be valid where consent "
                          "is not the basis, for example data voluntarily provided for a specified purpose (s.7(a)). "
                          "Confirm the lawful basis and that the notice is given.", base))
    return out


def consent_02(ev, ctx, req):
    trk = tracker_reqs(ev.requests)
    if not trk:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   "No classified third-party trackers were requested before any interaction "
                   "(curated host list only; unlisted hosts are not assessed).")]
    evid, n = tracker_evidence(trk), len(trk)
    if ev.consent_runs and banner_seen(ev):
        return [mk(req, T.POTENTIAL, S.HIGH, C.MEDIUM,
                   f"{n} requests to classified third-party tracker hosts fired before any consent interaction "
                   "although a consent banner was detected. Whether personal data was processed needs manual verification.",
                   evid, "Load non-essential third-party tags only after consent.")]
    why = "no consent banner was detected" if ev.consent_runs else "the consent test was not run"
    return [mk(req, T.MANUAL, S.MEDIUM, C.LOW,
               f"{n} requests to classified third-party tracker hosts fired before interaction, but {why}, so the "
               "consent state is unknown. Banner detection is heuristic and results reflect this scan's network vantage point.",
               evid, "Confirm manually, from an Indian network, whether a banner is shown and tags wait for consent.")]


def consent_03(ev, ctx, req):
    r = run_of(ev, "accept")
    if r is None or not r.banner_found:
        return []
    if r.accept_first_layer and not r.reject_first_layer:
        return [mk(req, T.POTENTIAL, S.MEDIUM, C.MEDIUM,
                   f"The banner offers \"{r.accept_label}\" on its first layer but no reject option was detected there. "
                   "Consent must be free and unconditional. The Act does not expressly require a first-layer reject "
                   "button, so treat this as a signal for review.",
                   [EvidenceRef(kind="consent_run", ref="accept", detail="reject_first_layer=False")],
                   "Offer an equally prominent reject option on the first layer.")]
    if r.accept_first_layer and r.reject_first_layer:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   "Accept and reject options were both detected on the banner's first layer.",
                   [EvidenceRef(kind="consent_run", ref="accept", detail=f"{r.accept_label!r} / {r.reject_label!r}")])]
    return []


def consent_04(ev, ctx, req):
    r = run_of(ev, "reject")
    if r is None or not r.banner_found:
        return []
    if not r.clicked:
        return [mk(req, T.MANUAL, S.LOW, C.LOW,
                   "No reject control could be clicked, so behaviour after refusal was not tested.")]
    trk = tracker_reqs(r.post_click_requests)
    if trk:
        return [mk(req, T.POTENTIAL, S.HIGH, C.MEDIUM,
                   f"{len(trk)} requests to classified tracker hosts occurred after the reject click, within the observation window.",
                   tracker_evidence(trk), "Block non-essential third-party tags after refusal.")]
    return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
               "No classified tracker requests were seen in the window after the reject click. "
               "This is an observation, not a compliance conclusion.")]


def consent_05(ev, ctx, req):
    ls = links_of(ev, "cookie_settings")
    if ls:
        return [mk(req, T.VERIFIED, S.INFO, C.LOW,
                   f"A cookie or consent settings link was found: {ls[0].href}. This does not show that withdrawal "
                   "is as easy as giving consent.", [EvidenceRef(kind="link", ref=ls[0].href, detail=ls[0].text)])]
    return [mk(req, T.MANUAL, S.LOW, C.LOW,
               "No persistent consent settings link was detected on the landing page. Confirm how consent can be withdrawn.")]


def consent_06(ev, ctx, req):
    return [mk(req, T.MANUAL, S.LOW, C.HIGH,
               "Records of notices given and consents obtained cannot be seen externally. Confirm they are kept and retrievable.")]


def transp_01(ev, ctx, req):
    trk = tracker_reqs(ev.requests)
    if not trk:
        return []
    cats = sorted({r.tracker_category for r in trk})
    doms = sorted({r.registrable_domain for r in trk})
    return [mk(req, T.MANUAL, S.LOW, C.MEDIUM,
               f"{len(doms)} third-party tracker domains were observed (categories: {', '.join(cats)}). Compare them with "
               "what the policy says about sharing; the automated contradiction check arrives with the policy analysis.",
               tracker_evidence(trk))]


def rights_01(ev, ctx, req):
    ls = links_of(ev, "data_rights")
    if ls:
        return [mk(req, T.VERIFIED, S.INFO, C.LOW, f"A rights-request link was found: {ls[0].href}",
                   [EvidenceRef(kind="link", ref=ls[0].href, detail=ls[0].text)])]
    return [mk(req, T.MANUAL, S.LOW, C.LOW,
               "No rights-request link was detected on the landing page. The policy text, analysed in a later phase, "
               "may describe how to make requests.")]


def griev_01(ev, ctx, req):
    ls = links_of(ev, "grievance")
    if ls:
        return [mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                   f"A grievance link was found: {ls[0].href}. A published response period of up to ninety days is "
                   "checked in the policy analysis.", [EvidenceRef(kind="link", ref=ls[0].href, detail=ls[0].text)])]
    return [mk(req, T.MANUAL, S.MEDIUM, C.LOW,
               "No grievance link was detected on the landing page. The policy text may describe the grievance route.")]


def contact_01(ev, ctx, req):
    ls = links_of(ev, "contact", "grievance")
    if ls:
        return [mk(req, T.VERIFIED, S.INFO, C.LOW,
                   f"A contact link was found: {ls[0].href}. This does not confirm DPO or responsible-person details.",
                   [EvidenceRef(kind="link", ref=ls[0].href, detail=ls[0].text)])]
    return [mk(req, T.MANUAL, S.LOW, C.LOW, "No contact link was detected on the landing page.")]


def child_01(ev, ctx, req):
    s = ev.signals
    sig = []
    if s.dob_inputs:
        sig.append(f"{s.dob_inputs} date-of-birth or age input(s)")
    if s.age_text:
        sig.append("age-related text")
    out = []
    if sig:
        out.append(mk(req, T.VERIFIED, S.INFO, C.LOW, "Age-related signals were detected: " + ", ".join(sig) + "."))
    if ctx.audience_includes_children is True:
        if not sig:
            out.append(mk(req, T.POTENTIAL, S.MEDIUM, C.LOW,
                          "The audience is stated to include children but no age gate or age signal was detected. "
                          "Verifiable parental consent is needed before processing a child's data.", [],
                          "Add an age check and a verifiable parental consent flow."))
        trk = tracker_reqs(ev.requests)
        if trk:
            out.append(mk(req, T.POTENTIAL, S.HIGH, C.LOW,
                          "The audience includes children and tracker requests fired. Tracking or targeted advertising "
                          "directed at children is prohibited unless an exemption applies (s.9(3)).",
                          tracker_evidence(trk), "Remove tracking and targeted advertising for child audiences."))
    return out


def retain_01(ev, ctx, req):
    msg = "Erasure behaviour and log retention cannot be observed externally."
    if ctx.ecommerce_ge_2cr_users is True:
        msg += (" As an e-commerce entity with at least two crore registered users in India, the Third Schedule's "
                "three-year inactivity erasure and 48-hour advance notice (Rule 8) apply; verify them.")
    return [mk(req, T.MANUAL, S.LOW, C.HIGH, msg)]


def sec_01(ev, ctx, req):
    s = ev.signals
    host = urlparse(ev.final_url).hostname or ""
    out = []
    local = is_local_host(host)
    if local:
        pass
    elif s.https is None:
        out.append(mk(req, T.MANUAL, S.LOW, C.LOW, "Transport signals were not captured in this scan; re-run the collector."))
    elif not s.https:
        out.append(mk(req, T.POTENTIAL, S.MEDIUM, C.MEDIUM,
                      "The landing page was served over plain HTTP. Rule 6 lists encryption among the minimum safeguards; "
                      "check whether personal data travels over this connection.",
                      [EvidenceRef(kind="signal", ref=ev.final_url, detail="scheme http")],
                      "Serve all pages over HTTPS and redirect HTTP to HTTPS."))
    else:
        out.append(mk(req, T.VERIFIED, S.INFO, C.HIGH, "The landing page was served over HTTPS."))
        if "strict-transport-security" not in s.headers:
            out.append(mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                          "No HSTS header was present on the landing response. This is a hardening signal, not a stated legal requirement."))
        weak = [c for c in ev.cookies if not c.secure and not c.third_party]
        if weak:
            out.append(mk(req, T.VERIFIED, S.INFO, C.MEDIUM,
                          f"{len(weak)} first-party cookies lack the Secure flag (hardening signal).",
                          [EvidenceRef(kind="cookie", ref=c.name, detail=c.domain) for c in weak[:10]]))
    prefix = "Local or private-network target, so transport checks were skipped. " if local else ""
    out.append(mk(req, T.MANUAL, S.LOW, C.HIGH,
                  prefix + "Encryption of stored data, access control, logging and monitoring, one-year log retention, "
                  "backups and processor contracts (Rule 6(1)) cannot be observed externally."))
    return out


def breach_01(ev, ctx, req):
    return [mk(req, T.MANUAL, S.LOW, C.HIGH,
               "Breach response (intimation without delay and a Board report within 72 hours) cannot be observed externally.")]


CHECKS = {
    "REQ-NOTICE-01": notice_01, "REQ-NOTICE-04": notice_04,
    "REQ-CONSENT-01": consent_01, "REQ-CONSENT-02": consent_02, "REQ-CONSENT-03": consent_03,
    "REQ-CONSENT-04": consent_04, "REQ-CONSENT-05": consent_05, "REQ-CONSENT-06": consent_06,
    "REQ-TRANSP-01": transp_01, "REQ-RIGHTS-01": rights_01, "REQ-GRIEV-01": griev_01,
    "REQ-CONTACT-01": contact_01, "REQ-CHILD-01": child_01, "REQ-RETAIN-01": retain_01,
    "REQ-SEC-01": sec_01, "REQ-BREACH-01": breach_01,
}
PENDING_LLM = ["REQ-NOTICE-02", "REQ-NOTICE-03"]