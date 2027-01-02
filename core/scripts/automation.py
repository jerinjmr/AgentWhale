"""Opt-in AgentWhale polling service. Invoke from the target repository."""
import argparse
import hashlib
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import coordinate as flow, executor, budget, team, delivery
else:
    import coordinate as flow
    import executor
    import budget
    import team
    import delivery

gate = flow.gate
HERE = Path(__file__).resolve().parent
TEMPLATE = (HERE.parent if __package__ else HERE) / "automation.toml"
JOBS = {
    "triage": ("tech-lead", "auto_triage"), "discovery": ("pm", "auto_plan"),
    "architecture": ("architect", "auto_plan"), "planning": ("tech-lead", "auto_plan"),
    "development": ("dev", "auto_implement"), "fix": ("dev", "auto_fix"),
    "review": ("reviewer", "auto_review"), "test": ("qa", "auto_test"),
    "release": ("release", "auto_release"),
}


def settings(file):
    if file.is_symlink() or file.stat().st_nlink != 1:
        raise ValueError("Unsafe configuration path")
    cfg = tomllib.loads(file.read_text(encoding="utf8"))
    defaults = tomllib.loads(TEMPLATE.read_text(encoding="utf8"))
    if "roles" not in cfg and all(type(cfg.get(k)) is int for k in ("max_parallel_workers", "max_parallel_developers")):
        cfg["max_parallel_workers"] = max(cfg["max_parallel_workers"], cfg["max_parallel_developers"])
    for key in ("roles", "collaboration", "max_rounds", "auto_merge", "auto_merge_high_risk", "developer_actor",
                "identity_mode", "auto_signoff", "max_infrastructure_retries", "failure_routes"):
        cfg.setdefault(key, defaults[key])
    # Older configurations relied on the shared ledger. Never silently lift a limit.
    cfg.setdefault("budget_mode", "ledger")
    if cfg["budget_mode"] not in ("provider", "ledger"):
        raise ValueError("Expected provider or ledger budget_mode")
    if set(cfg) != set(defaults) or any(type(cfg[k]) is not type(v) for k, v in defaults.items()):
        raise ValueError("Missing, unknown or mistyped automation settings")
    if cfg["mode"] not in ("manual", "monitor", "supervised", "autonomous"):
        raise ValueError("Unknown automation mode")
    if cfg["identity_mode"] not in ("personal", "team"):
        raise ValueError("Expected personal or team identity_mode")
    personal = cfg["identity_mode"] == "personal"
    if personal and cfg["developer_actor"]:
        raise ValueError("Leave developer_actor empty in personal mode")
    if personal and cfg["repository"].split("/")[0].lower() != cfg["actor"].lower():
        raise ValueError("Personal mode requires your own repository")
    if cfg["auto_merge_high_risk"] and (personal or not cfg["auto_merge"]):
        raise ValueError("High-risk automation requires team mode and explicit auto_merge")
    if cfg["auto_merge"] or cfg["auto_signoff"]:
        if not personal and (not re.fullmatch(r"[\w-]+", cfg["developer_actor"])
                             or cfg["developer_actor"].lower() == cfg["actor"].lower()):
            raise ValueError("Team delivery requires separate developer and supervisor identities")
        if not (cfg["allowed_paths"] and cfg["auto_review"] and cfg["auto_test"] and cfg["publish_pr_work"]):
            raise ValueError("Delivery needs paths, review, QA and report publication")
    team.configure(cfg)
    cfg["rules_fingerprint"] = flow.rules.summary()["fingerprint"]
    if file != TEMPLATE and cfg["mode"] != "manual" and (not re.fullmatch(r"[\w.-]+/[\w.-]+", cfg["repository"])
            or not re.fullmatch(r"[\w-]+", cfg["actor"])):
        raise ValueError("Set repository and actor")
    flow.rejection_limit(cfg["max_rejections"])
    flow.failure_policy(cfg)
    if not (30 <= cfg["interval_seconds"] <= 86400 and 10 <= cfg["timeout_seconds"] <= 3600
            and 1 <= cfg["max_parallel_workers"] <= 10
            and cfg["max_runs_per_week"] >= 0):
        raise ValueError("Invalid limits")
    if not 1 <= cfg["max_parallel_developers"] <= 5:
        raise ValueError("Expected 1-5 developers")
    if cfg["max_parallel_developers"] > 1 and not cfg["reference_feature"].strip():
        raise ValueError("Confirm a merged reference feature before increasing parallelism")
    scopes = []
    for number, paths in cfg["task_paths"].items():
        if (not number.isdigit() or not isinstance(paths, list) or not paths
                or any(not isinstance(p, str) or not p.strip() for p in paths)):
            raise ValueError("Invalid per-task scope")
        for path in paths:
            if not any(path == x or x.endswith("/") and path.startswith(x) for x in cfg["allowed_paths"]):
                raise ValueError("Per-task scope exceeds allowed_paths")
            if any(path.lower().startswith(x) or x.startswith(path.lower()) for x in scopes):
                raise ValueError("Parallel task scopes must not overlap")
            scopes.append(path.lower())
    if cfg["budget_mode"] == "ledger" or any(r["weekly_budget_usd"] is not None for r in cfg["roles"].values()):
        budget.money(cfg["reserve_usd"])
    if (set(cfg["providers"]) != set(executor.ROLES) or set(cfg["models"]) - set(executor.ROLES)
            or any(p not in executor.PROVIDERS for p in cfg["providers"].values())
            or any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]*", m) for m in cfg["models"].values())):
        raise ValueError("Invalid role, provider or model")
    if any(type(n) is not int or n <= 0 for n in cfg["approved_tasks"]):
        raise ValueError("Expected positive task numbers")
    if any(not isinstance(x, str) or not x.strip() for x in cfg["allowed_paths"] + cfg["test_command"]):
        raise ValueError("Paths and test arguments must be nonempty strings")
    if (cfg["auto_implement"] or cfg["auto_fix"]) and not cfg["allowed_paths"]:
        raise ValueError("Dev needs allowed_paths")
    if (cfg["auto_implement"] or cfg["auto_fix"] or cfg["auto_test"]) and not cfg["test_command"]:
        raise ValueError("Set test_command before enabling Dev or QA")
    return cfg


def status():
    return flow.run(flow.arguments(["status"]))


def identity(cfg):
    repo, branch = flow.repository()
    if repo != cfg["repository"] or gate.gh("api", "user")["login"] != cfg["actor"]:
        raise ValueError("GitHub repository or worker account changed")
    if cfg["identity_mode"] == "personal":
        owner = gate.gh("api", "repos/" + repo)["owner"]
        if owner["type"] != "User" or owner["login"] != cfg["actor"]:
            raise ValueError("Personal mode requires the repository owner")
    return branch


def post(endpoint, *, env=None, **fields):
    output = subprocess.check_output(["gh", "api", "--method", "POST",
                                     "repos/{owner}/{repo}/" + endpoint, "--input", "-"],
                                     input=json.dumps(fields), encoding="utf8", timeout=90, env=env)
    return json.loads(output)


def developer_env(login):
    if not login:
        return None
    token = os.environ.get("GH_AGENTWHALE_DEV_TOKEN")
    if not token:
        raise ValueError("Separate developer identity needed for automatic publication")
    env = dict(os.environ, GH_TOKEN=token)
    actual = subprocess.check_output(["gh", "api", "user", "--jq", ".login"],
                                     env=env, encoding="utf8", timeout=30).strip()
    if actual != login:
        raise ValueError("Wrong developer account")
    return env


def publish(repo, job, summary, check, developer=None):
    number, sha = job["pr"], job["sha"]
    if job["role"] == "dev":
        # Generated prose must not close unrelated issues on merge.
        summary = re.sub(r"(?i)\b(close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+", r"\1 — ", summary)
        task = job["issues"][0]
        branch = f"issue-{task}-agentwhale"
        if number:
            pr = gate.api(f"pulls/{number}")
            if pr["head"]["ref"] != branch or pr["head"]["repo"]["full_name"] != job["repo"]:
                raise ValueError("Manual fix required for external branches")
        executor.git(repo, "commit", "-m", f"Implement task #{task}")
        check()
        env = developer_env(developer)
        helper = ("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential") if developer else ()
        executor.git(repo, *helper, "push", "origin", f"HEAD:refs/heads/{branch}", env=env)
        if not number:
            check()
            post("pulls", env=env, title=f"Implement task #{task}", head=branch, base=job["branch"],
                 body=f"Fixes #{task}\n\n{summary}")
    else:
        verdict, details = summary.split("\n", 1)
        check()
        if job["role"] == "reviewer":
            word = "PASS" if verdict == "PASS" else "CHANGES REQUIRED"
            post(f"pulls/{number}/reviews", event="COMMENT", commit_id=sha,
                 body=f"REVIEW: {word} {sha}\n{details}")
        else:
            if verdict == "PASS":
                result = flow.functional(status(), job["issues"][0], sha)
                verdict = flow.qa.label(result)
                if verdict == "BLOCKED":
                    raise ValueError("QA prerequisites outstanding")
                details += (f"\nImplementation: submitted. Functional: {result['functional']}. "
                            f"Release blockers: {result['release_blockers']}")
            post(f"issues/{number}/comments", body=f"QA: {verdict} {sha}\n{details}")


def reserve(cfg, role):
    ledger = Path.home() / ".agentwhale/budget.sqlite"
    if not ledger.is_file():
        raise ValueError("Set a weekly limit with budget.py limit before dispatch")
    with closing(sqlite3.connect(ledger)) as conn:
        week = datetime.now(timezone.utc).strftime("%G-W%V")
        row = budget.reserve(conn, week, cfg["providers"][role], budget.money(cfg["reserve_usd"]))
        with conn:
            conn.execute("UPDATE runs SET state='automation-allocation' WHERE rowid=?", (row,))


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def policy_digest(cfg):
    # Preserve pre-upgrade authorizations only for the exact default retry policy.
    if cfg["max_infrastructure_retries"] == 2 and not cfg["failure_routes"]:
        return fingerprint({k: v for k, v in cfg.items() if k not in ("max_infrastructure_retries", "failure_routes")})
    return fingerprint(cfg)


@contextmanager
def exclusive(folder):
    # SQLite releases this independent process lock even after a crash.
    with closing(sqlite3.connect(folder / "poll.lock", timeout=0)) as lock:
        lock.execute("BEGIN EXCLUSIVE")
        yield


class Runner:
    def __init__(self, folder):
        self.folder = folder
        self.file = folder / "automation.toml"
        for name in ("queue.sqlite", "poll.lock", "dashboard.html", "worker.log", "stop"):
            target = folder / name
            if target.is_symlink() or (target.exists() and target.stat().st_nlink != 1):
                raise ValueError("Unsafe state path")
        self.db = sqlite3.connect(folder / "queue.sqlite", isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY, key TEXT UNIQUE, payload TEXT, policy TEXT,
            state TEXT, result TEXT DEFAULT '', started TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
          CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, topic TEXT, message TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
          CREATE TABLE IF NOT EXISTS cooldowns (provider TEXT PRIMARY KEY, until_time INTEGER, delay INTEGER);
          CREATE TABLE IF NOT EXISTS allocations (week TEXT, role TEXT, cost INTEGER);
          CREATE TABLE IF NOT EXISTS merge_attempts (
            repo TEXT, pr INTEGER, sha TEXT, decisions TEXT, PRIMARY KEY(repo,pr,sha));
          CREATE TABLE IF NOT EXISTS runs (week TEXT, job INTEGER);
          CREATE TABLE IF NOT EXISTS ci_reservations (
            repo TEXT, task INTEGER, sha TEXT, event TEXT, PRIMARY KEY(repo,task,sha,event));
        """)

    def notify(self, topic, message):
        last = self.db.execute("SELECT message FROM events WHERE topic=? ORDER BY id DESC LIMIT 1",
                               (topic,)).fetchone()
        if last and last[0] == message:
            return
        self.db.execute("INSERT INTO events(topic,message) VALUES(?,?)", (topic, message))
        print(f"{topic}: {message}", flush=True)
        if getattr(self, "cfg", {}).get("notify_bell"):
            if os.name == "nt":
                import winsound
                winsound.MessageBeep()
            else:
                print("\a", end="", flush=True)

    def enqueue(self, kind, sha, issues, pr=None, expected=None, **extra):
        if self.cfg["identity_mode"] == "personal" and pr and extra.get("stage") not in ("discovery", "architecture"):
            current = flow.pull(pr, self.branch)
            if (current["draft"] or current["merged"] or current["head"]["sha"] != sha
                    or current["user"]["login"] != self.cfg["actor"]
                    or current["head"]["repo"]["full_name"] != self.cfg["repository"]
                    or issues[0] not in self.cfg["approved_tasks"]):
                raise ValueError("Personal jobs require an authorized same-repository owner PR")
        if "stage" in extra:
            role = extra.pop("participant")
            flag = "auto_fix" if extra["stage"] in ("route", "diagnose") else "auto_plan"
            if extra["stage"] == "signoff":
                flag = "auto_merge" if self.cfg["auto_merge"] else "auto_signoff"
        else:
            role, flag = JOBS[kind]
        mode = self.cfg["roles"][role]["mode"]
        if mode in ("monitor", "manual"):
            if "stage" in extra:
                self.notify(kind, f"{role} is {mode}. Owner handoff required")
            return
        if not self.cfg[flag] or self.cfg["mode"] == "monitor":
            return
        job = dict(kind=kind, role=role, issues=issues, sha=sha, pr=pr,
                   repo=self.cfg["repository"], branch=self.branch, **extra)
        if "stage" in job or kind in ("development", "fix", "review", "test", "triage"):
            bodies = [gate.api(f"issues/{n}").get("body") or "" for n in issues]
            if expected is not None and bodies != [expected]:
                raise ValueError("Task changed during allocation")
            job["scope"] = fingerprint(bodies)
            if "stage" not in job and kind in ("test", "development", "fix"):
                state = status()
                plan = state.get("qa_plan", {}).get(str(issues[0]))
                if not plan:
                    raise ValueError("QA plan missing. Request owner replan")
                job["plan_digest"] = plan["digest"]
                if kind == "test" and plan["checks"]:
                    job["verification"] = flow.functional(state, issues[0], sha)
                    if flow.qa.label(job["verification"]) == "BLOCKED":
                        self.notify("QA", "Record case evidence: " + str(job["verification"]["merge_blockers"]))
                        return
        if role == "dev" and "stage" not in job:
            number = issues[0]
            job["paths"] = team.scope(self.cfg, number, bodies[0])
        # Changes to policy invalidate existing approval. Never re-run paid work
        # just because the default branch advanced during the same investigation.
        key = self.job_key(job)
        previous = self.db.execute("SELECT * FROM jobs WHERE key=?", (key,)).fetchone()
        if (previous and previous["state"] == "done" and ("stage" in job or kind in ("review", "test"))
                and previous["policy"] != policy_digest(self.cfg)):
            self.db.execute("UPDATE jobs SET key=? WHERE id=?", (f"prior-{previous['id']}", previous["id"]))
            previous = None
        if previous and previous["state"] in ("pending", "ready") and (
                previous["policy"] != policy_digest(self.cfg) or json.loads(previous["payload"]) != job):
            self.db.execute("UPDATE jobs SET state='stale',key=? WHERE id=?",
                            (f"stale-{previous['id']}", previous["id"]))
        self.live.add(key)
        state = "pending" if mode == "supervised" else "ready"
        result = self.db.execute("INSERT OR IGNORE INTO jobs(key,payload,policy,state) VALUES(?,?,?,?)",
                                 (key, json.dumps(job), policy_digest(self.cfg), state))
        if result.rowcount:
            self.notify(f"job {result.lastrowid}", f"{kind} {issues} {state}")

        return self.db.execute("SELECT * FROM jobs WHERE key=?", (key,)).fetchone()

    def ask(self, s, stage, role, sha, issues, evidence, turn, feedback, pr=None):
        author = None if stage == "signoff" else team.STAGES.get(stage, (role,))[0]
        assignment = ("Draft or revise using prior feedback." if role == author else
                      "Independently critique the draft. PASS only if supported by evidence.")
        row = self.enqueue(f"{stage}-{role}", sha, issues, pr, participant=role, stage=stage,
                           cycle=s.get("cycle"), sprint=s["sprint"], round=turn, evidence=evidence,
                           assignment=assignment, feedback=feedback)
        if row and row["state"] == "done":
            return dict(json.loads(row["result"]), role=role, job=row["id"])

    def developer(self):
        return delivery.developer(self.cfg)

    def merge(self, s):
        def recheck():
            current = status()
            if (current["revision"] != s["revision"] or current["paused"]
                    or settings(self.file) != self.cfg or (self.folder / "stop").exists()
                    or identity(self.cfg) != self.branch):
                raise ValueError("Workflow or policy changed before merge")
            flow.task(s, s["tasks"][0], self.branch, ready=True)
            proof = flow.proof(s, s["sha"])
            if proof["regression_jobs"]:
                gate.verify_ci(s["sha"], proof["regression_jobs"])
            if proof != s["quality"]:
                raise ValueError("Quality evidence changed before merge")

        return delivery.attempt(self, s, policy_digest(self.cfg), recheck)

    def observe(self, s):
        """Reconcile state before dispatch. A GitHub review is never a merge."""
        kind, number = s["phase"], s.get("pr")
        tasks = s.get("tasks", [])
        if kind == "development":
            matches = [p for p in gate.pages("pulls?state=open&per_page=100")
                       if p["base"]["ref"] == self.branch and p["user"]["login"] == self.developer()
                       and re.search(rf"(?im)^Fixes #{tasks[0]}\b", p["body"] or "")]
            if len(matches) > 1:
                raise ValueError("Multiple matching implementation PRs")
            if matches:
                if self.cfg["identity_mode"] == "personal" and tasks[0] not in self.cfg["approved_tasks"]:
                    raise ValueError("Task outside personal authorization")
                if matches[0]["draft"]:
                    self.notify("waiting", f"PR #{matches[0]['number']} is still a draft")
                    return s
                number = matches[0]["number"]
                self.notify("handoff", f"Detected PR #{number} for task #{tasks[0]}")
        if number:
            approvals = {}
            for r in gate.pages(f"pulls/{number}/reviews?per_page=100"):
                if r.get("user") and r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
                    approvals[r["user"]["login"]] = (r["state"], r["commit_id"])
            self.notify(f"PR {number}", json.dumps(approvals, sort_keys=True))
        if kind in ("unstarted", "discovery", "architecture", "planning", "complete", "release"):
            return s
        if kind == "development" and number:
            args = ["implementation", str(number)]
        elif kind in ("requirements", "design", "assignment", "development", "verification",
                      "merge", "fix", "escalated"):
            args = ["continue"]
        else:
            return s
        return self.transition(s, *args)

    def transition(self, s, *args):
        command = flow.arguments([*args, "--at", str(s["revision"])])
        if self.cfg["mode"] == "monitor":
            preview = json.loads(json.dumps(s))
            flow.advance(preview, command)
            self.notify("observed", self.summary(preview))
            return s
        return flow.run(command)

    @staticmethod
    def summary(s):
        return json.dumps({k: s.get(k) for k in ("phase", "paused", "tasks", "done", "pr", "sha",
                                                "reports", "attempts", "waiting", "candidate")})

    def developers(self, s, head):
        policy = self.cfg["roles"]["dev"]
        dynamic = policy["dynamic_allocation"]
        count = policy["max_instances"]
        tasks = s["tasks"] if dynamic else s["tasks"][:count]
        if not dynamic and not self.cfg["auto_implement"]:
            return
        if not dynamic and count == 1:
            if s["phase"] == "development":
                self.enqueue("development", head, tasks[:1])
            return
        prs = gate.pages("pulls?state=open&per_page=100")
        occupied, candidates = [], []
        for n in tasks:
            matches = [p for p in prs if re.search(rf"(?im)^Fixes #{n}\b", p["body"] or "")]
            if not dynamic and str(n) not in self.cfg["task_paths"]:
                raise ValueError("Parallel developers need explicit disjoint task_paths")
            body = gate.api(f"issues/{n}")["body"] or ""
            paths = team.scope(self.cfg, n, body)
            if matches:
                occupied.extend(paths)
            if dynamic and team.dependencies(body).intersection(tasks):
                continue
            try:
                flow.task(s, n, self.branch, ready=True)
            except SystemExit as exc:
                if str(exc).startswith("QA:"):
                    self.notify("QA", safe_error(exc))
                continue
            if not matches:
                candidates.append((n, paths, body))
            elif n != tasks[0] and len(matches) == 1:
                pr = matches[0]
                if (pr["base"]["ref"] == self.branch and pr["user"]["login"] == self.developer()
                        and not pr["draft"]):
                    sha, number = pr["head"]["sha"], pr["number"]
                    reports = flow.evidence(number, sha)
                    for role, kind in (("reviewer", "review"), ("qa", "test")):
                        if role not in reports:
                            self.enqueue(kind, sha, [n], number)
        selected = []
        for n, paths, body in candidates:
            if team.overlap(paths, occupied):
                continue
            row = self.enqueue("development", head, [n], expected=body)
            if row:
                occupied.extend(paths)
                if row["state"] in ("pending", "ready"):
                    selected.append(n)
            if len(selected) >= count:
                break
        if dynamic:
            self.notify("allocation", f"Dev assignments {selected} within {count} slots")

    def collaborate(self, s, head):
        phase = s["phase"]
        if not self.cfg["collaboration"] or not self.cfg["auto_plan"]:
            return True
        tasks = [n for n in self.cfg["approved_tasks"] if n not in s["done"]]
        issues = s.get("stories", []).copy()
        evidence = {}
        stage = phase
        if phase in ("requirements", "design"):
            stage = "discovery" if phase == "requirements" else "architecture"
            number = s[phase]
            pr = flow.pull(number, self.branch)
            files = gate.pages(f"pulls/{number}/files?per_page=100")
            if len(files) != pr["changed_files"] or any("patch" not in f for f in files):
                raise ValueError("Incomplete planning diff. Owner review required")
            evidence = dict(pr=number, sha=pr["head"]["sha"],
                            diff=[[f["filename"], f["patch"]] for f in files])
        elif phase == "planning":
            issues += tasks
            evidence["approved_tasks"] = tasks
            evidence["outstanding_checks"] = s.get("carry", [])
            try:
                evidence["qa_plan"] = flow.refresh_plan(s, tasks, self.branch)
            except SystemExit as exc:
                if not str(exc).startswith("QA:"):
                    raise
                self.notify("QA", safe_error(exc))
                return False
        elif phase == "complete":
            if not flow.pending_closure(s):
                return True
            report = s["sprint_report"]
            review = report.get("retrospective", {})
            if not review or review["mode"] != flow.quality.retro.mode():
                self.transition(s, "continue")
                return False
            if review.get("jobs"):
                return True
            issues += report["completed"]
            evidence["verified"] = report["evidence"]
        elif phase not in ("discovery", "architecture"):
            return True
        result = team.discuss(self, s, stage, head, issues, evidence)
        if result and phase == "complete" and review["mode"] != "disabled":
            result = team.discuss(self, s, "retro", head, issues,
                                  dict(acceptance=result, report=report,
                                       practices=flow.quality.retro.PRACTICES))
            if result:
                cmd = flow.arguments(["continue", "--at", str(s["revision"])])
                flow.run(cmd, retro_votes=result)
                self.notify("decision", "Retrospective ready. Review the updated sprint report.")
                return False
        return bool(result)

    def route(self, s):
        if not self.cfg["collaboration"] or not self.cfg["auto_fix"]:
            return True
        args = (s["sha"], s["tasks"][:1], s["reports"], 1)
        decision = self.ask(s, "route", "tech-lead", *args, [], s["pr"])
        if not decision:
            return False
        role = decision["verdict"]
        if role == "dev":
            self.diagnosis = decision
            return True
        if role != "owner":
            self.ask(s, "diagnose", role, *args, [decision], s["pr"])
        self.notify("escalation", f"PR #{s['pr']} routed to {role}. Owner action required")
        return False

    def plan(self, s, head):
        if self.cfg["mode"] == "monitor":
            return
        phase = s["phase"]
        if phase == "verification" and s.get("failure_handoff"):
            self.notify("failure handoff", s["waiting"])
            return s
        if phase in team.STAGES and not self.collaborate(s, head):
            return s
        if flow.pending_closure(s):
            self.notify("decision", s["next"])
            return s
        if (phase in ("planning", "complete") and self.cfg["auto_assign"]
                and self.cfg["roles"]["tech-lead"]["mode"] in ("autonomous", "supervised")):
            tasks = [str(n) for n in self.cfg["approved_tasks"] if n not in s["done"]]
            if tasks:
                if self.cfg["roles"]["dev"]["dynamic_allocation"]:
                    bodies = {n: gate.api(f"issues/{n}")["body"] for n in map(int, tasks)}
                    order = team.ordered(bodies)
                    # An external prerequisite can still block the first independent task.
                    for number in order:
                        if team.dependencies(bodies[number]).intersection(order):
                            continue
                        try:
                            flow.task(s, number, self.branch, ready=True)
                        except SystemExit:
                            continue
                        order.remove(number)
                        order.insert(0, number)
                        break
                    tasks = list(map(str, order))
                s = self.transition(s, "sprint", *tasks)
                phase = s["phase"]
        if (phase == "complete" and self.cfg["auto_release"]
                and self.cfg["roles"]["release"]["mode"] in ("autonomous", "supervised")):
            s = self.transition(s, "release")
            phase = s["phase"]
        if phase in ("discovery", "architecture", "planning"):
            if not self.cfg["collaboration"]:
                self.enqueue(phase, head, s.get("stories", []))
        elif phase == "release":
            if self.cfg["auto_release"]:
                s = self.transition(s, "continue")
                self.enqueue("release", s["candidate"], s["done"])
        elif phase == "development":
            self.developers(s, head)
        elif phase == "fix":
            if s["attempts"] < self.cfg["max_rejections"]:
                if not self.route(s):
                    return s
                extra = {"diagnosis": self.diagnosis} if self.cfg["collaboration"] else {}
                self.enqueue("fix", s["sha"], s["tasks"][:1], s["pr"], **extra)
            else:
                self.notify("escalation", f"Owner needed on PR #{s['pr']}")
        elif phase == "verification":
            for name, kind in (("reviewer", "review"), ("qa", "test")):
                if name not in s["reports"]:
                    self.enqueue(kind, s["sha"], s["tasks"][:1], s["pr"])
        elif phase == "merge":
            if self.cfg["auto_merge"] or self.cfg["auto_signoff"]:
                self.merge(s)
                return s
            self.notify("decision", f"Owner merge required on PR #{s['pr']} at {s['sha']}")
        elif phase == "escalated":
            self.notify("escalation", f"Owner needed on PR #{s['pr']}")
        if phase in ("verification", "merge") and self.cfg["roles"]["dev"]["dynamic_allocation"]:
            self.developers(s, head)
        return s

    def current(self, job, revision):
        s = status()
        if (s.get("paused") or s.get("revision") != revision or settings(self.file) != self.cfg
                or (self.folder / "stop").exists() or identity(self.cfg) != self.branch):
            raise ValueError("Configuration, workflow or worker changed")
        if "scope" in job:
            if fingerprint([gate.api(f"issues/{n}").get("body") or "" for n in job["issues"]]) != job["scope"]:
                raise ValueError("Task changed")
            if job["kind"] != "triage" and "stage" not in job:
                plan = flow.task(s, job["issues"][0], self.branch, ready=True)
                if "plan_digest" in job and job["plan_digest"] != plan["digest"]:
                    raise ValueError("QA plan changed before dispatch")
                if "verification" in job and flow.functional(s, job["issues"][0], job["sha"]) != job["verification"]:
                    raise ValueError("QA evidence changed before dispatch")
        if job.get("stage") in ("discovery", "architecture") and job["evidence"].get("pr"):
            evidence = job["evidence"]
            if flow.pull(evidence["pr"], self.branch)["head"]["sha"] != evidence["sha"]:
                raise ValueError("Planning PR changed")
        if job["kind"] == "triage":
            flow.issue(job["issues"][0], "bug")
        if job["kind"] == "development":
            if gate.api("issues?state=open&labels=S1&per_page=1"):
                raise ValueError("S1 blocks new work")
            number = job["issues"][0]
            if any(re.search(rf"(?im)^Fixes #{number}\b", p.get("body") or "")
                   for p in gate.pages("pulls?state=open&per_page=100")):
                raise ValueError("A PR already exists. Reconcile manually")
        if job["pr"]:
            pr = flow.pull(job["pr"], self.branch)
            if (self.cfg["identity_mode"] == "personal" and pr["user"]["login"] != self.developer()):
                raise ValueError("Unexpected personal PR author")
            if pr["merged"] or pr["draft"] or pr["head"]["repo"]["full_name"] != job["repo"]:
                raise ValueError("Ineligible PR")
            if not re.search(rf"(?im)^Fixes #{job['issues'][0]}\b", pr["body"] or ""):
                raise ValueError("Task no longer matches PR")
            sha = pr["head"]["sha"]
        else:
            sha = default_head(self.branch)
        if sha != job["sha"]:
            raise ValueError("Commit changed")

    @staticmethod
    def job_key(job):
        kind = job["kind"]
        key_data = dict(job)
        if kind == "fix":
            key_data.pop("diagnosis", None)
        if kind == "development":
            key_data.pop("paths")
        if kind == "triage":
            key_data.pop("scope")
        if kind in ("triage", "development", "architecture", "planning", "discovery"):
            key_data.pop("sha")
        return fingerprint(key_data)

    def launches(self, repo, issues):
        # Replacement rows receive fresh approval IDs. Attribute their reservations
        # to the same logical job even when a policy edit renamed the old row.
        counts = {}
        for row in self.db.execute("""
                SELECT jobs.payload, count(*) AS launches FROM runs JOIN jobs ON jobs.id=runs.job
                WHERE jobs.started IS NOT NULL GROUP BY runs.job"""):
            job = json.loads(row["payload"])
            if (job["repo"], job["issues"][:1]) == (repo, issues):
                key = self.job_key(job)
                counts[key] = counts.get(key, 0) + row["launches"]
        return counts

    def exhausted(self, row, cfg):
        job = json.loads(row["payload"])
        repo, issues = job["repo"], job["issues"][:1]
        counts = self.launches(repo, issues)
        return (self.job_key(job) in counts and
                self.retry_count(repo, issues, counts) >= cfg["max_infrastructure_retries"])

    def retry_count(self, repo, issues, counts=None):
        if counts is None:
            counts = self.launches(repo, issues)
        used = sum(count - 1 for count in counts.values())
        if issues:
            used += self.db.execute("SELECT count(*) FROM ci_reservations WHERE repo=? AND task=?",
                                    (repo, issues[0])).fetchone()[0]
        return used

    def reserve_ci(self, revision):
        """Reserve a single operator rerun. Never perform a remote write."""
        s = status()
        flow.require(not s["paused"] and s["revision"] == revision and s["phase"] == "verification",
                     "Refresh status before reserving a retry")
        branch = identity(self.cfg)
        flow.approval.identity(gate, s["repo"], branch)
        task = s["tasks"][0]
        flow.require(s.get("failure_handoff") == "infrastructure", "No active infrastructure failure")
        current = json.loads(json.dumps(s))
        flow.advance(current, flow.arguments(["continue", "--at", str(revision)]))
        flow.require(current == s and status()["revision"] == revision and settings(self.file) == self.cfg,
                     "Failure changed. Refresh status")
        flow.require(self.retry_count(s["repo"], [task]) < self.cfg["max_infrastructure_retries"],
                     "Infrastructure retry limit reached")
        ref = s["failures"]["current"]
        row = self.db.execute("INSERT OR IGNORE INTO ci_reservations VALUES (?,?,?,?)",
                              (s["repo"], task, s["sha"], ref))
        flow.require(row.rowcount == 1, "Already reserved. Reconcile the existing run with the provider")
        print(f"Reserved one operator rerun for task #{task} on {s['sha']}. No CI job was started.")

    def authorize(self, args, cfg):
        row = self.db.execute("SELECT * FROM jobs WHERE id=?", (args.id,)).fetchone()
        states = ("pending",) if args.action == "allow" else ("failed", "interrupted")
        flow.require(row and row["state"] in states, "Ineligible job")
        flow.require(args.action == "allow" or args.reconciled, "Inspect remote effects before retry")
        flow.require(row["policy"] == policy_digest(cfg), "Policy changed. Reconcile first")
        flow.require(not self.exhausted(row, cfg), "Infrastructure retry limit reached")
        role = json.loads(row["payload"])["role"]
        new = "ready" if args.action == "allow" or cfg["roles"][role]["mode"] == "autonomous" else "pending"
        changed = self.db.execute("UPDATE jobs SET state=? WHERE id=? AND state=?",
                                  (new, args.id, row["state"]))
        flow.require(changed.rowcount == 1, "Job changed. Refresh queue")

    def dispatch(self, revision):
        week = datetime.now(timezone.utc).strftime("%G-W%V")
        active = {}
        capacity = self.cfg["max_parallel_workers"]
        counts = dict.fromkeys(executor.ROLES, 0)
        with ThreadPoolExecutor(max_workers=capacity) as pool:
            ready = self.db.execute("SELECT * FROM jobs WHERE state='ready' ORDER BY id").fetchall()
            # Give each role its requested minimum share before filling spare slots.
            first, spare = [], []
            shares = dict.fromkeys(executor.ROLES, 0)
            for row in ready:
                if row["key"] not in self.live or row["policy"] != policy_digest(self.cfg):
                    continue
                role = json.loads(row["payload"])["role"]
                shares[role] += 1
                (first if shares[role] <= self.cfg["roles"][role]["min_instances"] else spare).append(row)
            for row in first + spare:
                job = json.loads(row["payload"])
                role = job["role"]
                policy = self.cfg["roles"][role]
                if len(active) >= capacity:
                    break
                if counts[role] >= policy["max_instances"]:
                    continue
                provider = self.cfg["providers"][role]
                if self.db.execute("SELECT 1 FROM cooldowns WHERE provider=? AND until_time>?",
                                   (provider, time.time())).fetchone():
                    continue
                if self.exhausted(row, self.cfg):
                    self.db.execute("UPDATE jobs SET state='exhausted' WHERE id=?", (row["id"],))
                    self.notify(f"job {row['id']}", "Infrastructure retry limit reached. Owner needed.")
                    continue
                cap = policy["weekly_budget_usd"]
                ledger = self.cfg["budget_mode"] == "ledger"
                cost = budget.money(self.cfg["reserve_usd"]) if ledger or cap is not None else 0
                spent = self.db.execute("SELECT coalesce(sum(cost),0) FROM allocations WHERE week=? AND role=?",
                                        (week, role)).fetchone()[0]
                if cap is not None and spent + cost > cap:
                    self.notify("budget", f"{role} weekly allocation exhausted {week}")
                    continue
                limit = self.cfg["max_runs_per_week"]
                if limit and self.db.execute("SELECT count(*) FROM runs WHERE week=?", (week,)).fetchone()[0] >= limit:
                    self.notify("budget", f"Run limit reached {week}")
                    break
                def check(j=job):
                    self.current(j, revision)
                try:
                    check()
                    if ledger:
                        reserve(self.cfg, role)
                except (Exception, SystemExit) as error:
                    self.notify("dispatch blocked", safe_error(error))
                    break
                counts[role] += 1
                # Reserve the attempt and mark it in flight atomically. A crash never
                # leaves a dispatched job eligible for another unattended attempt.
                with self.db:
                    self.db.execute("BEGIN IMMEDIATE")
                    if cost:
                        self.db.execute("INSERT INTO allocations VALUES(?,?,?)", (week, role, cost))
                    self.db.execute("INSERT INTO runs VALUES(?,?)", (week, row["id"]))
                    changed = self.db.execute(
                        "UPDATE jobs SET state='running',started=CURRENT_TIMESTAMP WHERE id=? AND state='ready'",
                        (row["id"],))
                    flow.require(changed.rowcount == 1, "Job changed before dispatch")
                self.notify(f"job {row['id']}", "running")
                self.dashboard()
                config = self.cfg.copy()
                config["publish_pr_work"] &= policy["allow_publish"]
                if role == "dev" and "stage" not in job:
                    config["allowed_paths"] = job["paths"]
                publisher = publish
                if (role == "dev" and "stage" not in job and self.cfg["identity_mode"] == "team"
                        and (self.cfg["auto_merge"] or self.cfg["auto_signoff"])):
                    from functools import partial
                    publisher = partial(publish, developer=self.developer())
                if not cost:
                    config["reserve_usd"] = None
                active[row["id"]] = (job["kind"], provider, policy["mode"],
                                     pool.submit(executor.execute, job, config, publisher, check))
            for number, (kind, provider, mode, future) in active.items():
                try:
                    result = future.result()
                    outcome = "done"
                    self.db.execute("DELETE FROM cooldowns WHERE provider=? AND until_time<=?",
                                    (provider, time.time()))
                except executor.ProviderLimited:
                    # The adapter raises this only before applying edits or publishing.
                    now = int(time.time())
                    last = self.db.execute("SELECT * FROM cooldowns WHERE provider=?", (provider,)).fetchone()
                    if not last or last["until_time"] <= now:
                        delay = min(21600, last["delay"] * 2) if last else 900
                        self.db.execute("INSERT OR REPLACE INTO cooldowns VALUES (?,?,?)",
                                        (provider, now + delay, delay))
                    outcome = "ready" if mode == "autonomous" else "pending"
                    result = f"{provider} usage limit. See provider cooldowns on the dashboard."
                    row = self.db.execute("SELECT * FROM jobs WHERE id=?", (number,)).fetchone()
                    if self.exhausted(row, self.cfg):
                        outcome = "exhausted"
                        result = f"{provider} infrastructure retry limit reached. Owner needed for job {number}."
                    self.notify("provider limit", result)
                except (Exception, SystemExit) as error:
                    result, outcome = safe_error(error), "failed"
                self.db.execute("UPDATE jobs SET state=?,result=? WHERE id=?", (outcome, result, number))
                self.notify(f"job {number}", f"{kind} {outcome}. See dashboard")

    def tick(self):
        self.cfg = settings(self.file)
        self.live = set()
        if self.db.execute("UPDATE jobs SET state='interrupted' WHERE state='running'").rowcount:
            self.notify("recovery", "Interrupted job. Inspect external effects before retrying")
        s = status()
        self.notify("workflow", self.summary(s))
        if self.cfg["mode"] == "manual" or s.get("paused") or s["phase"] == "unstarted":
            return
        self.branch = identity(self.cfg)
        if s.get("warnings"):
            self.notify("setup", "Review worker compatibility warnings before interactive delegation")
        if s.get("repo", self.cfg["repository"]) != self.cfg["repository"] or s.get("branch", self.branch) != self.branch:
            raise ValueError("Wrong checkout or default branch")
        head = default_head(self.branch)
        bugs = gate.pages("issues?state=open&labels=bug&per_page=100")
        for item in bugs:
            if "pull_request" in item:
                continue
            self.notify(f'bug {item["number"]}', "Open bug detected")
            if not {"blocked", "needs-human"} & {x["name"] for x in item["labels"]}:
                self.enqueue("triage", head, [item["number"]])
        try:
            if s["phase"] not in ("requirements", "design") or self.collaborate(s, head):
                s = self.observe(s)
                s = self.plan(s, head) or s
            self.notify("workflow", self.summary(s))
        except (Exception, SystemExit) as error:
            # Waiting for approval or CI must not hide unrelated bug triage.
            self.notify("waiting", safe_error(error))
            s = status()
            self.live = {r["key"] for r in self.db.execute("SELECT key,payload FROM jobs")
                         if r["key"] in self.live and json.loads(r["payload"])["kind"] == "triage"}
        if self.cfg["mode"] != "monitor" and not s.get("paused"):
            self.dispatch(s["revision"])

    def dashboard(self):
        rows = [dict(r) for r in self.db.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 100")]
        events = [dict(r) for r in self.db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 40")]
        for row in rows:
            row["payload"] = json.loads(row["payload"])
            row.pop("policy")
            row.pop("key")
        week = datetime.now(timezone.utc).strftime("%G-W%V")
        used = self.db.execute("SELECT count(*) FROM runs WHERE week=?", (week,)).fetchone()[0]
        data = dict(updated=datetime.now(timezone.utc).isoformat(), workflow=status(), runs_this_week=used,
                    jobs=rows, notifications=events)
        page = """<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="30">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>AgentWhale</title>
<style>body{background:#071e30;color:white;max-width:900px;margin:3em auto;padding:0 1em;
font:16px system-ui}h1,h2{color:#7bf2da}pre,details{white-space:pre-wrap;overflow-wrap:anywhere;
padding:1em;background:#123044;border-radius:10px;margin:.4em 0}summary{cursor:pointer}</style>
<h1>AgentWhale</h1>"""
        esc = html.escape
        verification = data["workflow"].get("sprint_report", {}).get("verification") or data["workflow"].get("verification")
        if verification:
            page += "<h2>Implementation, functional verification and release</h2><pre>" + esc(json.dumps(verification, indent=2)) + "</pre>"
        page += esc(data["updated"]) + f" · {used} worker runs this week<h2>Workflow</h2><pre>" + esc(json.dumps(data["workflow"], indent=2)) + "</pre>"
        data["allocated_usd"] = {r[0]: r[1] / 1_000_000 for r in self.db.execute(
            "SELECT role,sum(cost) FROM allocations WHERE week=? GROUP BY role", (week,))}
        data["cooldowns"] = {r["provider"]: datetime.fromtimestamp(r["until_time"], timezone.utc).isoformat()
                             for r in self.db.execute("SELECT * FROM cooldowns WHERE until_time>?", (time.time(),))}
        if data["cooldowns"]:
            page += "<h2>Provider retry times (UTC)</h2><pre>" + esc(json.dumps(data["cooldowns"])) + "</pre>"
        if data["allocated_usd"]:
            page += "<h2>Weekly allocations (USD)</h2><pre>" + esc(json.dumps(data["allocated_usd"])) + "</pre>"
        page += "<h2>Queue and decisions</h2>"
        for r in rows:
            label = f"#{r['id']} · {r['payload']['role']} · {r['payload']['kind']} · {r['state']}"
            page += "<details><summary>" + esc(label) + "</summary>" + esc(json.dumps(r["payload"], indent=2))
            page += "\n" + esc(r["result"]) + "</details>"
        page += "<h2>Notifications</h2><pre>" + esc("\n".join(
            f"{r['created']} {r['topic']} {r['message']}" for r in events)) + "</pre>"
        temp = self.folder / f"dashboard-{os.getpid()}.tmp"
        temp.write_text(page, encoding="utf8")
        temp.replace(self.folder / "dashboard.html")
        return data


def default_head(branch):
    from urllib.parse import quote
    return gate.api("branches/" + quote(branch, safe=""))["commit"]["sha"]


def safe_error(error):
    if isinstance(error, (ValueError, SystemExit, RuntimeError)):
        return str(error)[:300]
    return type(error).__name__ + " — check client installation, GitHub access and local settings"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("init", "once", "watch", "background", "stop", "dashboard", "queue", "history"):
        commands.add_parser(action)
    for action in ("allow", "retry"):
        cmd = commands.add_parser(action)
        cmd.add_argument("id", type=flow.positive)
        if action == "retry":
            cmd.add_argument("--reconciled", action="store_true", required=True)
    cmd = commands.add_parser("reserve-ci")
    cmd.add_argument("--at", type=flow.positive, required=True)
    cmd.add_argument("--owner-confirmed", action="store_true", required=True)
    commands.add_parser("policy")
    commands.add_parser("status")
    args = parser.parse_args()
    flow.require(Path.cwd() == Path(flow.git("rev-parse", "--show-toplevel")).resolve(),
                 "Run at the Git repository root")
    folder = Path(flow.git("rev-parse", "--git-common-dir")).resolve() / "agentwhale"
    flow.require(folder.resolve() == folder, "Unsafe automation directory")
    folder.mkdir(mode=0o700, exist_ok=True)
    for name in ("worker.log", "poll.lock", "stop"):
        path = folder / name
        flow.require(not path.is_symlink() and (not path.exists() or path.stat().st_nlink == 1),
                     "Unsafe worker state")
    config = folder / "automation.toml"
    stop = folder / "stop"
    if args.action == "init":
        text = TEMPLATE.read_text(encoding="utf8")
        if not __package__:
            text = text.replace(' = "codex"', ' = "' + {"cursor":"grok"}.get(flow.client(), flow.client()) + '"')
        with config.open("x", encoding="utf8") as out:
            out.write(text)
        print(config)
        return
    if args.action == "status":
        try:
            with exclusive(folder):
                running = False
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            running = True
        dashboard = folder / "dashboard.html"
        print(json.dumps(dict(running=running, stopping=running and stop.exists(),
              last_update=datetime.fromtimestamp(dashboard.stat().st_mtime, timezone.utc).isoformat()
              if dashboard.exists() else None, dashboard=str(dashboard))))
        return
    if args.action == "policy":
        cfg = settings(config)
        print(json.dumps(dict(mode=cfg["mode"], identity_mode=cfg["identity_mode"],
              actor=cfg["actor"], developer=delivery.developer(cfg),
              budget_mode=cfg["budget_mode"], max_runs_per_week=cfg["max_runs_per_week"] or None,
              signoff=delivery.SIGNERS if cfg["auto_merge"] or cfg["auto_signoff"] else [],
              owner=["requirements", "architecture", "task selection",
              "sprint closure", "production"], merge={level: delivery.roles(cfg, level) or "owner"
              for level in delivery.LEVELS}, quality=flow.quality.policy(),
              retrospective=flow.quality.retro.mode(), regression_jobs=flow.quality.regression_jobs()), indent=2))
        return
    if args.action == "stop":
        stop.touch()
        return
    if args.action == "background":
        flow.require(settings(config)["mode"] != "manual", "Set a mode before starting a worker")
        with exclusive(folder):
            stop.unlink(missing_ok=True)
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
        with (folder / "worker.log").open("a", encoding="utf8") as log:
            process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "watch"],
                                       stdin=subprocess.DEVNULL, stdout=log, stderr=log, **flags)
        time.sleep(1)
        flow.require(process.poll() is None, "Worker stopped. Inspect worker.log")
        print(f"Started worker {process.pid}. See {folder / 'worker.log'}")
        return
    runner = Runner(folder)
    with closing(runner.db):
        if args.action == "history":
            for row in runner.db.execute("SELECT id,created,payload,result FROM jobs WHERE state='done' ORDER BY id"):
                job = json.loads(row["payload"])
                if "stage" in job:
                    print(json.dumps(dict(id=row["id"], created=row["created"], kind=job["kind"],
                                          sha=job["sha"], round=job["round"], decision=json.loads(row["result"]))))
            return
        if args.action in ("dashboard", "queue"):
            data = runner.dashboard()
            if args.action == "queue":
                for item in data["jobs"]:
                    print(item["id"], item["state"], item["payload"])
            print(folder / "dashboard.html")
            return
        cfg = settings(config)
        if args.action == "reserve-ci":
            with exclusive(folder):
                runner.cfg = cfg
                runner.reserve_ci(args.at)
            return
        if args.action in ("allow", "retry"):
            # A background watcher owns the poll lock. Serialize only the queue mutation.
            with runner.db:
                runner.db.execute("BEGIN IMMEDIATE")
                runner.authorize(args, cfg)
            return
        with exclusive(folder):
            runner.cfg = cfg
            if cfg["mode"] == "manual":
                raise SystemExit("Manual mode. Configure automation.toml before running")
            stop.unlink(missing_ok=True)
            while not stop.exists():
                try:
                    runner.tick()
                except (Exception, SystemExit) as error:
                    runner.notify("worker error", safe_error(error))
                    if args.action == "once":
                        raise
                finally:
                    runner.dashboard()
                if args.action == "once" or runner.cfg["mode"] == "manual":
                    return
                for _ in range(runner.cfg["interval_seconds"]):
                    if stop.exists():
                        break
                    time.sleep(1)


if __name__ == "__main__":
    main()
