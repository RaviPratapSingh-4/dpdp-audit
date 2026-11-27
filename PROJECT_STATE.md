# PROJECT_STATE

## Scope

Evidence-based DPDP readiness auditor for websites. Not legal certification.

## Architecture

Collect (Playwright) -> deterministic YAML rules -> LLM clause analysis (quotes verified) -> findings (Verified/Potential/Assumption/Manual).

## Decisions

- Deterministic-first; LLM only for policy-clause classification.
- RAG optional, only if eval shows benefit.

## Milestones

- [X] Phase 0 foundation

## Current

Phase 0: environment + legal reading.

## Pending

Phases 1-10.

## Known issues

None.
