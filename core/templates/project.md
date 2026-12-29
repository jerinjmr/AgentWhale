# <Project name>

Project facts and domain rules. The installed AgentWhale plugin supplies default rules. Keep project-specific constraints in `.agentwhale/overrides.md`.

`TBD` means undecided. See [the invoice example](https://github.com/jerinjmr/AgentWhale/blob/main/examples/invoice-app.md) for how the domain rules can look.

## Product

The PM proposes these and the owner approves them.

- What it is: TBD
- Target users: TBD
- Problem it solves, and why they would switch: TBD
- Target countries or markets: TBD
- Out of scope for now: TBD

## Stack and commands

The Architect proposes these and the owner approves them. Write "none" where one does not apply.

- Type of project (web app, API, mobile app, CLI, library, data pipeline): TBD
- Language, framework, database: TBD
- Environments and hosting, or package registry: TBD
- Install: TBD
- Run locally: TBD
- Test: TBD
- End-to-end test: TBD
- Lint and type check: TBD
- Deploy or publish: TBD
- Roll back: TBD
- Reference feature to copy: TBD (set once the first complete feature is merged)

## Domain rules

Facts that must always hold in this project. Breaking one is always an S1 bug. The PM collects them from the owner. Write each so that a test can prove it, or write "none" if the owner confirms there are none.

1. TBD

Questions that help find them:

- What data must never be wrong, lost or changed after the fact?
- Who must never see or change whose data?
- Which calculations must be exact, and what is the correct rule?
- Which laws, standards or contracts apply?
- What must be recorded for audit?

## Project settings

- Copyright notice for new files: Follow the host project license and attribution policy.
- Weekly spend limit: owner sets it in the local AgentWhale budget ledger before metered runs
- Limits that differ from the team rules: none
