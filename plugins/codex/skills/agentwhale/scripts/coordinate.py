"""Checkpoint one delivery workflow per Git repository. Interactive planning approvals are separate from automatic transitions."""
import argparse
import json
import re
import sqlite3
import subprocess
import sys
import time
import tomllib
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

if __package__:
    from core.templates import gate
    from . import approval, rules, quality
else:
    import gate  # packaged beside this script
    import approval
    import rules
    import quality

qa = quality.casework
HERE = Path(__file__).resolve().parent
MAX_REJECTIONS = 10
NEXT = {
    "discovery": ("pm", "Interview the owner, then record the requirements PR and agreed stories."),
    "requirements": (None, "Preview for owner approval or wait for merge and approved story labels, then continue."),
    "architecture": ("architect", "Design approved stories, create tasks and record the design PR."),
    "design": (None, "Preview for owner approval or wait for the design merge, then continue."),
    "planning": ("tech-lead", "Propose an ordered sprint. Wait for owner selection and delegation."),
    "assignment": ("tech-lead", "Check the next task and dependencies with continue."),
    "development": ("dev", "Implement the current issue in isolation and record the PR."),
    "verification": ("reviewer + qa", "Request missing independent reports on this exact head, then continue."),
    "fix": ("dev", "Address findings on the same PR, then continue on a new head."),
    "escalated": (None, "Rejection limit reached. Mark needs-human and wait for an owner fix and new head."),
    "merge": (None, "Wait for owner or authorized runner merge. Continue to check the closed task and merged head."),
    "complete": ("tech-lead", "Report sprint results. Choose another sprint or prepare a release."),
    "release": ("release", "Prepare release notes, verification and rollback. Stop for owner approval."),
}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def client():
    return (HERE / "client.txt").read_text().strip() if not __package__ else "test"


def worker_warnings():
    if client() != "codex":
        return []
    warnings = []
    for worker, known in rules.WORKERS.items():
        path = Path(".codex/agents") / (worker + ".toml")
        content = rules.optional(path)
        if content and rules.digest(content) in known:
            warnings.append(f"Legacy {worker} copy. Route via the installed {worker} skill, bypass this local copy.")
        elif not content or f"Use the installed AgentWhale {worker} skill" not in content:
            warnings.append(f"Missing or custom {path}. Review before delegating. Preserve local edits.")
    return warnings


def setup_script():
    host = client()
    skill = "init" if host == "claude" else "agentwhale-init"
    return HERE.parents[1] / skill / "scripts/agentwhale.py"


def initialize(checks):
    host = client()
    script = setup_script()
    if not checks:
        path = Path(".agentwhale/checks.json")
        require(path.is_file(), "Specify --check JOB for each planned or required CI job")
        checks = json.loads(path.read_text(encoding="utf8"))
    require(isinstance(checks, list) and checks and all(isinstance(c, str) and c.strip()
            for c in checks), "Invalid CI job names")
    cmd = [sys.executable, str(script), "init", host]
    subprocess.run(cmd + ["--check=" + c for c in checks], check=True, stdout=sys.stderr)


def repository():
    repo = gate.gh("repo", "view", "--json", "nameWithOwner,defaultBranchRef")
    require(repo["defaultBranchRef"], "Push the reviewed initial commit before planning PRs")
    return repo["nameWithOwner"], repo["defaultBranchRef"]["name"]


def issue(number, *labels, inspect_blocked=False):
    item = gate.api(f"issues/{number}")
    names = {label["name"] for label in item["labels"]}
    require("pull_request" not in item and item["state"] == "open" and set(labels) <= names,
            f"Expected open issue #{number} with labels {labels}")
    require(inspect_blocked or not names.intersection({"blocked", "needs-human"}), f"Blocked issue #{number}")
    return item, names


def pull(number, branch):
    pr = gate.api(f"pulls/{number}")
    require(pr["base"]["ref"] == branch and (pr["merged"] or pr["state"] == "open"),
            f"PR #{number} must be open or merged into {branch}")
    return pr


def plan_pr(number, branch, filename):
    pr = pull(number, branch)
    files = gate.pages(f"pulls/{number}/files?per_page=100")
    require(any(f["filename"] == filename and f["status"] != "removed" for f in files),
            f"PR #{number} must update {filename}")
    return pr["merged"]


def task(s, number, branch, ready=False, *, inspect_blocked=False):
    item, labels = issue(number, "task", inspect_blocked=inspect_blocked and not ready)
    body = item.get("body") or ""
    parent = re.search(r"(?im)^Parent story:\s*#(\d+)\s*$", body)
    require(parent and int(parent[1]) in s["stories"], f"Check Parent story: #N on task #{number}")
    story, _ = issue(int(parent[1]), "story", "approved")
    deps = re.search(r"(?im)^Depends on:[ \t]*(none|#\d+(?:,\s*#\d+)*)\s*$", body)
    require(deps, f"Check Depends on: none or #N, #M on task #{number}")
    if ready:
        require(labels.intersection({"ready", "designed", "in-progress", "in-review", "awaiting-merge"}),
                f"Task #{number} is not ready")
        for dep in re.findall(r"#(\d+)", deps[1]):
            gate.dependency(dep, branch)
    plan = qa.plan(number, int(parent[1]), [body, story.get("body")])
    if ready:
        require(s.get("qa_plan", {}).get(str(number)) == plan,
                f"QA: scope for #{number} changed or not approved. Review and run replan")
    return plan


def folder_path():
    return Path(git("rev-parse", "--git-common-dir")).resolve()


def functional(s, number, sha):
    plan = s.get("qa_plan", {}).get(str(number))
    require(plan, "QA plan missing. Request owner replan")
    checks = plan["checks"]
    rows = qa.assess(checks, sha, qa.history(folder_path()))
    return qa.verdict(rows)


def proof(s, sha):
    folder = folder_path()
    data = quality.evaluate(quality.evidence(folder, sha), sha)
    data["regression_jobs"] = quality.regression_jobs()
    data["verification"] = functional(s, s["tasks"][0], sha)
    data["blocked"].extend(data["verification"]["merge_blockers"])
    return data


def refresh_plan(s, tasks, branch, *, inspect_blocked=False):
    return {str(n): task(s, n, branch, inspect_blocked=inspect_blocked) for n in tasks}


def live_case(case, plans):
    number, story = case["task"], case["story"]
    if (number, story) not in plans:
        bodies = [gate.api(f"issues/{n}").get("body") for n in (number, story)]
        plans[number, story] = qa.plan(number, story, [bodies[0] or "", bodies[1]])
    plan = plans[number, story]
    current = next((c for c in plan["checks"] if c["key"] == case["key"]), None)
    require(current, f"QA: restore case {case['id']} and its required environment")
    require(current["gate"] == case["gate"] and current["deferrable"] == case["deferrable"],
            "QA: restore the approved gate and deferral policy")
    return current


def release_checks(s, sha, *, candidate=False):
    pending, plans = {}, {}
    required = {r["key"]: r["case"] for r in s.get("carry", [])}
    if candidate:
        required.update(s.get("release_cases", {}))
    for previous in required.values():
        case = live_case(previous, plans)
        pending[case["key"]] = case
    attempts = qa.history(folder_path())
    return qa.assess(pending.values(), sha, attempts)


def check_release(s, sha):
    for row in release_checks(s, sha, candidate=True):
        case = row["case"]
        require(row["outcome"]["status"] == "passed",
                f"Release blocked: {case['id']} needs passing evidence on {sha} for {case['definition']}")


def sprint_report(s):
    report = quality.report(s)
    previous = {r["key"]: r for r in s.get("carry", [])}
    rows, plans = {}, {}
    attempts = qa.history(folder_path())
    for item in report["evidence"]:
        for saved in item.get("quality", {}).get("verification", {}).get("cases", []):
            case = live_case(saved["case"], plans)
            rows[case["key"]] = qa.assess([case], item["sha"], attempts)[0]
    if previous:
        sha = gate.api("branches/" + quote(s["branch"], safe=""))["commit"]["sha"]
        for row in release_checks(s, sha):
            rows[row["case"]["key"]] = row
    risks = [qa.risk(row, s["sprint"], previous.get(key)) for key, row in rows.items()
             if row["outcome"]["status"] != "passed"]
    # Bind risk changes to a new report without rewriting the original merge evidence.
    report["risk_updates"] = []
    for item in report["evidence"]:
        recorded = item.get("quality", {}).get("risks", [])
        latest = quality.evidence(folder_path(), item["sha"]) if item.get("sha") else {}
        if latest and latest.get("sha") == item.get("sha"):
            for entry in latest.get("risks", []):
                if entry not in recorded:
                    recorded = [*recorded, entry]
        for risk in recorded:
            key = approval.digest([item["task"], risk])
            resolved = latest.get("resolved_risks", {}).get(key) if latest.get("sha") == item.get("sha") else None
            if qa.filled(resolved):
                report["risk_updates"].append(dict(key=key, evidence=qa.clean(resolved)))
                continue
            if isinstance(risk, dict):
                details = {k: qa.clean(risk.get(k)) for k in (*qa.FOLLOW, *qa.RISK)}
                ids = risk.get("cases")
                eligible = {r["case"]["id"] for r in risks if r.get("waivable") and "case" in r}
                complete = (isinstance(ids, list) and ids and all(qa.filled(i) and i in eligible for i in ids)
                            and all(details.values()))
                risks.append(dict(key=key, cases=ids,
                                  waivable=bool(complete and risk.get("deferrable") is True), **details))
            else:
                risks.append(dict(key=key, reason=qa.clean(risk), waivable=False))
    report["outstanding"] = risks
    report["active_qa"] = s.get("active_qa", [])
    report["unknown_legacy_tasks"] = [item["task"] for item in report["evidence"]
                                      if "verification" not in item.get("quality", {})]
    report["verification"] = dict(qa.verdict(list(rows.values())), implementation="merged")
    if report["unknown_legacy_tasks"]:
        report["verification"].update(functional="unknown", release="unknown")
    if risks:
        report["verification"]["release"] = "blocked"
    report["retrospective"] = quality.retro.review(report)
    return report


def refreshed(s):
    current = sprint_report(s)
    old = s["sprint_report"]
    if ({k:v for k,v in old.items() if k != "retrospective"} ==
            {k:v for k,v in current.items() if k != "retrospective"}
            and old.get("retrospective", {}).get("mode") == current["retrospective"]["mode"]):
        return old
    return current


def evidence(number, sha, findings=None):
    """Use the latest matching report by the active GitHub account per role."""
    actor = gate.gh("api", "user")["login"]
    results = {}
    for role, endpoint, prefix in (("reviewer", "pulls/%s/reviews", "REVIEW"),
                                   ("qa", "issues/%s/comments", "QA")):
        for report in gate.pages(endpoint % number + "?per_page=100"):
            if (report.get("user") or {}).get("login") != actor:
                continue
            if role == "reviewer" and (report["commit_id"] != sha or report["state"] != "COMMENTED"):
                continue
            line = (report.get("body") or "").partition("\n")[0].strip()
            match = re.fullmatch(prefix + r": (PASS|FAIL|CHANGES REQUIRED|MERGE VERIFIED) " + re.escape(sha), line)
            if match:
                if match[1] != "MERGE VERIFIED" or role == "qa":
                    results[role] = "PASS" if match[1] == "MERGE VERIFIED" else match[1]
                    if findings is not None:
                        # Only authenticated, head-bound reports with an exact second line qualify.
                        findings.pop(role, None)
                        if results[role] != "PASS":
                            lines = report["body"].splitlines()
                            route = None
                            if len(lines) > 1 and lines[1].startswith("Failure: "):
                                route = lines[1].removeprefix("Failure: ")
                            findings[role] = ("report/" + role, report.get("id"), route)
    return results


def rejection_limit(value):
    if type(value) is not int or not 1 <= value <= MAX_REJECTIONS:
        raise ValueError(f"Expected max_rejections between 1 and {MAX_REJECTIONS}")
    return value


ROUTES = {"code": "dev", "test": "qa", "design": "architect", "requirement": "pm",
          "infrastructure": None, "unknown": None}


def valid_route(value):
    return isinstance(value, str) and re.fullmatch(
        r"(code|test|design|requirement|infrastructure)/[a-zA-Z0-9_.-]{1,64}", value)


def failure_policy(settings):
    limit = settings.get("max_infrastructure_retries", 2)
    if type(limit) is not int or limit < 0:
        raise ValueError("Expected nonnegative integer max_infrastructure_retries")
    routes = settings.get("failure_routes", {})
    if not isinstance(routes, dict) or not all(valid_route(v) for v in routes.values()):
        raise ValueError("Expected failure_routes mapping checks to cause/signature")
    return limit, routes


def route_failure(s, observations):
    settings = tomllib.loads(rules.optional(folder_path() / "agentwhale/automation.toml") or "")
    limit = rejection_limit(settings.get("max_rejections", MAX_REJECTIONS))
    retries, routes = failure_policy(settings)
    task_id, sha = s["tasks"][0], s["sha"]
    history = s.setdefault("failures", dict(version=1, task=task_id, groups={}, events={},
                                            investigations={}, rejected=[]))
    causes = set()
    keys = []
    for check, event, finding in observations:
        configured = routes.get(check) if check.startswith(("ci/", "case/", "report/")) else None
        route = finding or configured
        if not valid_route(route) or (configured and route != configured):
            causes.add("unknown")
            continue
        cause, signature = route.split("/")
        causes.add(cause)
        # Do not persist arbitrary provider text, check names or diagnostic payloads.
        key = approval.digest([task_id, check, cause, signature])
        source = approval.digest([check, event if event is not None else sha])
        if history["events"].get(source, sha) != sha:
            causes.add("unknown")
        keys.append((key, source))
    cause = next(iter(causes)) if len(causes) == 1 else "unknown"
    s["failure_handoff"] = cause
    if cause == "unknown":
        s["waiting"] = "Owner classification required for missing, stale or conflicting failure evidence."
        return
    for key, source in keys:
        history["events"][source] = sha
        heads = history["groups"].setdefault(key, {})
        heads.setdefault(sha, dict(at=int(time.time()), event=source, cause=cause))
        if len(heads) == 3:
            history["investigations"].setdefault(key, dict(sha=sha, resolved=False))
    history["current"] = approval.digest(sorted(set(keys)))
    if cause == "code":
        s.pop("failure_handoff", None)
        if sha not in history["rejected"] and s["attempts"] < limit:
            history["rejected"].append(sha)
            s["attempts"] += 1
        if s["attempts"] >= limit:
            s["phase"] = "escalated"
        else:
            s["phase"] = "fix"
    elif cause == "infrastructure":
        s["waiting"] = f"Runner operator inspection required. Infrastructure retry limit per task is {retries}."
    else:
        s["waiting"] = f"{ROUTES[cause]} review required for {cause} failure."
    if any(not item["resolved"] for item in history["investigations"].values()):
        if s["phase"] != "escalated":
            s["phase"] = "verification"
        hold_investigation(s)


def hold_investigation(s):
    message = "Tech Lead investigation required before further work."
    if s["phase"] == "escalated":
        message += " Rejection limit reached. Mark needs-human."
    s.update(failure_handoff="investigation", waiting=message)


def verify(s, branch):
    number = s["pr"]
    pr = pull(number, branch)
    sha = pr["head"]["sha"]
    require(re.search(rf"(?im)^Fixes #{s['tasks'][0]}\b", pr["body"] or ""),
            "Implementation PR needs Fixes #N for the active task")
    if pr["merged"]:
        require(s["phase"] == "merge" and sha == s["sha"], "Unverified merge. Stop for owner review")
        require(not s.get("quality", {}).get("blocked"), "Quality checks blocked")
        require(proof(s, sha) == s.get("quality"), "QA evidence changed before merge confirmation")
        plans = {}
        for row in s["quality"]["verification"]["cases"]:
            require(live_case(row["case"], plans) == row["case"], "QA plan changed before merge confirmation")
        jobs = quality.regression_jobs()
        if jobs:
            require(pr.get("merge_commit_sha"), "Missing merge commit")
            gate.verify_ci(pr["merge_commit_sha"], jobs)
        url = gate.dependency(str(s["tasks"][0]), branch)
        require(url == pr["html_url"], "Closing PR mismatch")
        s.setdefault("verified", []).append(dict(task=s["tasks"][0], pr=number, sha=sha,
                                                 reports=s["reports"], ci="PASS", quality=s.pop("quality", {}),
                                                 url=url, attempts=s["attempts"],
                                                 merge_commit=pr.get("merge_commit_sha"), regression_jobs=jobs))
        if "failures" in s:
            s["verified"][-1]["failures"] = s.pop("failures")
        s["done"].append(s["tasks"].pop(0))
        s.pop("verification", None)
        s.update(phase="assignment" if s["tasks"] else "complete", attempts=0,
                 pr=None, sha=None, reports={})
        if not s["tasks"]:
            s["sprint_report"] = sprint_report(s)
        return
    require(not pr["draft"], "Wait for a non-draft PR")
    task(s, s["tasks"][0], branch, ready=True)
    if any(not item["resolved"] for item in s.get("failures", {}).get("investigations", {}).values()):
        hold_investigation(s)
        return
    if s["sha"] != sha:
        s.pop("quality", None)
        s.update(sha=sha, reports={}, phase="verification")
    elif s["phase"] in ("fix", "escalated"):
        return
    findings = {}
    s["reports"] = evidence(number, sha, findings)
    s["phase"] = "verification"
    s["verification"] = functional(s, s["tasks"][0], sha)
    gaps = s["verification"]["merge_blockers"]
    failed = [("case/" + r["case"]["id"], None, None) for r in s["verification"]["cases"]
              if r["case"]["gate"] == "merge" and r["outcome"]["status"] == "failed"]
    if failed or findings:
        # Include simultaneous CI failures before deciding whether to charge a rejection.
        # Missing jobs still block merge but carry no failure classification.
        _, _, failed_ci = gate.ci_results(sha)
        require(pull(number, branch)["head"]["sha"] == sha, "PR changed. Continue again")
        if failed:
            s["reports"]["qa"] = "FAIL"
        route_failure(s, [*failed, *findings.values(), *failed_ci])
    elif gaps and s["reports"].get("reviewer", "PASS") == "PASS":
        s["waiting"] = "QA prerequisites outstanding: " + ", ".join(gaps)
        s["reports"].pop("qa", None)
    elif len(s["reports"]) == 2:
        try:
            verified = gate.gate("pr", str(number), Path(".agentwhale/checks.json"))
            jobs = quality.regression_jobs()
            if jobs:
                gate.verify_ci(sha, jobs)
        except gate.FailedCI as exc:
            require(exc.sha == sha == pull(number, branch)["head"]["sha"], "PR changed. Continue again")
            route_failure(s, exc.observations)
        except gate.PendingCI as exc:
            s["waiting"] = str(exc)
        else:
            require(verified == sha, "Changed head. Continue for new reviews")
            s["quality"] = proof(s, sha)
            if s["quality"]["blocked"]:
                s["waiting"] = "Missing or failed required checks: " + ", ".join(s["quality"]["blocked"])
            else:
                s["phase"] = "merge"


def pending_closure(s):
    return s["phase"] == "complete" and "sprint_report" in s and not s.get("closed")


def decide(s, args):
    require(pending_closure(s), "No sprint awaiting closure")
    report = s["sprint_report"]
    require(args.owner_confirmed and args.report == approval.digest(report), "Review the current sprint report")
    require(args.outcome == "rework" or refreshed(s) == report, "Evidence changed. Refresh with continue")
    risks = report.get("outstanding", [])
    if not risks:
        require(not args.risk, "No outstanding risk IDs")
    if args.outcome != "accept-risks":
        require(not args.risk, "Risk IDs only apply to accept-risks")
    if risks and args.outcome != "rework":
        require(args.outcome == "accept-risks" and all(r["waivable"] for r in risks),
                "Resolve mandatory risks or explicitly accept all deferrable risks")
        require(sorted(args.risk) == sorted(r["key"] for r in risks), "Name each outstanding risk exactly once")
    review = report.get("retrospective")
    require(review and review["mode"] == quality.retro.mode(), "Refresh the sprint report with continue")
    require(args.outcome == "rework" or review["status"] != "pending", "Team retrospective required")
    owner = approval.identity(gate, s["repo"], s["branch"])
    require(args.outcome == "close" or qa.clean(args.note), "Describe the risks or requested work")
    require(bool(args.tasks) == (args.outcome == "rework"), "Rework requires follow-up task IDs")
    decision = dict(owner=owner, outcome=args.outcome, report=args.report, note=qa.clean(args.note),
                    sprint=s["sprint"], tasks=args.tasks, revision=s["revision"],
                    outstanding=risks, accepted=args.risk if args.outcome == "accept-risks" else [])
    if args.outcome == "rework":
        require(len(set(args.tasks)) == len(args.tasks) and not set(args.tasks).intersection(s["done"]),
                "Select distinct outstanding tasks")
        s.setdefault("qa_plan", {}).update(refresh_plan(s, args.tasks, s["branch"]))
        s["planned"].extend(args.tasks)
        s.update(phase="assignment", tasks=args.tasks)
        s.pop("sprint_report")
    else:
        quality.retro.record(review)
        decision["retrospective"] = review
        s["carry"] = [risk for risk in risks if "case" in risk]
        for row in report["verification"]["cases"]:
            case = row["case"]
            if case["gate"] == "release":
                s.setdefault("release_cases", {})[case["key"]] = case
        s["closed"] = True
    s.setdefault("decisions", []).append(decision)


def advance(s, args):
    action, phase = args.action, s["phase"]
    if action == "pause":
        s["paused"] = True
        return
    if s["paused"]:
        require(action == "continue", "Paused. Only continue can resume work")
        s["paused"] = False
    s.pop("waiting", None)
    s.pop("failure_handoff", None)
    if action == "continue" and phase == "discovery":
        return
    repo, branch = repository()
    require(s.get("repo", repo) == repo and s.get("branch", branch) == branch,
            "Repository or default branch changed. Check the remote")
    s.update(repo=repo, branch=branch)
    if action == "resolve-failure":
        investigations = s.get("failures", {}).get("investigations", {})
        require(any(not row["resolved"] for row in investigations.values()), "No pending investigation")
        owner = approval.identity(gate, repo, branch)
        for row in investigations.values():
            if not row["resolved"]:
                row.update(resolved=True, owner=owner)
        return
    if action == "retro":
        require(phase == "complete" and not s.get("closed") and "sprint_report" not in s,
                "Backfill only a completed sprint without a report")
        delivered = [item["task"] for item in s.get("verified", [])]
        require(delivered[-len(args.tasks):] == args.tasks and len(set(args.tasks)) == len(args.tasks)
                and s["done"][-len(args.tasks):] == args.tasks, "Specify the verified final sprint in delivery order")
        s.update(sprint_offset=len(delivered) - len(args.tasks), planned=args.tasks, closed=False)
        s["sprint_report"] = sprint_report(s)
        return
    if action == "decide":
        decide(s, args)
        return
    if action == "retire-case":
        require(s.get("closed") and phase == "complete" and args.note.strip(),
                "Retire changed scope only between sprints with a rationale")
        match = next((r for r in s.get("carry", []) if r["key"] == args.key), None)
        require(match and match["waivable"], "Only an accepted, deferrable case may leave scope")
        owner = approval.identity(gate, repo, branch)
        s.setdefault("decisions", []).append(dict(owner=owner, outcome="retire-case", revision=s["revision"],
                                                  removed=match, note=qa.clean(args.note)))
        s["carry"].remove(match)
        s.get("release_cases", {}).pop(args.key, None)
        return
    if action in ("sprint", "release"):
        require(not pending_closure(s), "Owner sprint closure required")
    if action == "requirements":
        require(phase in ("discovery", "requirements"), "Not in discovery")
        plan_pr(args.pr, branch, "docs/prd.md")
        for n in args.stories:
            issue(n, "story")
        s.update(phase="requirements", requirements=args.pr, stories=args.stories)
    elif action == "design":
        require(phase in ("architecture", "design"), "Requirements approval needed")
        require(args.pr != s["requirements"], "Use a separate design PR")
        plan_pr(args.pr, branch, "docs/architecture.md")
        s.update(phase="design", design=args.pr)
    elif action == "sprint":
        require(phase in ("planning", "complete"), "Complete planning or the active sprint first")
        require(len(set(args.tasks)) == len(args.tasks), "Duplicate task")
        s["qa_plan"] = refresh_plan(s, args.tasks, branch)
        plans = {}
        s["active_qa"] = [dict(r, case=live_case(r["case"], plans)) for r in s.get("carry", [])]
        require(not set(args.tasks).intersection(s["done"]), "Already completed task")
        s.pop("verification", None)
        s.pop("sprint_report", None)
        s.update(phase="development", tasks=args.tasks, sprint=s["sprint"] + 1,
                 planned=list(args.tasks), sprint_offset=len(s.get("verified", [])), closed=False)
    elif action == "replan":
        require(s["tasks"] and args.owner_confirmed, "Confirm revised QA scope for active work")
        owner = approval.identity(gate, repo, branch)
        s.setdefault("qa_plan", {}).update(refresh_plan(s, s["tasks"], branch, inspect_blocked=True))
        imported = []
        if args.import_carry:
            # Backfill only completed work. This grants no waiver and schedules no code.
            entries = json.loads(rules.optional(qa.PLAN.absolute())).get("prior_checks", [])
            require(entries, "Define prior_checks in the reviewed case plan first")
            existing = {r["key"] for r in s.get("carry", [])}
            plans = {}
            for entry in entries:
                number, story = entry["task"], entry["story"]
                require(number in s["done"] and story in s["stories"]
                        and 0 < entry["source_sprint"] < s["sprint"], "Expected a completed earlier task")
                if number not in plans:
                    bodies = [gate.api(f"issues/{n}").get("body") for n in (number, story)]
                    plans[number] = qa.plan(number, story, [bodies[0] or "", bodies[1]])
                case = next((c for c in plans[number]["checks"] if c["id"] == entry["id"]), None)
                require(case and case["gate"] == "release" and story == case["story"],
                        "Only known release checks can be imported")
                if case["key"] in existing:
                    continue
                details = {key: qa.clean(entry.get(key)) for key in (*qa.FOLLOW, *qa.RISK, "follow_up")}
                require(all(details.values()), "Supply reason, prerequisites, owner, target and risk details")
                s.setdefault("carry", []).append(dict(case=case, key=case["key"], status="missing",
                                                    source_sprint=entry["source_sprint"], waivable=False, **details))
                existing.add(case["key"])
                imported.append(case["key"])
            s["active_qa"] = list(s["carry"])
        s.setdefault("replans", []).append(dict(owner=owner, revision=s["revision"], imported=imported,
                                                digest=approval.digest(s["qa_plan"])))
        if s.get("pr") and phase not in ("fix", "escalated"):
            s.update(phase="verification", reports={})
        return
    elif action == "implementation":
        if phase in ("verification", "fix", "merge"):
            previous = gate.api(f"pulls/{s['pr']}")
            require(previous["state"] == "closed" and not previous["merged"],
                    "Replace only a closed, unmerged PR")
            s.update(sha=None, reports={})
        else:
            require(phase == "development", "No task awaiting implementation")
        s["pr"] = args.pr
        verify(s, branch)
    elif action == "release":
        require(phase in ("complete", "release"), "Complete the sprint before release preparation")
        sha = gate.gate("release", None, Path(".agentwhale/checks.json"))
        check_release(s, sha)
        s.update(phase="release", candidate=sha)
    elif action == "continue":
        if phase == "requirements":
            require(plan_pr(s["requirements"], branch, "docs/prd.md"), "Awaiting requirements merge")
            for n in s["stories"]:
                issue(n, "story", "approved")
            s["phase"] = "architecture"
        elif phase == "design":
            require(plan_pr(s["design"], branch, "docs/architecture.md"), "Awaiting design merge")
            s["phase"] = "planning"
        elif phase in ("verification", "fix", "merge", "escalated"):
            verify(s, branch)
        elif phase == "release":
            check_release(s, s["candidate"])
            require(gate.gate("release", None, Path(".agentwhale/checks.json")) == s["candidate"],
                    "Candidate changed. Run release again and request fresh approval")
    if s["phase"] == "development" or phase == "assignment":
        require(not gate.api("issues?state=open&labels=S1&per_page=1"), "Open S1 blocks new work")
        task(s, s["tasks"][0], branch, ready=True)
        s["phase"] = "development"


def positive(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Use a positive issue or PR number")
    return number


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("start")
    start.add_argument("--check", action="append")
    start.add_argument("--new", action="store_true", help="Begin a new cycle after a completed sprint")
    commands.add_parser("status")
    proposal = commands.add_parser("plan-check")
    proposal.add_argument("tasks", type=positive, nargs="+")
    verdict = commands.add_parser("verdict")
    verdict.add_argument("task", type=positive)
    verdict.add_argument("sha")
    commands.add_parser("rules")
    commands.add_parser("pause")
    cmd = commands.add_parser("resolve-failure")
    cmd.add_argument("--at", type=positive, required=True)
    cmd.add_argument("--owner-confirmed", action="store_true", required=True)
    cmd = commands.add_parser("retro", help="Backfill the last completed legacy sprint")
    cmd.add_argument("--at", type=positive, required=True)
    cmd.add_argument("tasks", type=positive, nargs="+")
    cmd = commands.add_parser("retire-case")
    cmd.add_argument("key")
    cmd.add_argument("--at", type=positive, required=True)
    cmd.add_argument("--owner-confirmed", action="store_true", required=True)
    cmd.add_argument("--note", required=True)
    cmd = commands.add_parser("replan")
    cmd.add_argument("--import-carry", action="store_true")
    cmd.add_argument("--at", type=positive, required=True)
    cmd.add_argument("--owner-confirmed", action="store_true", required=True)
    cmd = commands.add_parser("decide")
    cmd.add_argument("--risk", action="append", default=[])
    cmd.add_argument("--at", type=positive, required=True)
    cmd.add_argument("--report", required=True)
    cmd.add_argument("--owner-confirmed", action="store_true", required=True)
    cmd.add_argument("--note", default="")
    cmd.add_argument("outcome", choices=("close", "accept-risks", "rework"))
    cmd.add_argument("tasks", nargs="*", type=positive)
    commands.add_parser("approvals")
    for name in ("preview", "approve"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--at", type=positive, required=True)
        if name == "approve":
            cmd.add_argument("--token", required=True)
            cmd.add_argument("--owner-confirmed", action="store_true", required=True)
    for name in ("continue", "sprint", "release", "requirements", "design", "implementation"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--at", type=int, required=True, help="Revision from status")
        if name in ("requirements", "design", "implementation"):
            cmd.add_argument("pr", type=positive)
        if name == "requirements":
            cmd.add_argument("stories", type=positive, nargs="+")
        if name == "sprint":
            cmd.add_argument("tasks", type=positive, nargs="+")
    return parser.parse_args(argv)


def run(args, *, retro_votes=None):
    root = Path(git("rev-parse", "--show-toplevel")).resolve()
    require(Path.cwd() == root, "Run from the Git project root")
    folder = Path(git("rev-parse", "--git-common-dir")).resolve()
    if args.action == "rules":
        return rules.resolve()
    if args.action not in ("status", "pause", "approvals"):
        rules.summary()  # Validate local constraints before changing checkpoints.
    db = folder / "agentwhale-v1.sqlite"
    require(not db.is_symlink() and (not db.exists() or db.stat().st_nlink == 1), "Unsafe state path")
    if not db.exists() and args.action != "start":
        require(args.action == "status", "Run start first")
        return {"phase": "unstarted", "next": "Run start"}
    mode = {"start": "rwc", "status": "ro", "plan-check": "ro", "verdict": "ro"}.get(args.action, "rw")
    with closing(sqlite3.connect(db.as_uri() + "?mode=" + mode, uri=True)) as conn, conn:
        if args.action == "start":
            conn.execute("CREATE TABLE IF NOT EXISTS workflow (id INTEGER PRIMARY KEY, data TEXT)")
        interactive = args.action in ("preview", "approve", "approvals")
        if interactive:
            conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT data FROM workflow WHERE id=1").fetchone()
        s = json.loads(row[0]) if row else {}
        revision = s.get("revision", 0)
        if args.action == "start":
            require(not s or (args.new and not s["paused"] and s["phase"] in ("complete", "release")),
                    "Existing workflow. Check status and continue instead")
            require(not s or not pending_closure(s), "Owner sprint closure required")
            if row:
                conn.execute("CREATE TABLE IF NOT EXISTS cycles (revision INTEGER PRIMARY KEY, data TEXT)")
                conn.execute("INSERT INTO cycles VALUES (?,?)", (revision, row[0]))
            initialize(args.check)
            s = dict(carry=s.get("carry", []), release_cases=s.get("release_cases", {}),
                     cycle=revision + 1, phase="discovery", paused=False, tasks=[], done=[], sprint=0,
                     attempts=0, reports={}, sha=None, pr=None)
        elif not s:
            require(args.action == "status", "Run start first")
            return {"phase": "unstarted", "next": "Run start"}
        elif args.action == "plan-check":
            return dict(proposed=refresh_plan(s, args.tasks, s["branch"], inspect_blocked=True),
                        carry=s.get("carry", []))
        elif args.action == "verdict":
            require(args.task in s["tasks"] and re.fullmatch("[0-9a-f]{40}", args.sha), "Expected active task and full SHA")
            task(s, args.task, s["branch"], ready=True)
            result = functional(s, args.task, args.sha)
            return dict(result, verdict=qa.label(result), sha=args.sha)
        elif interactive:
            require(args.action == "approvals" or args.at == revision, "Stale revision. Refresh status")
            return approval.command(sys.modules[__name__], db, s, args)
        elif args.action != "status":
            require(args.action == "pause" or args.at == revision, "Stale revision. Refresh status")
            if args.action in ("decide", "retire-case", "replan"):
                conn.execute("BEGIN IMMEDIATE")
                require(conn.execute("SELECT data FROM workflow WHERE id=1").fetchone() == row,
                        "State changed. Refresh status")
            advance(s, args)
            if args.action == "continue" and pending_closure(s):
                report = s["sprint_report"] = refreshed(s)
                if retro_votes is not None or report.get("retrospective", {}).get("mode") != quality.retro.mode():
                    report["retrospective"] = quality.retro.review(report, retro_votes)
        if args.action != "status" and (not row or s != json.loads(row[0])):
            s["revision"] = revision + 1
            if row:
                changed = conn.execute("UPDATE workflow SET data=? WHERE id=1 AND data=?",
                                       (json.dumps(s), row[0]))
                require(changed.rowcount == 1, "State changed. Refresh status")
            else:
                conn.execute("INSERT INTO workflow VALUES (1, ?)", (json.dumps(s),))
    if s["phase"] in ("planning", "complete"):
        s["planning_preview"] = s.get("carry", [])
    role, instruction = NEXT[s["phase"]]
    if s["paused"]:
        role, instruction = None, "Paused. Resume only at the owner's request."
    elif pending_closure(s):
        role, instruction = None, "Present sprint_report to the owner for a decision."
        review = s["sprint_report"].get("retrospective")
        if not review:
            instruction = "Run continue to refresh the retrospective."
        elif review["status"] == "pending":
            instruction = "Await seven-role retrospective. Enable collaboration and auto_plan or request rework."
        elif review["status"] == "ready":
            instruction = "Present the report. Closing saves the listed practices to docs/lessons-learned.md."
        s["report_id"] = approval.digest(s["sprint_report"])
    elif s.get("waiting"):
        role = "qa" if s["waiting"].startswith("QA") else None
        if "failure_handoff" in s:
            role = "tech-lead" if s["failure_handoff"] == "investigation" else ROUTES[s["failure_handoff"]]
        instruction = str(s["waiting"])
    elif s["phase"] == "verification":
        role = " + ".join(r for r in ("reviewer", "qa") if r not in s["reports"])
    try:
        policy = rules.summary()
        warnings = worker_warnings()
    except (ValueError, OSError) as error:
        if args.action not in ("status", "pause"):
            raise
        return dict(s, role=None, next="Resolve project rule errors", warnings=[str(error)])
    return dict(s, role=role, next=instruction, warnings=warnings, rules=policy)


if __name__ == "__main__":
    try:
        print(json.dumps(run(arguments(sys.argv[1:])), indent=2))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Workflow blocked. Check setup and GitHub access: {error}") from error
