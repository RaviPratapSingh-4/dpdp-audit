from fastapi.testclient import TestClient

from app.eval.scenarios import LLM_DEPENDENT, SCENARIOS
from app.eval.score import prf, score
from app.rules.loader import load_requirements
from demo_site.app import app

client = TestClient(app)


def test_prf_math_and_undefined_values():
    assert prf(3, 1, 1) == (0.75, 0.75)
    assert prf(0, 0, 0) == (None, None)
    assert prf(0, 2, 0) == (0.0, None)


def test_score_counts_and_mismatches():
    rows = [("a", {"R1", "R2"}, {"R1", "R3"}), ("b", set(), set()), ("c", {"R1"}, {"R1"})]
    m = score(rows)
    assert m["per_requirement"]["R1"] == {"tp": 2, "fp": 0, "fn": 0, "precision": 1.0, "recall": 1.0}
    assert m["per_requirement"]["R2"]["fn"] == 1 and m["per_requirement"]["R3"]["fp"] == 1
    assert m["overall"]["tp"] == 2 and m["overall"]["fp"] == 1 and m["overall"]["fn"] == 1
    assert ("a", "R3", "false positive") in m["mismatches"] and ("a", "R2", "missed") in m["mismatches"]


def test_score_ignores_requested_ids():
    m = score([("a", {"R1", "R2"}, {"R1"})], ignore={"R2"})
    assert m["overall"]["fn"] == 0 and "R2" not in m["per_requirement"]


def test_scenarios_are_well_formed():
    names = [s.name for s in SCENARIOS]
    assert len(names) == len(set(names))
    catalogue = set(load_requirements())
    for s in SCENARIOS:
        assert s.expected <= catalogue, s.name
        assert all("=" in kv for kv in s.query.split("&")), s.name


def test_every_scored_requirement_is_seeded_at_least_once():
    seeded = {rid for s in SCENARIOS for rid in s.expected}
    assert {"REQ-CONSENT-01", "REQ-CONSENT-02", "REQ-CONSENT-03", "REQ-CONSENT-04", "REQ-NOTICE-01",
            "REQ-CHILD-01"} | LLM_DEPENDENT <= seeded


def test_demo_policy_variants():
    p = lambda n: client.get(f"/privacy?policy={n}").text
    assert "do not share" in p(2) and "share data with" in p(1)
    assert "120 days" in p(3) and "30 days" in p(1)
    assert "@" not in p(4) and "@" in p(1)
    assert "keep your information for as long as necessary" in p(0)
    assert p(99) == p(0)


def test_demo_toggles():
    home = lambda q: client.get("/?" + q).text
    assert "Privacy Policy" in home("") and "Privacy Policy" not in home("policylink=0")
    assert "Contact" not in home("contact=0") and "Grievance Officer" not in home("grievance=0")
    assert "policy=3" in home("policy=3")
    assert home("rejtrack=1").count("fire();") == home("").count("fire();") + 1
    assert home("pretrack=1").count("fire();") == home("").count("fire();") + 1