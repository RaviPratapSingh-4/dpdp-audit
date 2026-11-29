# Demo script (about 5 minutes)

Set-up before the call: Docker Desktop running, then from the repo root:

```powershell
docker compose up -d db
docker compose --profile demo up -d
docker compose ps
```

Open the UI with `python -m streamlit run ui/main.py` (the API runs in Docker on port 8000). Demo store base URL inside Docker: `http://172.28.0.10:8001/`.

## 1. Frame it (30 s)
"It audits a site for DPDP readiness from the outside and shows the evidence behind every finding. It never says compliant or non-compliant."

## 2. A clean-ish baseline (60 s)
Scan `http://172.28.0.10:8001/?policy=1`. Open a finding and point at the status, the evidence list, the legal reference and the limitations line. Note that nothing says "pass".

## 3. A real problem, found from behaviour (60 s)
Scan `http://172.28.0.10:8001/?pretrack=1`. Expect a `potential_issue` for trackers before consent (REQ-CONSENT-02). Show the evidence: the tracker requests with their phase. Say what it does not claim: it cannot see whether personal data is processed.

## 4. The LLM step and its guard (90 s)
Tick "analyze policy" and scan `http://172.28.0.10:8001/?policy=2&pretrack=1`. Expect REQ-CONSENT-02 and REQ-TRANSP-01 (the policy denies sharing while trackers fire). Open the transparency finding and show the verified quote from the policy. Say: the model proposes, the code checks that the quote exists in the policy text, and a quote that does not exist is dropped.

## 5. Safety and engineering (60 s)
- Try scanning `http://example.com/` through the API or UI: it is refused with a message naming `SCAN_ALLOWED_HOSTS`.
- Show `Get-Content scripts\egress_probe.py -Raw | docker compose exec -T api python -` (all PASS).
- Show `.\scripts\check.ps1` (113 tests) and the evaluation table in `docs/eval-results.md`, and say plainly that the labels are synthetic.

## If something breaks
- Scan stays `running`: wait up to 60 s, the consent runs take time. If `failed`, read the error in the Scans tab.
- API not reachable: `docker compose ps`, then `docker compose logs api --tail 15`.
- LLM rate limit (free tier, about 2 chunks per minute): untick the LLM box and continue with deterministic findings.
