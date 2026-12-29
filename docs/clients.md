# Client setup and handoffs

Each plugin runs independently. Codex adds small worker definitions that reference the installed skills. [Routine upgrades](operations.md#upgrades) leave project files untouched.

## Install from GitHub

These commands install from the default branch. To test an unmerged branch, use the [local installation steps](#local-installation). Run the commands for your client in a terminal. For GitHub operations, authenticate the GitHub CLI with `gh auth login`.

### Claude Code

```sh
claude plugin marketplace add jerinjmr/AgentWhale
claude plugin install agentwhale@jerinjmr
```

### Codex

```sh
codex plugin marketplace add jerinjmr/AgentWhale
codex plugin add agentwhale@jerinjmr
```

### Grok Build (Cursor)

Follow the [local installation guide](#grok-build-editor) to copy the **contents** of [plugins/cursor](../plugins/cursor) into a new `~/.cursor/plugins/local/agentwhale/` directory. Include the hidden `.cursor-plugin` folder. [Reload the editor](https://docs.grok.com/build/agents-window/plugins) with local plugin imports enabled.

### GitHub Copilot

```sh
copilot plugin marketplace add jerinjmr/AgentWhale
copilot plugin install agentwhale@jerinjmr
```

For VS Code, see [client setup and troubleshooting](#github-copilot-setup).

After installation, restart your client and [initialize your project](../README.md#start-a-project).

## Local installation

Use a trusted AgentWhale checkout at the version you want to test. Run the matching commands from its root. Open your **target project** before asking the client to initialize it.

| Client | Register this checkout | Install |
| --- | --- | --- |
| Claude Code | `claude plugin marketplace add ./` | `claude plugin install agentwhale@jerinjmr` |
| Codex | `codex plugin marketplace add ./` | `codex plugin add agentwhale@jerinjmr` |
| Copilot CLI | `copilot plugin marketplace add ./` | `copilot plugin install agentwhale@jerinjmr` |

Use a separate profile if you already registered a marketplace called `jerinjmr`. A local marketplace can load files from the checkout, so keep it available.

### Grok Build editor

Copy the entire `plugins/cursor` directory to a new `~/.cursor/plugins/local/agentwhale` directory. From the checkout, this command works on Windows, macOS and Linux and stops if the destination exists.

```sh
python -c "from pathlib import Path; from shutil import copytree; copytree('plugins/cursor', Path.home()/'.cursor/plugins/local/agentwhale')"
```

If you downloaded the Cursor ZIP, extract it there instead. Verify that `agentwhale/.cursor-plugin/plugin.json` is present. Reload the editor with local plugin imports enabled. Request the `agentwhale-init` skill in chat. This integration targets the [Grok Build editor](https://docs.grok.com/build/agents-window/plugins). The separate Grok terminal client has different discovery rules.

### GitHub Copilot setup

Run `copilot plugin list` to confirm the installed version. In VS Code, open the [Agent Customizations editor](https://code.visualstudio.com/docs/copilot/customization/agent-plugins), choose **Install Plugin from Source**, and select the full local path to `plugins/copilot` or the extracted Copilot ZIP. Select the folder containing `plugin.json`. Reload and check the available agents. Your organization's policy may restrict plugins.

### Confirm setup

Use [start](../README.md#start-a-project) for coordinated work. For setup alone use `/agentwhale:init` in Claude Code, `$agentwhale-init` in Codex or request the `agentwhale-init` skill in Grok Build or Copilot. Specify the exact GitHub Actions job names for PRs and default branch pushes. Check `.agentwhale/checks.json` against your workflow's job names. If your client cannot locate the skill, you can run its bundled helper directly from the target project. For example, replace the path in this command with the absolute path to the installed Copilot plugin.

```sh
python "/path/to/copilot/skills/agentwhale-init/scripts/agentwhale.py" init copilot --check test
```

For the Grok Build editor, substitute the Cursor plugin path and `init cursor`. This initializes project files only. The client must still discover the plugin to run its agents.

## Switching clients

Commit the reviewed setup files and use the same GitHub repository in each client. When switching to Codex, rerun setup to add the three project workers. Keep local worktrees separate. Never assign the same task to two developers.

Start a fresh session with the intended agent and paste a handoff like this one, replacing the sample identifiers.

> Use AgentWhale QA to verify PR 13 for issue 12. Confirm the current head matches the supplied commit SHA before testing. Report evidence for each acceptance criterion and stop if the commit changes. Do not merge.

Run Reviewer independently on the same commit. If the host cannot delegate, start each role manually. Share the issue, PR, and commit with each role, then return both results to the Tech Lead. A changed commit needs fresh evidence. Implementation merges and publication decisions stay with the owner. See [planning approvals](coordinator.md#approve-a-plan-in-chat).
