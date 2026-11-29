from dataclasses import dataclass

# Requirements whose result depends on the policy text, so they need the LLM clause analysis.
LLM_DEPENDENT = frozenset({"REQ-NOTICE-02", "REQ-NOTICE-03", "REQ-GRIEV-01", "REQ-RIGHTS-01",
                           "REQ-CONTACT-01", "REQ-TRANSP-01"})


@dataclass(frozen=True)
class Scenario:
    name: str
    query: str                 # demo_site query string; baseline is the complete policy (policy=1)
    expected: frozenset        # requirement ids that must come out as potential_issue (ground truth)
    children: bool = False     # context flag audience_includes_children
    note: str = ""


def sc(name, query, expected=(), children=False, note=""):
    return Scenario(name, query, frozenset(expected), children, note)


SCENARIOS = [
    sc("baseline_clean", "policy=1", note="complete policy, banner with reject, no trackers: nothing should be flagged"),
    sc("pretrack", "policy=1&pretrack=1", ["REQ-CONSENT-02"]),
    sc("no_reject", "policy=1&reject=0", ["REQ-CONSENT-03"]),
    sc("preticked_box", "policy=1&consent_box=2", ["REQ-CONSENT-01"]),
    sc("tracks_after_reject", "policy=1&rejtrack=1", ["REQ-CONSENT-04"]),
    sc("no_policy_link", "policylink=0", ["REQ-NOTICE-01"]),
    sc("minimal_policy", "policy=0", ["REQ-NOTICE-03", "REQ-GRIEV-01", "REQ-RIGHTS-01"]),
    sc("policy_denies_sharing", "policy=2&pretrack=1", ["REQ-CONSENT-02", "REQ-TRANSP-01"]),
    sc("grievance_120_days", "policy=3", ["REQ-GRIEV-01"]),
    sc("policy_without_data_and_purposes", "policy=5", ["REQ-NOTICE-02"]),
    sc("no_contact_anywhere", "policy=4&contact=0&grievance=0", ["REQ-CONTACT-01", "REQ-NOTICE-03"]),
    sc("children_with_trackers", "policy=1&pretrack=1", ["REQ-CONSENT-02", "REQ-CHILD-01"], children=True),
    sc("no_banner_with_trackers", "policy=1&banner=0&pretrack=1",
       note="no banner detected: must be manual_verification, never potential_issue"),
]