![AgentWhale](assets/banner.png)

# AgentWhale

**Seven AI engineering roles, one GitHub workflow.** Take a feature from a rough idea to a reviewed pull request with Claude Code, Codex, Grok Build (Cursor), or GitHub Copilot.

[Get started](#install) · [Try the demo](examples/split-bill) · [Explore the seven roles](core/roles)

## Why AgentWhale?

- **Keep context when you switch tools.** Decisions, tasks, and test results stay in your repo, issues, and pull requests.
- **Get a second opinion.** Reviewer checks the code. QA independently tests the same commit against your requirements.
- **Stay in control.** You approve the scope, merge pull requests, and decide when to ship.

Open source. No AgentWhale account or server required.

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
