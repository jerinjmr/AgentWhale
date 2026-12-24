# Split Bill walkthrough

Copy the two Python files to an empty directory, open it in a terminal and run these commands with Python 3.11+.

```sh
git init
python split_bill.py 1000 3
python -m unittest -v
```

Expect `334 333 333` and three passing tests. Run `/agentwhale:init` in Claude Code or `$agentwhale-init` in Codex. In Grok Build or Copilot, request the `agentwhale-init` skill. Give the planned job name `test`. Inspect the changes with `git status --short`. Setup works offline once installed. Live delivery requires a GitHub remote and passing Actions checks.

## Rehearse a change

Use the [role commands](../../docs/workflow.md#role-commands) in separate sessions. For this local exercise tell each role to draft its output in chat, avoid remote writes and stop at any unmet prerequisite. The following handoffs illustrate a proposed feature.

| Role | Request | Evidence to look for |
|---|---|---|
| PM | Let a group rotate who receives the extra cent. What needs deciding? | Ask whether the starting position counts from one and what happens after the last person. |
| Architect | Design an optional one-based `--start` argument with wraparound. | Preserve the current default. Reject positions outside the group. |
| Tech Lead | Draft the task and its acceptance checks. | Require `split_bill.py 5 3 --start 3` to print `2 1 2`. Identify missing CI before assigning. |
| Dev | Draft a failing test and a minimal patch. | The baseline rejects the new flag. The proposed patch keeps all existing tests green. |
| Reviewer | Check the patch for off-by-one errors. | Validate both bounds and the default independently. |
| QA | Draft black-box checks. | Cover a zero bill, fewer cents than people, wrapping and invalid positions. |
| Release | Assess readiness using only the evidence here. | Stop. A local test run supplies no reviewed commit or passing remote checks. |

For a quick failure drill, temporarily replace `share + 1` with `share` in the disposable copy. Run the tests and confirm lost cents are detected. Restore the line and rerun. On GitHub, a new commit requires fresh review and QA evidence.
