<!-- Copyright (c) 2026 jerinjmr. MIT License. -->

# Route failures before spending a retry

Proposed for [story #21](https://github.com/jerinjmr/AgentWhale/issues/21). The existing coordinator owns rejection counts. The optional worker can stop and restart independently. A worker-only counter would miss manual sessions. Parsing CI messages would also let arbitrary output control dispatch.

## Decision

Keep the existing FailedCI exception and attach structured observations from the gate. Preserve the message for CLI users. A check conclusion alone cannot distinguish a failed assertion from a broken runner. Only trusted configuration or an authenticated structured finding may establish cause. Discard free text from identity and routing. Treat missing or contradictory evidence as unknown.

| Evidence | Handoff | Effect |
| --- | --- | --- |
| Verified implementation defect | Dev | Use reject once per affected head and enforce max_rejections |
| Test defect | QA | Request corrected evidence and keep the gate closed |
| Requirement gap | PM | Request clarification |
| Design gap | Architect | Request design review |
| Confirmed runner failure | Runner operator | Check the separate retry allowance |
| Unknown or mixed causes | Owner | Hold for classification |
| Pending or missing check | No dispatch | Preserve waiting state |

Use the current task and head from the coordinator. Reject stale observations. Store a versioned, optional failure record in the checkpoint with redacted identifiers, seen event IDs, counted heads per failure, investigation status and infrastructure retries used. Read absent records as empty. Preserve existing attempt counts on upgrade. Archive the summary with verified task evidence before resetting for the next task.

Deduplicate deliveries by source and event ID. Count a matching failure once per head even if a provider creates another run. Persist the third distinct head and a single investigation request in the same revision. Hold automated work for Tech Lead investigation. An earlier stop limit still wins. A green rerun on the same head requires fresh gate evaluation and cannot erase prior spending.

Persist a retry reservation before invoking a runner. Reuse the existing job journal and an idempotent key derived from task, head and reservation. Recheck revision, pause, mode, authorization and budget before dispatch. After a crash, reconcile the reservation against the journal and provider. If the outcome is uncertain, require owner inspection. Never infer that a missing response authorizes another write.

## Retry limits and failure identity

Read `max_infrastructure_retries` from the same project-local automation.toml as `max_rejections`. Default to two extra attempts per task after the first run. Zero disables infrastructure retries. Reject negative values, booleans and non-integers before allocating work. Keep the existing implementation rejection limit of ten and honor lower project limits. Stop when the applicable allowance runs out. Never reset it on a restart or a new head for the same task.

Match on task, check, cause and stable error signature. Use a trusted error code or a stable case ID and failure category. Exclude volatile timestamps, run IDs and commit hashes from the signature. A missing reliable signature requires inspection. For example, the same runner error on commits A, B and C triggers one alert on C. A second event for B adds nothing. A different error code on C counts toward a separate investigation. The alert never authorizes an extra attempt.

## Trade-offs and validation

Keeping the records in the checkpoint works without a background worker. It increases checkpoint size and requires redaction before reporting. Revisit storage if long tasks measurably slow checkpoint writes. Avoid a second database until manual and automated sessions can share one transaction boundary.

Extend tests/test_coordinate.py and tests/test_automation.py with PRD cases R21-T1 through R21-T5. Keep the ten-rejection regression with explicit code evidence. Add separate fixtures for pending, unclassified, stale and mixed findings, distinct checks, same-head recovery and a crash on either side of a reservation. Assert the role, counters, revision, investigation count and external calls after each step. Verify legacy checkpoints and generated client parity.
