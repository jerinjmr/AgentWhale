# Quality gates and delegated merges

All seven roles share the same policy in Claude Code, Codex, Cursor with Grok Build and GitHub Copilot. [Initialize automation](automation.md#quick-start) from a trusted installation. Run the commands below at the project root with `AW` pointing to its scripts directory.

Upgrading preserves existing settings. Automatic merges start **off**, including in autonomous mode. The suite policy file is optional. The [case plan](#functional-checkpoints) is required before assignment. Finish active reviews before changing policy and check `python "$AW/automation.py" policy` after changes.

## GitHub identity

Set `identity_mode` at the top of the local automation file. This selects the GitHub login arrangement independently of automation level and retrospective mode. All four plugins use the same settings. Older configurations default to team mode and keep their existing permissions.

| Mode | Who opens the PR | Who runs checks and requests eligible merges |
|---|---|---|
| `personal` | Your own GitHub login | The same login on your own user-owned repository |
| `team` | The configured developer account | A separate collaborator with write access and no admin, maintain or bypass privileges |

**Personal setup.** Use the exact login reported by `gh api user --jq .login`. Leave `developer_actor` empty. No second token is needed. Use a trusted, isolated environment. Only the supervisor should have access to GitHub credentials.

```toml
identity_mode = "personal"
repository = "your-login/project"
actor = "your-login"
developer_actor = ""
```

**Team setup.** Use the example below with two identities for automated signoff or merge. For both modes, combine your identity settings with the job settings below. Edit existing keys once. Check `automation policy` before polling.

## Decide who can merge

Manual leaves control with you. Monitor observes. Supervised queues enabled jobs for your approval. Only autonomous can merge, and only for explicitly authorized tasks. A more restrictive role can prevent automatic signoff. You retain requirements, architecture, sprint selection, sprint closure and release decisions.

| Highest risk | Examples | After opting in |
|---|---|---|
| Low | Documentation or tests | Architect and Tech Lead |
| Medium | Ordinary feature code | Architect and Tech Lead |
| High | Authentication, billing, database changes | Both signoffs plus human action. Only team mode supports an explicit high-risk opt-in |
| Critical | CI, policy files, destructive SQL | Both signoffs plus human action |

The runner checks paths on both sides of renames and scans patches for risk indicators. Inspect the dashboard for per-file levels. Classification is heuristic. Keep sensitive areas outside allowed paths and enforce mandatory reviews with GitHub rules. Keep your branch protected, require current CI and up-to-date branches, and give the runner no bypass rights.

Personal mode defers protected or unknown branch status to the owner to avoid using admin exemptions. Keep protections in place. Automated signoffs can still run. An open change request blocks automatic merging.

Edit these **top-level fields** in the local file printed by `automation init`. Adapt the scope and trusted test command to your project.

```toml
identity_mode = "team"
repository = "org/project"
actor = "review-worker"
developer_actor = "dev-worker"

# Shared job settings for either identity mode
mode = "autonomous"
auto_signoff = true
auto_review = true
auto_test = true
publish_pr_work = true
auto_merge = true
auto_merge_high_risk = false
approved_tasks = [42]
allowed_paths = ["src/", "tests/"]
test_command = ["python", "-m", "unittest", "discover", "-s", "tests"]
```

Set `auto_signoff = true` and `auto_merge = false` for reviews with manual merges. Enabling automatic merges always enables both signoffs. Each decision consumes a separate job. Plan for at least four jobs per ready PR plus retries and retrospective work.

In team mode, if the supervisor also publishes development branches, provide `GH_AGENTWHALE_DEV_TOKEN` for the developer through the isolated runner's secret store. Never commit credentials. Run only trusted code on isolated disposable infrastructure. Environment filtering alone cannot isolate processes from the host or stored credentials.

The developer opens a same-repo PR with a single standalone `Fixes #42`. Reviewer and QA must each run successfully and publish evidence on that head. The Architect and Tech Lead independently review the diff and evidence on that revision. Inspect their decisions with `automation history`. The runner requires four distinct successful local jobs even if comments already say PASS. It posts review comments only. Internal decisions do not satisfy GitHub’s required human reviews. The runner checks scope, current policy, CI, evidence, mergeability and S1 blockers before requesting a squash merge pinned to the head. If the outcome is uncertain, inspect GitHub manually. It will not resubmit that head. The next task waits for verified issue closure and configured post-merge checks.

## Plan tests before coding

Have PM and QA map every approved criterion to a stable case. For backfill, compare existing tests to the approved criteria first. The [sample](../examples/split-bill/cases.json) maps one existing automated test and proposes a new manual case. Copy it as `cases.json`, replace the examples and add task and PR numbers as they become available.

```sh
python "$AW/quality.py" design cases.json
python "$AW/quality.py" design cases.json --write
python "$AW/quality.py" regression cases.json --changed src/cart.py
python "$AW/quality.py" trace cases.json --sha "$(git rev-parse HEAD)" --evidence results.json
```

Review and commit the plan and case files in `docs/testing` or set `--directory`. Existing files are preserved. Resolve “review existing” entries by hand. Include `repository` as `owner/name` in the plan and `story`, `task`, `pr` and optional `release` on each case for GitHub links. Trace prints Markdown and returns nonzero on gaps. It checks local automated test paths and supplied IDs, without querying remote links.

Regression selection returns case IDs. Map them to your trusted CI runner. Unknown changes or missing mappings select the entire regression pool. Always run the full suite after merging. For example, this repo [runs tests on PRs and pushes](../.github/workflows/test.yml). For bug fixes keep the reproducing test and link the failing and passing runs.

## Functional checkpoints

The same commands apply to Claude Code, Codex, Cursor and Copilot. Use the trusted installed scripts directory for `AW`. Keep a single coordinator checkout. QA and PM review criteria against the approved story before committing `docs/testing/cases.json`. The coordinator validates these declared requirements. It cannot infer missing requirements from prose.

```json
{
  "scope": "Session handling",
  "criteria": ["AC1"],
  "tasks": {
    "12": {"criteria": ["AC1"]},
    "14": {"nonfunctional": "Format the developer guide only"}
  },
  "cases": [{
    "id": "LOGIN-1", "story": 2, "task": 12, "criterion": "AC1",
    "preconditions": "Signed out with a synthetic account",
    "steps": ["Open sign in", "Complete a live provider login"],
    "expected": "The account home opens", "priority": "P0", "regression": true,
    "environment": {"auth": "live", "database": "local", "device": "physical"},
    "gate": "release", "deferrable": true
  }]
}
```

Every criterion needs a task mapping. Every assigned functional task needs its own cases and a nonempty `docs/testing/functional/ID.md` per case. Use stable unique IDs and distinct IDs for scenarios requiring different environments. A task with an explicit nonfunctional rationale cannot also declare cases. The default gate is merge. Only an explicitly deferrable release case allows risk acceptance. Keep environment values short, lowercase and synthetic, for example `live`, `local`, `mock`, `physical` or `emulated`. All required dimensions must match.

### Upgrade and plan

1. Backfill the tasks and environments in your existing case plan. Keep your edited Markdown. Run `python "$AW/quality.py" design docs/testing/cases.json --write` to create missing documents only.
2. Run `python "$AW/coordinate.py" plan-check 12 14` at planning. Review task scope and carried checks with the owner. The command only previews. The sprint command uses the approved tasks. Neither preview nor carryover authorizes new implementation or external writes.
3. If an active sprint predates case checks, or if task or story bodies, case definitions or case documents change, review the new plan. Have the owner run `python "$AW/coordinate.py" replan --at R --owner-confirmed` for outstanding tasks. Review affected cases again. Legacy totals and comments do not become per-case passes.
4. Read the case `definition` from coordinator status under `qa_plan`. Test the PR head. In a private file outside the checkout replace the placeholders below with the full commit and definition digests.

```json
{
  "id": "LOGIN-1", "sha": "40_HEX_CHARACTERS", "definition": "64_HEX_CHARACTERS",
  "status": "blocked", "method": "manual",
  "environment": {"auth": "live", "database": "local", "device": "physical"},
  "reason": "No device available", "owner": "QA", "action": "Repeat on Android",
  "target": "Sprint 3", "prerequisites": "Test phone", "follow_up": "#81",
  "consequence": "Device login unverified", "mitigation": "Hold release"
}
```

```sh
python "$AW/quality.py" record /private/attempt.json
python "$AW/quality.py" history
python "$AW/coordinate.py" verdict 12 FULL_PR_SHA
```

Use `manual` or `automated`. Passed and failed attempts require `actual` and `evidence`. Blocked means a prerequisite was unavailable, skipped means a deliberate omission and not executed means no attempt. All three require reason, owner, action and target. Include prerequisites, consequence and mitigation for deferral. Record the services actually used. A mock result cannot satisfy a live requirement. For a blocked check describe the intended environment and do not claim execution.

The recorder rejects incomplete input, stores only selected fields, and redacts common credential and email patterns. Use synthetic data and evidence references only. Never supply secrets or personal data. The append-only attempt history is in the Git common directory under `agentwhale/attempts.sqlite`. The latest matching observation counts once. Missing, stale and environment-mismatched results stay visible. Restrict access to that directory. Workers and dashboards may display evidence summaries.

Record outcomes from a trusted test harness or the human tester before automated QA signs off. A worker cannot infer individual results from a green job. A missing prerequisite pauses verification without a developer rejection. The verdict command reports the functional gate only. Reviewer, CI and configured suite checks still apply. Use `QA: MERGE VERIFIED SHA` when only release checks remain, and reserve `QA: PASS SHA` for full verification.

### Migrating an active sprint

Plan preview and owner migration can inspect a blocked task. Assignment and PR verification still require an unblocked task. Replanning preserves rejected PRs, escalation and retry counts. To import missing release checks from a completed earlier sprint, add a reviewed `prior_checks` array to the plan. Each entry needs a case id, numeric task, story and source_sprint, plus reason, owner, action, target, prerequisites, consequence, mitigation and follow_up. Use `replan --at R --owner-confirmed --import-carry`. This records the owner and deduplicates outstanding checks. It never grants risk acceptance, executes a test, reopens implementation work or creates issues.

### Carryover and risk decisions

Review `sprint_report.outstanding` and the separate implementation, functional and release fields. Run continue after evidence changes to refresh the report and retrospective. Each accepted release risk requires an explicit key and rationale. Incomplete records, failures and merge blockers cannot be waived. Legacy free-text risks are non-waivable. To document a resolved narrative risk add `resolved_risks` mapping its key to a verification reference in the original SHA evidence file. This cannot clear a case failure.

Check `planning_preview` and `active_qa` for follow-ups. The same case and required environment carry forward once, with the original sprint and any linked follow-up. Use the current default branch SHA and updated case definition for a rerun. Release preparation rechecks all release cases on the candidate SHA, including cases that passed on a PR. Owner risk acceptance never clears these checks. For a genuinely removed requirement between sprints the owner can use `python "$AW/coordinate.py" retire-case KEY --at R --owner-confirmed --note "Scope removed by decision 32"`. This records the removed case and rationale. It does not mark a test as passed.

## Require evidence

Optional `.agentwhale/quality.toml` example with illustrative thresholds. Use actual GitHub Actions job names that run on both the PR head and the merge commit.

```toml
regression_jobs = ["test"]
[checks]
unit = "required"
integration = "advisory"
functional = "advisory"
regression = "disabled"
traceability = "advisory"
security = "advisory"
uat = "advisory"
coverage = "required"
[coverage]
overall = 80
changed = 90
critical = 95
```

Omitted checks are disabled except coverage when thresholds are supplied. Required checks block on missing, stale, failed, pending or skipped evidence. Advisory findings stay visible. Named regression jobs are enforced independently of local JSON.

Use your trusted CI adapter to normalize results into this format. Replace SHA with the full commit ID. Store the verified artifact outside the checkout under `<git common directory>/agentwhale/evidence/<SHA>.json`. Never accept a PR-supplied report as trusted evidence. The runner reads this file locally. It does not download or authenticate artifacts.

```json
{
  "sha": "SHA",
  "source": "https://example.org/runs/42",
  "unit": {"status":"pass","passed":3,"failed":0,"skipped":0,"kind":"automated","source":"unit.xml"},
  "integration": {"status":"pending"},
  "functional": {"status":"skipped","passed":0,"failed":0,"skipped":1,"kind":"manual"},
  "coverage": {"overall":85,"changed":91,"critical":96,"uncovered":["cart.py:34"]},
  "cases": {"SPLIT-001":"pass"},
  "defects": [],
  "risks": ["Device testing pending"]
}
```

Run `python "$AW/quality.py" check results.json` at the tested commit. Supply separate counts and sources per suite, including traceability if enforced. Use actual coverage measurements. Label mocked results explicitly. A passing suite needs positive passes and zero failures and skips.

## Sprint retrospectives

The final verified task generates a retrospective in the sprint report. Review its observations and proposed preventive practices alongside quality results before deciding. Set the optional top-level field in `.agentwhale/quality.toml` before any table.

```toml
retrospective = "automatic"
```

| Mode | What happens before closure |
|---|---|
| `automatic` (default) | A local evidence review identifies repeat reviews, missing results, coverage gaps, failures and risks. With collaborative planning enabled, Tech Lead, PM and Architect can refine the findings. Their discussion is optional for closure. |
| `team` | All seven roles must agree. Missing decisions, revisions and escalations block closure. The owner can request rework. |
| `disabled` | Skip the retrospective and leave the lessons file untouched. Owner closure is still required. |

For a discussion, enable `collaboration` and `auto_plan` in [local automation](automation.md). Run the worker in supervised or autonomous mode with the participating roles enabled. Allow for three acceptance jobs plus three or seven retrospective jobs per successful first round. Normal provider, approval, budget and retry limits apply. A local evidence review alone makes no model calls. Check the report's `retrospective.jobs` for completed discussion jobs. An empty list means no completed discussion. After a policy change or an upgrade from a pending v0.7.0 report, run `continue` and review the refreshed report ID.

**What gets saved.** Closing or accepting risks writes the reviewed practices to `docs/lessons-learned.md` in the current checkout. Rework saves no lessons. The coordinator deduplicates rows and preserves existing custom text. Only predefined observations and actions can be added. No sprint IDs, names, companies, teams, links, customer details, raw comments or owner notes are copied. Existing custom text is not redacted. Inspect it before sharing. A documentation commit or PR is a separate action.

Interactive roles consult the file before work. Automated workers receive recognized practices from the local document as guidance. The private sprint report and worker history can contain operational details. Keep them private. Discussion jobs use your configured model providers. The retrospective creates no issues, sends no telemetry and reports nothing to another repository. Only create a project follow-up with explicit permission.

**Older sprints.** If the last completed sprint predates sprint reports, confirm its task IDs in delivery order. For example, run `python "$AW/coordinate.py" retro --at R 41 42` with the current revision and actual task IDs. This adds a report and requires a closure decision. The IDs must match the end of the verified delivery history. Check the sprint boundary yourself because older versions did not record it.

## Close a sprint

Ask for coordinator status. Inspect the report, per-PR commits, coverage, risks and missing results. Totals count executions on verified heads. Unknown counts appear as null. Review pending work before closing. Use the interactive owner account to decide on that exact report. Substitute the displayed revision and report ID.

```sh
python "$AW/coordinate.py" decide close --at R --report ID --owner-confirmed
python "$AW/coordinate.py" decide accept-risks --risk KEY --note "Device checks deferred until test phone arrives" --at R --report ID --owner-confirmed
python "$AW/coordinate.py" decide rework 51 52 --note "Add device checks" --at R --report ID --owner-confirmed
```

Repeat `--risk KEY` once per outstanding key. Choose one outcome. Rework needs outstanding task IDs. Closure permits planning the next sprint or preparing a release. Publishing remains a separate owner decision.
