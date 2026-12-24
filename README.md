![AgentWhale](assets/banner.png)

# AgentWhale

**Seven AI engineering roles for Claude Code and OpenAI Codex.** Start with a feature idea and follow it through GitHub issues, implementation, code review, testing, and release planning.

You choose which roles to run. The team shares context through project files, issues, and pull requests. You approve stories, merge changes, and decide when to ship.

[Install](#install) · [Start a project](#start-a-project) · [Run the team](#run-the-team) · [Try the demo](examples/split-bill) · [Upgrade](docs/operations.md#upgrades)

## Install

Choose a client and run its commands in your terminal. Both plugins include the setup files, so you can install directly from GitHub.

**Prerequisites** — Git, Python 3.11+, and the Claude Code or Codex CLI. For GitHub issues, pull requests, and CI checks, install the GitHub CLI and sign in with `gh auth login`.

### Claude Code

```sh
claude plugin marketplace add jerinjmr/AgentWhale
claude plugin install agentwhale@jerinjmr
```

### Codex

```sh
codex plugin marketplace add jerinjmr/AgentWhale
codex plugin add agentwhale@jerinjmr
```

Restart your client after installation.

<details>
<summary>Testing a local checkout?</summary>

Run the install commands from the AgentWhale checkout with `./` in place of `jerinjmr/AgentWhale`.

</details>

## Start a project

Want to try AgentWhale in a disposable repository first? The [Split Bill walkthrough](examples/split-bill) includes a small Python app, three tests, and a feature request for all seven roles.

### 1. Set up your repository

Open your project's Git repository and enter the matching prompt **inside your client**.

| Client | Setup prompt |
| --- | --- |
| Claude Code | `/agentwhale:init Use the test CI job` |
| Codex | `$agentwhale-init Use the test CI job` |

Replace `test` with the exact GitHub Actions job name that runs on pull requests and pushes to your default branch. List all required jobs if you have several. If CI is still in progress, give the planned name. Delivery stays blocked until the required checks pass.

Using both clients? Run both prompts in the same repository. Setup preserves existing files and adds missing worktree entries to `.gitignore`.

### 2. Review the generated files

| File | What to check |
| --- | --- |
| `.agentwhale/project.md` | Add your project name, goals, and constraints. Leave open decisions as `TBD`. See the [invoice app example](examples/invoice-app.md). |
| `.agentwhale/checks.json` | Confirm the required CI job names. |
| `.agentwhale/TEAM.md` | Review the [team rules](templates/TEAM.md), including which decisions need your approval. |
| `.codex/agents/` | For Codex, review the Dev, Reviewer, and QA workers before trusting the project. |

Run `git status --short` to see all changes. Inspect the Python helpers and `docs/lessons-learned.md` in your editor. Commit the reviewed setup files. For Codex, start a fresh session so it can load the workers.

### 3. Connect the GitHub workflow

From your project directory, confirm that `gh repo view` shows the intended repository. Then create any missing issue labels.

```sh
python .agentwhale/agentwhale.py labels
```

Configure [owner review and required CI checks](docs/operations.md#protect-the-default-branch) before delegating writes.

## Run the team

For a new feature, start with the **PM**. For Claude Code, run `claude --agent agentwhale:pm` in your terminal. In Codex, begin your message with `$pm`. Try this request in either client.

> Interview me about adding CSV export to our invoice list. Ask a few questions at a time. Show me draft acceptance criteria before changing files or opening issues.

If you already have approved stories, start with the **Architect**. Use a fresh session for each handoff and point the next role to the relevant issue or pull request.

### Role commands

Run Claude commands in your terminal. Enter Codex prompts in chat. Replace the sample issue and pull request numbers with yours.

| Role | Claude Code | Codex |
| --- | --- | --- |
| PM | `claude --agent agentwhale:pm` | `$pm start the interview` |
| Architect | `claude --agent agentwhale:architect` | `$architect design approved stories` |
| Tech Lead | `claude --agent agentwhale:tech-lead` | `$tech-lead delegate to Dev, Reviewer and QA` |
| Dev | `claude --agent agentwhale:dev` | `$dev implement issue 12` |
| Reviewer | `claude --agent agentwhale:reviewer` | `$reviewer review PR 13` |
| QA | `claude --agent agentwhale:qa` | `$qa verify PR 13` |
| Release | `claude --agent agentwhale:release` | `$release prepare a release` |

### From idea to release

1. **Plan.** The PM drafts requirements and stories. Merge the requirements document and apply the `approved` label to the stories you accept.
2. **Design.** The Architect records decisions and breaks approved stories into tasks. Review and merge the design before implementation.
3. **Build.** Ask the Tech Lead to delegate to Dev, Reviewer, and QA. Dev works in an isolated Git worktree and opens a pull request with tests.
4. **Verify.** Reviewer checks the code and QA tests the acceptance criteria. Both must pass the latest commit. Check CI before you merge.
5. **Release.** The Release role checks the candidate and prepares a rollback plan. You decide whether to ship.

## Guides and support

- [Operations](docs/operations.md) covers branch protection, delivery checks, and upgrades.
- [Budgeted runs](docs/operations.md#budgeted-runs) explains the optional launcher. AgentWhale does not meter interactive sessions.
- [Claude agents](claude-code/agents) and [Codex skills](codex/skills) contain the instructions for each role.
- [Contributing](CONTRIBUTING.md) and the [submission checklist](docs/submission.md) cover validation, packaging, and publishing.

[Get help](https://github.com/jerinjmr/AgentWhale/issues) · [Report a vulnerability](SECURITY.md) · [Privacy](PRIVACY.md) · [Terms](TERMS.md) · [MIT license](LICENSE)
