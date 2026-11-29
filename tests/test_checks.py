from app.findings import ScanContext, Status
from app.models import PageSignals
from app.rules.checks import CHECKS, PENDING_LLM
from app.rules.engine import evaluate
from app.rules.loader import load_requirements
from tests.helpers import form, make_ev, req, run


def by_id(rep, rid):
    return [f for f in rep.findings if f.requirement_id == rid]


def test_catalogue_matches_checks():
    assert set(load_requirements()) == set(CHECKS) | set(PENDING_LLM)


def test_trackers_with_banner_are_potential():
    rep = evaluate(make_ev(requests=[req()], runs=[run("accept"), run("reject")]))
    assert by_id(rep, "REQ-CONSENT-02")[0].status == Status.POTENTIAL


def test_trackers_without_banner_are_manual_never_potential():
    nb = dict(banner=False, acc=False, rej=False, clicked=False)
    rep = evaluate(make_ev(requests=[req()], runs=[run("accept", **nb), run("reject", **nb)]))
    assert by_id(rep, "REQ-CONSENT-02")[0].status == Status.MANUAL


def test_no_trackers_is_an_observation_not_compliance():
    f = by_id(evaluate(make_ev()), "REQ-CONSENT-02")[0]
    assert f.status == Status.VERIFIED


def test_post_reject_trackers_potential():
    rep = evaluate(make_ev(runs=[run("accept"), run("reject", post=[req()])]))
    assert by_id(rep, "REQ-CONSENT-04")[0].status == Status.POTENTIAL


def test_missing_reject_button_flagged_and_untestable():
    rep = evaluate(make_ev(runs=[run("accept", rej=False), run("reject", rej=False, clicked=False)]))
    assert by_id(rep, "REQ-CONSENT-03")[0].status == Status.POTENTIAL
    assert by_id(rep, "REQ-CONSENT-04")[0].status == Status.MANUAL


def test_preticked_checkbox_flagged():
    rep = evaluate(make_ev(forms=[form(checked=True)]))
    assert by_id(rep, "REQ-CONSENT-01")[0].status == Status.POTENTIAL


def test_form_without_consent_box_is_manual():
    rep = evaluate(make_ev(forms=[form(with_box=False)]))
    assert by_id(rep, "REQ-CONSENT-01")[0].status == Status.MANUAL


def test_unknown_context_creates_assumptions():
    ids = {f.requirement_id for f in evaluate(make_ev()).findings if f.status == Status.ASSUMPTION}
    assert ids == {"CTX-CONSENT-BASIS", "CTX-CHILDREN", "CTX-ECOM-THRESHOLD"}
    ctx = ScanContext(consent_is_basis=True, audience_includes_children=False, ecommerce_ge_2cr_users=False)
    assert not [f for f in evaluate(make_ev(), ctx).findings if f.status == Status.ASSUMPTION]


def test_http_flagged_but_localhost_skipped():
    rep = evaluate(make_ev(signals=PageSignals(https=False)))
    assert by_id(rep, "REQ-SEC-01")[0].status == Status.POTENTIAL
    rep2 = evaluate(make_ev(final_url="http://127.0.0.1:8001/", signals=PageSignals(https=False)))
    assert all(f.status != Status.POTENTIAL for f in by_id(rep2, "REQ-SEC-01"))


def test_children_audience_with_trackers_flagged():
    rep = evaluate(make_ev(requests=[req()]), ScanContext(audience_includes_children=True))
    assert any(f.status == Status.POTENTIAL for f in by_id(rep, "REQ-CHILD-01"))


def test_no_finding_claims_compliance():
    for ev in (make_ev(), make_ev(requests=[req()], runs=[run("accept"), run("reject")])):
        for f in evaluate(ev).findings:
            assert "compliant" not in f.summary.lower()

def test_local_target_gives_a_single_security_finding():
    from app.findings import ScanContext
    from tests.helpers import make_ev
    sec = [f for f in CHECKS["REQ-SEC-01"](make_ev(final_url="http://localhost:8001/"), ScanContext(),
                                           load_requirements()["REQ-SEC-01"])]
    assert len(sec) == 1 and sec[0].summary.startswith("Local or private-network target")


def test_private_ip_target_is_not_flagged_for_plain_http():
    from app.findings import ScanContext
    from app.models import PageSignals
    from tests.helpers import make_ev
    for url in ("http://172.28.0.10:8001/", "http://10.0.0.5/"):
        sec = CHECKS["REQ-SEC-01"](make_ev(final_url=url), ScanContext(), load_requirements()["REQ-SEC-01"])
        assert len(sec) == 1 and sec[0].status.value == "manual_verification"
    public = CHECKS["REQ-SEC-01"](make_ev(final_url="http://8.8.8.8/", signals=PageSignals(https=False)), ScanContext(), load_requirements()["REQ-SEC-01"])
    assert any(f.status.value == "potential_issue" for f in public)
