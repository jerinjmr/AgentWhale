<!-- Copyright (c) 2026 jerinjmr. MIT License. -->

# Delivery architecture for AgentWhale

This design covers the nine open stories in the [PRD](prd.md) at 7a57d16. Tracker #14 groups #21 through #28. Story #38 covers recovery when external decisions block delivery. GitHub marks #46 through #50 as closed without plans for implementation. Their proposed changes are outside this design. No verification depends on those changes being available.

## First delivery

Start with #21. In core/templates/gate.py, verify_ci distinguishes failed checks from pending checks but reports a combined message. In core/scripts/coordinate.py, verify calls reject for failed functional cases, negative reviews and FailedCI. Today all three paths consume the same allowance. Preserve the required check named `test` and the separate PendingCI path. See [the routing decision](adr/001-failure-routing.md) for the proposed contract and regression cases.

## Existing boundaries and proposed contracts

- The installed coordinator reads project rules, resolves GitHub evidence through the gate and commits workflow checkpoints in the Git common directory. Preserve its CLI and compare-and-update revision checks. Keep checkpoint ownership with the coordinator. Workers return evidence.
- Separate an observation from its effect. A decision consumes a checkpoint, revision and observations and returns the next state and requested actions. Recheck pause, revision, permissions, budget and head before acting. A failed read leaves the last checkpoint intact. For uncertain writes, inspect the remote object and local journal before proceeding. An ambiguous outcome requires owner reconciliation.
- Record task, exact head, check, source event ID, normalized cause, occurrence time and a redacted evidence reference. Deduplicate deliveries of the same event and repeated observations of the same failure on a head. Keep infrastructure counts distinct from implementation rejections. Persist counters across restarts. The third distinct matching occurrence triggers a Tech Lead investigation.
- Keep versioned case definitions in docs/testing/cases.json. Append results through casework with case ID, commit, environment, outcome and evidence reference. Preserve existing outcomes. Missing environments and expired exceptions cannot turn a required check green. Dashboards read snapshots and never advance workflow state.
- Run external tools only through approved, isolated runners. Give test jobs no deployment credentials. Only the supervisor performs authorized writes. Keep raw observations local and expose redacted summaries. Require fresh owner decisions for changes to scope, dependencies, baselines and production delivery.
- Bind staging evidence to commit, package digest and target. Reconcile any previous deployment attempt before retrying. Record smoke outcome, preview reference and UAT decision. A new candidate invalidates the prior decision. Rehearse rollback with a mock adapter and require proof of service and migration compatibility.

## Proposed task boundaries

Each heading links to an approved parent story. Dependencies refer to technical tasks. Apply both PRD criteria and the full GitHub checklist for each story. These are planned checks, not completed QA evidence.

### [Task #52](https://github.com/jerinjmr/AgentWhale/issues/52) for [#21](https://github.com/jerinjmr/AgentWhale/issues/21) · Separate failure causes and retry accounting

**coordinate, automation, executor** · R21-01 and R21-02 · No technical prerequisite

Allow two infrastructure retries per task by default, configurable per project. Keep the ten-rejection limit and respect lower limits. Group failures by task, check, cause and stable error signature across distinct commits.

Route code to Dev, tests to QA, requirements to PM, design to Architect and infrastructure to the operator. Escalate unknowns to the owner.

**Verification** — Replay R21-T1 through R21-T5 from the PRD. Include restart, provider budget exhaustion and max_rejections.

### [Task #53](https://github.com/jerinjmr/AgentWhale/issues/53) for [#22](https://github.com/jerinjmr/AgentWhale/issues/22) · Provision disposable test environments

**executor and quality** · R22-01 and R22-02 · No technical prerequisite

Preflight runtimes, ports, services, migrations and fixtures. Register run-owned resources before use and clean only that inventory.

**Verification** — Run two jobs concurrently. Interrupt one, simulate stale configuration and partial setup, verify isolation and sanitized logs.

### [Task #54](https://github.com/jerinjmr/AgentWhale/issues/54) for [#23](https://github.com/jerinjmr/AgentWhale/issues/23) · Evaluate defensive reports

**quality and gate** · R23-01 and R23-02 · After #53

Normalize owner-configured checks into redacted findings. Apply severity policy and time-bound exceptions before delivery.

**Verification** — Use synthetic dependency, secret and static reports. Exercise unavailable required checks, missing owners and expired exceptions.

### [Task #55](https://github.com/jerinjmr/AgentWhale/issues/55) for [#24](https://github.com/jerinjmr/AgentWhale/issues/24) · Record browser and visual evidence

**casework, quality and executor** · R24-01 and R24-02 · After #53

Record actual engines, devices and viewports. Mask fixtures and require deliberate approval for baseline changes.

**Verification** — Check keyboard, focus, accessibility, overflow, noise, layout shifts, image pairs and absent browsers.

### [Task #56](https://github.com/jerinjmr/AgentWhale/issues/56) for [#25](https://github.com/jerinjmr/AgentWhale/issues/25) · Validate a staging candidate

**delivery, gate and casework** · R25-01 and R25-02 · After #54, #55

Require opt-in, verified artifact and isolated destination. Generate UAT from cases and bind the decision to the candidate.

**Verification** — Mock smoke success, refusal, changed head, failed migration, rollback and restored service. Assert no production publish.

### [Task #57](https://github.com/jerinjmr/AgentWhale/issues/57) for [#26](https://github.com/jerinjmr/AgentWhale/issues/26) · Build the read-only evidence view

**automation dashboard and quality** · R26-01 and R26-02 · After #52

Join sprint, PR, CI, tests, coverage, defects, retries, spend and blockers to source evidence with revision and freshness.

**Verification** — Render empty, stale, interrupted and hostile-text fixtures. Check escaping and redaction and compare state before and after.

### [Task #59](https://github.com/jerinjmr/AgentWhale/issues/59) for [#38](https://github.com/jerinjmr/AgentWhale/issues/38) · Propose blocker recovery

**coordinate, automation and dashboard** · R38-01 and R38-02 · After #57

Require explicit external evidence. Evaluate dependencies, test coverage, path conflicts and capacity. Notify once per change. Preserve obligations on replanning.

**Verification** — Exercise cycles, no safe slice, owner dismissal, stale approval, partial apply and recovery in four clients and three modes.

### [Task #58](https://github.com/jerinjmr/AgentWhale/issues/58) for [#27](https://github.com/jerinjmr/AgentWhale/issues/27) · Group recurring misses across sprints

**retro and quality** · R27-01 and R27-02 · After #52

Group escaped defects, rejections and missed cases by cause. Link evidence and deduplicate owned recommendations locally.

**Verification** — Replay two sprints twice. Verify one proposal, no remote disclosure and no rule edits before owner review.

### [Task #60](https://github.com/jerinjmr/AgentWhale/issues/60) for [#28](https://github.com/jerinjmr/AgentWhale/issues/28) · Check release readiness across clients

**package, setup and delivery** · R28-01 and R28-02 · After #56, #59, #58

Collect install, upgrade, customization, restart, duplicate-event, performance, resource and rollback evidence per client.

**Verification** — Rehearse four client profiles and manifest checks. Missing required proof blocks readiness. Document limitations and verify no publish.

## Build and rollout

Edit shared core sources and regenerate the four client distributions through tools/package.py --sync. Review the generated diff. Run the package consistency check and both unittest suites. Validate the documented upgrade path with preserved owner customizations, checkpoints and approvals. Test missing and stale evidence on each boundary. QA maps the final task IDs and functional cases before dispatch. Use only verified archives in SHA256SUMS. Stop on missing proof and restore the previously verified package if upgrade validation fails. No automatic release.

## Design decisions pending

Confirm deployment scale, runtime and spending constraints before staging. Specify the initial environment and browser profiles before scheduling their tasks. Keep live staging disabled until a provider and destination are explicitly selected.
