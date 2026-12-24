<img src="assets/logo.png" width="80" alt="AgentWhale whale logo">

# AgentWhale for OpenAI Codex

Plan a feature, split it into tasks, implement changes, review and test the same commit, then prepare a release. The seven roles are PM, Architect, Tech Lead, Dev, Reviewer, QA and Release.

In a trusted local Git repository, run `$agentwhale-init use the test CI job`. Replace test with the exact Actions job name. Python 3.11+ and Git are required. Use an authenticated GitHub CLI for online tasks. Setup is separate from the seven roles. Review the three worker files in `.codex/agents/` and start a fresh trusted Codex session before using `$pm`.

Review generated files before committing. Keep owner credentials separate from agent credentials. The owner decides what to merge or publish.

[Guide](https://github.com/jerinjmr/AgentWhale#install) · [Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Terms](TERMS.md) · [License](LICENSE)
