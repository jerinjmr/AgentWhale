# Automation in AgentWhale

The optional Python worker uses the same seven roles and local checkpoint as the [coordinator](coordinator.md). It polls GitHub on an awake machine. You can close your editor after starting a background process. Closing a laptop or shutting down the machine stops polling unless the worker runs on another host.

| Mode | Checks GitHub | Advances checkpoints | Launches model jobs |
| --- | --- | --- | --- |
| `manual` (default) | On request | On request | Only in your interactive session |
| `monitor` | Yes | Preview only | Never |
| `supervised` | Yes | When checks pass | After you allow each job |
| `autonomous` | Yes | When checks pass | Only enabled jobs, within configured limits |

**You approve scope, design, sprint tasks, merges and production releases.** An approval review triggers a fresh check. The worker never merges PRs, adds approval labels, changes branch protection or deploys software.

## Quick start

1. [Install the plugin](clients.md), initialize a trusted Git project with `start` and push the reviewed setup to a GitHub repository with a default branch. Use a dedicated, isolated runner with a scoped GitHub worker account. Check `gh auth status` and `gh repo view`.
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

Use `supervised` first. Set a weekly budget, then change only the keys you need in the generated file. Keep the other settings. Example values below apply to a Python project.

```toml
mode = "supervised"
auto_triage = true
auto_plan = true
auto_review = true
auto_test = true
test_command = ["python", "-m", "unittest", "discover", "-s", "tests"]
max_runs_per_week = 10
reserve_usd = "2.00"
publish_pr_work = false
```

- **Plan.** PM drafts questions, Architect proposes a design and Tech Lead suggests a sprint. Their reports stay local. Complete interviews, create the planning PRs and record agreed story and design IDs through the coordinator. Existing approvals and merges allow the worker to advance.
- **Assign.** Use `sprint` interactively or enable `auto_assign` with a specific ordered `approved_tasks` list. Each task must link an approved story and list its dependencies. The worker respects S1 blocks and the [task format](coordinator.md#from-idea-to-release).
- **Build.** Enable `auto_implement` and `auto_fix` with narrowly scoped `allowed_paths` such as `["src/invoices/", "tests/invoices/"]`. Dev returns exact text edits. The runner applies them to a separate checkout and runs your test command. Without publication, inspect the local patch and publish manually. A failed local test stops the job for inspection.
- **Review.** When the worker account opens a PR containing a standalone `Fixes #12` line for the active task, Reviewer and QA can run in separate workspaces. Use `max_parallel_workers = 2` to run them concurrently. Reports must refer to the same head. Pending CI waits. Explicit failures can trigger fixes up to the configured rejection limit. After you merge and GitHub closes the task, the next task can start.
- **Publish PR work.** Only enable `publish_pr_work` if you authorize pushing task branches, opening PRs and posting verdicts. It also needs a Git author identity, GitHub write permissions and working CI. Fixes target the worker's own `issue-N-agentwhale` branch. Local-only reports are not GitHub verdicts. A completed preview is never published retroactively.
- **Triage and release.** `auto_triage` investigates open issues labeled `bug` once per issue, including existing ones. Findings stay local. `auto_release` prepares notes and rollback guidance after the release gate passes.

Start with one developer. For two or three independent tasks, set `max_parallel_developers`, identify the owner-confirmed merged `reference_feature`, and reserve disjoint subsets of `allowed_paths` under `[task_paths]`. For example, use `"12" = ["src/invoices/"]` and `"14" = ["src/customers/"]`. The worker can prepare independent PRs together. It verifies and advances them in sprint order.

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

Run `python .agentwhale/budget.py limit 20` to set an example $20 weekly limit. This changes the existing shared ledger for the OS account. Keep provider billing limits in place. Each launch permanently charges its configured reservation to the local weekly allocation, including failures. Claude receives a per-call budget flag. Other providers may bill more or less than the allocation. A run limit and timeout bound dispatch, not the provider invoice.

| Command after `automation` | Behavior |
| --- | --- |
| `watch` / `background` | Poll in the foreground or as a detached local process. The interval starts after a cycle finishes. No login or reboot service is installed. |
| `queue` / `dashboard` | Inspect job IDs or refresh the local report. The worker records notifications in the dashboard and console or `worker.log`. Optional `notify_bell` signals changes. |
| `allow 7` | Authorize pending job 7. Changes to scope, commit or policy invalidate pending decisions. |
| `stop` | Stop future polls. In-flight processes may finish. The coordinator's `pause` also blocks new dispatches until you request `continue`. |
| `retry 7` | After inspecting remote effects, requeue a failed or interrupted job under the same policy. Supervised retries need fresh approval. |

Restart the worker after a crash. It marks unfinished jobs interrupted and reconciles GitHub before dispatch. Check branches and PRs before retrying a partial push. Jobs with stale inputs cannot run. A changed configuration may require manual completion of an old job. Keep the local dashboard and logs private.

[Workflow diagram](how-it-works.md) · [Coordinator](coordinator.md) · [Back to AgentWhale](../README.md)
