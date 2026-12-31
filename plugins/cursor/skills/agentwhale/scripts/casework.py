"""Approved functional scope and private, append-only QA observations."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

if __package__:
    from . import approval, rules
else:
    import approval
    import rules

PLAN = Path("docs/testing/cases.json")
OUTCOMES = {"passed", "failed", "blocked", "skipped", "not executed"}
FOLLOW = ("reason", "owner", "action", "target")
RISK = ("consequence", "mitigation", "prerequisites")
TEXT = ("actual", "evidence", "follow_up", *FOLLOW, *RISK)


def check(ok, message):
    if not ok:
        raise SystemExit("QA: " + message)


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def environment(value):
    return (isinstance(value, dict) and bool(value)
            and all(re.fullmatch(r"[a-z][a-z0-9_-]*", k) and filled(v)
                    and re.fullmatch(r"[a-z0-9_.-]{1,48}", v) for k, v in value.items())
            and value.get("device", "physical") in ("physical", "emulated", "none"))


def plan(task, story, scope):
    raw = rules.optional(PLAN.absolute())
    check(raw, f"create {PLAN} and map task #{task} before development")
    data = json.loads(raw)
    spec = data.get("tasks", {}).get(str(task), {})
    check(isinstance(spec, dict) and spec, f"missing tasks.{task} criterion list or nonfunctional rationale")
    rows = data.get("cases", [])
    check(isinstance(rows, list) and all(isinstance(r, dict) and "id" in r for r in rows),
          "each case needs an ID")
    ids = [c["id"] for c in rows]
    check(all(isinstance(i, str) and re.fullmatch(r"[a-zA-Z0-9_-]+", i) for i in ids)
          and len(set(i.casefold() for i in ids)) == len(ids), "invalid or duplicate case ID")
    declared = {criterion for t in data["tasks"].values() for criterion in t.get("criteria", [])}
    check(declared == set(data.get("criteria", [])), "map every approved criterion in tasks")
    rows = [c for c in rows if str(c.get("task", "")).lstrip("#") == str(task)]
    if filled(spec.get("nonfunctional")):
        check(not rows and not spec.get("criteria"), f"conflicting exemption for #{task}")
        return {"digest": approval.digest([scope, spec]), "checks": []}
    criteria = spec.get("criteria")
    check(isinstance(criteria, list) and criteria and all(map(filled, criteria))
          and len(set(criteria)) == len(criteria), f"list unique required criteria for #{task}")
    check(set(criteria) <= set(data.get("criteria", [])), f"unknown required criterion on #{task}")
    missing = set(criteria) - {c.get("criterion") for c in rows}
    check(not missing, f"unmapped criteria on #{task}: {sorted(missing)}")
    checks = []
    for case in rows:
        cid = case["id"]
        path = PLAN.parent / "functional" / (cid + ".md")
        doc = rules.optional(path.absolute())
        check(filled(doc), f"missing or empty {path}")
        check(str(case.get("story", "")).lstrip("#") == str(story)
              and case.get("criterion") in criteria and filled(case.get("preconditions"))
              and isinstance(case.get("steps"), list) and case["steps"] and all(map(filled, case["steps"]))
              and filled(case.get("expected")), f"repair story, criterion, preconditions, steps or expected result in {cid}")
        env = case.get("environment")
        stage = case.get("gate", "merge")
        check(environment(env) and stage in ("merge", "release"), f"specify environment and gate for {cid}")
        check(type(case.get("deferrable", False)) is bool, f"invalid deferrable flag for {cid}")
        definition = {k: v for k, v in case.items() if k not in ("pr", "release")}
        checks.append(dict(id=cid, task=task, story=story, environment=env, gate=stage,
                           deferrable=stage == "release" and case.get("deferrable", False),
                           key=cid + "-" + approval.digest(env)[:16],
                           definition=approval.digest([definition, doc, scope])))
    return dict(digest=approval.digest([spec, checks]), checks=checks)


def clean(text):
    if not filled(text):
        return ""
    return re.sub(r"(?i)(?:bearer\s+\S+|(?:password|secret|token|api[_-]?key)\s*[:=]\s*\S+|"
                  r"(?:gh[pousr]_|github_pat_|sk-)\S+|[\w.+-]+@[\w.-]+\.\w+|https?://\S+\?\S+)",
                  "[redacted]", " ".join(text.split()))[:500]


def database(folder):
    path = folder / "agentwhale" / "attempts.sqlite"
    check(not path.is_symlink() and path.resolve() == path.absolute()
          and (not path.exists() or path.stat().st_nlink == 1), "unsafe attempt storage")
    return path


def record(folder, row):
    """Accept only explicit fields. A rerun appends a new observation, never replaces one."""
    for key, pattern in (("sha", "[0-9a-f]{40}"), ("definition", "[0-9a-f]{64}"), ("id", r"[\w-]+")):
        check(re.fullmatch(pattern, row.get(key, "")), "invalid " + key)
    status = row.get("status", "").lower()
    check(status in OUTCOMES and environment(row.get("environment")), "invalid status or environment")
    check(row.get("method") in ("manual", "automated"), "specify manual or automated")
    item = {k: row[k] for k in ("id", "sha", "definition", "method", "environment")}
    item.update(status=status, **{k: clean(row.get(k)) for k in TEXT})
    needed = ("actual", "evidence") if status in ("passed", "failed") else FOLLOW
    check(all(item[k] for k in needed), "incomplete outcome, supply " + ", ".join(needed))
    path = database(folder)
    path.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS attempts (seq INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        return db.execute("INSERT INTO attempts(body) VALUES (?)", (json.dumps(item),)).lastrowid


def history(folder):
    path = database(folder)
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return [dict(json.loads(body), attempt=n) for n, body in db.execute(
            "SELECT seq,body FROM attempts ORDER BY seq")]


def assess(checks, sha, attempts):
    results = []
    for case in checks:
        related = [a for a in attempts if a["id"] == case["id"]]
        current = [a for a in related if a["sha"] == sha and a["definition"] == case["definition"]]
        matching = [a for a in current if all(a["environment"].get(k) == v
                                             for k, v in case["environment"].items())]
        if matching:
            outcome = matching[-1]
        else:
            outcome = dict(status="wrong environment" if current else "stale" if related else "missing")
        results.append(dict(case=case, sha=sha, outcome=outcome))
    return results


def verdict(rows):
    gaps = [r for r in rows if r["outcome"]["status"] != "passed"]
    merge = [r["case"]["id"] for r in gaps if r["case"]["gate"] == "merge"]
    counts = {}
    for row in rows:
        status = row["outcome"]["status"]
        counts[status] = counts.get(status, 0) + 1
    return dict(cases=rows, counts=counts, release="blocked" if gaps else "case checks clear",
                implementation="submitted", functional="incomplete" if gaps else
                ("passed" if rows else "nonfunctional"), merge_blockers=merge,
                release_blockers=[r["case"]["id"] for r in gaps])


def risk(row, sprint, prior=None):
    case, result = row["case"], row["outcome"]
    details = {k: result.get(k) or (prior or {}).get(k, "") for k in TEXT}
    details["reason"] = details["reason"] or result["status"]
    return dict(key=case["key"], case=case, sha=row["sha"], status=result["status"],
                source_sprint=(prior or {}).get("source_sprint", sprint), **details,
                waivable=case["deferrable"] and result["status"] in ("blocked", "skipped", "not executed")
                and all(result.get(k) for k in (*FOLLOW, *RISK)))


def label(result):
    if any(r["case"]["gate"] == "merge" and r["outcome"]["status"] == "failed"
           for r in result["cases"]):
        return "FAIL"
    if result["merge_blockers"]:
        return "BLOCKED"
    return "MERGE VERIFIED" if result["release_blockers"] else "PASS"
