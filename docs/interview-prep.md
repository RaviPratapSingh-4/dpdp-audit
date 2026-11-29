# Interview prep

## The 30-second pitch
"I built an auditor that checks a website against India's DPDP Act from the outside. It drives a real browser, records what happens before and after the consent banner, and produces findings that each have evidence and a legal reference. The checks are deterministic code. An LLM is used only to pull clauses out of the privacy policy, and every quote it returns is verified against the policy text in code. It never gives a compliant or non-compliant verdict, only observations and potential issues."

## What I would stress
- Judgement about where an LLM belongs: only where the input is language, with output that code can verify.
- Honest evaluation: I report the scores and say what they do not prove.
- Production habits on a small project: migrations, rate limits, an SSRF guard, container egress rules, CI.
- Scope control: legal uncertainty is written into the data model instead of hidden.

## Questions to expect, with honest answers

**Why not just ask an LLM to read the whole site?** Browser behaviour is a fact and code can observe it exactly; a model would add cost, variance and no accuracy. The policy text is the one place where language understanding is needed.

**How do you stop the model from hallucinating?** Strict JSON schema output, and each quote is searched for in the policy text. If it is not found, it is discarded. A topic is reported as present only with a verified quote. Absence is a `potential_issue` only when every chunk was analysed.

**Your precision and recall are 1.00. Is that meaningful?** Only as a regression guard. I wrote the labels, the checks and the demo policies, the sentences are clean, and it is 13 cases on one synthetic store. I do not claim accuracy on real sites. The next step would be labelled real policies from people who did not write the checks.

**What are the false-positive risks on real sites?** Banner detection is heuristic, so a missed banner could turn into a wrong reading; the code downgrades to `manual_verification` when no banner is detected. Tracker lists are curated, so unknown hosts are never called trackers, which risks false negatives instead.

**Why no pass/fail?** The Act has no cookie-specific rule, many obligations cannot be seen from outside, and a wrong "compliant" is worse than no verdict. The status model keeps fact and legal reading apart.

**How did you handle SSRF?** An explicit host allowlist, redirects validated hop by hop, navigations audited afterwards, and in Docker iptables rules that reject private and metadata ranges. Remaining gap: no per-domain filtering of public addresses, and running outside Docker has no network-layer protection.

**Why Alembic, and why not auto-migrate on start-up?** `create_all` never alters existing tables, so the schema would drift the first time a column changed. The API checks the revision at start-up and refuses to run on the wrong one. The migration is an explicit command because the start-up cleanup already assumes a single process.

**What would you do next?** Multi-page crawling, labelled real policies for evaluation, retrieval grounding only if an eval shows it helps, per-key limits and a shared limiter store if it ever ran as more than one process, and a review of provider data-use terms.

**What would you do differently?** Start the evaluation set earlier with outside labels, and put the migration setup in from the first table.

## Numbers to have ready
18 requirements, 16 deterministic checks, 7 clause-based checks, 13 seeded scenarios, 113 tests, one baseline migration. Eval: 8/8 deterministic, 16/16 with the LLM step, on synthetic data.

## Be careful about
- Do not call it a compliance tool. The disclaimer is part of the product.
- Do not scan or demo against any company's live site. The test target is the demo store.
- My experience: about 7 months, made up of 5 months as an AI/ML intern at Hestabit plus a 2-month data science internship.
