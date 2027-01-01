# AgentWhale

Project facts and domain rules. The installed AgentWhale plugin supplies default rules. Keep project-specific constraints in `.agentwhale/overrides.md`.

`TBD` means undecided. See [the invoice example](https://github.com/jerinjmr/AgentWhale/blob/main/examples/invoice-app.md) for how the domain rules can look.

## Product

The PM proposes these and the owner approves them.

- What it is: An open-source toolkit that coordinates seven engineering roles across four coding clients.
- Target users: Project owners, maintainers and engineering teams using AgentWhale.
- Problem it solves, and why they would switch: Teams can resume work across tools and review delivery evidence without reconstructing decisions from individual sessions.
- Target countries or markets: TBD
- Out of scope for now: Production publication, new accounts, permission changes, automatic approval and changes to owner budgets in this cycle.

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

1. Preserve owner approval boundaries. A missing permission stops the affected write. A proposed change to scope or dependencies requires explicit owner consent.
2. Preserve saved checkpoints and customizations across supported upgrades. Reconcile uncertain remote outcomes before retrying an action.
3. Keep private project details local and credentials out of shared evidence. Use synthetic data in test fixtures.
4. Respect configured budget and retry limits across pauses, restarts and repeated events.
5. Tie verification and release decisions to the exact commit. Missing or stale evidence cannot count as a pass.

## Project settings

- Copyright notice for new files: Follow the host project license and attribution policy.
- Weekly spend limit: owner sets it in the local AgentWhale budget ledger before metered runs
- Limits that differ from the team rules: none
