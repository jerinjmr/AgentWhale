# Coordinating a project

The coordinator is a skill that routes work to the seven existing roles. It runs while you interact with your client. It keeps one workflow per Git checkout, shared by linked worktrees. New worker settings default to autonomous with all jobs disabled. An [optional local worker](automation.md) can poll GitHub, queue role assignments and run approved work between sessions.

## Commands

Start in a trusted local Git repository with Git, Python 3.11+ and your [installed plugin](clients.md). Enter these prompts in chat. The examples use Codex. In Claude Code replace `$agentwhale` with `/agentwhale:coordinate`. In the Grok Build editor and GitHub Copilot, say “Use the agentwhale skill with command” followed by the same verb and request.

| Request | What happens |
| --- | --- |
| `$agentwhale start Build an invoicing app` | Initializes project files and starts PM discovery. Provide the CI job names when asked. |
| `$agentwhale rules` | Shows current team defaults, local constraints and chat approval availability. |
| `$agentwhale status` | Shows saved progress, active task, PR, evidence and next step without dispatching work. |
| `$agentwhale pause` | Prevents new coordinated handoffs. Already running commands may finish. |
| `$agentwhale continue` | Resumes from the checkpoint and rechecks the current phase. Use after owner decisions, CI or a merge. |
| `$agentwhale sprint Delegate tasks 12 and 14 to Dev, Reviewer and QA` | Checks the ordered task list and starts one task at a time. Replace the example numbers with yours. |
| `$agentwhale release` | Checks the default branch, CI and critical bugs, then asks Release to prepare a candidate and rollback plan. |

## Approve a plan in chat

At the requirements or design checkpoint, ask for `$agentwhale preview`. Check the repository, owner account, diff, PR head and story list. When the coordinator explicitly asks whether to merge and update the listed stories, reply **Approved** to that preview. You can still use GitHub directly.

The coordinator rechecks the active revision, identity, base and head commits, PR metadata, configured CI and story snapshots. Only a clean same-repo planning PR can be squash-merged. Eligible files are the expected planning document, the project brief in `.agentwhale/project.md` and, for design, decision records in `docs/adr/`. Review project settings carefully. Required GitHub reviews still apply. An implementation PR or release cannot use this command.

Requirements approval changes each listed open story from `spec-review` to `approved`, preserving unrelated labels. Design approval changes no labels. A preview expires in 15 minutes. A new preview replaces it. A submitted decision is single-use. Changed scope needs fresh review.

**Trust boundary.** Use a trusted interactive session signed in as the personal repository owner or an organization repository administrator. The host interprets your reply and attests to it. The CLI cannot authenticate chat authors or prove consent independently. Anyone with access to this local account and its GitHub credentials can invoke the CLI. Keep privileged credentials away from unattended workers. Existing project restrictions still apply. Review the [effective rules](operations.md#upgrades) before using this path.

**Recovery.** GitHub merging and label changes are separate operations. Run `$agentwhale approvals` for recent local events, then inspect the actual PR and stories. If the merge succeeded but a label write failed, reconcile remaining labels manually after checking each story. Run `continue` to verify the result. Do not repeat a merge after a timeout. The ordinary worker has no approval command.

## From idea to release

1. **Start locally.** Review the generated files before trusting them. For an empty repo, create a GitHub remote and push a reviewed initial commit before opening a PR. Configure a real Actions job for pull requests and default branch pushes. Naming a job during setup does not create a workflow. Authenticate with `gh auth login` and confirm the repository and account. Approve label creation separately.
2. **Approve scope.** PM interviews you, drafts requirements in `docs/prd.md` and creates story issues after agreement. Merge the requirements PR and label accepted stories `approved`. Use `continue`. The coordinator verifies the merged PR and labels before handing off to Architect.
3. **Approve design.** Architect prepares `docs/architecture.md` and linked tasks. Merge the design PR and continue for a sprint proposal. For existing tasks add standalone lines such as `Parent story: #11` and `Depends on: none` or `Depends on: #12, #14`. Keep the parent open through implementation.
4. **Delegate.** Review the [mandatory QA plan and carried tests](quality.md#functional-checkpoints) with the owner. Run `plan-check` with the proposed task numbers and return any gaps to QA. Confirm the sprint and request delegation. Tech Lead coordinates Dev, Reviewer and QA. Each PR needs its own `Fixes #12` line for the active task. Use separate sessions if your client cannot delegate. The [manual commands](workflow.md#role-commands) remain available.
5. **Verify and merge.** The coordinator checks the newest matching report for each role under the active GitHub CLI identity. Reviewer submits a PR review comment starting with `REVIEW: PASS SHA` or `REVIEW: CHANGES REQUIRED SHA`. QA records each attempt, checks the coordinator verdict and posts a PR conversation comment starting with `QA: PASS SHA`, `QA: FAIL SHA`, `QA: BLOCKED SHA` or `QA: MERGE VERIFIED SHA`. The last option is for outstanding release-only checks. A comment cannot substitute for case evidence. Replace SHA with the full commit hash. New commits need fresh reports. A pending check waits. By default, the tenth rejected revision of an issue requires owner intervention. Each rejected commit counts once, even if both reviewers fail it. The coordinator honors a lower [local rejection limit](automation.md). Review the evidence and merge, or wait for an [authorized automatic merge](quality.md), then continue. The issue must be completed by that PR before the next assignment.
6. **Prepare a release.** After reviewing the [sprint report](quality.md), explicitly close the sprint or request rework. Closure allows another sprint or release preparation. Check remaining scope and staging results. You decide whether to publish. Run the [release gate](operations.md#check-delivery) again and verify the exact approved commit before deployment. To replace a completed cycle, explicitly request `start --new`.

## What is enforced

The bundled Python helper validates phase transitions, GitHub records, dependencies and CI. Client instructions guide interviews, planning, agent delegation, GitHub writes and reporting. They require working tools and appropriate permissions. Reports from one GitHub login do not prove independent authorship. Inspect the actual review and QA evidence. Enforce [branch protection](operations.md#protect-the-default-branch) and deployment approvals separately.

## Resume and recovery

- Checkpoints live in `agentwhale-v1.sqlite` under `git rev-parse --git-common-dir`. No brief or chat transcript is saved there. Save decisions in reviewed project files. Another clone has its own checkpoint.
- Start a fresh client in the same checkout and request status. Set up any missing client workers before continuing. Status is a snapshot. A failed transition leaves the previous checkpoint intact. Fix the reported problem and retry. Refresh status if another session advanced the revision.
- If the team lost context, provide the existing issue and PR numbers. Reuse existing work. A closed, unmerged implementation PR can be replaced after confirming the new PR fixes the same task. Never invent missing evidence or edit the database to force a pass.
- To inspect the local checkpoint directly, use `python "/path/to/plugin/skills/agentwhale/scripts/coordinate.py" status` from the project root. For Claude the skill folder is `coordinate`. Use the script in the installed plugin, not a copy from an untrusted branch.

[Upgrade without changing project files](operations.md#upgrades)
