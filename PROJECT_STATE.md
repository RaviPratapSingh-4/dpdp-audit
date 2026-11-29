# PROJECT_STATE (updated 2026-11-29, Phase 8f)

## Scope
dpdp-audit: evidence-based DPDP readiness auditor for websites. Produces findings with evidence and legal references. Not legal advice, not legal certification, not a compliance verdict. Portfolio project for a referred AI Engineer opportunity (owner: Ravi, AI/ML + backend, ~7 months experience). Domain focus: D2C e-commerce (mCaffeine/Hyphen group). Do NOT scan those live sites; the test target is demo_site/.

## Environment
Windows, PowerShell, Python 3.12 venv at D:\Projects\dpdp-audit\.venv. Docker Desktop works (start it before docker commands). Host port 5432 is taken by a local process (PID 7736, probably PostgreSQL); the compose Postgres (postgres:16-alpine) is bound to 127.0.0.1:5433. Always run from the repo root with `python -m ...`. Secrets only in .env (git-ignored); .env.example is committed. The demo server has no auto-reload: restart it after editing demo_site/app.py.

## Architecture
API (FastAPI, X-API-Key) -> background scan job -> Collect (Playwright, SSRF-guarded) -> deterministic YAML rule engine -> optional LLM clause analysis (quotes verified in code) -> findings -> PostgreSQL.
Finding status: verified_observation | potential_issue | assumption | manual_verification. No pass/fail; "no issue observed" appears only as a verified_observation and never means "compliant".
Stack: Python 3.12, FastAPI, Playwright, Pydantic, SQLAlchemy 2 + psycopg 3, PostgreSQL, Streamlit (+ httpx client), Groq with Gemini fallback, pytest, ruff, Docker Compose.

## File map
- app/models.py: evidence models (ScanEvidence, PolicyEvidence, ConsentRun, FormEvidence, LinkEvidence, ...)
- app/findings.py: Status, Severity, Confidence, EvidenceRef, Finding, ScanContext, Report, DISCLAIMER
- app/security.py: SSRF guard. allowed_hosts (SCAN_ALLOWED_HOSTS), check_target, block_reason, resolve_redirects, Guard/install_guard, UnsafeTarget
- app/db.py: ScanRecord (table scans), make_engine(url=None) reads DATABASE_URL (sqlite:// for tests), Store (init_db = SQLite test helper only, refuses other databases; schema_problem; check_schema = startup check, skipped on SQLite; create_scan, mark_running, save_result, save_failure, get, list without heavy columns, fail_interrupted)
- alembic.ini + migrations/ (env.py reads DATABASE_URL via app.db.make_engine; versions/0001_create_scans_table.py = baseline). Folder is named migrations because a folder named alembic would shadow the package
- app/schemas.py: ScanRequest, ScanCreated, ScanSummary, ScanDetail
- app/ratelimit.py: RateLimiter (in-memory sliding window; check/record/hit), client_ip (direct peer, X-Forwarded-For ignored)
- app/jobs.py: run_scan(store, sid, req); stored errors sanitized
- app/api.py: create_app(store, api_key, runner, workers) factory. GET /health (no key); POST /scans (202); GET /scans; GET /scans/{id}. API_KEY at least 16 chars; POST /scans limited per client IP (RATE_LIMIT_SCANS_PER_MIN, default 10), failed keys limited per IP (RATE_LIMIT_AUTH_FAILS_PER_MIN, default 20; 0 disables); 429 + Retry-After
- app/collector/: collect.py, consent.py (both guarded), trackers.py + app/data/trackers.yaml, run.py (CLI)
- app/rules/: requirements.yaml (18 requirements, single source of legal references), loader.py, checks.py (16 deterministic checks), policy_checks.py (7 clause-based checks), engine.py (evaluate(ev, ctx, requirements, clauses)), run.py (CLI)
- app/llm/client.py: LLMClient.complete_json(...); Groq then Gemini, retries, TPM throttle, never logs prompts
- app/llm/clauses.py: chunking, SCHEMA/SYSTEM prompt, verify, analyze_policy -> ClauseAnalysis, cache in data/cache/
- app/eval/: scenarios.py (13 seeded Scenario objects with expected potential_issue ids; LLM_DEPENDENT set), score.py (potential_ids, prf, score, render_markdown), run.py (harness CLI; saves evidence in data/eval/, writes data/eval/results.md and results.json)
- app/export.py: to_markdown / to_html / to_json(report dict); validates via Report; HTML escaped, no scripts
- ui/client.py: ApiClient (httpx, X-API-Key header, from_env: API_URL default http://127.0.0.1:8000, API_KEY), ApiError with friendly messages
- ui/main.py: Streamlit (not app.py: Streamlit puts the script folder first on sys.path and would shadow the app package); tabs New scan / Scans; context flags tri-state, analyze_policy checkbox, first-party list; auto-refresh fragment (3s) while queued/running; downloads .md/.html/.json
- .streamlit/config.toml: telemetry off, bound to 127.0.0.1
- demo_site/app.py: FastAPI test store. Query toggles: banner, reject, pretrack, consent_box (0 none, 1 unticked, 2 pre-ticked), grievance, contact, policylink, policy (0 minimal; 1 complete; 2 denies sharing; 3 grievance period 120 days; 4 complete without any contact address; 5 without data and purposes), rejtrack (trackers fire after reject)
- docker-compose.yml: db (postgres:16-alpine, volume dpdp_pgdata, 127.0.0.1:5433), api (build ., env_file .env, DATABASE_URL overridden to db:5432, SCAN_ALLOWED_HOSTS=${DOCKER_SCAN_ALLOWED_HOSTS:-172.28.0.10:8001}, 127.0.0.1:8000, volume dpdp_data for data/), demo (profile demo, fixed IP 172.28.0.10 on network dpdp 172.28.0.0/24, healthcheck disabled)
- docker-entrypoint.sh (egress filter with iptables when EGRESS_FILTER=1, then drops to appuser with no capabilities via setpriv; fails closed), .gitattributes (*.sh LF), scripts/egress_probe.py
- Dockerfile (python:3.12-slim, ENTRYPOINT docker-entrypoint.sh, iptables installed, no USER line, copies alembic.ini and migrations, libatomic1 needed by Playwright's node, playwright install --with-deps chromium, non-root appuser, HEALTHCHECK /health), .dockerignore, requirements-api.txt (direct deps only; requirements.txt = full dev freeze, UTF-8)
- .github/workflows/ci.yml (ruff + pytest on push/PR; actions/checkout@v6, setup-python@v6), ruff.toml (E,F,I; E501/E731/E741 ignored), scripts/check.ps1 (local CI)
- tests/: helpers.py, test_migrations.py, test_api_limits.py, test_checks.py, test_collector_utils.py, test_consent_utils.py, test_llm_client.py, test_clauses.py, test_policy_checks.py, test_security.py, test_db.py, test_api.py, test_jobs.py, test_eval.py, test_export.py, test_ui_client.py, test_ui_app.py (Streamlit AppTest with a fake client)
- scripts/: smoke.py, debug_banner.py, llm_smoke.py, db_smoke.py

## Commands
- demo server (own window): python -m uvicorn demo_site.app:app --port 8001
- API (own window): python -m uvicorn app.api:create_app --factory --port 8000
- UI (own window, API must be running): python -m streamlit run ui/main.py  (http://localhost:8501)
- Docker stack: docker compose build api; docker compose --profile demo up -d; docker compose ps; docker compose logs api --tail 15; scan the demo inside Docker at http://172.28.0.10:8001/?policy=1 (policy=2&pretrack=1 with the LLM box ticked gives CONSENT-02 + TRANSP-01); stop any local API on port 8000 first
- local check (ruff + pytest): .\scripts\check.ps1
- migrations (local DB on 5433 and the Docker api use the same dpdp_pgdata volume): python -m alembic upgrade head | python -m alembic current | python -m alembic check (model vs DB drift) | python -m alembic revision --autogenerate -m "message" (review the file before applying) | python -m alembic stamp 0001 (only for a database whose tables already exist). Docker: docker compose up -d db; docker compose run --rm api python -m alembic upgrade head; docker compose up -d
- egress check (api container running): Get-Content scripts\egress_probe.py -Raw | docker compose exec -T api python -   (all lines PASS; db is fixed at 172.28.0.5; EGRESS_ALLOW default 172.28.0.5:5432,172.28.0.10:8001, override with DOCKER_EGRESS_ALLOW; EGRESS_FILTER=0 turns the filter off)
- database only: docker compose up -d | docker compose ps | docker compose down (keeps data volume)
- scan CLI: python -m app.collector.run "<url>" [--first-party d1 d2]
- rules CLI: python -m app.rules.run data\<id>.json [--consent-basis yes|no|unknown] [--children ...] [--ecommerce-2cr ...] [--analyze-policy] [--no-cache]
- evaluation: python -m app.eval.run [--no-llm] [--rescan] [--only name1,name2] (needs the demo server running only when it must scan; saved evidence in data\eval is reused)
- DB smoke: python -m scripts.db_smoke data\<id>.json
- re-freeze deps (UTF-8): pip freeze | Out-File -Encoding utf8 requirements.txt
- tests: python -m pytest -q (113 passing; no Docker or network needed)
- LLM smoke: python -m scripts.llm_smoke --only groq|gemini

## Decisions
- Deterministic-first; the LLM is used only for privacy-policy clause extraction. RAG optional (Phase 9) only if a retrieval eval shows benefit.
- First-party vs third-party by registrable domain (tldextract), --first-party override. Tracker categories from a curated list; unlisted hosts are never called trackers.
- "Manage preferences" is not a Reject button. Banner detection is heuristic: no banner = "banner not detected"; trackers without a detected banner are manual_verification.
- DPDP has no cookie-specific provision; tracking before consent is a potential_issue (s.4, s.6). Reject-button asymmetry is a signal only.
- Retention periods and named recipients are not required notice content under s.5(1); absence is not a finding by itself.
- Unknown context flags produce assumption findings. requirements.yaml is the single source of legal references.
- Clause analysis: topic present -> verified_observation with verified quote; absent -> potential_issue (medium) only if every chunk was analysed, else manual_verification; never claims compliance. Opt-in (--analyze-policy / analyze_policy).
- Scan only sites we own or have permission to test. SCAN_ALLOWED_HOSTS (default localhost:8001,127.0.0.1:8001; "host" or "host:port"; a domain entry covers subdomains; non-default ports need an explicit port; empty = nothing allowed). Private/loopback IPs only for an entry that is exactly "localhost" or an IP literal. Main-frame navigations must be allowlisted; subresources only need public IPs. Redirects validated hop by hop before browsing and navigations audited afterwards; a violation discards the scan.
- Storage: one scans table, evidence and report as JSONB; schema managed by Alembic (create_all only in SQLite tests). The API refuses to start if the database is not at the newest revision (explicit `alembic upgrade head`, no auto-migrate on startup). DB row id is the job id. Stored errors are sanitized.
- Rate limiting: in-memory per client IP, single process; reads (GET) and /health are not limited; a locked-out IP is refused even with the right key until the window passes. Behind Docker on Windows all host clients may share one IP.
- Egress (8f): iptables OUTPUT rules inside the api container allow loopback, replies, the db and the demo store, and reject private, loopback, link-local, CGNAT and multicast ranges; public addresses stay open (LLM APIs, allowlisted public scan targets). This closes the blind-GET-to-internal and DNS-rebinding-to-private residual risks at the network layer. No per-domain filtering.
- API: single shared X-API-Key; POST /scans validates the URL synchronously (400 on refusal); bounded thread pool; GET /scans/{id} returns the report, not the raw evidence.
- Evaluation: ground truth = set of requirement ids expected as potential_issue per seeded scenario; precision/recall on potential_issue only (micro overall, per requirement). --no-llm scores only non-policy requirements. Evidence is saved per scenario so reruns cost no scans; LLM results are cached by policy text hash.

## Legal facts to respect (refs live in requirements.yaml)
Notice duty attaches to consent requests (s.5(1)); language option s.5(3), s.6(3); Rule 3(c) communication link; Rule 9 DPO or contact details; Rule 14(3) grievance response period not over 90 days, published prominently; Third Schedule e-commerce at least 2 crore registered users, 3 years, 48h notice; Rule 6 does not name HTTPS or HSTS (indicators only). Rules apply about 18 months after Gazette publication (secondary sources say 2027-05-13).

## LLM facts (checked 2026-11-28)
- Groq free tier openai/gpt-oss-120b: 30 RPM, 1K RPD, 8K TPM, 200K TPD; client throttles to about 6.5K TPM (about 2 chunks per minute). Strict json_schema works on gpt-oss and Qwen; Llama 3.3 is not on the strict list.
- Schemas: hand-written, all properties required, additionalProperties false, no $ref. Clauses schema verified live on Groq and on Gemini.
- Gemini: generationConfig.responseMimeType = application/json plus responseJsonSchema; gemini-2.5-flash works on free tier.
- Only public policy text is sent to LLMs. Provider free-tier data-use terms not yet reviewed.

## Evaluation result (2026-11-29)
13 seeded scenarios on the demo store. Deterministic checks only: precision 1.00, recall 1.00 (TP 8, FP 0, FN 0). Full pipeline with Groq gpt-oss-120b clause analysis: precision 1.00, recall 1.00 (TP 16, FP 0, FN 0). Caveat: labels and demo policies are written by the project author; clean synthetic sentences; this shows designed behaviour and guards against regressions, not accuracy on real sites.

## Milestones
- [x] Phases 0-5: environment, collector, consent test, catalogue, rule engine, LLM client, clause analysis, SSRF guard, PostgreSQL storage, API + auth + background scans
- [x] Phase 6: evaluation harness (scores above)
- [x] Phase 7: Streamlit UI + Markdown/HTML/JSON export (97 tests; manual browser check pending user confirmation)
- [x] Phase 8a-8c: neutral finding titles, one SEC-01 note, not_evaluated with id/title/reason; CI + ruff + check script; GitHub repo RaviPratapSingh-4/dpdp-audit (private until the Phase 10 README); API Docker image + compose (verified: build, db, api, demo, Groq call from container); SEC-01 treats private/loopback IP literals as local
- [x] Phase 8d: Alembic migrations (baseline 0001 matches the existing scans table; existing DB to be stamped by the user; API startup schema check; 104 tests)
- [x] Phase 8e: API rate limiting (per IP; scan creation and failed keys)
- [x] Phase 8f: egress rules for the API container (verify with scripts/egress_probe.py)
- [ ] Phase 9: optional (multi-page crawl, RAG grounding)
- [ ] Phase 10: README, architecture doc, limitations, demo script, interview prep (copy data\eval\results.md into docs/)

## Current status
Phases 0-8f built; 113 tests passing in the sandbox (user confirms locally, in CI and with egress_probe.py after applying). Next: Phase 9 (optional) and 10 (README, architecture doc, limitations, demo script, interview prep; copy data\eval\results.md into docs/; then make the repo public).

## Known issues / limitations
- Docker: image about 1.5 GB; the api container starts as root only to install egress rules (docker compose exec gives a root shell); public internet stays reachable; demo store reachable only by IP literal 172.28.0.10 because the SSRF guard allows private addresses only for localhost or IP-literal allowlist entries; change the compose subnet if 'Pool overlaps'.
- Same requirement can appear twice (link-based and policy-based evidence), by design.
- UI: no PDF export, no scan comparison; UI trusts the API URL in .env (use loopback); verified only with Streamlit AppTest and a fake client, not in a live browser by the assistant.
- requirements.txt was saved as UTF-16 by PowerShell; re-save as UTF-8 (see Commands).
- One network vantage point; consent experience can differ by region.
- bbc.com: no banner detected from this machine; cause unverified. Not a test target.
- Banner, age-gate and language detection are heuristics; absence means manual verification.
- Forms are inspected but never submitted; no logged-in areas; one landing page plus the policy page. A policy on a non-allowlisted host is refused (scan aborts); add the host to SCAN_ALLOWED_HOSTS.
- External scans cannot see retention, breach handling, internal security, consent records or form processing; always manual verification.
- Clause analysis checks that topics are stated, not that they are itemised, accurate or complete. Grievance periods stated in hours or months are not recognised.
- Evaluation covers only seeded cases on the demo store (see result caveat); no real-site ground truth exists. Verified observations and manual_verification statuses are not scored.
- SSRF residual risks: a subresource redirect can cause one blind GET to an internal address (no response data returned); DNS rebinding between check and browser lookup is not closed in the app. Inside Docker the egress rules (8f) block private targets at the network layer; running the API outside Docker has no such protection.
- API: one shared key; migrations are manual (run before starting a new image); fail_interrupted at startup and the rate limiter assume a single API process.
- Dev database password is a local placeholder; the DB port is bound to 127.0.0.1 only.
- Scan JSONs created before Phase 3 lack newer fields; re-scan.
- Not read in the Gazette: Fourth Schedule Part B, Rules 4, 13, 17-23.

## Working agreement
Give complete replacement files, not patches. Ask all needed inputs in one batch and wait for "ready" before reading uploaded files. Real values in commands, never placeholders. Search only to verify current facts. Concise, direct, honest about gaps. Warn when the chat gets long and give a handoff.