---
name: agentwhale-init
description: Initialize AgentWhale in a local Git project on explicit request. Set up project files and checks without publishing changes.
---

This is a setup utility. Do not start the engineering team.

1. Confirm the intended project using `git rev-parse --show-toplevel`. Stop outside a Git working tree or if the target is ambiguous. Read host instructions. Check Python 3.11+ and Git. GitHub CLI is needed later for online operations.
2. Ask which GitHub Actions jobs run on both pull requests and default branch pushes. Use exact display names. If CI is missing, ask for a planned name and explain that delivery stays blocked until that job passes.
3. Resolve the bundled `scripts/agentwhale.py` relative to this SKILL.md. If its path is unavailable, stop and ask for the installed plugin location. Use the project root as the working directory. Never substitute a setup script from the target project. Pass job names as literal arguments. Quote paths and names for the current shell.
4. Run this example with the confirmed job in place of test. Repeat --check for each additional job.

```sh
python "<absolute path to this skill>/scripts/agentwhale.py" init codex --check test
```

5. Inspect `git status --short` and report created and preserved files. Review `.agentwhale/project.md`, `.agentwhale/checks.json`, worktree ignores and `docs/lessons-learned.md`. Rules and Python tools live in the installed plugin. Existing projects do not need a template refresh. Inspect any custom TEAM.md and overrides through the coordinator rules command. Never overwrite them automatically.
6. Explain next steps to the owner. Review the three workers in `.codex/agents/` and restart Codex before using `$pm`. Stop after local setup. Leave commits, labels, branch protections, budget changes and releases to the owner.
