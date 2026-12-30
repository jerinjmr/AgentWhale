"""Project-local retrospectives. Only fixed vocabulary can enter the lessons file."""
import tomllib
from tempfile import NamedTemporaryFile
from pathlib import Path

if __package__:
    from . import rules
else:
    import rules

ROLES = ("tech-lead", "pm", "architect", "dev", "reviewer", "qa", "release")
FILE = Path("docs/lessons-learned.md")
HEADER = "# Lessons learned\n\n| Observation | Preventive practice |\n|---|---|\n"
PRACTICES = {
    "review": ("Changes needed another review", "Check acceptance criteria against the diff before requesting review."),
    "evidence": ("Test results were incomplete", "Capture separate results for each test suite on the tested commit."),
    "coverage": ("Coverage gaps were reported", "Add boundary tests for uncovered paths before merging."),
    "regression": ("Defects or failing checks were reported", "Reproduce each defect with a failing test before fixing it."),
    "risk": ("Residual risk was reported", "Define a verification step for each unresolved risk before release."),
    "scope": ("Scope needs clarification", "Write observable acceptance criteria before estimating work."),
    "integration": ("Integration needs attention", "Exercise shared interfaces and failure paths together."),
    "release": ("Release checks need attention", "Verify recovery and rollback steps before deployment."),
    "verification": ("Verification completed", "Repeat review and testing whenever the tested commit changes."),
}


def mode():
    config = tomllib.loads(rules.optional(Path(".agentwhale/quality.toml").absolute()) or "")
    value = config.get("retrospective", "automatic")
    if value not in ("automatic", "team", "disabled"):
        raise ValueError("Expected retrospective = automatic, team or disabled")
    return value


def review(report, votes=None):
    selected = mode()
    if selected == "disabled":
        return dict(mode=selected, status="disabled", lessons=[])
    codes = set()
    for item in report["evidence"]:
        if item.get("attempts"):
            codes.add("review")
        results = item.get("quality", {}).get("results", {})
        if any(results.get(k, {}).get("status") in (None, "missing", "pending", "skipped")
               for k in ("unit", "integration", "functional")):
            codes.add("evidence")
        if results.get("coverage", {}).get("gaps"):
            codes.add("coverage")
        if any(v.get("status") == "fail" for k, v in results.items() if k != "coverage"):
            codes.add("regression")
    if report["defects"]:
        codes.add("regression")
    if report["risks"]:
        codes.add("risk")
    jobs = []
    if votes is not None:
        expected = ROLES if selected == "team" else ROLES[:3]
        if (sorted(v["role"] for v in votes) != sorted(expected)
                or any(v["verdict"] != "PASS" for v in votes)
                or len({v["job"] for v in votes}) != len(expected)):
            raise ValueError("Independent retrospective consensus required")
        jobs = [v["job"] for v in votes]
        for vote in votes:
            for code in vote.get("lessons", []):
                if code not in PRACTICES:
                    raise ValueError("Unknown practice")
                codes.add(code)
    return dict(mode=selected, status="pending" if selected == "team" and not jobs else "ready",
                jobs=jobs, lessons=[dict(code=k, observation=PRACTICES[k][0], practice=PRACTICES[k][1])
                                    for k in sorted(codes or {"verification"})])


def row(code):
    return "| " + " | ".join(PRACTICES[code]) + " |"


def context():
    # Never inject arbitrary text from a project document into worker prompts.
    lines = set((rules.optional(FILE.absolute()) or "").splitlines())
    return [PRACTICES[k][1] for k in PRACTICES if row(k) in lines]


def record(review):
    if review["status"] == "disabled":
        return
    if review["status"] != "ready":
        raise ValueError("Retrospective incomplete")
    path = FILE.absolute()
    old = rules.optional(path)
    rows = [row(item["code"]) for item in review["lessons"]]
    missing = [r for r in rows if r not in (old or "").splitlines()]
    if not missing:
        return
    path.parent.mkdir(exist_ok=True)
    # Preserve custom content. Replace only the exact unused legacy scaffold.
    legacy = ("# Lessons learned\n\n\nThe Tech Lead adds to this in the weekly retrospective, through a PR.\n\n"
              "| Date | Issue | What happened | Root cause | What we changed |\n|---|---|---|---|---|")
    if not old or old.strip() == legacy:
        prefix = HEADER
    elif old.rstrip().endswith(("|---|---|", *(row(k) for k in PRACTICES))):
        prefix = old.rstrip("\n") + "\n"
    else:
        prefix = old.rstrip("\n") + "\n\n" + HEADER.split("\n\n", 1)[1]
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes((prefix + "\n".join(missing) + "\n").encode())
        if rules.optional(path) != old:
            raise ValueError("Lessons changed. Retry after review")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
