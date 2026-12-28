![AgentWhale](assets/banner.png)

# AgentWhale

**An open-source team of AI agents for software engineering.**

Plan, build, review, test, and ship software with Claude Code, OpenAI Codex, Grok Build (Cursor), or GitHub Copilot.

[Meet the team](#meet-the-seven-agents) · [Get started](#install) · [Try the demo](examples/split-bill)

## Why AgentWhale?

- **Keep context when you switch tools.** Decisions, tasks, and test results stay in your repo, issues, and pull requests.
- **Get a second opinion.** The Reviewer checks the code. QA tests the same commit against your requirements.
- **Stay in control.** You approve the scope, merge pull requests, and decide when to ship.

No AgentWhale account or server required.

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

## Start a project

Open your repository and enter the prompt in your client. Replace `test` with your GitHub Actions job name.

| Client | Setup prompt |
| --- | --- |
| [Claude Code](docs/clients.md#claude-code) | `/agentwhale:init Use the test CI job` |
| [Codex](docs/clients.md#codex) | `$agentwhale-init Use the test CI job` |
| [Grok Build](docs/clients.md#grok-build-editor) or [Copilot](docs/clients.md#github-copilot) | `Use the agentwhale-init skill with the test CI job.` |

## Run the team

[Review the setup](docs/workflow.md), then ask the [PM](docs/workflow.md#role-commands) to plan your first feature.

> Help me plan CSV export for invoices. Ask who needs it and what to include, then draft acceptance criteria before writing code.

[Role commands](docs/workflow.md#role-commands) · [Operations](docs/operations.md) · [Contribute](CONTRIBUTING.md) · [Support](https://github.com/jerinjmr/AgentWhale/issues)

[Security](SECURITY.md) · [Privacy](PRIVACY.md) · [Terms](TERMS.md) · [MIT license](LICENSE)
