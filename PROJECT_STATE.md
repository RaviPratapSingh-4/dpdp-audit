# PROJECT_STATE (updated 2026-11-28)

## Scope
dpdp-audit: evidence-based DPDP readiness auditor for websites. Produces findings with evidence and legal references. Not legal advice, not legal certification, not a compliance verdict. Portfolio project for a referred AI Engineer opportunity (owner: Ravi, AI/ML + backend, ~7 months experience). Domain focus: D2C e-commerce (mCaffeine/Hyphen group). Do NOT scan those live sites; the test target is demo_site/.

## Environment
Windows, PowerShell, Python 3.12 venv at D:\Projects\dpdp-audit\.venv, Docker Desktop (not used yet). Always run from the repo root with `python -m ...` (running scripts by path breaks `app` imports). Secrets only in .env (git-ignored); .env.example is committed.

## Architecture
Collect (Playwright) -> deterministic YAML rule engine -> LLM clause analysis (Phase 4b, quotes verified in code) -> findings.
Finding status: verified_observation | potential_issue | assumption | manual_verification. No pass/fail; "no issue observed" appears only as a verified_observation and never means "compliant".
Stack: Python 3.12, FastAPI, Playwright, Pydantic, PostgreSQL, Streamlit, Groq with Gemini fallback, pytest, ruff, Docker Compose.

## File map
- app/models.py: evidence models (RequestEvidence, CookieEvidence, FormField with checked and label, FormEvidence, LinkEvidence, PolicyEvidence, ConsentRun, PageSignals, ScanEvidence)
- app/findings.py: Status, Severity, Confidence, EvidenceRef, Finding, ScanContext, Report, DISCLAIMER
- app/collector/: collect.py (scan one URL), consent.py (accept/reject runs), trackers.py + app/data/trackers.yaml (curated hosts), run.py (CLI)
- app/rules/: requirements.yaml (18 requirements, single source of legal references), loader.py, checks.py (16 checks; PENDING_LLM = REQ-NOTICE-02, REQ-NOTICE-03), engine.py, run.py (CLI)
- app/llm/client.py: LLMClient.complete_json(system, user, schema, name, order) -> LLMResult; Groq then Gemini fallback, retries, TPM throttle, never logs prompts
- demo_site/app.py: FastAPI test store; query toggles: banner, reject, pretrack, consent_box (0 none, 1 unticked, 2 pre-ticked), grievance
- tests/: helpers.py, test_checks.py, test_collector_utils.py, test_consent_utils.py, test_llm_client.py
- scripts/: smoke.py, debug_banner.py, llm_smoke.py

## Commands
- demo server (own window): python -m uvicorn demo_site.app:app --port 8001 (no auto-reload; restart after edits)
- scan: python -m app.collector.run "<url>" [--first-party d1 d2] (prints scan id; saves data\<id>.json)
- rules: python -m app.rules.run data\<id>.json [--consent-basis yes|no|unknown] [--children ...] [--ecommerce-2cr ...]
- tests: python -m pytest -q (23 passing)
- LLM smoke: python -m scripts.llm_smoke --only groq|gemini

## Decisions
- Deterministic-first; the LLM is used only for privacy-policy clause classification.
- RAG is optional (Phase 9), added only if a retrieval eval shows it improves explanations. The Mavenir project already shows RAG.
- First-party vs third-party is decided by registrable domain (tldextract), with a --first-party override.
- Tracker categories come from a curated list; unlisted hosts stay unclassified and are never called trackers.
- A "Manage preferences" or settings-style button is not a Reject button; reject_first_layer is true only for a real reject label.
- Banner detection is heuristic. If no banner is found the result is "banner not detected", never "no consent mechanism"; trackers without a detected banner are manual_verification, not potential.
- DPDP has no cookie-specific provision; tracking before consent is a potential_issue (s.4, s.6) needing manual verification of whether personal data is involved.
- Reject-button asymmetry is a signal only: the Act has no explicit first-layer reject rule; s.6(4) and s.6(6) concern withdrawal, not initial refusal.
- Retention periods and named recipients are not required notice content under s.5(1); their absence is not a finding by itself.
- Unknown context flags (consent_is_basis, audience_includes_children, ecommerce_ge_2cr_users) produce assumption findings.
- app/rules/requirements.yaml is the single source of legal references, verified against the Act and Rules Gazette texts.
- Scan only sites we own or have permission to test.

## Legal facts to respect (refs live in requirements.yaml)
Notice duty attaches to consent requests (s.5(1)); language option s.5(3) and s.6(3); Rule 3(c) communication link; Rule 9 prominent DPO or contact details; Rule 14(3) grievance response period not over 90 days, published prominently; Third Schedule e-commerce at least 2 crore registered users, 3 years, 48h notice; Rule 6 does not name HTTPS or HSTS (indicators only). Rules apply about 18 months after Gazette publication (secondary sources say 2027-05-13).

## LLM facts (checked 2026-11-28)
- Groq free tier for openai/gpt-oss-120b: 30 RPM, 1K RPD, 8K TPM, 200K TPD. Strict json_schema works on gpt-oss and Qwen; Llama 3.3 is not on the strict list. The client throttles to about 6.5K TPM.
- Schemas must be hand-written, flat, with all properties required, additionalProperties false, and no $ref (Pydantic-generated schemas use $ref).
- Gemini request shape that works: generationConfig.responseMimeType = application/json plus responseJsonSchema. Free quotas are per project in AI Studio, not in the docs; GEMINI_MODEL default gemini-2.5-flash worked on the free tier.
- Only public policy text is sent to LLMs, never form entries or cookie values. Provider free-tier data-use terms not yet reviewed.

## Milestones
- [x] Phase 0: environment, repo, smoke test
- [x] Phase 1: evidence collector
- [x] Phase 2: consent behaviour test, validated on the demo store
- [x] Demo store (demo_site/app.py) with toggleable violations
- [x] Phase 3: requirements catalogue (18, checked against the Gazette text) + rule engine + tests, validated on demo scans
- [x] Phase 4a: LLM client. Groq and Gemini both verified working.
- [ ] Phase 4b: clause analysis
- [ ] Phase 5: API, database, auth, SSRF guard
- [ ] Phase 6: evaluation harness (precision/recall on seeded violations)
- [ ] Phase 7: Streamlit UI, report export
- [ ] Phase 8: tests, CI, Docker, hardening
- [ ] Phase 9: optional (multi-page crawl, RAG grounding)
- [ ] Phase 10: README, architecture doc, limitations, demo script, interview prep

## Current status
Phases 0-4a complete; 23 tests passing. 16 deterministic checks; REQ-NOTICE-02 and REQ-NOTICE-03 await clause analysis. Next: Phase 4b.

## Phase 4b plan
1. Chunk ev.policy.text by paragraphs, up to about 5,000 characters per chunk (TPM budget).
2. One strict-schema call per chunk extracting statements: topic (enum: data_collected, purposes, rights_process, withdrawal, board_complaint, grievance_contact, grievance_period_days, third_party_sharing, retention, children, dpo_contact, language_options, other), a verbatim quote, and an integer-or-null days field.
3. Verify each quote is a substring of the policy text after normalising whitespace, case and curly quotes; drop failures.
4. Cache by sha256(policy text) + prompt version + model in data/cache/ so reruns cost no tokens.
5. Aggregate across chunks into findings: NOTICE-02 (data and purposes), NOTICE-03 (withdrawal, rights, Board complaint, link), GRIEV-01 (published period of at most 90 days), RIGHTS-01, CONTACT-01, TRANSP-01 (policy denies sharing but trackers observed -> potential), RETAIN-01 informational. Topic present -> verified_observation with quote; absent or vague -> potential_issue (medium confidence); never claim compliance.
6. Engine accepts optional clause results; PENDING_LLM shrinks accordingly. Unit tests use synthetic labelled policies with the LLM mocked; live tests are manual.

## Known issues / limitations
- Findings reflect one network vantage point; consent experience can differ by region.
- bbc.com: no consent banner detected from this machine; cause unverified. Not a test target.
- Banner, age-gate and language detection are heuristics; absence means manual verification. Button matching covers common labels only.
- Forms are inspected but never submitted; no logged-in areas; one landing page plus the policy page.
- An external scan cannot see retention, breach handling, internal security, consent records, or what a form does with data; these are always manual verification.
- Scan JSONs created before Phase 3 lack the new fields; re-scan before running the rule engine.
- Not read in the Gazette: Fourth Schedule Part B, Rules 4, 13 and 17-23.

## Working agreement
Give complete replacement files, not patches. Ask all needed inputs in one batch and wait for "ready" before reading uploaded files. Use real values in commands, never placeholders. Search only to verify current facts (models, limits). Concise, direct, honest about gaps.