# PROJECT_STATE (updated 2026-11-28)

## Scope
dpdp-audit: evidence-based DPDP readiness auditor for websites. Produces findings with evidence and legal references. Not legal advice, not legal certification, not a compliance verdict. Portfolio project for a referred AI Engineer opportunity (owner: Ravi, AI/ML + backend, ~7 months experience). Domain focus: D2C e-commerce (mCaffeine/Hyphen group). Do NOT scan those live sites; the test target is demo_site/.

## Environment
Windows, PowerShell, Python 3.12 venv at D:\Projects\dpdp-audit\.venv. Docker Desktop works (v29.9.3; start it before docker commands). Host port 5432 is taken by a local process (PID 7736, probably PostgreSQL); the compose Postgres must map to 5433. Always run from the repo root with `python -m ...`. Secrets only in .env (git-ignored); .env.example is committed.

## Architecture
Collect (Playwright, guarded) -> deterministic YAML rule engine -> LLM clause analysis (quotes verified in code) -> findings.
Finding status: verified_observation | potential_issue | assumption | manual_verification. No pass/fail; "no issue observed" appears only as a verified_observation and never means "compliant".
Stack: Python 3.12, FastAPI, Playwright, Pydantic, PostgreSQL, Streamlit, Groq with Gemini fallback, pytest, ruff, Docker Compose.

## File map
- app/models.py: evidence models (ScanEvidence, PolicyEvidence, ConsentRun, FormEvidence, LinkEvidence, ...)
- app/findings.py: Status, Severity, Confidence, EvidenceRef, Finding, ScanContext, Report, DISCLAIMER
- app/security.py: SSRF guard. allowed_hosts (SCAN_ALLOWED_HOSTS), check_target, block_reason, resolve_redirects (hop-by-hop with httpx), Guard/install_guard (Playwright route + request audit; .blocked, .violations, .check()), UnsafeTarget
- app/collector/: collect.py, consent.py (both call resolve_redirects + install_guard, guard.check() before closing), trackers.py + app/data/trackers.yaml, run.py (CLI; exits with "refused: ..." on UnsafeTarget)
- app/rules/: requirements.yaml (18 requirements, single source of legal references), loader.py, checks.py (16 deterministic checks; PENDING_LLM = REQ-NOTICE-02, REQ-NOTICE-03), policy_checks.py (7 clause-based checks), engine.py (evaluate(ev, ctx, requirements, clauses); SUPERSEDED drops deterministic manual placeholders), run.py (CLI)
- app/llm/client.py: LLMClient.complete_json(...) -> LLMResult; Groq then Gemini, retries, TPM throttle, never logs prompts
- app/llm/clauses.py: chunk_text, SCHEMA/SYSTEM prompt, verify, analyze_policy -> ClauseAnalysis, cache in data/cache/
- demo_site/app.py: FastAPI test store; query toggles: banner, reject, pretrack, consent_box (0 none, 1 unticked, 2 pre-ticked), grievance
- tests/: helpers.py, test_checks.py, test_collector_utils.py, test_consent_utils.py, test_llm_client.py, test_clauses.py, test_policy_checks.py, test_security.py
- scripts/: smoke.py, debug_banner.py, llm_smoke.py

## Commands
- demo server (own window): python -m uvicorn demo_site.app:app --port 8001 (no auto-reload)
- scan: python -m app.collector.run "<url>" [--first-party d1 d2] (prints scan id; saves data\<id>.json; refuses hosts not in SCAN_ALLOWED_HOSTS)
- rules: python -m app.rules.run data\<id>.json [--consent-basis yes|no|unknown] [--children ...] [--ecommerce-2cr ...] [--analyze-policy] [--no-cache]
- tests: python -m pytest -q (64 passing)
- LLM smoke: python -m scripts.llm_smoke --only groq|gemini

## Decisions
- Deterministic-first; the LLM is used only for privacy-policy clause extraction. RAG optional (Phase 9) only if a retrieval eval shows benefit.
- First-party vs third-party by registrable domain (tldextract), --first-party override. Tracker categories from a curated list; unlisted hosts are never called trackers.
- "Manage preferences" is not a Reject button. Banner detection is heuristic: no banner = "banner not detected"; trackers without a detected banner are manual_verification.
- DPDP has no cookie-specific provision; tracking before consent is a potential_issue (s.4, s.6). Reject-button asymmetry is a signal only.
- Retention periods and named recipients are not required notice content under s.5(1); absence is not a finding by itself.
- Unknown context flags produce assumption findings. requirements.yaml is the single source of legal references.
- Clause analysis: topic present -> verified_observation with verified quote; absent -> potential_issue (medium) only if every chunk was analysed, else manual_verification; never claims compliance. Opt-in via --analyze-policy.
- Scan only sites we own or have permission to test. Enforced by SCAN_ALLOWED_HOSTS (default localhost:8001,127.0.0.1:8001; entries "host" or "host:port"; a domain entry also covers its subdomains; non-default ports need an explicit port entry; empty = nothing allowed). Private or loopback IPs are allowed only for an entry that is exactly "localhost" or an IP literal. Main-frame navigations must be allowlisted; subresources (trackers) only need public IPs. Redirects are validated hop by hop before browsing (Playwright routing does not see redirect hops, verified) and navigations are audited afterwards; a violation discards the scan.
- Phase 5 plan: 5a SSRF guard (done); 5b PostgreSQL via compose on host port 5433, SQLAlchemy 2 + psycopg 3, tables created with create_all (Alembic in Phase 8); 5c FastAPI: X-API-Key auth (key in .env), POST /scans returns a job id and runs in a background task, GET /scans/{id} to poll, report stored with the evidence.

## Legal facts to respect (refs live in requirements.yaml)
Notice duty attaches to consent requests (s.5(1)); language option s.5(3), s.6(3); Rule 3(c) communication link; Rule 9 DPO or contact details; Rule 14(3) grievance response period not over 90 days, published prominently; Third Schedule e-commerce at least 2 crore registered users, 3 years, 48h notice; Rule 6 does not name HTTPS or HSTS (indicators only). Rules apply about 18 months after Gazette publication (secondary sources say 2027-05-13).

## LLM facts (checked 2026-11-28)
- Groq free tier openai/gpt-oss-120b: 30 RPM, 1K RPD, 8K TPM, 200K TPD; client throttles to about 6.5K TPM (about 2 chunks per minute). Strict json_schema works on gpt-oss and Qwen; Llama 3.3 is not on the strict list.
- Schemas: hand-written, all properties required, additionalProperties false, no $ref. Clauses schema verified live on Groq and on Gemini (demo policy: 4 statements, 0 dropped on each).
- Gemini: generationConfig.responseMimeType = application/json plus responseJsonSchema; gemini-2.5-flash works on free tier.
- Only public policy text is sent to LLMs. Provider free-tier data-use terms not yet reviewed.

## Milestones
- [x] Phases 0-4: environment, collector, consent test, demo store, 18-requirement catalogue, rule engine, LLM client, clause analysis
- [x] Phase 5: 5a SSRF guard, 5b PostgreSQL storage, 5c API + X-API-Key auth + background scans (all verified: 81 tests; 401 and 400 checks; API scan reached done with 20 findings including policy analysis)
- [ ] Phase 6: evaluation harness (precision/recall on seeded violations; consider a policy toggle in demo_site)
- [ ] Phase 7: Streamlit UI, report export
- [ ] Phase 8: tests, CI, Docker, hardening (network egress rules, Alembic)
- [ ] Phase 9: optional (multi-page crawl, RAG grounding)
- [ ] Phase 10: README, architecture doc, limitations, demo script, interview prep

## Current status
Phases 0-5 complete and verified; 81 tests passing. Next: Phase 6 evaluation harness.

## Known issues / limitations
- One network vantage point; consent experience can differ by region.
- bbc.com: no banner detected from this machine; cause unverified. Not a test target.
- Banner, age-gate and language detection are heuristics; absence means manual verification.
- Forms are inspected but never submitted; no logged-in areas; one landing page plus the policy page. A policy on a non-allowlisted host is refused (scan aborts); add the host to SCAN_ALLOWED_HOSTS.
- External scans cannot see retention, breach handling, internal security, consent records or form processing; always manual verification.
- Clause analysis checks that topics are stated, not that they are itemised, accurate or complete. Grievance periods stated in hours or months are not recognised.
- SSRF residual risks: a subresource redirect can cause one blind GET to an internal address (no response data returned); DNS rebinding between check and browser lookup is not closed; network egress rules come in Phase 8.
- Scan JSONs created before Phase 3 lack newer fields; re-scan.
- Not read in the Gazette: Fourth Schedule Part B, Rules 4, 13, 17-23.

## Working agreement
Give complete replacement files, not patches. Ask all needed inputs in one batch and wait for "ready" before reading uploaded files. Real values in commands, never placeholders. Search only to verify current facts. Concise, direct, honest about gaps. Warn when the chat gets long and give a handoff.