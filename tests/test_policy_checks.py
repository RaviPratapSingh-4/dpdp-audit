from app.findings import Status
from app.llm.clauses import ClauseAnalysis, Statement
from app.models import LinkEvidence
from app.rules.checks import PENDING_LLM
from app.rules.engine import evaluate
from tests.helpers import make_ev, req

Q = "This is a verbatim quote."


def analysis(topics=(), days=0, complete=True):
    stmts = [Statement(topic=t, quote=Q, days=days if t == "grievance_period_days" else 0) for t in topics]
    return ClauseAnalysis(policy_sha256="x", statements=stmts, chunks=1, failed_chunks=0 if complete else 1)


def one(rep, rid):
    fs = [f for f in rep.findings if f.requirement_id == rid]
    assert len(fs) == 1, [f.summary for f in fs]
    return fs[0]


def test_without_clauses_nothing_changes():
    assert [x.split(":")[0] for x in evaluate(make_ev()).not_evaluated] == PENDING_LLM
    assert all("policy analysis not run" in x for x in evaluate(make_ev()).not_evaluated)


def test_complete_analysis_clears_pending():
    assert evaluate(make_ev(), clauses=analysis()).not_evaluated == []


def test_incomplete_analysis_keeps_pending():
    items = evaluate(make_ev(), clauses=analysis(complete=False)).not_evaluated
    assert [x.split(":")[0] for x in items] == PENDING_LLM and all("policy analysis incomplete" in x for x in items)


def test_notice_02_present_is_observation_with_quotes():
    f = one(evaluate(make_ev(), clauses=analysis(["data_collected", "purposes"])), "REQ-NOTICE-02")
    assert f.status == Status.VERIFIED and f.evidence[0].ref == Q


def test_notice_02_missing_purposes_is_potential():
    f = one(evaluate(make_ev(), clauses=analysis(["data_collected"])), "REQ-NOTICE-02")
    assert f.status == Status.POTENTIAL and "purposes" in f.summary


def test_absence_with_incomplete_analysis_is_manual_never_potential():
    rep = evaluate(make_ev(), clauses=analysis(complete=False))
    assert one(rep, "REQ-NOTICE-02").status == Status.MANUAL
    assert one(rep, "REQ-NOTICE-03").status == Status.MANUAL


def test_notice_03_all_present_is_observation():
    link = [LinkEvidence(text="Contact", href="https://x.test/contact", kind="contact")]
    rep = evaluate(make_ev(links=link), clauses=analysis(["withdrawal", "rights_process", "board_complaint"]))
    assert one(rep, "REQ-NOTICE-03").status == Status.VERIFIED


def test_notice_03_missing_board_complaint_is_potential():
    link = [LinkEvidence(text="Contact", href="https://x.test/contact", kind="contact")]
    f = one(evaluate(make_ev(links=link), clauses=analysis(["withdrawal", "rights_process"])), "REQ-NOTICE-03")
    assert f.status == Status.POTENTIAL and "Board" in f.summary


def test_grievance_period_within_ninety_days():
    rep = evaluate(make_ev(), clauses=analysis(["grievance_period_days"], days=30))
    assert any(f.status == Status.VERIFIED and "30 days" in f.summary for f in rep.findings)


def test_grievance_period_over_ninety_days_is_potential():
    rep = evaluate(make_ev(), clauses=analysis(["grievance_period_days"], days=120))
    assert any(f.status == Status.POTENTIAL and "120 days" in f.summary for f in rep.findings)


def test_grievance_period_missing_is_potential():
    rep = evaluate(make_ev(), clauses=analysis(["grievance_contact"]))
    assert any(f.requirement_id == "REQ-GRIEV-01" and f.status == Status.POTENTIAL for f in rep.findings)


def test_denial_plus_trackers_is_potential_and_replaces_manual():
    f = one(evaluate(make_ev(requests=[req()]), clauses=analysis(["no_third_party_sharing"])), "REQ-TRANSP-01")
    assert f.status == Status.POTENTIAL


def test_conflicting_sharing_statements_are_manual():
    rep = evaluate(make_ev(requests=[req()]), clauses=analysis(["no_third_party_sharing", "third_party_sharing"]))
    assert one(rep, "REQ-TRANSP-01").status == Status.MANUAL


def test_sharing_statement_with_trackers_is_manual_not_compliance():
    f = one(evaluate(make_ev(requests=[req()]), clauses=analysis(["third_party_sharing"])), "REQ-TRANSP-01")
    assert f.status == Status.MANUAL and "does not confirm" in f.summary


def test_no_trackers_no_transparency_finding_from_policy():
    rep = evaluate(make_ev(), clauses=analysis(["no_third_party_sharing"]))
    assert not [f for f in rep.findings if f.requirement_id == "REQ-TRANSP-01"]


def test_rights_absent_but_link_present_adds_no_gap():
    link = [LinkEvidence(text="My data", href="https://x.test/rights", kind="data_rights")]
    rep = evaluate(make_ev(links=link), clauses=analysis())
    assert not [f for f in rep.findings if f.requirement_id == "REQ-RIGHTS-01" and f.status == Status.POTENTIAL]