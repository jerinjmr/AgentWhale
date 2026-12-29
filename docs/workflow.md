# Working with AgentWhale

[Install and initialize your client](../README.md#install) before using the roles. If your checks are still being set up, give the planned job names. Delivery stays blocked until the checks pass.

## Review the generated files

| File | What to check |
| --- | --- |
| `.agentwhale/project.md` | Add your project name, goals, and constraints. Leave open decisions as `TBD`. See the [invoice app example](../examples/invoice-app.md). |
| `.agentwhale/checks.json` | Confirm the required CI job names. |
| `.agentwhale/overrides.md` | Optional project rules. Review the [installed defaults and upgrade behavior](operations.md#upgrades). |
| `.codex/agents/` | For Codex, review the Dev, Reviewer, and QA workers before trusting the project. |

Run `git status --short` to see all changes. Inspect the worker definitions and `docs/lessons-learned.md` in your editor. Commit the reviewed setup files. For Codex, start a fresh session so it can load the workers.

## Connect the GitHub workflow

From your project directory, confirm that `gh repo view` shows the intended repository. Use the installed setup script to create missing issue labels. Replace the path with the actual installed location. Claude Code uses the `init` folder.

```sh
python "/installed/skills/agentwhale-init/scripts/agentwhale.py" labels
```

Configure [owner review and required CI checks](operations.md#protect-the-default-branch) before delegating writes.

## Run the team

For a new feature, start with the **PM**. For Claude Code, run `claude --agent agentwhale:pm` in your terminal. In Codex, begin your message with `$pm`. In Grok Build or Copilot, select or request the AgentWhale `pm` agent. Try this request.

> Interview me about adding CSV export to our invoice list. Ask a few questions at a time. Show me draft acceptance criteria before changing files or opening issues.

If you already have approved stories, start with the **Architect**. Use a fresh session for each handoff and point the next role to the relevant issue or pull request.

### Role commands

Run Claude commands in your terminal. Enter Codex prompts in chat. For Grok Build and Copilot, use the agent names in the first column. Replace the sample issue and pull request numbers with yours.

| Role and agent name | Claude Code | Codex |
| --- | --- | --- |
| PM (`pm`) | `claude --agent agentwhale:pm` | `$pm start the interview` |
| Architect (`architect`) | `claude --agent agentwhale:architect` | `$architect design approved stories` |
| Tech Lead (`tech-lead`) | `claude --agent agentwhale:tech-lead` | `$tech-lead delegate to Dev, Reviewer and QA` |
| Dev (`dev`) | `claude --agent agentwhale:dev` | `$dev implement issue 12` |
| Reviewer (`reviewer`) | `claude --agent agentwhale:reviewer` | `$reviewer review PR 13` |
| QA (`qa`) | `claude --agent agentwhale:qa` | `$qa verify PR 13` |
| Release (`release`) | `claude --agent agentwhale:release` | `$release prepare a release` |

If the Tech Lead cannot delegate, use the [manual handoff](clients.md#switching-clients) to run each role in a separate session.

### From idea to release

1. **Plan.** The PM drafts requirements and stories. Use [chat approval](coordinator.md#approve-a-plan-in-chat) or merge the requirements document and apply the `approved` label to the stories you accept.
2. **Design.** The Architect records decisions and breaks approved stories into tasks. Review and merge the design before implementation.
3. **Build.** Ask the Tech Lead to delegate to Dev, Reviewer, and QA. Dev works in an isolated Git worktree and opens a pull request with tests.
4. **Verify.** Reviewer checks the code and QA tests the acceptance criteria. Both must pass the latest commit. Check CI before you merge.
5. **Release.** The Release role checks the candidate and prepares a rollback plan. You decide whether to ship.
