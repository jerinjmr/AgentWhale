# AgentWhale directory submission checklist

## Listing copy

An open-source team of AI agents for software engineering. Plan features, write code, review changes, test, and ship with seven specialized agents. You decide what to merge and when to release.

Requires a local Git checkout and Python 3.11+. For online work, authenticate the GitHub CLI. No AgentWhale account or hosted service is required. Use the [logo](../assets/logo.png), [guide](../README.md#install), [support channel](https://github.com/jerinjmr/AgentWhale/issues), [privacy policy](../PRIVACY.md) and [terms](../TERMS.md).

## Before submitting

- [ ] Review the license, artwork, policy text, public publisher identity and contact links. Confirm private reporting is available from the [Security page](https://github.com/jerinjmr/AgentWhale/security).
- [ ] Complete [local validation](../CONTRIBUTING.md#validate-locally). Check install and upgrade in all four clients. Verify autonomous defaults with jobs disabled and [automation modes](automation.md) with a test account. Exercise [coordinator commands](coordinator.md) including pause and resume in a disposable project. Rehearse the [demo](../examples/split-bill) and test a disposable GitHub PR with separate reviewer and QA sessions. Check that failed CI blocks release.
- [ ] Merge the reviewed version. Check public links from a signed-out session, including policy URLs on main. Confirm all manifests match the release tag and the installed plugins resolve to the reviewed version.
- [ ] Download the passing test job's agentwhale-packages artifact and unpack the outer archive. Verify the four ZIPs against the accompanying SHA256SUMS, for example with `sha256sum -c SHA256SUMS` on Linux. Use files from the same build. Attach the ZIPs and checksums to the matching GitHub release when approved.

## Claude

Use the [Claude submission form](https://claude.ai/directory/manage/new) and [plugin guide](https://claude.com/resources/articles/build-plugins-for-claude). Provide the public [repository](https://github.com/jerinjmr/AgentWhale) and identify the plugin directory `plugins/claude-code/` within the marketplace. The standalone archive is `agentwhale-claude-code-0.7.3.zip`. Its root contains `.claude-plugin/plugin.json`. Check the icon and run `/agentwhale:init Use the test CI job` in a disposable repository.

## OpenAI Codex

Follow the [submission guide](https://developers.openai.com/plugins/deploy/submission) in the [developer dashboard](https://platform.openai.com/plugins). Check the verified individual or business name that users will see before proceeding. Upload only `agentwhale-codex-0.7.3.zip`. Its root contains `.codex-plugin/plugin.json`. Check the logo and composer icon. Try `$agentwhale-init Use the test CI job` in a disposable repository.

The plugin uses skills and local tools with no MCP server. It declares [local execution](https://developers.openai.com/plugins/deploy/desktop-only) because it needs a checkout, Git and Python. Check availability and eligibility in the dashboard. Resolve automated findings and retest any changed build. Only the publisher should accept agreements, request review and approve publication.

## Grok Build (Cursor)

Validate the [marketplace manifest](../.cursor-plugin/marketplace.json) and [plugin](../plugins/cursor) with the [official template validator](https://github.com/cursor/plugin-template/blob/main/scripts/validate-template.mjs). Test the editor with the extracted `agentwhale-cursor-0.7.3.zip` and verify agent discovery before following the [publishing guide](https://docs.grok.com/build/agents-window/plugins).

## GitHub Copilot

Test the [marketplace](../.github/plugin/marketplace.json) and standalone `agentwhale-copilot-0.7.3.zip` with the [Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference). Confirm the root plugin.json, seven .agent.md profiles and the setup and coordinator skills. Verify VS Code separately using the plugin directory. A repository marketplace is distinct from a curated listing.
