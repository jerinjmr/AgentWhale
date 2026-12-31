<img src="assets/logo.png" width="80" alt="AgentWhale whale logo">

# AgentWhale for Grok Build (Cursor)

An open-source team of AI agents for software engineering. Plan features, write code, review changes, test, and ship with seven specialized agents. Choose a personal GitHub login or separate team identities. Review sprint lessons before saving them locally. You set the [merge policy and quality gates](https://github.com/jerinjmr/AgentWhale/blob/main/docs/quality.md), close each sprint and approve releases. [Review and approve plans in chat](https://github.com/jerinjmr/AgentWhale/blob/main/docs/coordinator.md#approve-a-plan-in-chat).

In a trusted Git repository, try `Use the agentwhale skill with command start` with a feature idea. Use `status`, `pause`, `continue`, `sprint` or `release` with the same entry point. For setup alone, ask to run the `agentwhale-init` skill with the test CI job. Replace test with the exact Actions job name. Setup requires Python 3.11+ and Git. Use an authenticated GitHub CLI for online tasks.

Review generated files before committing. Ask for the AgentWhale PM agent to start the interview. If the host cannot delegate, start a fresh session for each role with the issue or pull request number.

New worker settings default to autonomous with all jobs off. Ask for `Use the agentwhale skill with command automation` to configure optional monitoring, supervised jobs or autonomous delivery. [Automation guide](https://github.com/jerinjmr/AgentWhale/blob/main/docs/automation.md)

[Guide](https://github.com/jerinjmr/AgentWhale#install) · [Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Terms](TERMS.md) · [License](LICENSE)

[Upgrade without changing project files](https://github.com/jerinjmr/AgentWhale/blob/main/docs/operations.md#upgrades)

Before assigning work, [upgrade the QA plan](https://github.com/jerinjmr/AgentWhale/blob/main/docs/quality.md#functional-checkpoints). Record each case against the exact commit and required environment. Only the owner can accept a deferral at sprint closure. Release checks remain mandatory.
