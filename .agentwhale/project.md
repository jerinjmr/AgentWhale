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

- Type of project (web app, API, mobile app, CLI, library, data pipeline): Python CLI and four generated client plugins
- Language, framework, database: Python 3.11+ standard library, local JSON checkpoints and SQLite worker journal
- Environments and hosting, or package registry: Local Git checkout and GitHub Actions on Ubuntu with Python 3.11
- Install: Follow docs/clients.md for the selected client. Development requires Python, Git and gh for GitHub operations.
- Run locally: python tools/package.py to validate and build the plugins
- Test: python -m unittest discover -s tests -v
- End-to-end test: python -m unittest discover -s examples/split-bill -v plus the clean-profile smoke checks in CONTRIBUTING.md
- Lint and type check: No separate lint or static type job in the current workflow
- Deploy or publish: Out of scope. Build local ZIPs and review dist/SHA256SUMS.
- Roll back: Restore the last verified plugin build and check saved state before resuming.
- Reference feature to copy: Coordinator verification in core/scripts/coordinate.py and tests/test_coordinate.py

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
