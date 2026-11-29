# Evaluation results

Mode: full pipeline with LLM clause analysis. LLM: groq:openai/gpt-oss-120b. Target: potential_issue findings on the seeded demo store.

Overall: precision 1.00, recall 1.00 (TP 16, FP 0, FN 0).

| Requirement | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| REQ-CHILD-01 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-CONSENT-01 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-CONSENT-02 | 3 | 0 | 0 | 1.00 | 1.00 |
| REQ-CONSENT-03 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-CONSENT-04 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-CONTACT-01 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-GRIEV-01 | 2 | 0 | 0 | 1.00 | 1.00 |
| REQ-NOTICE-01 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-NOTICE-02 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-NOTICE-03 | 2 | 0 | 0 | 1.00 | 1.00 |
| REQ-RIGHTS-01 | 1 | 0 | 0 | 1.00 | 1.00 |
| REQ-TRANSP-01 | 1 | 0 | 0 | 1.00 | 1.00 |

## Scenarios

| Scenario | Expected | Predicted | Match |
|---|---|---|---|
| baseline_clean | - | - | yes |
| pretrack | REQ-CONSENT-02 | REQ-CONSENT-02 | yes |
| no_reject | REQ-CONSENT-03 | REQ-CONSENT-03 | yes |
| preticked_box | REQ-CONSENT-01 | REQ-CONSENT-01 | yes |
| tracks_after_reject | REQ-CONSENT-04 | REQ-CONSENT-04 | yes |
| no_policy_link | REQ-NOTICE-01 | REQ-NOTICE-01 | yes |
| minimal_policy | REQ-GRIEV-01, REQ-NOTICE-03, REQ-RIGHTS-01 | REQ-GRIEV-01, REQ-NOTICE-03, REQ-RIGHTS-01 | yes |
| policy_denies_sharing | REQ-CONSENT-02, REQ-TRANSP-01 | REQ-CONSENT-02, REQ-TRANSP-01 | yes |
| grievance_120_days | REQ-GRIEV-01 | REQ-GRIEV-01 | yes |
| policy_without_data_and_purposes | REQ-NOTICE-02 | REQ-NOTICE-02 | yes |
| no_contact_anywhere | REQ-CONTACT-01, REQ-NOTICE-03 | REQ-CONTACT-01, REQ-NOTICE-03 | yes |
| children_with_trackers | REQ-CHILD-01, REQ-CONSENT-02 | REQ-CHILD-01, REQ-CONSENT-02 | yes |
| no_banner_with_trackers | - | - | yes |

Limits: seeded violations on one synthetic store; scores show the checks behave as designed on these cases, not accuracy on real sites. Labels were written by the same author as the checks.
