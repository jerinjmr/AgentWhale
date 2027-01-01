<!-- Copyright (c) 2026 jerinjmr. MIT License. -->

# AgentWhale reliability and delivery roadmap

**Requirements for review · baseline 0.8.1 at 248fbdf**

This cycle covers five audit findings and nine open enhancements. Address both high-priority CI stories first. No milestone date or release is promised.

## Problem and success measures

Maintainers currently rely on local Windows checks and movable action versions. Operators also need predictable recovery after interrupted work, clear CLI feedback and evidence they can trust across clients. The goal is to reduce manual verification and repeated retries while keeping owners in control.

Success requires both CI platforms to report on pushes and PRs, one verified four-package artifact per green build, zero duplicate effects in recovery fixtures and a passing case for every applicable acceptance criterion. Each case must identify its requirement, commit, environment and outcome. Missing evidence stays visible.

## Delivery order

| Order | Scope | Exit evidence |
| --- | --- | --- |
| 1 | A1 then A2, high priority | Separate PRs for the same workflow. Validate both job names and the single artifact before pinning every reference. Require owner review of CI. |
| 2 | A3, A4 and #21 | Capture existing rejection behavior first. Verify timeouts and CLI errors. Then exercise retry accounting and recovery against the same fixtures. |
| 3 | A5 and #22 | Lock in the new failure behavior before refactoring. Exercise isolated test runs independently. |
| 4 | #23 and #24, then #25 | Use isolated runners and synthetic fixtures. Verify staging through a mock provider. |
| 5 | #26, #38 and #27 | Reuse the sprint report and retry evidence. Add blocker proposals to the dashboard. Verify lessons across two sprints. |
| 6 | #28 | Rehearse the assembled release on four clients and document remaining gaps. |

Use [#14](https://github.com/jerinjmr/AgentWhale/issues/14) as the tracker. Its completed items stay closed. #38 is included alongside the tracker. Existing issues retain their full criteria and shared checklist. The order above is a planning proposal, not a new hard dependency.

## Project rules and exclusions

All stories preserve owner approvals, spending limits, private project data, saved progress and evidence tied to the exact commit. A missing permission blocks the affected write. An empty project shows missing evidence without inventing a pass. Preserve the seven roles, overrides and automation modes. Update shared core, regenerate all four clients where relevant and include upgrade guidance, diagrams, test evidence and limitations. Store test definitions separately from run reports.

This cycle excludes production publication, new accounts, permission changes, automatic approval and changes to owner budgets. No new paid services are assumed.

## Audit stories

### [A1 · #46](https://github.com/jerinjmr/AgentWhale/issues/46) · Keep the required CI job stable and add Windows coverage

As a maintainer, I want to detect Windows regressions before merge.

- **A1-01** Given a push or PR, when CI runs, then Ubuntu Python 3.11 retains the exact job name `test` and Windows Python 3.13 runs the main and example suites separately.
- **A1-02** Given a failing Windows fixture, when results are reviewed, then the failure is visible and a missing `test` cannot satisfy the gate. A green run produces one artifact containing four archives and matching SHA256SUMS.

Out of scope — Changing server branch protections or adding Windows as a required check.

### [A2 · #47](https://github.com/jerinjmr/AgentWhale/issues/47) · Pin the build actions and review updates

As a release maintainer, I want to reproduce which action code built a package.

- **A2-01** Given the two CI jobs, when checkout, setup-python or upload-artifact is referenced, then every use identifies a verified upstream commit by full SHA and documents its version.
- **A2-02** Given a scheduled update, when a PR proposes new pins, then it runs the same checks with read-only contents and checkout credential persistence disabled. A floating reference fails validation. No update merges automatically.

Out of scope — Upgrading action major versions or changing runner permissions.

### [A3 · #48](https://github.com/jerinjmr/AgentWhale/issues/48) · Recover predictably after GitHub timeouts

As a coordinator operator, I want to resume a stalled check without duplicating work.

- **A3-01** Given a timed-out metadata read, when the deadline expires, then show a concise retry instruction and retain the prior checkpoint. A successful refresh advances once.
- **A3-02** Given a remote write of unknown outcome, when the session resumes, then require reconciliation before retry. Test both a completed write and one that never reached GitHub.

Out of scope — Changing the existing 90-second read deadline or adding automatic write retries.

### [A4 · #49](https://github.com/jerinjmr/AgentWhale/issues/49) · Explain invalid budget and QA inputs

As a CLI user, I want to correct input without interpreting a traceback.

- **A4-01** Given an invalid amount or rate, when parsed, then identify the argument and valid format, exit with a usage error and leave the ledger untouched. Verify valid micro-dollar input.
- **A4-02** Given incomplete JSON, when loading a QA plan, then show its filename, line and column without a traceback or generated files. Valid input retains existing output.

Out of scope — Changes to pricing, billing policy or the case schema.

### [A5 · #50](https://github.com/jerinjmr/AgentWhale/issues/50) · Preserve workflow behavior while separating decisions from execution

As a maintainer, I want to change one transition without disturbing another.

- **A5-01** Given saved 0.8.1 checkpoints, when resuming each supported phase, then table-driven tests verify the next phase, evidence retained or cleared and expected external actions before and after extraction.
- **A5-02** Given a paused, stale or blocked plan, when inspected, then no unauthorized delivery occurs. Review the coordinator and automation entry points separately and verify recovery after interruption.

Out of scope — New phases, checkpoint format changes or broader automation permissions.

## Existing GitHub stories

### [#21](https://github.com/jerinjmr/AgentWhale/issues/21) · Failure routing

As a Tech Lead, I want to preserve implementation attempts for code problems.

- **R21-01** Classify code, test, requirements, design and infrastructure failures. Route to Dev, QA, PM, Architect or the runner operator respectively. Refer uncertainty to the owner.
- **R21-02** Count three distinct occurrences of the same failure once each and alert the Tech Lead on the third. Repeated events on the same commit must not inflate counts. Bound infrastructure retries separately and preserve spending and rejection limits across restarts.

### [#22](https://github.com/jerinjmr/AgentWhale/issues/22) · Isolated test runs

As a QA engineer, I want to trust results from clean environments.

- **R22-01** Check runtime, port, service, migration and configuration readiness before testing. Report missing or stale dependencies without starting the suite.
- **R22-02** Run concurrent disposable environments with synthetic data. Interrupt one and prove cleanup touches only its own resources and reports contain no private data.

### [#23](https://github.com/jerinjmr/AgentWhale/issues/23) · Defensive review checks

As a reviewer, I want to see project-approved check results on the PR.

- **R23-01** Use isolated, least-privileged checks for dependency, secret and static-analysis reports. Show redacted severity, file and remediation.
- **R23-02** Using synthetic reports, verify unavailable mandatory checks and unresolved policy failures block delivery. Honor only documented exceptions with an owner, reason and unexpired end date.

### [#24](https://github.com/jerinjmr/AgentWhale/issues/24) · Browser and visual coverage

As a QA engineer, I want to detect user-visible regressions.

- **R24-01** Record actual desktop and mobile coverage across configured Chromium, Firefox and WebKit runners. Report unavailable combinations explicitly.
- **R24-02** Use masked deterministic fixtures for keyboard, focus, accessibility and overflow checks. Compare baseline and current images, distinguish layout changes from noise and require deliberate baseline acceptance.

### [#25](https://github.com/jerinjmr/AgentWhale/issues/25) · Staging and user acceptance

As a release owner, I want to approve a tested candidate with recovery evidence.

- **R25-01** Require opt-in, verified artifact identity, isolation and passing gates before staging. Provide preview, smoke results and a checklist from functional cases.
- **R25-02** Bind acceptance or rejection to the candidate commit and invalidate on change. Rehearse mock failure, rollback and migration compatibility without publishing to production.

### [#26](https://github.com/jerinjmr/AgentWhale/issues/26) · Evidence dashboard

As a project owner, I want to inspect progress and gaps together.

- **R26-01** Show project, revision, freshness and linked sprint, PR, CI, test, coverage, defect, retry, spending and release evidence.
- **R26-02** Display missing, interrupted and empty states. Verify redaction and safe rendering of untrusted text with no state changes by default.

### [#27](https://github.com/jerinjmr/AgentWhale/issues/27) · Cross-sprint learning

As a Tech Lead, I want to prevent repeated misses.

- **R27-01** Group escaped defects, repeated rejections and missed checks by cause over two sprints. Link the underlying issues and tests.
- **R27-02** Deduplicate proposed tests, lessons and rule changes, name owners and require owner approval for rule changes. Keep private details local.

### [#28](https://github.com/jerinjmr/AgentWhale/issues/28) · Four-client release readiness

As a release owner, I want to see evidence before declaring readiness.

- **R28-01** Verify clean install, upgrade, customization and approval preservation on all four clients. Identify unsupported combinations and check packages, manifests, digests and recovery instructions.
- **R28-02** Measure restart, duplicate events, resource limits and representative performance. Missing required evidence blocks readiness. List residual risks and never publish automatically.

### [#38](https://github.com/jerinjmr/AgentWhale/issues/38) · Blocker recovery proposals

As a sprint owner, I want to keep independent work moving.

- **R38-01** On an explicit external blocker, identify affected criteria, dependencies, shared files, capacity and safe alternatives or explain why none exist. Show order, risks, tests, downstream gates and unblock conditions once per changed blocker on the dashboard.
- **R38-02** Require owner approval for changes. Preserve story, case IDs and delivery gates. Exercise stale, partial, dismissed, resolved and duplicate events, cycles and conflicts across all four clients and three modes. A draft or elapsed time alone never qualifies.

## First roadmap investigation · #21

The current rejection path in core/scripts/coordinate.py increments attempts and moves to fix or escalation. Existing worker recovery in core/scripts/automation.py asks for inspection after interruption. Reuse those behaviors as comparison points. Do not assume every CI failure is a code rejection.

| Case | Synthetic sequence | Expected evidence |
| --- | --- | --- |
| R21-T1 | Replay a failed CI event three times on one head | One recorded occurrence, no repeated dispatch |
| R21-T2 | Same normalized error on three distinct heads for one task | One Tech Lead alert at the third occurrence, subject to existing stop limits |
| R21-T3 | Runner unavailable, restart, then successful check | Infrastructure counter persists separately, implementation attempts unchanged |
| R21-T4 | Write times out after remote success | Reconcile once, no repeated side effect |
| R21-T5 | Unknown cause or exhausted budget | Explain the stop to the owner without launching a worker |

## Decisions before implementation

Decide the infrastructure retry limit and what constitutes the same failure across commits before #21. Select supported disposable environments before #22 and the intended browser coverage before #24. The staging provider remains undecided. QA must map the final criteria to executable and manual cases before task assignment. No implementation or release permission is implied.
