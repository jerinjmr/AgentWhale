"""One-shot owner decisions for planning PRs, invoked only by the interactive coordinator."""
import hashlib
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

TTL = 900


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def identity(gate, repo, branch):
    meta = gate.gh("api", f"repos/{repo}")
    user = gate.gh("api", "user")["login"]
    check(meta["full_name"] == repo and meta["default_branch"] == branch
          and meta["permissions"]["admin"] and
          (meta["owner"]["type"] == "Organization" or meta["owner"]["login"] == user),
          "Use the owner account or a repository administrator for an organization")
    return user


def story(gate, number):
    item = gate.api(f"issues/{number}")
    labels = sorted(label["name"] for label in item["labels"])
    check("pull_request" not in item and item["state"] == "open" and item["number"] == number
          and "story" in labels and not {"blocked", "needs-human"} & set(labels)
          and len({"spec-review", "approved"} & set(labels)) == 1,
          f"Story #{number} is not eligible")
    return dict(number=number, title=item["title"], content=digest(item["body"]),
                labels=labels, updated=item["updated_at"])


def snapshot(flow, s):
    gate = flow.gate
    policy = flow.rules.summary()
    check(policy["chat_approvals"], "Project policy requires manual approval on GitHub")
    phase = s["phase"]
    check(phase in ("requirements", "design") and not s["paused"], "Active planning PR required")
    repo, branch = flow.repository()
    check((repo, branch) == (s["repo"], s["branch"]), "Repository changed")
    actor = identity(gate, repo, branch)
    number = s[phase]
    ids = s["stories"] if phase == "requirements" else []
    check(len(set(ids)) == len(ids) and (ids or phase == "design"), "Invalid story list")
    stories = [story(gate, n) for n in ids]
    doc = "docs/prd.md" if phase == "requirements" else "docs/architecture.md"
    initial = flow.pull(number, branch)
    files = gate.pages(f"pulls/{number}/files?per_page=100")
    paths = [f["filename"] for f in files]
    check(doc in paths and all(f["status"] in ("added", "modified") and
          (f["filename"] in (doc, ".agentwhale/project.md") or
           phase == "design" and re.fullmatch(r"docs/adr/[\w.-]+\.md", f["filename"]))
          for f in files), "Only planning documents are eligible")
    checks = Path(".agentwhale/checks.json")
    sha = gate.gate("pr", str(number), checks)
    info = gate.gh("pr", "view", str(number), "--repo", repo, "--json",
                   "reviewDecision,closingIssuesReferences")
    check(info["reviewDecision"] in ("", None, "APPROVED") and not info["closingIssuesReferences"],
          "Resolve review requirements and remove automatic issue closures")
    pr = flow.pull(number, branch)
    check(initial["head"]["sha"] == sha and initial["base"]["sha"] == pr["base"]["sha"]
          and pr["state"] == "open" and not pr["draft"] and pr["mergeable_state"] == "clean"
          and pr["head"]["sha"] == sha and pr["head"]["repo"]["full_name"] == repo
          and pr["changed_files"] == len(files), "PR must be clean, current and from this repository")
    return dict(repo=repo, branch=branch, actor=actor, rules=policy["fingerprint"], revision=s["revision"], phase=phase,
                pr=number, sha=sha, base=pr["base"]["sha"], files=paths, stories=stories,
                checks=json.loads(checks.read_text(encoding="utf8")), title=pr["title"],
                description=digest(pr["body"]))


def apply(flow, plan, record):
    gate = flow.gate
    repo, number, sha = plan["repo"], plan["pr"], plan["sha"]
    root = f"repos/{repo}"
    check(identity(gate, repo, plan["branch"]) == plan["actor"], "Owner identity changed")
    record("merge requested")
    result = gate.gh("api", "--method", "PUT", f"{root}/pulls/{number}/merge",
                     "-f", f"sha={sha}", "-f", "merge_method=squash")
    check(result["merged"], "Merge refused")
    record("merged", commit=result["sha"])
    for original in plan["stories"]:
        if "approved" in original["labels"]:
            continue
        n = original["number"]
        check(identity(gate, repo, plan["branch"]) == plan["actor"], "Owner identity changed")
        check(story(gate, n) == original, f"Story #{n} changed after merge")
        record("label requested", issue=n)
        endpoint = f"{root}/issues/{n}/labels"
        gate.gh("api", "--method", "POST", endpoint, "-F", "labels[]=approved")
        record("approved added", issue=n)
        gate.gh("api", "--method", "DELETE", endpoint + "/spec-review")
        current = story(gate, n)
        check("approved" in current["labels"] and current["content"] == original["content"]
              and current["title"] == original["title"], f"Reconcile story #{n}")
        record("labels verified", issue=n)
    record("completed")
    return dict(merged=number, sha=sha, next="Run continue to verify the checkpoint")


def command(flow, db, s, args):
    """The caller holds the workflow write lock. Audit entries survive failed GitHub writes."""
    path = db.with_name("agentwhale-approvals.sqlite")
    check(not path.is_symlink() and (not path.exists() or path.stat().st_nlink == 1), "Unsafe audit path")
    with closing(sqlite3.connect(path, isolation_level=None)) as audit:
        audit.row_factory = sqlite3.Row
        audit.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, at INTEGER, token TEXT, action TEXT, detail TEXT)""")
        if args.action == "approvals":
            return [dict(row, detail=json.loads(row["detail"])) for row in audit.execute(
                "SELECT * FROM events ORDER BY id DESC LIMIT 100")]
        token = secrets.token_hex(16) if args.action == "preview" else args.token

        def record(action, **detail):
            audit.execute("INSERT INTO events(at,token,action,detail) VALUES(?,?,?,?)",
                          (int(time.time()), token, action, json.dumps(detail)))

        if args.action == "preview":
            plan = snapshot(flow, s)
            record("preview", **plan)
            return dict(token=token, valid_seconds=TTL, merge_method="squash", plan=plan,
                        replace_spec_review_with_approved=[i["number"] for i in plan["stories"]
                                                          if "spec-review" in i["labels"]])
        row = audit.execute("SELECT * FROM events WHERE action='preview' ORDER BY id DESC LIMIT 1").fetchone()
        check(row and row["token"] == token and not audit.execute(
            "SELECT 1 FROM events WHERE token=? AND action!='preview'", (token,)).fetchone(),
            "Invalid, replaced or used approval preview")
        plan = json.loads(row["detail"])
        record("owner chat approval attested", actor=plan["actor"])
        try:
            check(0 <= time.time() - row["at"] < TTL, "Expired preview")
            check(plan == snapshot(flow, s), "Plan changed. Request a fresh decision")
            check(0 <= time.time() - row["at"] < TTL, "Expired preview")
            return apply(flow, plan, record)
        except (Exception, SystemExit) as exc:
            record("stopped", error=type(exc).__name__)
            raise
