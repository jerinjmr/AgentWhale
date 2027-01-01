"""GitHub checks for AgentWhale. Run from the target Git repository."""
import argparse
import json
import subprocess
from pathlib import Path
from urllib.parse import quote


def gh(*args):
    return json.loads(subprocess.check_output(["gh", *args], encoding="utf8", timeout=90))


def api(path):
    return gh("api", "repos/{owner}/{repo}/" + path)


def pages(path, key=None):
    result = gh("api", "--paginate", "--slurp", "repos/{owner}/{repo}/" + path)
    if not result:
        raise SystemExit("Missing GitHub response")
    return [item for page in result for item in (page[key] if key else page)]


class FailedCI(SystemExit):
    """A check has returned an explicit failure."""

    def __init__(self, message, sha=None, observations=()):
        super().__init__(message)
        self.sha = sha
        self.observations = observations


class PendingCI(SystemExit):
    """One or more checks are missing or inconclusive."""


def ci_results(sha):
    checks = pages(f"commits/{sha}/check-runs?per_page=100", "check_runs")
    statuses = pages(f"commits/{sha}/statuses?per_page=100")
    latest = {}
    for status in statuses:  # GitHub returns newest first
        latest.setdefault(status["context"], status)
    passed = set()
    failures = [name for name, row in latest.items() if row["state"] != "success"]
    observations = [("status/" + name, row.get("id"), None) for name, row in latest.items()
                    if row["state"] in ("failure", "error")]
    for run in checks:
        if run["status"] == "completed" and run["conclusion"] in ("failure", "timed_out"):
            # Only Actions checks are eligible for owner-configured routing.
            source = "ci/" if (run.get("app") or {}).get("slug") == "github-actions" else "external/"
            observations.append((source + run["name"], run.get("id"), None))
        if run["status"] != "completed" or run["conclusion"] != "success":
            failures.append(run["name"])
        elif run["app"]["slug"] == "github-actions":
            passed.add(run["name"])
    return passed, failures, observations


def verify_ci(sha, required):
    passed, failures, observations = ci_results(sha)
    if not required or failures or set(required) - passed:
        message = (f"CI blocked. Missing successful Actions jobs: {sorted(set(required)-passed)}. "
                   f"Unsuccessful or pending: {failures}")
        if observations:
            raise FailedCI(message, sha, observations)
        raise PendingCI(message)


def dependency(number, branch):
    query = """
    query($owner:String!, $repo:String!, $issue:Int!) {
      repository(owner:$owner, name:$repo) {
        issue(number:$issue) {
          state stateReason
          closedByPullRequestsReferences(first:100) {
            nodes { url merged baseRefName repository { nameWithOwner } }
          }
        }
      }
    }"""
    repo = gh("repo", "view", "--json", "nameWithOwner")["nameWithOwner"]
    owner, name = repo.split("/")
    issue = gh("api", "graphql", "-f", "query=" + query, "-f", "owner=" + owner,
               "-f", "repo=" + name, "-F", "issue=" + number)["data"]["repository"]["issue"]
    if issue["state"] == "CLOSED" and issue["stateReason"] == "COMPLETED":
        for pr in issue["closedByPullRequestsReferences"]["nodes"]:
            if (pr["merged"] and pr["baseRefName"] == branch
                    and pr["repository"]["nameWithOwner"] == repo):
                return pr["url"]
    raise SystemExit("Dependency needs a completed issue and a merged closing PR on the default branch")


def gate(action, number, checks_path=None):
    branch = gh("repo", "view", "--json", "defaultBranchRef")["defaultBranchRef"]["name"]
    if action == "dependency":
        return dependency(number, branch)
    required = json.loads((checks_path or Path(".agentwhale/checks.json")).read_text(encoding="utf8"))
    if not isinstance(required, list) or not all(isinstance(x, str) and x.strip() for x in required):
        raise SystemExit("Expected a list of required Actions job names")
    if action == "pr":
        def current():
            pr = api("pulls/" + number)
            if pr["state"] != "open" or pr["draft"] or pr["base"]["ref"] != branch:
                raise SystemExit("Expected an open, non-draft PR to the default branch")
            return pr["head"]["sha"]
    else:
        def current():
            if api("issues?state=open&labels=S1&per_page=1"):
                raise SystemExit("Open S1")
            return api("branches/" + quote(branch, safe=""))["commit"]["sha"]
    sha = current()
    verify_ci(sha, required)
    if sha != current():
        raise SystemExit("Commit changed during verification")
    return sha


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["dependency", "pr", "release"])
    parser.add_argument("number", nargs="?")
    args = parser.parse_args()
    if (args.action == "release" and args.number) or (
        args.action != "release" and not (args.number or "").isdigit()
    ):
        parser.error("Specify a number only for dependency or pr")
    print(gate(args.action, args.number))
