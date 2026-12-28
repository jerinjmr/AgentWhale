![AgentWhale](assets/banner.png)

# AgentWhale

**An open-source team of AI agents for software engineering.**

Plan, build, review, test, and ship software with Claude Code, OpenAI Codex, Grok Build (Cursor), or GitHub Copilot.

[How it works](#how-it-works) · [Meet the team](#meet-the-seven-agents) · [Get started](#install) · [Try the demo](examples/split-bill)

## Why AgentWhale?

- **Keep context when you switch tools.** Decisions, tasks, and test results stay in your repo, issues, and pull requests.
- **Get a second opinion.** The Reviewer checks the code. QA tests the same commit against your requirements.
- **Stay in control.** You approve the scope, merge pull requests, and decide when to ship.

No AgentWhale account or server required.

## How it works

```mermaid
flowchart TD
    PM[Product Manager] -->|You approve the scope| Arch[Architect]
    Arch -->|You approve the design| Lead[Tech Lead]
    Lead -->|Assign task| Dev[Developer]
    Dev --> Review[Code Reviewer]
    Dev --> QA[QA Engineer]
    Review --> Check{Review, QA and CI}
    QA --> Check
    Check -->|Fix needed| Dev
    Check -->|All pass| Merge([You merge])
    Merge -->|Sprint complete| Release[Release Engineer]
    Release --> Ship([You approve release])

    classDef owner fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    class Merge,Ship owner
```

The [coordinator](docs/coordinator.md) saves progress between sessions. Each code change needs fresh review and QA.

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

Open a Git repository and give AgentWhale a goal. It sets up your project and starts the PM interview.

| Client | Example request |
| --- | --- |
| [Claude Code](docs/clients.md#claude-code) | `/agentwhale:coordinate start Build an invoicing app` |
| [Codex](docs/clients.md#codex) | `$agentwhale start Build an invoicing app` |
| [Grok Build](docs/clients.md#grok-build-editor) or [Copilot](docs/clients.md#github-copilot) | `Use the agentwhale skill with command start. Build an invoicing app.` |

## Run the team

Use `status`, `pause`, or `continue` with the same entry point. After you approve the plan, use `sprint` to coordinate delivery and `release` to prepare a candidate. [How the coordinator works](docs/coordinator.md)

Prefer to run individual roles? [Set up the project](docs/clients.md#confirm-setup) and choose a role below.

[Role commands](docs/workflow.md#role-commands) · [Operations](docs/operations.md) · [Contribute](CONTRIBUTING.md) · [Support](https://github.com/jerinjmr/AgentWhale/issues)

[Security](SECURITY.md) · [Privacy](PRIVACY.md) · [Terms](TERMS.md) · [MIT license](LICENSE)
