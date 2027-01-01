"""Run the packaged entry points and exercise GitHub transitions without network access."""
import contextlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.scripts import coordinate as flow
from core.templates import gate
from tools import package
from tools.package import CLIENTS, ROOT


def script(host, location=None):
    skill = "coordinate" if host == "claude-code" else "agentwhale"
    return (location or ROOT / "plugins" / host) / "skills" / skill / "scripts/coordinate.py"


class LocalTests(unittest.TestCase):
    def test_every_client(self):
        from zipfile import ZipFile
        package.build()
        for host in CLIENTS:
            with self.subTest(host=host), tempfile.TemporaryDirectory() as folder:
                version = json.loads(package.source("plugin.json"))["version"]
                location = Path(folder) / "installed plugin"
                with ZipFile(ROOT / "dist" / f"agentwhale-{host}-{version}.zip") as archive:
                    archive.extractall(location)
                folder = Path(folder) / "target project"
                folder.mkdir()

                def invoke(*args, ok=True, client=host):
                    result = subprocess.run([sys.executable, script(client, location if client == host else None), *args],
                                            capture_output=True, text=True, cwd=folder)
                    self.assertEqual(result.returncode == 0, ok, result.stderr)
                    return json.loads(result.stdout) if ok else result.stderr

                subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
                auto = script(host, location).with_name("automation.py")
                init = subprocess.run([sys.executable, auto, "init"], capture_output=True,
                                      text=True, cwd=folder, check=True)
                config = Path(init.stdout.strip()).read_text(encoding="utf8")
                self.assertIn('mode = "autonomous"', config)
                self.assertIn("max_rejections = 10", config)
                self.assertNotEqual(subprocess.run([sys.executable, auto, "once"], cwd=folder,
                                                   capture_output=True).returncode, 0)
                self.assertEqual(invoke("status")["phase"], "unstarted")
                invoke("start", ok=False)
                self.assertEqual(invoke("start", "--check", "unit tests")["role"], "pm")
                invoke("start", "--check", "replacement", ok=False)
                self.assertTrue(invoke("pause", client="copilot")["paused"])
                invoke("continue", "--at", "1", ok=False)
                invoke("sprint", "--at", "2", "15", ok=False)
                self.assertTrue(invoke("status", client="cursor")["paused"])
                self.assertEqual(invoke("continue", "--at", "2", client="codex")["role"], "pm")
                self.assertEqual(invoke("status")["revision"], 3)
                if host == "codex":
                    self.assertEqual(invoke("status")["warnings"], [])
                    worker = Path(folder) / ".codex/agents/qa.toml"
                    worker.write_text("owner customization")
                    self.assertTrue(invoke("status")["warnings"])
                    self.assertEqual(worker.read_text(), "owner customization")
                checks = Path(folder) / ".agentwhale/checks.json"
                self.assertEqual(json.loads(checks.read_bytes()), ["unit tests"])
                self.assertEqual((Path(folder) / ".codex/agents/dev.toml").exists(), host == "codex")
                self.assertNotIn("sqlite", subprocess.check_output(
                    ["git", "status", "--porcelain", "-uall"], cwd=folder, text=True))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(contextlib.ExitStack())
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(contextlib.chdir(root))
        (root / ".git").mkdir()
        stack.enter_context(patch.object(flow, "git", side_effect=lambda *a: str(
            root if a[-1] == "--show-toplevel" else root / ".git")))
        stack.enter_context(patch.object(flow, "initialize"))
        self.repo = "team/demo"
        self.merged = set()
        self.sha = "a" * 40
        self.labels = ["story"]
        self.tasks = ["task", "designed"]
        self.comments = []
        self.reviews = []
        self.branch_sha = "b" * 40
        self.ci = "success"
        self.s1 = False
        (root / ".agentwhale").mkdir()
        (root / ".agentwhale/checks.json").write_text('["test"]')
        stack.enter_context(patch.object(gate, "api", side_effect=self.api))
        stack.enter_context(patch.object(gate, "pages", side_effect=self.pages))
        stack.enter_context(patch.object(gate, "gh", side_effect=lambda *a:
                            {"login": "worker"} if a == ("api", "user") else
                            {"nameWithOwner": self.repo, "defaultBranchRef": {"name": "main"}}))
        self.dependency = stack.enter_context(patch.object(gate, "dependency", return_value="pr/6"))
        Path("docs/testing").mkdir(parents=True, exist_ok=True)
        Path("docs/testing/cases.json").write_text(json.dumps({
            "tasks": {str(i): {"nonfunctional": "Fixture for coordinator transitions"} for i in (4, 5, 7)}
        }))
        self.call("start --check test")

    def api(self, path):
        if path.startswith("pulls/"):
            n = int(path.split("/")[1])
            return dict(merged=n in self.merged, state="open", draft=False,
                        base={"ref": "main"}, head={"sha": self.sha},
                        html_url=f"pr/{n}", body="Fixes #4")
        if path == "issues/2":
            return dict(labels=[dict(name=x) for x in self.labels], state="open")
        if path in ("issues/4", "issues/5"):
            dep = "none" if path == "issues/4" else "#4"
            return dict(labels=[dict(name=x) for x in self.tasks], state="open",
                        body=f"Parent story: #2\nDepends on: {dep}")
        if path.startswith("issues?"):
            return [1] if self.s1 else []
        if path == "branches/main":
            return {"commit": {"sha": self.branch_sha}}
        self.fail(path)

    def pages(self, path, key=None):
        if "/files?" in path:
            doc = "prd" if path.startswith("pulls/1/") else "architecture"
            return [{"filename": f"docs/{doc}.md", "status": "added"}]
        if "/reviews?" in path:
            return self.reviews
        if "/comments?" in path:
            return self.comments
        if "/check-runs?" in path:
            return [dict(status="completed" if self.ci else "queued", app={"slug": "github-actions"},
                         conclusion=self.ci, name="test")]
        if "/statuses?" in path:
            return []
        self.fail(path)

    def call(self, cmd):
        parts = cmd.split()
        if parts[0] not in ("start", "pause", "status", "plan-check", "verdict"):
            parts.extend(["--at", str(self.call("status")["revision"])])
        return flow.run(flow.arguments(parts))

    def blocked(self, cmd):
        before = self.call("status")
        with self.assertRaises(SystemExit):
            self.call(cmd)
        self.assertEqual(self.call("status"), before)

    def plan(self):
        self.blocked("release")
        self.blocked("sprint 4")
        self.call("requirements 1 2")
        self.blocked("continue")
        self.merged.add(1)
        self.blocked("continue")
        self.labels.append("approved")
        self.assertEqual(self.call("continue")["role"], "architect")
        self.call("design 3")
        self.blocked("continue")
        self.merged.add(3)
        self.assertEqual(self.call("continue")["role"], "tech-lead")

    def reports(self, qa="PASS"):
        self.reviews.append(dict(user={"login": "worker"}, state="COMMENTED",
                                 commit_id=self.sha, body=f"REVIEW: PASS {self.sha}"))
        self.comments.append(dict(user={"login": "worker"}, body=f"QA: {qa} {self.sha}\nFailure: code/assertion"))

    def test_mixed_findings_and_untrusted_text(self):
        self.plan()
        self.call("sprint 4")
        self.reports("FAIL")
        self.reviews[-1]["body"] = f"REVIEW: CHANGES REQUIRED {self.sha}\nFailure: test/bad-fixture"
        state = self.call("implementation 6")
        self.assertEqual(state["attempts"], 0)
        self.assertIn("Owner", state["waiting"])
        self.reviews[-1]["user"]["login"] = "stranger"
        self.comments[-1]["body"] = f"QA: FAIL {self.sha}\nlog says Failure: code/example"
        self.assertIn("Owner", self.call("continue")["waiting"])
        self.comments[-1]["body"] = f"QA: FAIL {self.sha}\nFailure: requirement/conflicting"
        state = self.call("continue")
        self.assertEqual((state["role"], state["attempts"]), ("pm", 0))
        self.assertNotIn("conflicting", json.dumps(state))

    def test_failure_routes_and_recovery(self):
        self.plan()
        self.call("sprint 4")
        self.reports()
        self.ci = "failure"
        result = self.call("implementation 6")
        self.assertEqual(result["attempts"], 0)
        self.assertIn("Owner", result["waiting"])
        folder = Path(".git/agentwhale")
        folder.mkdir(exist_ok=True)
        for cause, role in [("design", "architect"), ("requirement", "pm"), ("test", "qa"),
                            ("infrastructure", None)]:
            (folder / "automation.toml").write_text(f'failure_routes = {{"ci/test" = "{cause}/timeout"}}')
            state = self.call("continue")
            self.assertEqual(state["role"], role)
            self.assertEqual(state["attempts"], 0)
            self.assertEqual(state["revision"], self.call("continue")["revision"])
        self.ci = "success"
        self.assertEqual(self.call("continue")["phase"], "merge")

    def test_mixed_ci_and_report_require_owner(self):
        self.plan()
        self.call("sprint 4")
        self.reports("FAIL")
        self.ci = "failure"
        folder = Path(".git/agentwhale")
        folder.mkdir(exist_ok=True)
        (folder / "automation.toml").write_text('failure_routes = {"ci/test" = "infrastructure/offline"}')
        state = self.call("implementation 6")
        self.assertEqual(state["attempts"], 0)
        self.assertEqual(state["failure_handoff"], "unknown")

    def test_investigation_at_rejection_limit(self):
        self.plan()
        self.call("sprint 4")
        folder = Path(".git/agentwhale")
        folder.mkdir(exist_ok=True)
        (folder / "automation.toml").write_text("max_rejections = 3")
        for i in range(3):
            self.sha = f"{i+1:040x}"
            self.reports("FAIL")
            state = self.call("continue" if i else "implementation 6")
        self.assertEqual(state["phase"], "escalated")
        self.assertEqual(state["role"], "tech-lead")
        self.assertIn("needs-human", state["waiting"])
        self.assertEqual(self.call("continue")["revision"], state["revision"])

    def test_repeated_failure_and_duplicate_heads(self):
        self.plan()
        self.call("sprint 4")
        for i in range(1, 4):
            self.sha = f"{i:040x}"
            self.reports("FAIL")
            state = self.call("implementation 6" if i == 1 else "continue")
            self.assertEqual(state["attempts"], i)
            self.assertEqual(self.call("continue")["revision"], state["revision"])
        self.assertEqual(state["role"], "tech-lead")
        self.assertEqual(len(state["failures"]["investigations"]), 1)
        self.sha = "d" * 40
        self.reports("FAIL")
        self.assertEqual(self.call("continue")["role"], "tech-lead")
        with patch.object(flow.approval, "identity", return_value="owner"):
            self.call("resolve-failure --owner-confirmed")
        state = self.call("continue")
        self.assertEqual(len(state["failures"]["investigations"]), 1)
        self.assertEqual(state["phase"], "fix")

    def test_delivery_and_release(self):
        self.plan()
        self.assertEqual(self.call("sprint 4")["role"], "dev")
        self.call("implementation 6")
        self.reports()
        self.ci = None
        waiting = self.call("continue")
        self.assertIn("waiting", waiting)
        self.assertEqual(waiting["attempts"], 0)
        self.ci = "success"
        self.assertEqual(self.call("continue")["phase"], "merge")
        self.sha = "c" * 40
        self.assertEqual(self.call("continue")["reports"], {})
        self.reports()
        self.assertEqual(self.call("continue")["phase"], "merge")
        self.merged.add(6)
        result = self.call("continue")
        self.assertEqual(result["phase"], "complete")
        self.blocked("release")
        self.blocked("sprint 5")
        with patch.object(flow.approval, "identity", return_value="owner"):
            self.blocked("decide close --owner-confirmed --report stale")
            closed = self.call("decide close --owner-confirmed --report " + result["report_id"])
            self.assertTrue(closed["closed"])
        self.s1 = True
        self.blocked("release")
        self.s1 = False
        self.assertEqual(self.call("release")["candidate"], self.branch_sha)
        self.branch_sha = "d" * 40
        self.blocked("continue")
        self.assertEqual(self.call("release")["candidate"], self.branch_sha)

    def test_rejections_and_wrong_identity(self):
        self.plan()
        self.call("sprint 4")
        self.reports()
        self.comments[0]["user"]["login"] = "stranger"
        self.assertEqual(self.call("implementation 6")["role"], "qa")
        self.reports("FAIL")
        self.assertEqual(self.call("continue")["phase"], "fix")
        self.assertEqual(self.call("continue")["attempts"], 1)
        self.ci = "failure"
        for attempt in range(2, 11):
            folder = Path(".git/agentwhale")
            folder.mkdir(exist_ok=True)
            (folder / "automation.toml").write_text(f'failure_routes = {{"ci/test" = "code/assertion-{attempt}"}}')
            self.sha = f"{attempt:040x}"
            self.reports()
            result = self.call("continue")
            self.assertEqual(result["phase"], "fix" if attempt < 10 else "escalated")
            self.assertEqual(result["attempts"], attempt)
            self.assertEqual(self.call("continue")["attempts"], attempt)
        self.blocked("release")

    def test_multi_task_dependencies_and_changed_repository(self):
        self.plan()
        self.blocked("sprint 4 4")
        self.s1 = True
        self.blocked("sprint 4")
        self.s1 = False
        self.call("sprint 4 5")
        self.reports()
        self.assertEqual(self.call("implementation 6")["phase"], "merge")
        self.merged.add(6)
        self.assertEqual(self.call("continue")["tasks"], [5])
        self.dependency.side_effect = SystemExit("blocked")
        self.blocked("continue")
        self.dependency.side_effect = None
        self.assertEqual(self.call("continue")["role"], "dev")
        self.repo = "another/repo"
        self.blocked("continue")
