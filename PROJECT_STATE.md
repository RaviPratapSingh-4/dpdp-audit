# PROJECT_STATE (updated 2026-11-28)

## Scope
dpdp-audit: evidence-based DPDP readiness auditor for websites. Produces findings with evidence and legal references. Not legal advice, not legal certification, not a compliance verdict. Portfolio project for a referred AI Engineer opportunity (owner: Ravi, AI/ML + backend, ~7 months experience). Domain focus: D2C e-commerce (mCaffeine/Hyphen group). Do NOT scan those live sites; the test target is demo_site/.

## Environment
Windows, PowerShell, Python 3.12 venv at D:\Projects\dpdp-audit\.venv, Docker Desktop (not used yet). Always run from the repo root with `python -m ...`. Secrets only in .env (git-ignored); .env.example is committed.

## Architecture
Collect (Playwright) -> deterministic YAML rule engine -> LLM clause analysis (quotes verified in code) -> findings.
Finding status: verified_observation | potential_issue | assumption | manual_verification. No pass/fail; "no issue observed" appears only as a verified_observation and never means "compliant".
Stack: Python 3.12, FastAPI, Playwright, Pydantic, PostgreSQL, Streamlit, Groq with Gemini fallback, pytest, ruff, Docker Compose.

## File map
- app/models.py: evidence models (ScanEvidence, PolicyEvidence, ConsentRun, FormEvidence, LinkEvidence, ...)
- app/findings.py: Status, Severity, Confidence, EvidenceRef, Finding, ScanContext, Report, DISCLAIMER
- app/collector/: collect.py, consent.py, trackers.py + app/data/trackers.yaml, run.py (CLI)
- app/rules/: requirements.yaml (18 requirements, single source of legal references), loader.py, checks.py (16 deterministic checks; PENDING_LLM = REQ-NOTICE-02, REQ-NOTICE-03), policy_checks.py (7 clause-based checks: NOTICE-02/03, GRIEV-01, RIGHTS-01, CONTACT-01, RETAIN-01, TRANSP-01), engine.py (evaluate(ev, ctx, requirements, clauses); SUPERSEDED drops deterministic manual placeholders), run.py (CLI)
- app/llm/client.py: LLMClient.complete_json(system, user, schema, name, order) -> LLMResult; Groq then Gemini, retries, TPM throttle, never logs prompts
- app/llm/clauses.py: chunk_text, SCHEMA/SYSTEM prompt, verify (quote substring + days-in-quote), analyze_policy -> ClauseAnalysis (complete = no failed chunks), cache in data/cache/
- demo_site/app.py: FastAPI test store; query toggles: banner, reject, pretrack, consent_box (0 none, 1 unticked, 2 pre-ticked), grievance
- tests/: helpers.py, test_checks.py, test_collector_utils.py, test_consent_utils.py, test_llm_client.py, test_clauses.py, test_policy_checks.py
- scripts/: smoke.py, debug_banner.py, llm_smoke.py

## Commands
- demo server (own window): python -m uvicorn demo_site.app:app --port 8001 (no auto-reload)
- scan: python -m app.collector.run "<url>" [--first-party d1 d2] (prints scan id; saves data\<id>.json)
- rules: python -m app.rules.run data\<id>.json [--consent-basis yes|no|unknown] [--children ...] [--ecommerce-2cr ...] [--analyze-policy] [--no-cache]
- tests: python -m pytest -q (48 passing)
- LLM smoke: python -m scripts.llm_smoke --only groq|gemini

## Decisions
- Deterministic-first; the LLM is used only for privacy-policy clause extraction. RAG optional (Phase 9) only if a retrieval eval shows benefit.
- First-party vs third-party by registrable domain (tldextract), --first-party override. Tracker categories from a curated list; unlisted hosts are never called trackers.
- "Manage preferences" is not a Reject button. Banner detection is heuristic: no banner found = "banner not detected"; trackers without a detected banner are manual_verification.
- DPDP has no cookie-specific provision; tracking before consent is a potential_issue (s.4, s.6). Reject-button asymmetry is a signal only.
- Retention periods and named recipients are not required notice content under s.5(1); absence is not a finding by itself.
- Unknown context flags produce assumption findings. requirements.yaml is the single source of legal references.
- Clause analysis: topic present -> verified_observation with verified quote; absent -> potential_issue (medium) only if every chunk was analysed, else manual_verification; never claims compliance. Policy denying all sharing + trackers observed -> TRANSP-01 potential; sharing statement + trackers -> manual. Topic no_third_party_sharing added; days is integer, 0 = not stated. Rights/contact gaps are not added when a landing-page link exists. Opt-in via --analyze-policy so default runs cost no tokens.
- Scan only sites we own or have permission to test.

## Legal facts to respect (refs live in requirements.yaml)
Notice duty attaches to consent requests (s.5(1)); language option s.5(3), s.6(3); Rule 3(c) communication link; Rule 9 DPO or contact details; Rule 14(3) grievance response period not over 90 days, published prominently; Third Schedule e-commerce at least 2 crore registered users, 3 years, 48h notice; Rule 6 does not name HTTPS or HSTS (indicators only). Rules apply about 18 months after Gazette publication (secondary sources say 2027-05-13).

## LLM facts (checked 2026-11-28)
- Groq free tier openai/gpt-oss-120b: 30 RPM, 1K RPD, 8K TPM, 200K TPD; client throttles to about 6.5K TPM (about 2 chunks per minute). Strict json_schema works on gpt-oss and Qwen; Llama 3.3 is not on the strict list.
- Schemas: hand-written, all properties required, additionalProperties false, no $ref. Clauses schema verified live on Groq gpt-oss-120b (demo policy: 4 statements, 0 dropped).
- Gemini: generationConfig.responseMimeType = application/json plus responseJsonSchema; gemini-2.5-flash worked on free tier, and the clauses schema is verified live on it (4 statements, 0 dropped).
- Only public policy text is sent to LLMs. Provider free-tier data-use terms not yet reviewed.

## Milestones
- [x] Phases 0-3: environment, collector, consent test, demo store, 18-requirement catalogue, rule engine
- [x] Phase 4a: LLM client (Groq and Gemini verified)
- [x] Phase 4b: clause analysis; 48 tests pass; live Groq run on demo policy verified
- [ ] Phase 5: API, database, auth, SSRF guard
- [ ] Phase 6: evaluation harness (precision/recall on seeded violations; consider a policy toggle in demo_site)
- [ ] Phase 7: Streamlit UI, report export
- [ ] Phase 8: tests, CI, Docker, hardening
- [ ] Phase 9: optional (multi-page crawl, RAG grounding)
- [ ] Phase 10: README, architecture doc, limitations, demo script, interview prep

## Current status
Phases 0-4b complete; 48 tests passing. Next: Phase 5 (API, database, auth, SSRF guard).

## Known issues / limitations
- One network vantage point; consent experience can differ by region.
- bbc.com: no banner detected from this machine; cause unverified. Not a test target.
- Banner, age-gate and language detection are heuristics; absence means manual verification.
- Forms are inspected but never submitted; no logged-in areas; one landing page plus the policy page.
- External scans cannot see retention, breach handling, internal security, consent records or form processing; always manual verification.
- Clause analysis checks that topics are stated, not that they are itemised, accurate or complete; vague wording is not detected. Grievance periods stated in hours or months are not recognised (treated as not stated).
- Scan JSONs created before Phase 3 lack newer fields; re-scan.
- Not read in the Gazette: Fourth Schedule Part B, Rules 4, 13, 17-23.

## Working agreement
Give complete replacement files, not patches. Ask all needed inputs in one batch and wait for "ready" before reading uploaded files. Real values in commands, never placeholders. Search only to verify current facts. Concise, direct, honest about gaps. Warn when the chat gets long and give a handoff.