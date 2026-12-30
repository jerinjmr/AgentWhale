"""Conservative, opt-in implementation merges. Agents never receive merge tools."""
import json
import re
from pathlib import Path

if __package__:
    from . import coordinate as flow
else:
    import coordinate as flow

gate = flow.gate
LEVELS = ("low", "medium", "high", "critical")
CONTROL = re.compile(r"(^|/)(\.github|\.agentwhale|\.agents?|\.claude(-plugin)?|\.codex(-plugin)?|\.cursor(-plugin)?|\.grok|"
                     r"agents\.md|claude\.md|codeowners|jenkinsfile|\.git[^/]*|\.env[^/]*|"
                     r"deploy[^/]*|pipeline[^/]*|infra|terraform|polic(?:y|ies)|ci)(/|$)|"
                     r"\.(tf|tfvars|pem|key|p12|sh|ps1|bat|cmd)$|(^|/)(dockerfile|makefile)")
DANGER = re.compile(r"\b(drop\s+(table|schema|column|database|constraint|policy)|truncate|"
                    r"delete\s+from|disable\s+row\s+level|rm\s+-rf|force.push|"
                    r"bypass|production|auto.merge|branch.protection|workflow_dispatch)\b", re.I)
SENSITIVE = re.compile(r"auth|login|token|credential|secret|permission|role|access|security|"
                       r"session|privacy|crypto|payment|invoice|billing|financ|pricing|"
                       r"tax|gst|money|migrat|database|\.sql|password|oauth|dependenc|"
                       r"package\.json|requirements\.txt|\.lock|lockfile|pyproject", re.I)


def risk(files, total):
    if not files or len(files) != total:
        raise ValueError("Incomplete changed file list")
    reasons = {}
    for entry in files:
        patch = entry.get("patch")
        names = [entry["filename"]]
        if entry.get("status") == "renamed":
            names.append(entry["previous_filename"])
        elif entry.get("status") not in ("added", "modified", "removed"):
            raise ValueError("Unsupported file status")
        if not patch or sum(line.startswith(("+", "-")) for line in patch.splitlines()) != entry["changes"]:
            raise ValueError("Missing or truncated diff")
        for name in names:
            path = name.lower()
            if CONTROL.search(path) or DANGER.search(patch):
                level = "critical"
            elif SENSITIVE.search(path + "\n" + patch) or entry["status"] == "removed":
                level = "high"
            elif path.endswith((".md", ".css", ".rst")) or path.startswith(("tests/", "docs/")):
                level = "low"
            else:
                level = "medium"
            reasons[name] = level
    return max(reasons.values(), key=LEVELS.index), reasons


def roles(cfg, level):
    if (cfg["mode"] != "autonomous" or not cfg["auto_merge"] or level == "critical"
            or level == "high" and not cfg["auto_merge_high_risk"]):
        return ()
    signers = ("tech-lead",) if level == "low" else ("architect", "tech-lead")
    if any(cfg["roles"][r]["mode"] != "autonomous" for r in (*signers, "reviewer", "qa")):
        return ()
    return signers


def inspect(runner, s):
    cfg, number = runner.cfg, s["pr"]
    task = s["tasks"][0]
    pr = flow.pull(number, runner.branch)
    author = pr["user"]["login"]
    if (task not in cfg["approved_tasks"] or pr["draft"] or pr["merged"]
            or pr["head"]["repo"]["full_name"] != cfg["repository"]
            or pr["head"]["sha"] != s["sha"] or author != cfg["developer_actor"]
            or author.lower() == cfg["actor"].lower() or pr.get("mergeable_state") != "clean"
            or pr.get("mergeable") is not True
            or re.findall(r"(?i)\b(?:fix(?:es|ed)?|clos(?:e|es|ed)|resolv(?:e|es|ed))\s+(\S+)", pr["body"]) != [f"#{task}"]):
        raise ValueError("Owner merge required: PR source, scope or mergeability")
    files = gate.pages(f"pulls/{number}/files?per_page=100")
    level, reasons = risk(files, pr["changed_files"])
    paths = cfg["task_paths"].get(str(task), cfg["allowed_paths"])
    if any(not any(n == p or p.endswith("/") and n.startswith(p) for p in paths) for n in reasons):
        raise ValueError("PR outside authorized scope")
    return dict(risk=level, paths=reasons, author=author, head=s["sha"], base=pr["base"]["sha"],
                task=task, title=pr["title"], body=pr["body"], quality=s.get("quality"))


def attempt(runner, s, policy_hash, recheck):
    cfg, db = runner.cfg, runner.db
    if not cfg["auto_merge"] or cfg["mode"] != "autonomous":
        return False
    info = inspect(runner, s)
    runner.notify("risk", json.dumps(info["paths"], sort_keys=True))
    required = roles(cfg, info["risk"])
    if not required:
        runner.notify("decision", f"Owner merge required for PR #{s['pr']} ({info['risk']})")
        return False
    # A published PASS alone is insufficient. Require distinct, successful local jobs.
    proof = {}
    for kind in ("review", "test"):
        row = runner.enqueue(kind, s["sha"], s["tasks"][:1], s["pr"])
        if not row or row["state"] != "done" or row["policy"] != policy_hash or not row["result"].startswith("PASS\n"):
            return False
        proof[kind] = dict(job=row["id"], result=row["result"])
    decisions = []
    for role in required:
        vote = runner.ask(s, "signoff", role, s["sha"], s["tasks"][:1],
                          dict(info, checks=proof), 1, list(decisions), s["pr"])
        if not vote or vote["verdict"] != "PASS":
            runner.notify("decision", f"PR #{s['pr']} needs {role} signoff or owner review")
            return False
        decisions.append(vote)
    if len({d["job"] for d in decisions}) != len(required):
        return False
    # Never bypass branch protections or retry an ambiguous network write.
    meta = gate.gh("api", "repos/" + cfg["repository"])
    if (meta["permissions"]["admin"] or meta["permissions"].get("maintain")
            or not meta["permissions"]["push"] or not meta["allow_squash_merge"]
            or meta["owner"]["login"].lower() == cfg["actor"].lower()):
        raise ValueError("Use a non-admin worker with no bypass rights")
    if gate.api("issues?state=open&labels=S1&per_page=1"):
        raise ValueError("Open S1")
    if (flow.evidence(s["pr"], s["sha"]) != {"reviewer": "PASS", "qa": "PASS"}
            or gate.gate("pr", str(s["pr"]), Path(".agentwhale/checks.json")) != s["sha"]
            or inspect(runner, s) != info):
        raise ValueError("Changed merge evidence")
    recheck()
    key = (cfg["repository"], s["pr"], s["sha"])
    if not db.execute("INSERT OR IGNORE INTO merge_attempts VALUES (?,?,?,?)",
                      (*key, json.dumps(decisions))).rowcount:
        runner.notify("decision", "Merge already attempted. Inspect GitHub before taking action.")
        return False
    result = gate.gh("api", "--method", "PUT", f"repos/{cfg['repository']}/pulls/{s['pr']}/merge",
                     "-f", "sha=" + s["sha"], "-f", "merge_method=squash",
                     "-f", f"commit_title=Implement task #{info['task']} (#{s['pr']})",
                     "-f", f"commit_message=Fixes #{info['task']}")
    if result.get("merged") is not True:
        raise ValueError("Merge not confirmed. Owner reconciliation required")
    runner.notify("merged", f"PR #{s['pr']} merged. Verify issue closure on next poll.")
    return True
