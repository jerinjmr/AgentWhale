# AgentWhale privacy

AgentWhale distributes local instructions and Python utilities. The project operates no hosted backend, analytics service or advertising tracker. It does not require a separate AgentWhale account.

## Where data goes

- Setup reads the Git working directory and writes project templates, CI job names, and worktree ignores. Codex setup also writes three project worker definitions. Setup does not contact GitHub. Project files can become public if committed or shared.
- Claude Code, Codex, Grok Build or GitHub Copilot may process prompts, selected source files, command output and other session context according to your client, provider, plan and settings. A local checkout does not guarantee local model processing.
- Git and GitHub CLI use your configured credentials and repository permissions. Issues, PR descriptions, reviews, logs, release notes and other submitted data have the visibility of the destination. Research, builds, tests, package managers and deployment commands may contact additional services you use.
- The coordinator stores the local phase, revision, repository and branch identifiers, issue and PR numbers, commit hashes, verdicts and CI status in `agentwhale-v1.sqlite` in the Git common directory. It reads GitHub metadata through your authenticated GitHub CLI. It does not persist conversations or source files in the checkpoint. After stopping work, you can remove that database to discard local progress.
- The optional worker polls GitHub using the configured account. Its local configuration, queue, job summaries, patches, notifications and dashboard live under `agentwhale/` in the Git common directory. The dashboard is a local file. Job results and logs can contain sensitive material. Stop the worker before removing its files. Removing local records does not delete provider sessions, GitHub records or the separate budget ledger.
- Enabled jobs send the effective rules, including local overrides, repository files, issue context, diffs and test evidence to the configured provider for each role. Each role can use a different provider. With collaboration enabled, summaries, planning diffs and feedback can cross provider boundaries. The local queue retains those decisions. The worker may run local tests. Publishing PR branches, review comments and QA reports requires a separate opt-in.
- The optional budget launcher reads CLI responses to compute costs. It stores the limit, UTC week, tool, cost and reservation status in `~/.agentwhale/budget.sqlite`. It prints output to the terminal. The ledger stores no prompts, source code or responses. Your shell and host tools may retain their own logs.

## Your controls

Review commands before execution. Use test data, least-privilege credentials and isolated worktrees. Keep sensitive values out of instructions, prompts, commits and public reports. Uninstall through your client. Review project changes before removing generated files or workers. After all runs stop, you can remove the local ledger to erase history and reset its spending limit. Removing local files does not erase remote content or Git history.

Consult [Anthropic](https://www.anthropic.com/legal/privacy), [OpenAI](https://openai.com/policies/privacy-policy/) and [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) about their own data practices. For Grok Build, check the data settings and policies of your editor and selected model provider. Ask general questions in [Issues](https://github.com/jerinjmr/AgentWhale/issues). For potential exposure of sensitive data use [private reporting](https://github.com/jerinjmr/AgentWhale/security/advisories/new).

## Planning approvals

Interactive planning previews and decisions persist in `agentwhale-approvals.sqlite` in the local Git common directory. Records include timestamps, preview IDs, GitHub login, repository, commits, file names, PR and story titles, labels, content fingerprints and attempted actions. Chat text and issue bodies are not stored in this ledger. The latest 100 events are shown by the approvals command. Keep this file private. Removing it invalidates pending previews and clears local history. GitHub retains its own activity records.
