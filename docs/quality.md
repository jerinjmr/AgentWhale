# Quality gates and delegated merges

All seven roles share the same policy in Claude Code, Codex, Cursor with Grok Build and GitHub Copilot. [Initialize automation](automation.md#quick-start) from a trusted installation. Run the commands below at the project root with `AW` pointing to its scripts directory.

Upgrading preserves existing settings. Automatic merges start **off**, including in autonomous mode. No quality file is required. Finish active reviews before changing policy and check `python "$AW/automation.py" policy` after changes.

## Decide who can merge

Manual leaves control with you. Monitor observes. Supervised queues enabled jobs for your approval. Only autonomous can merge, and only for explicitly authorized tasks. A more restrictive role can prevent automatic signoff. You retain requirements, architecture, sprint selection, sprint closure and release decisions.

| Highest risk | Examples | After opting in |
|---|---|---|
| Low | Documentation or tests | Tech Lead |
| Medium | Ordinary feature code | Architect and Tech Lead |
| High | Authentication, billing, database changes | Human by default. A separate opt-in requires Architect and Tech Lead |
| Critical | CI, policy files, destructive SQL | Always human |

The runner checks paths on both sides of renames and scans patches for risk indicators. Inspect the dashboard for per-file levels. Classification is heuristic. Keep sensitive areas outside allowed paths and enforce mandatory reviews with GitHub rules. Keep your branch protected, require current CI and up-to-date branches, and give the runner no bypass rights.

Edit these **top-level fields** in the local file printed by `automation init`. Adapt the scope and trusted test command to your project.

```toml
mode = "autonomous"
repository = "org/project"
actor = "review-worker"
developer_actor = "dev-worker"
auto_review = true
auto_test = true
publish_pr_work = true
auto_merge = true
auto_merge_high_risk = false
approved_tasks = [42]
allowed_paths = ["src/", "tests/"]
test_command = ["python", "-m", "unittest", "discover", "-s", "tests"]
```

Use separate GitHub logins. Authenticate the supervisor as a collaborator with write access without maintain or admin privileges. If it also publishes development branches, provide `GH_AGENTWHALE_DEV_TOKEN` for the developer through the isolated runner's secret store. Never commit credentials. Run only trusted code on isolated disposable infrastructure. Environment filtering alone cannot isolate processes from the host or stored credentials.

The developer opens a same-repo PR with a single standalone `Fixes #42`. Reviewer and QA must each run successfully and publish evidence on that head. Internal decisions do not count toward GitHub's required human reviews. The runner checks scope, current policy, CI, evidence, mergeability and S1 blockers before requesting a squash merge pinned to the head. If the outcome is uncertain, inspect GitHub manually. It will not resubmit that head. The next task waits for verified issue closure and configured post-merge checks.

## Plan tests before coding

Have PM and QA map every approved criterion to a stable case. For backfill, compare existing tests to the approved criteria first. The [sample](../examples/split-bill/cases.json) maps one existing automated test and proposes a new manual case. Copy it as `cases.json`, replace the examples and add task and PR numbers as they become available.

```sh
python "$AW/quality.py" design cases.json
python "$AW/quality.py" design cases.json --write
python "$AW/quality.py" regression cases.json --changed src/cart.py
python "$AW/quality.py" trace cases.json --sha "$(git rev-parse HEAD)" --evidence results.json
```

Review and commit the plan and case files in `docs/testing` or set `--directory`. Existing files are preserved. Resolve “review existing” entries by hand. Include `repository` as `owner/name` in the plan and `story`, `task`, `pr` and optional `release` on each case for GitHub links. Trace prints Markdown and returns nonzero on gaps. It checks local automated test paths and supplied IDs, without querying remote links.

Regression selection returns case IDs. Map them to your trusted CI runner. Unknown changes or missing mappings select the entire regression pool. Always run the full suite after merging. For example, this repo [runs tests on PRs and pushes](../.github/workflows/test.yml). For bug fixes keep the reproducing test and link the failing and passing runs.

## Require evidence

Optional `.agentwhale/quality.toml` example with illustrative thresholds. Use actual GitHub Actions job names that run on both the PR head and the merge commit.

```toml
regression_jobs = ["test"]
[checks]
unit = "required"
integration = "advisory"
functional = "advisory"
regression = "disabled"
traceability = "advisory"
security = "advisory"
uat = "advisory"
coverage = "required"
[coverage]
overall = 80
changed = 90
critical = 95
```

Omitted checks are disabled except coverage when thresholds are supplied. Required checks block on missing, stale, failed, pending or skipped evidence. Advisory findings stay visible. Named regression jobs are enforced independently of local JSON.

Use your trusted CI adapter to normalize results into this format. Replace SHA with the full commit ID. Store the verified artifact outside the checkout under `<git common directory>/agentwhale/evidence/<SHA>.json`. Never accept a PR-supplied report as trusted evidence. The runner reads this file locally. It does not download or authenticate artifacts.

```json
{
  "sha": "SHA",
  "source": "https://example.org/runs/42",
  "unit": {"status":"pass","passed":3,"failed":0,"skipped":0,"kind":"automated","source":"unit.xml"},
  "integration": {"status":"pending"},
  "functional": {"status":"skipped","passed":0,"failed":0,"skipped":1,"kind":"manual"},
  "coverage": {"overall":85,"changed":91,"critical":96,"uncovered":["cart.py:34"]},
  "cases": {"SPLIT-001":"pass"},
  "defects": [],
  "risks": ["Device testing pending"]
}
```

Run `python "$AW/quality.py" check results.json` at the tested commit. Supply separate counts and sources per suite, including traceability if enforced. Use actual coverage measurements. Label mocked results explicitly. A passing suite needs positive passes and zero failures and skips.

## Close a sprint

Ask for coordinator status. Inspect the report, per-PR commits, coverage, risks and missing results. Totals count executions on verified heads. Unknown counts appear as null. Review pending work before closing. Use the interactive owner account to decide on that exact report. Substitute the displayed revision and report ID.

```sh
python "$AW/coordinate.py" decide close --at R --report ID --owner-confirmed
python "$AW/coordinate.py" decide accept-risks --note "Device checks deferred" --at R --report ID --owner-confirmed
python "$AW/coordinate.py" decide rework 51 52 --note "Add device checks" --at R --report ID --owner-confirmed
```

Choose one outcome. Rework needs outstanding task IDs. Closure permits planning the next sprint or preparing a release. Publishing remains a separate owner decision.
