![AgentWhale](assets/banner.png)

# AgentWhale

**Your AI software engineering team.** Seven roles take a feature from idea to release across Claude Code, OpenAI Codex, Grok Build (Cursor), and GitHub Copilot.

You choose which roles to run. The team shares context through project files, issues, and pull requests. You approve stories, merge changes, and decide when to ship.

[Install](#install) · [Start a project](#start-a-project) · [Run the team](#run-the-team) · [Try the demo](examples/split-bill) · [Upgrade](docs/operations.md#upgrades)

## Install

Choose [Claude Code](#claude-code), [Codex](#codex), [Grok Build](#grok-build-cursor), or [GitHub Copilot](#github-copilot). Each plugin includes the same project setup, roles, and checks.

**Prerequisites** — Git, Python 3.11+, and your chosen client. For GitHub issues, pull requests, and CI checks, install the GitHub CLI and sign in with `gh auth login`.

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

### Grok Build (Cursor)

Follow the [local installation guide](docs/clients.md#grok-build-editor) to copy the **contents** of [plugins/cursor](plugins/cursor) into a new `~/.cursor/plugins/local/agentwhale/` directory. Include the hidden `.cursor-plugin` folder. [Reload the editor](https://docs.grok.com/build/agents-window/plugins) with local plugin imports enabled.

### GitHub Copilot

```sh
copilot plugin marketplace add jerinjmr/AgentWhale
copilot plugin install agentwhale@jerinjmr
```

For VS Code, see [client setup and troubleshooting](docs/clients.md). Restart your client after installation. To test a branch before it reaches the default branch, follow the [local installation steps](docs/clients.md#local-installation).

## Start a project

Want to try AgentWhale in a disposable repository first? The [Split Bill walkthrough](examples/split-bill) includes a small Python app, three tests, and a feature request for all seven roles.

### 1. Set up your repository

Open your project's Git repository and enter the matching prompt **inside your client**.

| Client | Setup prompt |
| --- | --- |
| Claude Code | `/agentwhale:init Use the test CI job` |
| Codex | `$agentwhale-init Use the test CI job` |
| Grok Build or Copilot | `Use the agentwhale-init skill to set up this repository with the test CI job.` |

Replace `test` with the exact GitHub Actions job name that runs on pull requests and pushes to your default branch. List all required jobs if you have several. If CI is still in progress, give the planned name. Delivery stays blocked until the required checks pass.

Switching clients? Run setup for each in the same repository. Setup preserves existing files and adds missing worktree entries to `.gitignore`.

### 2. Review the generated files

| File | What to check |
| --- | --- |
| `.agentwhale/project.md` | Add your project name, goals, and constraints. Leave open decisions as `TBD`. See the [invoice app example](examples/invoice-app.md). |
| `.agentwhale/checks.json` | Confirm the required CI job names. |
| `.agentwhale/TEAM.md` | Review the [team rules](core/templates/TEAM.md), including which decisions need your approval. |
| `.codex/agents/` | For Codex, review the Dev, Reviewer, and QA workers before trusting the project. |

Run `git status --short` to see all changes. Inspect the Python helpers and `docs/lessons-learned.md` in your editor. Commit the reviewed setup files. For Codex, start a fresh session so it can load the workers.

### 3. Connect the GitHub workflow

From your project directory, confirm that `gh repo view` shows the intended repository. Then create any missing issue labels.

```sh
python .agentwhale/agentwhale.py labels
```

Configure [owner review and required CI checks](docs/operations.md#protect-the-default-branch) before delegating writes.

## Run the team

For a new feature, start with the **PM**. For Claude Code, run `claude --agent agentwhale:pm` in your terminal. In Codex, begin your message with `$pm`. In Grok Build or Copilot, select or request the AgentWhale `pm` agent. Try this request.

> Interview me about adding CSV export to our invoice list. Ask a few questions at a time. Show me draft acceptance criteria before changing files or opening issues.

If you already have approved stories, start with the **Architect**. Use a fresh session for each handoff and point the next role to the relevant issue or pull request.

### Role commands

Run Claude commands in your terminal. Enter Codex prompts in chat. For Grok Build and Copilot, use the agent names in the first column. Replace the sample issue and pull request numbers with yours.

| Role and agent name | Claude Code | Codex |
| --- | --- | --- |
| PM (`pm`) | `claude --agent agentwhale:pm` | `$pm start the interview` |
| Architect (`architect`) | `claude --agent agentwhale:architect` | `$architect design approved stories` |
| Tech Lead (`tech-lead`) | `claude --agent agentwhale:tech-lead` | `$tech-lead delegate to Dev, Reviewer and QA` |
| Dev (`dev`) | `claude --agent agentwhale:dev` | `$dev implement issue 12` |
| Reviewer (`reviewer`) | `claude --agent agentwhale:reviewer` | `$reviewer review PR 13` |
| QA (`qa`) | `claude --agent agentwhale:qa` | `$qa verify PR 13` |
| Release (`release`) | `claude --agent agentwhale:release` | `$release prepare a release` |

If the Tech Lead cannot delegate, use the [manual handoff](docs/clients.md#switching-clients) to run each role in a separate session.

### From idea to release

1. **Plan.** The PM drafts requirements and stories. Merge the requirements document and apply the `approved` label to the stories you accept.
2. **Design.** The Architect records decisions and breaks approved stories into tasks. Review and merge the design before implementation.
3. **Build.** Ask the Tech Lead to delegate to Dev, Reviewer, and QA. Dev works in an isolated Git worktree and opens a pull request with tests.
4. **Verify.** Reviewer checks the code and QA tests the acceptance criteria. Both must pass the latest commit. Check CI before you merge.
5. **Release.** The Release role checks the candidate and prepares a rollback plan. You decide whether to ship.

## Guides and support

- [Operations](docs/operations.md) covers branch protection, delivery checks, and upgrades.
- [Budgeted runs](docs/operations.md#budgeted-runs) explains the optional Claude Code and Codex launcher. AgentWhale does not meter interactive sessions.
- [Shared role instructions](core/roles) define the seven roles. [Client plugins](plugins) contain their generated versions.
- [Contributing](CONTRIBUTING.md) and the [submission checklist](docs/submission.md) cover validation, packaging, and publishing.

[Get help](https://github.com/jerinjmr/AgentWhale/issues) · [Report a vulnerability](SECURITY.md) · [Privacy](PRIVACY.md) · [Terms](TERMS.md) · [MIT license](LICENSE)
