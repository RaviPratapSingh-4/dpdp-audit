# PROJECT_STATE

## Scope
Evidence-based DPDP readiness auditor for websites (dpdp-audit). Produces findings with evidence and legal references. Not legal certification and not a compliance verdict.

## Architecture
Collect (Playwright) -> deterministic YAML rules -> LLM clause analysis (verbatim quotes verified in code) -> findings.
Finding status: Verified observation | Potential issue | Assumption | Manual verification. No pass/fail; "no issue observed" never means "compliant".
Stack: Python 3.12, FastAPI, Playwright, Pydantic, PostgreSQL, Streamlit, Groq with Gemini fallback, pytest, ruff, Docker Compose.

## Decisions
- Deterministic-first; the LLM is used only for privacy-policy clause classification.
- RAG is optional (Phase 9), added only if a retrieval eval shows it improves explanations.
- First-party vs third-party is decided by registrable domain (tldextract), with an `--first-party` override.
- Tracker categories come from a curated list (app/data/trackers.yaml); unlisted hosts stay unclassified and are never called trackers.
- A "Manage preferences" or settings-style button is not counted as a Reject button; `reject_first_layer` is true only for a real reject label.
- Banner detection is heuristic: if no banner is found, the result is "banner not detected", never "no consent mechanism".
- DPDP has no cookie-specific provision; tracking before consent is a Potential issue (s.4, s.6) that needs manual verification of whether personal data is involved.
- Scan only sites we own or have permission to test. Demo store is the test target.
- app/rules/requirements.yaml is the single source of legal references, verified against the Act and Rules Gazette texts.
- Four finding statuses. "No issue observed" appears only as a Verified observation and never as compliant.
- Unknown context flags (consent basis, child audience, e-commerce threshold) produce Assumption findings.

## Milestones
- [x] Phase 0: environment, repo, smoke test
- [x] Phase 1: evidence collector (requests, cookies, forms, links, policy text)
- [x] Phase 2: consent behaviour test (accept/reject runs, tracker classification), validated on demo store
- [x] Demo store (demo_site/app.py) with toggleable violations
- [x] Phase 3: requirements catalogue(18, checked against the Gazette text) + rule engine
- [ ] Phase 4: LLM clause analysis
- [ ] Phase 5: API, database, auth, SSRF guard
- [ ] Phase 6: evaluation harness (precision/recall on seeded violations)
- [ ] Phase 7: Streamlit UI, report export
- [ ] Phase 8: tests, CI, Docker, hardening
- [ ] Phase 9: optional (multi-page crawl, RAG grounding)
- [ ] Phase 10: README, architecture doc, limitations, demo script

## Current status
Phases 0-3 complete. 16 deterministic checks, 2 requirements pending LLM analysis (REQ-NOTICE-02, REQ-NOTICE-03), 16 tests passing. Next: Phase 4, LLM clause analysis.

## Pending
Phases 4-10. Verify requirements.yaml against primary sources before writing rules.

## Known issues / limitations
- Findings reflect the scanner's network vantage point; consent experience can differ by region.
- bbc.com: no consent banner detected from this machine; cause unverified. Not used as a test target.
- Button matching covers common labels only; unusual banners may be missed.
- Forms are inspected but never submitted; logged-in areas are out of scope.
- An external scan cannot see retention, internal security, breach processes, or what a form does with data; these are always Manual verification.
- Scan JSONs created before Phase 3 lack the new fields; re-scan before running the rule engine.
- Not read in the Gazette: Fourth Schedule Part B, Rules 4, 13 and 17-23.
- Age-gate and language detection are heuristics; absence means manual verification.