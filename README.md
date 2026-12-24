![AgentWhale](assets/banner.png)

# <img src="assets/logo.svg" alt="" width="44" height="44" align="center"> AgentWhale

AgentWhale brings seven AI teammates to your GitHub project through Claude Code and OpenAI Codex. They turn a feature idea into a plan, implement it in isolated worktrees, and review and test each change before release. You decide what to build, merge pull requests, and approve releases.

## Install

Use Python 3.11+, Git, an authenticated GitHub CLI and one or both agent CLIs. Clone the repository once for the shared setup and optional budget launcher. Then install the plugin for your tool from GitHub.

```sh
git clone https://github.com/jerinjmr/AgentWhale.git
cd AgentWhale
```

**Claude Code**

```sh
claude plugin marketplace add jerinjmr/AgentWhale
claude plugin install agentwhale@jerinjmr
```

**Codex**

```sh
codex plugin marketplace add jerinjmr/AgentWhale
codex plugin add agentwhale@jerinjmr
```

Restart the client after installing. To test a local checkout, run the same commands inside the clone with `./` in place of `jerinjmr/AgentWhale`.

## Start a project

From the software project's Git repository, run the setup script from your clone. Substitute its actual path. Choose `claude`, `codex` or `both`. Replace `test` with a GitHub Actions job name that runs on PRs and default branch pushes. Repeat `--check` for each required job.

```sh
python ../AgentWhale/agentwhale.py init both --check test
```

1. Review `.agentwhale/project.md` and fill in the project name and known constraints. Leave undecided facts as TBD. See the [invoice example](examples/invoice-app.md).
2. Check `.agentwhale/checks.json`, the [team rules](templates/TEAM.md), and the generated files. Setup preserves existing files and appends missing worktree ignore entries. For Codex it installs three project workers in `.codex/agents/`. Review them before trusting the project.
3. In a repository with a GitHub remote, use `python ../AgentWhale/agentwhale.py labels` to create missing labels. Commit the reviewed files before starting workers. Configure [owner review and CI](docs/operations.md#protect-the-default-branch) before delegating writes.
4. Start with PM for a new product or Architect for an existing codebase. Use fresh sessions for handoffs. Interactive sessions are unmetered by AgentWhale. See [budgeted runs](docs/operations.md#budgeted-runs) before automating work.

## Run the team

Use the Claude command in a terminal and the Codex prompt inside Codex. For the Tech Lead, explicitly request delegation to Dev, Reviewer and QA. Use issues and PRs to carry context between sessions.

| Role | Claude Code | Codex | Output |
|---|---|---|---|
| PM | `claude --agent agentwhale:pm` | `$pm start the interview` | Product requirements and stories |
| Architect | `claude --agent agentwhale:architect` | `$architect design approved stories` | Decisions, contracts and linked tasks |
| Tech Lead | `claude --agent agentwhale:tech-lead` | `$tech-lead run delivery and delegate to dev, reviewer and qa` | Triage, assignments and merge readiness |
| Dev | `claude --agent agentwhale:dev` | `$dev implement issue 12` | Implementation and regression tests |
| Reviewer | `claude --agent agentwhale:reviewer` | `$reviewer review PR 13` | Findings tied to a commit |
| QA | `claude --agent agentwhale:qa` | `$qa verify PR 13` | Acceptance evidence and defects |
| Release | `claude --agent agentwhale:release` | `$release prepare a release` | Verified candidate and rollback plan |

Merge the PRD and apply `approved` to accepted stories. Merge the design before implementation. Both Reviewer and QA must pass the latest commit before owner merge. Ask the Tech Lead for a weekly retrospective to record lessons. No background scheduling is enabled.

## Repository guide

- [Claude agents](claude-code/agents) and [Codex skills](codex/skills) contain the seven roles.
- [Templates](templates) supply common project rules and GitHub checks.
- [Operations](docs/operations.md) covers branch protection, cost limits, release checks and upgrades.
- [Contributing and publishing](CONTRIBUTING.md) covers local validation and GitHub releases.

Licensed under [MIT](LICENSE).
