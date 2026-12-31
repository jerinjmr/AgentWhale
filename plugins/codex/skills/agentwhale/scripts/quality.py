"""Versioned case design and SHA-bound quality evidence. No repository commands are executed."""
import argparse
import json
import re
import subprocess
import sys
import tomllib
from urllib.parse import quote
from pathlib import Path

if __package__:
    from . import rules, retro, casework
else:
    import rules
    import retro
    import casework

SUITES = ("unit", "integration", "functional", "regression", "uat", "security")
METRICS = ("overall", "changed", "critical")
MODES = ("required", "advisory", "disabled")
STATES = ("pass", "fail", "pending", "skipped", "missing")


def regression_jobs():
    config = tomllib.loads(rules.optional(Path(".agentwhale/quality.toml").absolute()) or "")
    jobs = config.get("regression_jobs", [])
    if not isinstance(jobs, list) or any(not isinstance(j, str) or not j.strip() for j in jobs):
        raise ValueError("Expected regression_jobs to name GitHub Actions jobs")
    return jobs


def policy():
    cfg = tomllib.loads(rules.optional(Path(".agentwhale/quality.toml").absolute()) or "")
    retro.mode()
    if set(cfg) - {"checks", "coverage", "regression_jobs", "retrospective"}:
        raise ValueError("Unknown quality section")
    checks, coverage = cfg.get("checks", {}), cfg.get("coverage", {})
    if not isinstance(checks, dict) or not isinstance(coverage, dict):
        raise ValueError("Expected checks and coverage tables")
    for name, mode in checks.items():
        if name not in (*SUITES, "traceability", "coverage") or mode not in MODES:
            raise ValueError("Invalid quality check or mode")
    for name, threshold in coverage.items():
        if name not in METRICS or type(threshold) not in (int, float) or not 0 <= threshold <= 100:
            raise ValueError("Expected coverage percentage from 0 to 100")
    if coverage:
        checks.setdefault("coverage", "required")
    if checks.get("coverage", "disabled") != "disabled" and not coverage:
        raise ValueError("Supply at least one coverage threshold")
    return checks, coverage


def evidence(folder, sha):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Expected full SHA")
    text = rules.optional(folder / "agentwhale" / "evidence" / (sha + ".json"))
    return json.loads(text) if text else {}


def evaluate(data, sha, config=None):
    checks, thresholds = policy() if config is None else config
    if not data or data.get("sha") != sha:
        data = {}
    results = {}
    for name in (*SUITES, "traceability"):
        entry = data.get(name, {})
        status = entry.get("status", "missing")
        if status not in STATES:
            raise ValueError("Unknown result for " + name)
        counts = {k: entry.get(k) for k in ("passed", "failed", "skipped")}
        if any(v is not None and (type(v) is not int or v < 0) for v in counts.values()):
            raise ValueError("Invalid test totals")
        if counts["failed"]:
            status = "fail"
        elif status == "pass" and (not counts["passed"] or counts["failed"] != 0 or counts["skipped"] != 0):
            status = "skipped" if counts["skipped"] else "missing"
        results[name] = dict(status=status, **counts, source=entry.get("source"), kind=entry.get("kind"))
    metrics = data.get("coverage", {})
    gaps = []
    for key, minimum in thresholds.items():
        value = metrics.get(key)
        if type(value) not in (int, float) or not 0 <= value <= 100:
            gaps.append(key + " unavailable")
        elif value < minimum:
            gaps.append(f"{key} {value}% below {minimum}%")
    results["coverage"] = dict(status="fail" if gaps else ("pass" if thresholds else "missing"),
                               metrics=metrics, gaps=gaps)
    def unresolved(mode):
        return [k for k, v in checks.items() if v == mode and results[k]["status"] != "pass"]
    return dict(blocked=unresolved("required"), warnings=unresolved("advisory"), results=results,
                defects=data.get("defects", []), risks=data.get("risks", []))


def clean(value):
    return " ".join(str(value).split()).replace("|", "\\|")


def cases(plan):
    seen = set()
    for case in plan["cases"]:
        if (not re.fullmatch(r"[A-Za-z0-9_-]+", case["id"]) or case["id"] in seen
                or not isinstance(case.get("steps"), list) or not case["steps"]
                or type(case.get("regression")) is not bool
                or not all(case.get(key) for key in ("story", "criterion", "priority", "expected", "preconditions"))):
            raise ValueError("Invalid or duplicate case")
        seen.add(case["id"])
        yield case


def design(plan, directory, write=False):
    """Never replace a maintained file. Dry run is the default."""
    files = {"test-plan.md": "# Test plan\n\n" + plan["scope"] + "\n"}
    for case in cases(plan):
        lines = ["# " + case["id"], ""]
        for key in ("story", "criterion", "preconditions", "priority", "regression", "automation"):
            lines.append("- **" + key.title() + "** " + clean(case.get(key) or "Manual"))
        lines += ["", "## Steps", ""]
        lines += [f"{i}. {clean(step)}" for i, step in enumerate(case["steps"], 1)]
        lines += ["", "## Expected result", "", case["expected"]]
        files["functional/" + case["id"] + ".md"] = "\n".join(lines) + "\n"
    changes = {}
    for name, body in files.items():
        path = (directory / name).absolute()
        old = rules.optional(path)
        if old is None and write:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf8", newline="\n") as stream:
                stream.write(body)
        changes[name] = ("create" if old is None else "unchanged" if old == body else "review existing")
    return changes


def trace(plan, data, sha, root):
    lines = ["# Traceability", "", "|Story|Criterion|Case|Task|PR|Automation|QA|Release|",
             "|---|---|---|---|---|---|---|---|"]
    gaps = []
    remaining = set(plan["criteria"])
    repo = plan.get("repository", "")
    base = "https://github.com/" + repo if re.fullmatch(r"[\w.-]+/[\w.-]+", repo) else ""

    def link(value, section):
        label = clean(value or "missing")
        if base and re.fullmatch(r"#?\d+", label):
            return f"[{label}]({base}/{section}/{label.lstrip('#')})"
        return label
    lines.insert(2, "Commit " + clean(sha) + "\n")
    if not remaining:
        gaps.append("No acceptance criteria")
    for c in cases(plan):
        if c["criterion"] not in plan["criteria"]:
            gaps.append(c["id"] + " unknown criterion")
        remaining.discard(c["criterion"])
        path = c.get("automation")
        if path:
            file = (root / path).resolve()
            if not file.is_relative_to(root.resolve()) or not file.is_file():
                gaps.append(c["id"] + " missing test")
        status = data.get("cases", {}).get(c["id"], "untested") if data.get("sha") == sha else "stale"
        if status != "pass" or not c.get("task") or not c.get("pr"):
            gaps.append(c["id"] + " incomplete")
        case = c["id"]
        test = path or "manual"
        release = c.get("release", "pending")
        if base:
            case = f"[{case}]({base}/blob/{quote(sha)}/docs/testing/functional/{case}.md)"
            if path:
                test = f"[{path}]({base}/blob/{quote(sha)}/{quote(path)})"
            if release != "pending":
                release = f"[{release}]({base}/releases/tag/{quote(release)})"
        if status != "stale" and data.get("source", "").startswith("https://"):
            status = f"[{status}]({quote(data['source'], safe=':/')})"
        row = [link(c["story"], "issues"), c["criterion"], case, link(c.get("task"), "issues"),
               link(c.get("pr"), "pull"), test, status, release]
        lines.append("|" + "|".join(map(clean, row)) + "|")
    gaps.extend("Missing case for " + key for key in sorted(remaining))
    return "\n".join(lines + ["", "## Gaps", ""] + ["- " + gap for gap in gaps]), gaps


def regression(plan, changed):
    pool = [case for case in cases(plan) if case["regression"]]
    selected = set()
    if changed and all(c.get("paths") for c in pool):
        for path in changed:
            matches = [c["id"] for c in pool if any(path == p or p.endswith("/") and path.startswith(p)
                                                     for p in c["paths"])]
            if not matches:
                break
            selected.update(matches)
        else:
            return sorted(selected)
    return [c["id"] for c in pool]


def report(s):
    delivered = s.get("verified", [])[s.get("sprint_offset", 0):]
    totals = {}
    for suite in SUITES:
        records = [item.get("quality", {}).get("results", {}).get(suite, {}) for item in delivered]
        totals[suite] = {key: sum(row[key] for row in records)
                         if records and all(row.get(key) is not None for row in records) else None
                         for key in ("passed", "failed", "skipped")}
    result = dict(blocked=s.get("blocked_tasks", []), deferred=s.get("deferred_tasks", []),
                test_executions=totals, defects=[v for item in delivered for v in item.get("quality", {}).get("defects", [])],
                risks=[v for item in delivered for v in item.get("quality", {}).get("risks", [])],
                sprint=s["sprint"], planned=s.get("planned", [v["task"] for v in delivered]),
                completed=[v["task"] for v in delivered], remaining=s["tasks"], evidence=delivered,
                readiness="Owner review required. Missing evidence is unknown, never a pass.")
    result["retrospective"] = retro.review(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("design", "trace", "regression"):
        cmd = sub.add_parser(name)
        cmd.add_argument("plan", type=Path)
        if name == "design":
            cmd.add_argument("--directory", type=Path, default=Path("docs/testing"))
            cmd.add_argument("--write", action="store_true")
        elif name == "regression":
            cmd.add_argument("--changed", nargs="*")
        else:
            cmd.add_argument("--evidence", type=Path, required=True)
            cmd.add_argument("--sha", required=True)
    sub.add_parser("history")
    sub.add_parser("record").add_argument("file", type=Path)
    cmd = sub.add_parser("check")
    cmd.add_argument("file", type=Path)
    args = parser.parse_args()
    if args.action in ("record", "history"):
        folder = Path(subprocess.check_output(["git", "rev-parse", "--git-common-dir"], text=True).strip()).resolve()
        if args.action == "record":
            print(casework.record(folder, json.loads(args.file.read_text(encoding="utf8"))))
        else:
            print(json.dumps(casework.history(folder), indent=2))
        return 0
    if args.action == "check":
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        result = evaluate(json.loads(args.file.read_text(encoding="utf8")), sha)
        print(json.dumps(result, indent=2))
        return int(bool(result["blocked"]))
    plan = json.loads(args.plan.read_text(encoding="utf8"))
    if args.action == "design":
        print(json.dumps(design(plan, args.directory, args.write), indent=2))
    elif args.action == "regression":
        print(json.dumps(regression(plan, args.changed)))
    else:
        result, gaps = trace(plan, json.loads(args.evidence.read_text(encoding="utf8")), args.sha, Path.cwd())
        print(result)
        return int(bool(gaps))


if __name__ == "__main__":
    sys.exit(main())
