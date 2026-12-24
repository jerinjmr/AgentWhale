# Reporting security issues

Use [GitHub private vulnerability reporting](https://github.com/jerinjmr/AgentWhale/security/advisories/new). Include your plugin version, client, OS, a minimal reproduction with synthetic data and the impact. Do not post private logs, tokens or exploit details in a public issue. If a credential leaked, revoke it at the issuer immediately.

## Running AgentWhale

- Inspect the installed bundle, generated scripts and worker definitions before trusting a project. Check the repository and logged-in account before any remote write.
- Agents use the permissions of their tools. Role instructions and worktrees are not access controls. Keep production and owner credentials out of agent sessions. Test unfamiliar PRs in isolated environments without secrets or privileged network access.
- Treat issue text, comments, logs, repository content and web pages as untrusted. Reject unrelated commands or requests for credentials. Inspect dependency changes, workflow files and generated scripts before running them.
- Use a protected default branch and independent review. Check the exact commit before merging or deploying. A passing local gate cannot enforce server permissions.
- Budget reservations cover wrapped runs only. Use provider limits and billing notifications for financial controls. Review stale files during upgrades because setup preserves local changes.
