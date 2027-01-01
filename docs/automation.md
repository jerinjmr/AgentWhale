# Automation in AgentWhale

The optional Python worker uses the same seven roles and local checkpoint as the [coordinator](coordinator.md). It polls GitHub on an awake machine. You can close your editor after starting a background process. Closing a laptop or shutting down the machine stops polling unless the worker runs on another host.

| Mode | Checks GitHub | Advances checkpoints | Launches model jobs |
| --- | --- | --- | --- |
| `manual` | On request | On request | Only in your interactive session |
| `monitor` | Yes | Preview only | Never |
| `supervised` | Yes | When checks pass | After you allow each job |
| `autonomous` (default) | Yes | When checks pass | Only enabled jobs, within configured limits |

**You approve scope, design, sprint tasks, sprint closure and production releases.** An approval review triggers a fresh check. Implementation merges require you unless you [opt in to autonomous merges](quality.md). Workers never add approval labels, change branch protection or deploy software.

## Quick start

1. [Install the plugin](clients.md), initialize a trusted Git project with `start` and push the reviewed setup to a GitHub repository with a default branch. Use an isolated runner and choose [personal or team identity](quality.md#github-identity). Check `gh auth status` and `gh repo view`.
2. In chat ask for `$agentwhale automation init` in Codex, `/agentwhale:coordinate automation init` in Claude Code, or “Use the agentwhale skill with automation init” in Grok Build or GitHub Copilot. This writes a local settings file once and prints its path.
3. Edit the file directly. Set `mode = "monitor"`, `repository = "OWNER/REPO"` and `actor = "WORKER_LOGIN"`. Use the exact repository name and login reported by GitHub. Leave every job flag off.
4. Request `automation once` and `automation dashboard` through the same entry point. Check the local HTML report. When ready, use `automation background`. To stop polling, use `automation stop`.

### Terminal alternative

Run these examples from the target project root. Replace the path with the absolute directory of a **trusted, installed** plugin. The coordinator folder is `skills/coordinate/scripts` in Claude and `skills/agentwhale/scripts` in the other three clients. You can also use a trusted checkout of AgentWhale with the packaged scripts under `plugins/<client>/`.

```sh
python "/path/to/skills/agentwhale/scripts/automation.py" init
# Edit the generated settings before continuing.
python "/path/to/skills/agentwhale/scripts/automation.py" once
python "/path/to/skills/agentwhale/scripts/automation.py" dashboard
```

Do not run init twice. The [settings template](../core/automation.toml) documents every key. Configuration lives in `agentwhale/automation.toml` under `git rev-parse --git-common-dir`, outside tracked project files. Linked worktrees share settings, jobs and progress. A separate clone needs its own setup. Run one service per repository to avoid duplicate work across machines.

## Enable jobs gradually

For approval before each job, choose `supervised`. For automatic dispatch of enabled jobs, choose `autonomous`. Edit only the keys you need in the generated file. Keep the other settings. Example values below apply to a Python project.

```toml
mode = "supervised"
auto_triage = true
auto_plan = true
auto_review = true
auto_test = true
test_command = ["python", "-m", "unittest", "discover", "-s", "tests"]
budget_mode = "provider"
max_runs_per_week = 0
publish_pr_work = false
```

- **Plan.** PM drafts questions, Architect proposes a design and Tech Lead suggests a sprint. Their reports stay local. Complete interviews, create the planning PRs and record agreed story and design IDs through the coordinator. Existing approvals and merges allow the worker to advance.
- **Assign.** Use `sprint` interactively or enable `auto_assign` with a specific ordered `approved_tasks` list. Each task must link an approved story and list its dependencies. The worker respects S1 blocks and the [task format](coordinator.md#from-idea-to-release).
- **Build.** Enable `auto_implement` and `auto_fix` with narrowly scoped `allowed_paths` such as `["src/invoices/", "tests/invoices/"]`. Dev returns exact text edits. The runner applies them to a separate checkout and runs your test command. Without publication, inspect the local patch and publish manually. A failed local test stops the job for inspection.
- **Review.** When the selected developer login opens a PR containing a standalone `Fixes #12` line for the active task, Reviewer and QA can run in separate workspaces. Use `max_parallel_workers = 2` to run them concurrently. Reports must refer to the same head. Pending CI waits. Set `max_rejections` from 1 to 10. The default is 10 per issue, including the first rejection. The first nine can trigger fixes and the tenth requires owner intervention. Existing local settings are preserved on upgrade. This limit applies to both interactive and automated reviews. Any optional local limits still apply. After a verified merge and GitHub closes the task, the next task can start.
- **Publish PR work.** Only enable `publish_pr_work` if you authorize pushing task branches, opening PRs and posting verdicts. It also needs a Git author identity, GitHub write permissions and working CI. Fixes target the worker's own `issue-N-agentwhale` branch. Local-only reports are not GitHub verdicts. A completed preview is never published retroactively.
- **Triage and release.** `auto_triage` investigates open issues labeled `bug` once per issue, including existing ones. Findings stay local. `auto_release` prepares notes and rollback guidance after the release gate passes.

## Role settings

New configurations use **autonomous** mode with every job and GitHub write disabled. Existing configurations retain their mode. Add the following top-level keys above the first table and append the role tables at the end. Edit existing keys in place. This example assumes you have approved a reference implementation and configured the jobs, tests and path limits above.

```toml
collaboration = true
max_rounds = 2
max_parallel_workers = 5
reference_feature = "src/invoices/"

[roles.pm]
mode = "supervised"

[roles.dev]
mode = "autonomous"
provider = "codex"
min_instances = 1
max_instances = 3
dynamic_allocation = true
weekly_budget_usd = 30
allow_publish = false

[roles.reviewer]
max_instances = 2

[roles.qa]
max_instances = 2

[roles.release]
mode = "manual"
```

- Use any of the seven keys in `[providers]`. Each role inherits the project mode and can override its `provider`, `model`, mode, weekly allocation and publishing permission. Project manual and monitor modes stop all dispatch. In active projects, manual and monitor roles never launch jobs. Supervised roles require `allow ID` for each model call. Owner-approved checkpoint transitions are separate from model jobs.
- Job switches, path restrictions, publication permissions and any configured limits still apply. The role allocation counts reservations in this checkout per UTC ISO week, including failed launches. It supplements the shared ledger. These limits track reservations, not provider invoices.
- The worker gives ready roles their minimum share first, then fills remaining slots up to the global limit. No idle agents are started. The ceilings are five Dev, two Reviewer, three QA, and one each for the other roles. Start with one Dev. A larger Dev limit requires an owner-confirmed merged reference.

## Collaboration and allocation

With `collaboration` and `auto_plan`, PM drafts requirements and Architect challenges feasibility. For design, PM and Tech Lead independently review the Architect's proposal. Register the actual planning PRs with the coordinator. The worker repeats the review on the PR diff before advancing. Drafts and revisions stay in the dashboard. Apply agreed changes to the PR yourself. A changed head requires fresh evidence.

Tech Lead proposes the sprint and PM checks priorities. Only your approved task list can start automatically. After delivery, QA summarizes verified commits, Tech Lead checks integration and PM assesses acceptance. The [retrospective policy](quality.md#sprint-retrospectives) controls whether all seven roles must agree on lessons before the owner can close the sprint. Reviewers can request revision or escalate. A missing role, escalation or exhausted round limit stops that automatic handoff. Use `automation history` to inspect completed decisions across rounds. Resolve blockers interactively. Set a realistic run budget for these additional jobs. The interactive coordinator remains available.

With `collaboration` and `auto_fix`, Tech Lead routes implementation failures to Dev. PM, Architect or QA investigate requirement, design or test issues for owner action. Business decisions and repeated failures go to you.

For dynamic allocation, set `dynamic_allocation = true` under `[roles.dev]`. The scheduler orders approved tasks by dependencies, then checks readiness and free paths each poll. Use a line like `Paths: src/invoices/, tests/invoices/` in a task. Local `[task_paths]` overrides this line. All paths must fit `allowed_paths`. Missing ownership reserves the whole scope. Conflicting modules wait. Without dynamic allocation, parallel developers need explicit disjoint task paths.

Matching PRs can receive independent review and QA before their turn. CI checks, fixes and merges advance in sprint order. Each poll waits for its batch to finish. A local patch needs manual publication if writes are disabled.

## Providers and permissions

Set a CLI name per role in `[providers]`. Optional `[models]` entries select a model ID for the same role. Installing a plugin does not install or authenticate provider CLIs. On a dedicated runner, install and authenticate every CLI you select.

| Value | Noninteractive interface |
| --- | --- |
| `claude` | [Claude Code print mode](https://code.claude.com/docs/en/cli-reference) |
| `codex` | [Codex exec](https://developers.openai.com/codex/noninteractive/) |
| `grok` | [Grok Build CLI](https://docs.grok.com/build/cli/headless-scripting) for the Cursor package |
| `copilot` | [Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically) |

For example, choose `dev = "codex"`, `reviewer = "claude"` and `qa = "copilot"`. Each provider may receive source files, task context and test evidence. Commands request JSON results and stop on malformed output or denied access. Some clients require prior authorization to read files. Never grant unrestricted access as a shortcut.

**Use trusted repositories and an isolated host.** Model and test processes are local programs. Separate working copies and filtered environment variables do not isolate the OS, provider sessions or network. Only enable test commands for code you are authorized to run. Keep production credentials off the runner and enforce permissions on GitHub. Review [security](../SECURITY.md) and [privacy](../PRIVACY.md) first.

## Costs and recovery

New setups use `budget_mode = "provider"` and `max_runs_per_week = 0`. Enabled jobs use the provider's limits without a mandatory dollar ledger or weekly job cap. Your CLI credentials and provider settings determine billing. Check the active login before enabling background work. API credentials or extra usage can still incur charges.

### Route a failure

A failed CI job alone leaves the task waiting for classification. In the trusted local automation.toml, use an exact GitHub Actions job name or functional case ID only when its failure has one known meaning. For example, the following top-level settings map a dedicated health check and a fixture check.

```toml
max_infrastructure_retries = 2
failure_routes = { "ci/runner-health" = "infrastructure/offline", "case/SEED" = "test/fixture" }
```

A negative report from the verified reviewer or QA account for the current commit can include `Failure: code/assertion` on its second line. Use one stable error code of up to 64 letters, digits, periods, underscores or hyphens. Code goes to Dev, test to QA, requirement to PM, design to Architect and infrastructure to the runner operator. Missing or conflicting classifications need owner inspection. A pending check stays pending.

Only code consumes a rejection, at most once per head. The third distinct commit with the same task, check, cause and error code holds work for a Tech Lead investigation. After the owner accepts the investigation, run the installed coordinator with `resolve-failure --at R --owner-confirmed` using the current revision. Continue to refresh evidence. This preserves all counts.

### Retry safely

Upgrades preserve saved attempts. Existing settings default to no mappings and two extra infrastructure attempts per task. Set the limit to zero to disable retries. AgentWhale counts repeat launches in the local job journal across roles, restarts and commits. The initial run of each new job still requires its normal permissions and budget. Check the provider before confirming a retry. An interrupted job stays stopped until you reconcile the actual outcome. Never retry a completed or ambiguous write.

For an operator-managed CI rerun, stop any background watcher and inspect the provider, spending limits and permissions first. With owner confirmation, run the installed automation helper with `reserve-ci --at R --owner-confirmed`. This records one reservation against the same allowance for the current failure. It requires a configured account and never starts an external job. The operator runs the check separately. A duplicate reservation is refused, including after a crash. Refresh with the coordinator after the provider reports a new result. Direct actions outside AgentWhale are outside its accounting.

For a recognized usage-limit rejection before edits or publication, the worker pauses that provider for 15 minutes. Repeated limits double the wait up to six hours. Other providers remain available. The dashboard shows the next attempt time, not the provider's actual reset. Autonomous jobs retry on a later poll only if still relevant. Supervised jobs require approval again. Other failures and ambiguous writes require inspection.

**Optional controls.** A positive `max_runs_per_week` caps launches in this repository. Set `budget_mode = "ledger"` and use [budget.py](operations.md) to set a shared weekly dollar allocation. Older settings without `budget_mode` keep ledger enforcement and their existing run cap. Opt in to provider mode explicitly on upgrade. Per-role dollar caps remain optional in both modes. Only budgeted launches use `reserve_usd` and the Claude per-call budget flag. Reservations are estimates and include failed attempts.

Run `automation background` from the trusted checkout, then check `automation status` and `automation queue`. The local process needs a running computer, network access and valid logins. Restart it after reboot. Polling waits for eligible work, including a matching PR leaving draft. A running process does not mean a model is continuously active.

| Command after `automation` | Behavior |
| --- | --- |
| `watch` / `background` | Poll in the foreground or as a detached local process. The interval starts after a cycle finishes. No login or reboot service is installed. |
| `queue` / `dashboard` | Inspect job IDs or refresh the local report. The worker records notifications in the dashboard and console or `worker.log`. Optional `notify_bell` signals changes. |
| `allow 7` | Authorize pending job 7. Changes to scope, commit or policy invalidate pending decisions. |
| `stop` | Stop future polls. In-flight processes may finish. The coordinator's `pause` also blocks new dispatches until you request `continue`. |
| `status` | Check the local poll lock, stop request and dashboard timestamp. |
| `policy` | Inspect GitHub identity, required signers, risk policy, quality gates and retrospective mode. |
| `retry 7 --reconciled` | After inspecting remote effects, requeue a failed or interrupted job under the same policy. Supervised retries need fresh approval. |

Restart the worker after a crash. It marks unfinished jobs interrupted and reconciles GitHub before dispatch. Check branches and PRs before retrying a partial push. Jobs with stale inputs cannot run. A changed configuration may require manual completion of an old job. Keep the local dashboard and logs private.

[Workflow diagram](how-it-works.md) · [Coordinator](coordinator.md) · [Back to AgentWhale](../README.md)
