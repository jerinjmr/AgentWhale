"""Set up AgentWhale inside a Git repository without overwriting project files."""
import argparse
import json
import subprocess
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
IN_CHECKOUT = SCRIPTS.parts[-2:] == ("core", "scripts")
ROOT = SCRIPTS.parent if IN_CHECKOUT else SCRIPTS
PROJECT = ROOT.parent if IN_CHECKOUT else ROOT
WORKERS = PROJECT / "plugins/codex/agents" if IN_CHECKOUT else ROOT / "codex/agents"
LABELS = """story task bug proposal tech-debt spec-review approved designed ready in-progress
in-review awaiting-merge triage backlog blocked needs-human S1 S2 S3 rc:spec-gap rc:design
rc:impl rc:test-gap rc:review-miss""".split()


def init(root, platform, jobs):
    if not jobs or not all(isinstance(job, str) and job.strip() for job in jobs):
        raise SystemExit("Provide a nonempty GitHub Actions job name")
    sources = {".agentwhale/" + name: ROOT / "templates" / name for name in ("TEAM.md", "project.md", "gate.py")}
    for script in ("agentwhale.py", "budget.py"):
        sources[".agentwhale/" + script] = SCRIPTS / script
    sources[".agentwhale/LICENSE"] = PROJECT / "LICENSE"
    sources["docs/lessons-learned.md"] = PROJECT / "docs/lessons-learned.md"
    if platform in ("codex", "both"):
        for worker in ("dev", "qa", "reviewer"):
            file = WORKERS / (worker + ".toml")
            sources[".codex/agents/" + file.name] = file
    files = {dest: source.read_bytes() for dest, source in sources.items()}
    files[".agentwhale/checks.json"] = (json.dumps(jobs, indent=2) + "\n").encode()
    # Refuse redirected write targets before creating any files.
    root = root.resolve()
    for dest in [*files, ".gitignore"]:
        path = root / dest
        if (path.resolve() != path or path.is_symlink()
                or (path.exists() and (not path.is_file() or path.stat().st_nlink > 1))):
            raise SystemExit(f"Unsafe target: {path}")
    for dest, data in files.items():
        path = root / dest
        if not path.resolve().is_relative_to(root) or path.is_symlink():
            raise SystemExit(f"Unsafe path: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as stream:
                stream.write(data)
            print("Created", dest)
        except FileExistsError:
            if path.read_bytes() != data:
                print("Preserved existing file, compare manually:", dest)
    ignore = root / ".gitignore"
    if ignore.is_symlink():
        raise SystemExit("Refusing linked .gitignore")
    existing = ignore.read_bytes() if ignore.exists() else b""
    missing = [p for p in (b".worktrees/", b".claude/worktrees/") if p not in existing.splitlines()]
    if missing:
        with ignore.open("ab") as stream:
            stream.write(b"\n" + b"\n".join(missing) + b"\n")


def ruleset(jobs, app_id):
    return dict(name="AgentWhale owner review and CI", target="branch", enforcement="active",
                conditions={"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
                bypass_actors=[], rules=[
                    {"type": "deletion"}, {"type": "non_fast_forward"},
                    {"type": "pull_request", "parameters": dict(
                        required_approving_review_count=1, dismiss_stale_reviews_on_push=True,
                        require_code_owner_review=True, require_last_push_approval=True,
                        required_review_thread_resolution=True)},
                    {"type": "required_status_checks", "parameters": dict(
                        strict_required_status_checks_policy=True,
                        required_status_checks=[dict(context=j, integration_id=app_id) for j in jobs])}])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    setup = sub.add_parser("init")
    setup.add_argument("platform", choices=["claude", "codex", "both", "cursor", "copilot"])
    setup.add_argument("--check", action="append", required=True)
    sub.add_parser("labels").add_argument("--preview", action="store_true")
    sub.add_parser("protect").add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()).resolve()
    if args.action == "init":
        if not (ROOT / "templates").is_dir():
            parser.error("Use the installed setup skill to initialize or upgrade a project")
        if args.platform in ("codex", "both") and not WORKERS.is_dir():
            parser.error("Initialize Codex from the Codex plugin or an AgentWhale checkout")
        init(root, args.platform, args.check)
    elif args.action == "labels":
        known = json.loads(subprocess.check_output(["gh", "label", "list", "--limit", "1000", "--json", "name"]))
        for label in LABELS:
            if label.lower() not in {r["name"].lower() for r in known}:
                if args.preview:
                    print("Missing label:", label)
                else:
                    subprocess.run(["gh", "label", "create", label], check=True)
    else:
        jobs = json.loads((root / ".agentwhale/checks.json").read_text(encoding="utf8"))
        if not isinstance(jobs, list) or not jobs or not all(isinstance(j, str) and j.strip() for j in jobs):
            parser.error("Configure required Actions job names first")
        app_id = int(subprocess.check_output(["gh", "api", "apps/github-actions", "--jq", ".id"]))
        payload = json.dumps(ruleset(jobs, app_id), indent=2)
        if args.apply:
            subprocess.run(["gh", "api", "repos/{owner}/{repo}/rulesets", "--method", "POST",
                            "--input", "-"], input=payload, text=True, check=True)
        else:
            print(payload)


if __name__ == "__main__":
    main()
