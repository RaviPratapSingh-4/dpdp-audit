# Architecture

## Pipeline

```mermaid
flowchart LR
    C[Client: Streamlit UI or HTTP] -->|X-API-Key| A[FastAPI]
    A -->|check_target| S[SSRF guard]
    A --> D[(PostgreSQL scans table)]
    A -->|thread pool| J[Scan job]
    J --> K[Collector: Playwright]
    K --> E[Evidence]
    E --> R[Rule engine: YAML requirements]
    E -.opt-in.-> L[LLM clause extraction]
    L -.quotes verified.-> R
    R --> F[Findings and report]
    F --> D
```

1. `POST /scans` validates the key, the rate limit and the target URL (400 if the target is not allowed), stores a `queued` row and submits the job to a bounded thread pool. The row id is the job id.
2. The collector runs a fresh browser context three times (no interaction, accept, reject) and gathers requests, cookies, banner buttons, forms, links and the policy text into one `ScanEvidence` object.
3. The rule engine evaluates 18 requirements from `requirements.yaml`. Context flags that the user did not set (for example "is consent the lawful basis") produce `assumption` findings instead of guesses.
4. With the option ticked, the policy text is chunked and sent to the LLM for clause extraction. The result feeds 7 clause-based checks.
5. The report and the evidence are stored as JSON. `GET /scans/{id}` returns the report, not the raw evidence.

## Design decisions and why

**Deterministic first, LLM only for text.** Browser behaviour (a tracker request before any click) is a fact, so plain code handles it. Reading a privacy policy is a language task, so that is the only place a model is used. The model is asked for structured output with a strict JSON schema, and every quote it returns is searched for in the policy text. A quote that is not there is dropped, so the model cannot invent policy language into a finding.

**No verdicts.** The four statuses separate what was observed from what it might mean legally. A tracker request is `verified_observation` when it is a fact; the legal reading ("this may be a problem under s.4 and s.6") stays `potential_issue`. The Act has no cookie-specific rule, and the code says so instead of pretending otherwise.

**Absence is not a finding by itself.** If the policy text does not state something, the finding is `potential_issue` only when every chunk of the policy was analysed; otherwise it is `manual_verification`. Retention periods and named recipients are not required notice content under s.5(1), so their absence is not flagged.

**One source of legal references.** `requirements.yaml` holds titles, references, what is observable and what is not. Checks look the reference up there, so a legal citation exists in exactly one place.

**Evaluation as a regression harness.** Seeded scenarios with expected requirement ids, scored for precision and recall, with the evidence saved so reruns need no scans and LLM answers cached by a hash of the policy text.

## Security

- **SSRF guard** (`app/security.py`): an explicit allowlist of hosts (`SCAN_ALLOWED_HOSTS`). Private and loopback addresses are reachable only through an allowlist entry that is exactly `localhost` or an IP literal. Redirects are validated hop by hop before the browser follows them, and every main-frame navigation is audited afterwards; a violation discards the scan.
- **Network layer in Docker**: the API container installs iptables rules at start-up that reject private, loopback, link-local and metadata ranges, except the database and demo store. It then drops to a non-root user with no capabilities. If the rules cannot be installed, the container does not start. This closes the residual risks the app-level guard cannot (a blind request from a subresource redirect, DNS rebinding to a private address). Public addresses stay reachable, so there is no per-domain filtering.
- **API**: one shared key compared in constant time, 16-character minimum. Scan creation is limited per client IP, and repeated wrong keys lock that IP out for the window. The limiter is in memory and assumes one API process.
- **Secrets**: only in `.env` (git-ignored). Prompts are never logged. Stored error messages are sanitised.

## Storage and migrations

One `scans` table with the evidence and report as JSONB. Alembic manages the schema (baseline `0001`). The API refuses to start if the database is not at the newest revision and never creates or alters tables itself; migrations are an explicit command. Tests use SQLite with `create_all`, plus tests that run the migration and compare it with the models.

## Layout

| Path | Role |
|---|---|
| `app/collector/` | Playwright collection, consent runs, tracker catalogue |
| `app/rules/` | requirements, loader, deterministic and clause-based checks, engine |
| `app/llm/` | provider client (Groq, Gemini), clause extraction with quote verification |
| `app/eval/` | seeded scenarios, scoring, harness |
| `app/api.py`, `app/jobs.py`, `app/db.py`, `app/ratelimit.py`, `app/security.py` | service layer |
| `ui/` | Streamlit app and API client |
| `demo_site/` | the test store with query toggles |
| `migrations/` | Alembic |
