# Limitations

What this tool can and cannot tell you.

## What an outside scan cannot see
Retention, breach handling, internal security, consent records and what happens to a submitted form are not visible from outside. They always come out as `manual_verification`. Forms are inspected but never submitted, and logged-in areas are not scanned.

## Coverage
One landing page plus the policy page. One network vantage point, so the consent experience in another region may differ. A policy on a host that is not in `SCAN_ALLOWED_HOSTS` is refused and the scan aborts.

## Heuristics
Banner, age-gate and language detection are heuristics. No banner detected means "banner not detected", and trackers without a detected banner become `manual_verification`. Tracker categories come from a curated list; an unlisted host is never called a tracker. "Manage preferences" is not treated as a reject button. A reject-button asymmetry is a signal only, because the Act does not expressly require a first-layer reject button.

## Legal reading
DPDP has no cookie-specific provision, so tracking before consent is only ever a `potential_issue` under s.4 and s.6. The rules apply about 18 months after Gazette publication (secondary sources say 2027-05-13). I have not read Fourth Schedule Part B or Rules 4, 13 and 17-23 in the Gazette text. The same requirement can appear twice, once from links and once from the policy text, by design.

## Clause analysis
It checks that a topic is stated, not that it is itemised, accurate or complete. A grievance period written in hours or months is not recognised. Only public policy text is sent to a provider, and I have not reviewed the free-tier data-use terms of Groq or Gemini.

## Evaluation
Thirteen seeded cases on a demo store. The labels and policies were written by the author of the checks. There is no real-site ground truth. Verified observations and manual-verification statuses are not scored.

## Service
One shared API key. The rate limiter and the start-up cleanup of interrupted scans assume a single API process. The egress rules apply only inside Docker and do not filter by domain. The UI has no PDF export and no scan comparison, and it was verified with Streamlit's test harness and a fake client rather than a live browser session by the assistant that wrote it. The dev database password is a local placeholder.
