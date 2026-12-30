![AgentWhale](assets/banner.png)

# AgentWhale

**An open-source team of AI agents for software engineering.**

Plan, build, review, test, and ship software with Claude Code, OpenAI Codex, Grok Build (Cursor), or GitHub Copilot.

[How it works](docs/how-it-works.md) · [Meet the team](#meet-the-seven-agents) · [Get started](#install) · [Try the demo](examples/split-bill)

## Features

- **Plan together.** PM and Architect refine requirements. Tech Lead checks feasibility and assigns work.
- **Build in parallel.** Up to five developers can tackle independent tasks while Reviewer and QA check each PR.
- **Choose how each role runs.** Set its automation mode, provider, model and weekly budget.
- **[Approve plans in chat](docs/coordinator.md#approve-a-plan-in-chat).** Review the exact PR and stories, then authorize the merge and label changes in one reply.
- **Stay in control.** Set [quality gates and merge rules](docs/quality.md). High-risk PRs need you by default. Review the sprint report before closing.
- **Learn from each sprint.** Review [anonymous lessons](docs/quality.md#sprint-retrospectives) before saving them in your project.
- **Design tests early.** Trace acceptance criteria to versioned cases, PRs and test results.

[Compare automation modes](docs/automation.md)

## Meet the seven agents

| Agent | What they do |
| --- | --- |
| [Product Manager (PM)](core/roles/pm.md) | Clarifies requirements and writes user stories with acceptance criteria. |
| [Architect](core/roles/architect.md) | Designs the system and breaks approved stories into technical tasks. |
| [Tech Lead](core/roles/tech-lead.md) | Prioritizes work, coordinates agents, and flags blockers. |
| [Developer](core/roles/dev.md) | Implements one issue per pull request and adds tests. |
| [Code Reviewer](core/roles/reviewer.md) | Independently checks the code for bugs, security risks, and project rule violations. |
| [QA Engineer](core/roles/qa.md) | Tests behavior against acceptance criteria, reports bugs, and verifies fixes. |
| [Release Engineer](core/roles/release.md) | Verifies release readiness and publishes only with your approval. |

## Install

[Install the plugin for your client](docs/clients.md#install-from-github). You'll need Git, Python 3.11+, and the GitHub CLI for online work.

[Upgrade the plugin without changing project files](docs/operations.md#upgrades)

## Start a project

Open a Git repository and give AgentWhale a goal. It sets up your project and starts the PM interview.

| Client | Example request |
| --- | --- |
| [Claude Code](docs/clients.md#claude-code) | `/agentwhale:coordinate start Build an invoicing app` |
| [Codex](docs/clients.md#codex) | `$agentwhale start Build an invoicing app` |
| [Grok Build](docs/clients.md#grok-build-editor) or [Copilot](docs/clients.md#github-copilot) | `Use the agentwhale skill with command start. Build an invoicing app.` |

## Run the team

Use `status`, `pause`, or `continue` with the same entry point. After you approve the plan, use `sprint` to coordinate delivery and `release` to prepare a candidate. [How the coordinator works](docs/coordinator.md)

New workers default to **Autonomous**. Jobs and GitHub writes stay off until you enable them. [Set up a worker](docs/automation.md#quick-start) to monitor GitHub between sessions.

Prefer to run individual roles? [Set up the project](docs/clients.md#confirm-setup) and choose a role below.

[Role commands](docs/workflow.md#role-commands) · [Operations](docs/operations.md) · [Contribute](CONTRIBUTING.md) · [Support](https://github.com/jerinjmr/AgentWhale/issues)

[Security](SECURITY.md) · [Privacy](PRIVACY.md) · [Terms](TERMS.md) · [MIT license](LICENSE)
