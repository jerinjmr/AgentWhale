![AgentWhale](assets/banner.png)

# AgentWhale

**An open-source team of AI agents for software engineering.**

Plan, build, review, test, and ship software with Claude Code, OpenAI Codex, Grok Build (Cursor), or GitHub Copilot.

[How it works](docs/how-it-works.md) · [Meet the team](#meet-the-seven-agents) · [Get started](#install) · [Try the demo](examples/split-bill)

## Features

- **[Personal or team mode](docs/quality.md#github-identity).** Use your GitHub login on your own repository or separate developer and reviewer accounts.
- **Plan and build together.** Turn requirements into test cases and assign independent tasks to up to five developers.
- **Review every ready PR.** Reviewer, QA and CI check the same commit. Architect and Tech Lead each sign off before an automatic merge.
- **[Run in the background](docs/automation.md#costs-and-recovery).** Use provider limits by default. Set optional job caps and budgets.
- **[Control automation](docs/automation.md).** Set permissions by role. Automatic merging is opt-in. High-risk PRs need you by default.
- **[Close the sprint](docs/quality.md#sprint-retrospectives).** Review test results and risks, request rework or accept the sprint. Choose an automatic retrospective or require all seven roles to agree.
- **Reuse lessons.** Save anonymous practices in `docs/lessons-learned.md` when you close the sprint. No automatic upstream feedback.

[How to approve a plan in chat](docs/coordinator.md#approve-a-plan-in-chat) · [Configure quality gates](docs/quality.md)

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
