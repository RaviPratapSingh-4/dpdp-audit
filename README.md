# dpdp-audit

[![ci](https://github.com/RaviPratapSingh-4/dpdp-audit/actions/workflows/ci.yml/badge.svg)](https://github.com/RaviPratapSingh-4/dpdp-audit/actions/workflows/ci.yml)

An evidence-based readiness auditor for websites, built around India's Digital Personal Data Protection Act 2023 and the DPDP Rules 2025. It opens a site in a real browser, records what actually happens (which trackers fire before consent, what the banner offers, what the signup form does, what the privacy policy says), and turns that into findings that each carry their evidence and a legal reference.

It is **not** legal advice, not a certification and not a compliance verdict. There is no pass/fail score. Every finding is one of four statuses: `verified_observation`, `potential_issue`, `assumption` or `manual_verification`. "No issue observed" can appear, but it never means "compliant".

It is meant for any public website, with particular attention to what shops and other consumer sites commonly do: signup and marketing-consent forms, consent banners, and ad and analytics trackers. I tested it only against a small demo store I wrote myself.

## How it works

```
POST /scans -> background job -> browser collection (SSRF-guarded) -> rule engine -> findings -> PostgreSQL
                                                       \-> optional LLM clause analysis (quotes verified in code)
```

- **Collection** (Playwright): requests before any interaction, after clicking accept and after clicking reject; cookies; the consent banner and its buttons; forms (inspected, never submitted); footer and policy links; the privacy policy text.
- **Rules**: 18 requirements in one YAML file that is the single source of legal references. 16 deterministic checks and 7 clause-based checks produce findings from the evidence.
- **LLM, used narrowly**: only to extract clauses from the privacy policy (Groq, with Gemini as fallback). Every quote the model returns is checked against the policy text in code, and a quote that is not found is discarded. The model never decides a legal status on its own. It is opt-in per scan.
- **API and UI**: FastAPI with an API key, a bounded worker pool and rate limits; a Streamlit UI; export to Markdown, HTML and JSON.

More detail and the reasoning behind the choices: [docs/architecture.md](docs/architecture.md).

## Evaluation

13 seeded scenarios on the demo store, each with an expected set of `potential_issue` requirement ids.

| Mode | Precision | Recall | TP / FP / FN |
|---|---|---|---|
| Deterministic checks only | 1.00 | 1.00 | 8 / 0 / 0 |
| Full pipeline (Groq gpt-oss-120b clause analysis) | 1.00 | 1.00 | 16 / 0 / 0 |

Read this with care. The labels and the demo policies were written by the same person who wrote the checks, and the policy sentences are clean and synthetic. The numbers show that the code behaves as designed and guard against regressions. They say nothing about accuracy on real sites, and there is no real-site ground truth yet. Details: [docs/eval-results.md](docs/eval-results.md).

## Responsible use

Scan only sites you own or have permission to test. The API refuses any target that is not in `SCAN_ALLOWED_HOSTS` (default: the local demo store). Only the public policy text is sent to an LLM, and only when you tick the option. I have not yet reviewed the data-use terms of the free-tier LLM providers.

## Quick start (Windows, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
Copy-Item .env.example .env
```

Edit `.env`: set `API_KEY` (16+ characters; `python -c "import secrets; print(secrets.token_urlsafe(32))"` makes one) and, for the LLM step, `GROQ_API_KEY` and/or `GEMINI_API_KEY`.

Run the stack with Docker (database, API and demo store):

```powershell
docker compose up -d db
docker compose run --rm api python -m alembic upgrade head
docker compose --profile demo up -d
```

Scan the demo store inside Docker at `http://172.28.0.10:8001/?policy=1`. Without Docker, run the demo store, the API and the UI in three windows:

```powershell
python -m uvicorn demo_site.app:app --port 8001
python -m uvicorn app.api:create_app --factory --port 8000
python -m streamlit run ui/main.py
```

The UI is at http://localhost:8501. Run the checks with `.\scripts\check.ps1` (ruff plus 113 tests, no network or Docker needed).

## What a finding looks like

The shape is below; the values are illustrative.

```json
{
  "requirement_id": "REQ-CONSENT-02",
  "title": "Third-party trackers observed before any consent interaction",
  "status": "potential_issue",
  "severity": "medium",
  "confidence": "high",
  "summary": "...",
  "evidence": [{"kind": "request", "ref": "https://tracker.example/collect", "detail": "..."}],
  "legal_refs": ["Act s.4", "Act s.6(1)"],
  "recommendation": "...",
  "limitations": "Whether personal data is processed cannot be seen from outside."
}
```

## Limitations

The main ones: one landing page plus the policy page, one network vantage point, heuristic banner detection, and no view of retention, breach handling, internal security or consent records. The full list is in [docs/limitations.md](docs/limitations.md).

## Docs

[Architecture](docs/architecture.md) | [Limitations](docs/limitations.md) | [Evaluation](docs/eval-results.md) | [Demo script](docs/demo-script.md) | [Interview prep](docs/interview-prep.md)
