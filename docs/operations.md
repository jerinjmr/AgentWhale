# Operating AgentWhale

## Protect the default branch

Run setup from the target repository. Confirm the target with `gh repo view`. Use an owner account for administration and a separate, limited account for agent-created PRs. Keep owner tokens out of the agent environment. Require owner review through a catch-all entry such as `* @your-handle` in the target's `.github/CODEOWNERS`. Check for later patterns that override it. The owner needs write access.

First merge CODEOWNERS and a working CI workflow. Confirm the job names in `.agentwhale/checks.json` on PRs and default branch pushes. Preview with the owner account.

```sh
python .agentwhale/agentwhale.py protect
```

After verifying the preview, the repository and the availability of an independent approver, run once.

```sh
python .agentwhale/agentwhale.py protect --apply
```

This creates an active [GitHub branch ruleset](https://docs.github.com/en/rest/repos/rules#create-a-repository-ruleset) with no configured bypass actors. It requires a PR, one approval, code owner review for owned files, fresh approval after pushes, resolved review threads, an up-to-date branch and the specified GitHub Actions jobs. It blocks deletion and force pushes. Repeating the command creates another ruleset. Edit or disable it in repository settings. Repository plan and permissions must support rulesets.

**Avoid locking yourself out.** The PR author cannot approve their own PR. A solo maintainer who also authors PRs needs another eligible reviewer for those PRs. Check the rules on a test PR. GitHub may let a writer merge once all rules pass. For exclusive owner merging, restrict the agent to a fork or a credential without upstream merge access. The plugin cannot revoke permissions on a shared login.

## Check delivery

Run these from the project root against the trusted copy of the gate.

| Command | Success condition |
|---|---|
| `python .agentwhale/gate.py dependency 12` | Issue completed with a linked closing PR merged to the same repository's default branch. Inspect the returned PR to verify the required change remains in place. |
| `python .agentwhale/gate.py pr 13` | Open non-draft PR to the default branch with successful CI and an unchanged head SHA. |
| `python .agentwhale/gate.py release` | No open S1 and a stable default branch SHA with successful CI. |

The gate requires every configured Actions job and rejects pending, failed, skipped or cancelled checks and unsuccessful latest commit statuses. This strict policy can block releases with intentionally skipped jobs. Missing data, network failures and insufficient access block progress. Repeat the release check after owner approval. Deploy the tested artifact only if the SHA still matches. Enforce deployment approvals in the host environment too. A local command alone cannot prevent manual deployment.

## Budgeted runs

The [automation worker](automation.md#costs-and-recovery) charges the shared ledger a fixed allocation per launch across all four providers. This section covers direct noninteractive runs.

The optional launcher supports Claude Code and Codex only. Use provider spending controls for Grok Build and Copilot. For supported noninteractive tasks, set a weekly USD limit once per local OS account. These examples use a $25 limit and reserve $2 for one run.

```sh
python .agentwhale/budget.py limit 25
python .agentwhale/budget.py status
python .agentwhale/budget.py claude 2 "Use the agentwhale:reviewer agent to review PR 13 and report findings."
```

For Codex, substitute an actual model and three positive USD rates per million tokens, in input, cached input and output order. Use the applicable rates for your account. In PowerShell or Bash, single quotes keep the skill name literal.

```sh
python .agentwhale/budget.py codex 2 '$reviewer review PR 13' --model MODEL --rates INPUT CACHED OUTPUT
```

The launcher reserves funds atomically in `~/.agentwhale/budget.sqlite` before starting a process. Both tools and all local projects share the limit. Weeks start Monday UTC. A failed or interrupted run keeps its reservation. The ledger stores week, tool, amount and status. It does not store prompts or responses. Treat CLI output as sensitive.

Claude receives `--max-budget-usd` and reports its cost. Codex costs are estimates from [JSON turn usage](https://developers.openai.com/codex/noninteractive/) at the supplied rates. Codex can exceed a reservation during a run. An overrun is recorded and returns an error. The next launch must fit the remaining budget. Missing or partial usage, delegated work, model changes, subscriptions and external services can make this differ from billing. Reconcile against provider usage.

This is a launch limit for wrapped runs. Direct CLI sessions, other machines and processes outside the launcher bypass it. Use provider-side limits where available. Keep interactive interviews, owner decisions and release approval in a live session.

## Upgrades

For upgrades from 0.3.0, follow the [worker migration steps](coordinator.md#upgrading-from-030) before running a sprint.

For Grok Build, replace the local plugin directory with a fresh copy after saving any edits elsewhere. For other clients, refresh the marketplace and reinstall the plugin as needed. Rerun the [setup command](../README.md#start-a-project) for each client. This also adds the local helpers to projects initialized with v0.1.0. Compare preserved files with the new templates and merge changes through a PR. Keep project facts and lessons. Do not overwrite custom worker definitions or existing repository protections.
