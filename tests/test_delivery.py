"""No network, credentials or real merges."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.scripts import delivery, quality, automation as auto
import test_coordinate as workflow


def changes(path="src/menu.py", patch="+title = 'file'"):
    return [dict(status="added", filename=path, patch=patch, changes=1)]


class QualityTests(unittest.TestCase):
    def test_cases_preserve_existing_and_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            c = dict(id="T1", criterion="A", story="#1", steps=["click"], expected="success",
                     priority="P0", preconditions="ready", regression=True, paths=["src/"],
                     automation="test.py", task="#2", pr="#3")
            plan = dict(scope="demo", criteria=["A"], cases=[c])
            quality.design(plan, root)
            self.assertFalse((root / "test-plan.md").exists())
            quality.design(plan, root, True)
            file = root / "functional/T1.md"
            file.write_text("Manual edits")
            self.assertEqual(quality.design(plan, root, True)["functional/T1.md"], "review existing")
            self.assertEqual(file.read_text(), "Manual edits")
            data = dict(sha="head", cases={"T1": "pass"})
            self.assertTrue(quality.trace(plan, data, "head", root)[1])
            (root / "test.py").touch()
            self.assertFalse(quality.trace(plan, data, "head", root)[1])
            self.assertTrue(quality.trace(plan, data, "new", root)[1])
            plan["criteria"].append("B")
            self.assertTrue(quality.trace(plan, data, "head", root)[1])
            plan["cases"].append(dict(c, id="T2", paths=["other/"]))
            self.assertEqual(quality.regression(plan, ["src/app.py"]), ["T1"])
            self.assertEqual(quality.regression(plan, ["shared/file"]), ["T1", "T2"])
            plan["cases"].append(c)
            with self.assertRaises(ValueError):
                quality.design(plan, root)

    def test_thresholds_and_skip(self):
        config = ({"coverage": "required", "unit": "required", "uat": "advisory"}, {"changed": 90})
        data = dict(sha="head", coverage={"changed": 90},
                    unit=dict(status="pass", passed=9, failed=0, skipped=0))
        result = quality.evaluate(data, "head", config)
        self.assertFalse(result["blocked"])
        self.assertEqual(result["warnings"], ["uat"])
        self.assertEqual(len(quality.evaluate(data, "old", config)["blocked"]), 2)
        for value in (89, "unsupported", None):
            data["coverage"]["changed"] = value
            self.assertIn("coverage", quality.evaluate(data, "head", config)["blocked"])
        data["unit"]["skipped"] = 1
        self.assertIn("unit", quality.evaluate(data, "head", config)["blocked"])

    def test_risk(self):
        for name, expected in [("docs/help.md", "low"), ("src/cart.py", "medium"),
                               ("src/auth.py", "high"), (".github/workflows/test.yml", "critical")]:
            self.assertEqual(delivery.risk(changes(name), 1)[0], expected)
        self.assertEqual(delivery.risk(changes(patch="+DROP TABLE accounts"), 1)[0], "critical")
        renamed = changes("docs/a.md")
        renamed[0].update(status="renamed", previous_filename=".agentwhale/quality.toml")
        self.assertEqual(delivery.risk(renamed, 1)[0], "critical")
        for files in ([], changes(patch=""), changes(patch="+x\n+y")):
            with self.assertRaises(ValueError):
                delivery.risk(files, 1)


class Gates(unittest.TestCase):
    setUp = workflow.WorkflowTests.setUp
    api = workflow.WorkflowTests.api
    pages = workflow.WorkflowTests.pages
    call = workflow.WorkflowTests.call
    blocked = workflow.WorkflowTests.blocked
    plan = workflow.WorkflowTests.plan
    reports = workflow.WorkflowTests.reports

    def test_required_artifact_and_closure(self):
        self.plan()
        Path(".agentwhale/quality.toml").write_text('[checks]\nunit="required"')
        self.call("sprint 4")
        self.reports()
        self.assertIn("waiting", self.call("implementation 6"))
        path = Path(".git/agentwhale/evidence")
        path.mkdir(parents=True)
        (path / (self.sha + ".json")).write_text(json.dumps(dict(
            sha=self.sha, unit=dict(status="pass", passed=10, failed=0, skipped=0))))
        self.assertEqual(self.call("continue")["phase"], "merge")
        self.merged.add(6)
        result = self.call("continue")
        self.assertEqual(result["sprint_report"]["completed"], [4])
        with patch.object(auto.flow.approval, "identity", return_value="owner"):
            cmd = "decide accept-risks --owner-confirmed --report " + result["report_id"]
            self.blocked(cmd)
            result = self.call(cmd + " --note device-pending")
            self.assertEqual(result["decisions"][-1]["owner"], "owner")
            self.assertEqual(self.call("sprint 5")["planned"], [5])

    def test_regression_before_and_after_merge(self):
        self.plan()
        self.call("sprint 4")
        self.reports()
        policy = Path(".agentwhale/quality.toml")
        policy.write_text('regression_jobs=["missing"]')
        self.assertIn("waiting", self.call("implementation 6"))
        policy.write_text('regression_jobs=["test"]')
        self.assertEqual(self.call("continue")["phase"], "merge")
        self.merged.add(6)
        with patch.object(auto.gate, "api", side_effect=lambda path: dict(
                self.api(path), merge_commit_sha=self.branch_sha) if path == "pulls/6" else self.api(path)):
            self.ci = "failure"
            self.blocked("continue")
            self.ci = "success"
            report = self.call("continue")["sprint_report"]
            self.assertEqual(report["evidence"][0]["merge_commit"], self.branch_sha)
            self.assertIsNone(report["test_executions"]["uat"]["passed"])

    def test_mixed_sprint_report(self):
        data = dict(sha=self.sha, unit=dict(status="pass", passed=4, failed=0, skipped=0),
                    functional=dict(status="fail", passed=0, failed=1, skipped=1, kind="mocked"),
                    risks=["No device tests"])
        checks = quality.evaluate(data, self.sha, ({"uat": "advisory"}, {}))
        result = quality.report(dict(sprint=1, tasks=[], verified=[dict(task=4, quality=checks)]))
        self.assertEqual(result["test_executions"]["unit"]["passed"], 4)
        self.assertEqual(result["test_executions"]["functional"]["failed"], 1)
        self.assertEqual(result["evidence"][0]["quality"]["warnings"], ["uat"])
        self.assertEqual(result["risks"], data["risks"])

    def test_rework(self):
        self.plan()
        self.call("sprint 4")
        self.reports()
        self.call("implementation 6")
        self.merged.add(6)
        result = self.call("continue")
        with patch.object(auto.flow.approval, "identity", return_value="owner"):
            result = self.call("decide rework 5 --owner-confirmed --note missing --report " + result["report_id"])
        self.assertEqual(result["phase"], "assignment")
        self.assertEqual(result["planned"], [4, 5])


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(mode="autonomous", actor="worker", developer_actor="author", approved_tasks=[4],
                        repository="team/demo", allowed_paths=["src/"], task_paths={},
                        auto_merge=True, auto_merge_high_risk=False,
                        roles={r: dict(mode="autonomous") for r in ("architect", "tech-lead", "qa", "reviewer")})
        self.s = dict(sha="abc", tasks=[4], pr=6)
        self.repo = dict(owner=dict(login="team"), permissions=dict(admin=False, push=True), allow_squash_merge=True)
        self.pr = dict(title="task", body="Fixes #4", user=dict(login="author"), base=dict(sha="base"),
                       head=dict(sha="abc", repo=dict(full_name="team/demo")), mergeable=True,
                       mergeable_state="clean", draft=False, merged=False, changed_files=1)
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.runner = auto.Runner(Path(self.temp))
        self.addCleanup(self.runner.db.close)
        self.runner.cfg = self.cfg
        self.runner.branch = "main"
        self.runner.notify = lambda *args: None
        self.runner.enqueue = lambda *a: dict(state="done", policy="cfg", result="PASS\nevidence", id=a[0])
        self.runner.ask = lambda *a: dict(role=a[2], job=a[2], verdict="PASS")
        self.enterContext(patch.object(auto.flow, "pull", return_value=self.pr))
        self.enterContext(patch.object(auto.flow, "evidence", return_value=dict(reviewer="PASS", qa="PASS")))
        self.enterContext(patch.object(auto.gate, "gate", return_value="abc"))
        self.enterContext(patch.object(auto.gate, "api", return_value=[]))
        self.pages = self.enterContext(patch.object(auto.gate, "pages", return_value=changes()))
        self.gh = self.enterContext(patch.object(auto.gate, "gh", side_effect=lambda *a:
                                   dict(merged=True) if "PUT" in a else self.repo))

    def attempt(self):
        return delivery.attempt(self.runner, self.s, "cfg", lambda: None)

    def test_once(self):
        self.assertTrue(self.attempt())
        self.assertFalse(self.attempt())
        writes = [c for c in self.gh.call_args_list if "PUT" in c.args]
        self.assertEqual(len(writes), 1)
        self.assertIn("sha=abc", writes[0].args)

    def test_modes_and_opt_in(self):
        self.assertFalse(delivery.roles(self.cfg, "high"))
        self.cfg["auto_merge_high_risk"] = True
        self.assertEqual(delivery.roles(self.cfg, "high"), ("architect", "tech-lead"))
        self.assertFalse(delivery.roles(self.cfg, "critical"))
        self.assertEqual(delivery.roles(self.cfg, "low"), ("architect", "tech-lead"))
        for mode in ("manual", "monitor", "supervised"):
            self.cfg["mode"] = mode
            self.assertFalse(self.attempt())
        self.gh.assert_not_called()

    def personal(self):
        self.cfg.update(identity_mode="personal", repository="worker/demo", developer_actor="")
        self.repo.update(owner=dict(login="worker", type="User"), permissions=dict(admin=True, push=True))
        self.pr["user"]["login"] = "worker"
        self.pr["head"]["repo"]["full_name"] = "worker/demo"
        auto.gate.api.side_effect = lambda path: (dict(protected=False, commit=dict(sha="base"))
                                                 if path == "branches/main" else [])

    def test_personal_owner_can_merge_with_both_reviews(self):
        self.personal()
        self.assertTrue(self.attempt())
        self.assertIn("sha=abc", self.gh.call_args.args)

    def test_personal_protected_unknown_or_changed_base(self):
        self.personal()
        for branch in (dict(protected=True), {}, dict(protected=False, commit=dict(sha="moved"))):
            auto.gate.api.side_effect = lambda path: branch if path == "branches/main" else []
            with self.assertRaises(ValueError):
                self.attempt()
        self.assertFalse(any("PUT" in call.args for call in self.gh.call_args_list))

    def test_personal_rejects_other_author_fork_and_organization(self):
        self.personal()
        self.pr["user"]["login"] = "different"
        with self.assertRaises(ValueError):
            self.attempt()
        self.personal()
        self.pr["head"]["repo"]["full_name"] = "other/demo"
        with self.assertRaises(ValueError):
            self.attempt()
        self.personal()
        self.repo["owner"]["type"] = "Organization"
        with self.assertRaises(ValueError):
            self.attempt()
        self.assertFalse(any("PUT" in call.args for call in self.gh.call_args_list))

    def test_high_risk_gets_both_reviews_and_never_personal_merge(self):
        self.personal()
        self.pages.return_value = changes("src/billing.ts")
        with patch.object(self.runner, "ask", wraps=self.runner.ask) as ask:
            self.assertFalse(self.attempt())
            self.assertCountEqual([c.args[2] for c in ask.call_args_list], ["architect", "tech-lead"])
            self.assertTrue(all(c.args[7] == [] for c in ask.call_args_list))
        self.gh.assert_not_called()

    def test_missing_duplicate_or_reused_job_never_merges(self):
        self.personal()
        for response in (None, "same", "test"):
            self.runner.ask = lambda *a: response and dict(role=a[2], job=response, verdict="PASS")
            self.assertFalse(self.attempt())
        self.gh.assert_not_called()

    def test_signoff_only_and_native_review_blocks(self):
        self.cfg.update(auto_signoff=True, auto_merge=False)
        with patch.object(self.runner, "ask", wraps=self.runner.ask) as ask:
            self.assertFalse(self.attempt())
            self.assertEqual(ask.call_count, 2)
        self.gh.assert_not_called()
        self.cfg["auto_merge"] = True
        self.pages.side_effect = lambda path: ([dict(state="CHANGES_REQUESTED", user=dict(login="human"))]
                                               if "/reviews?" in path else changes())
        with self.assertRaisesRegex(ValueError, "Outstanding"):
            self.attempt()
        self.assertFalse(any("PUT" in call.args for call in self.gh.call_args_list))

    def test_no_author_or_stale_approvals(self):
        self.pr["user"]["login"] = "worker"
        with self.assertRaises(ValueError):
            self.attempt()
        self.pr["user"]["login"] = "author"
        self.pr["head"]["sha"] = "moved"
        with self.assertRaises(ValueError):
            self.attempt()
        self.pr["head"]["sha"] = "abc"
        self.runner.ask = lambda *a: dict(job=4, verdict="REVISE")
        self.assertFalse(self.attempt())
        self.gh.assert_not_called()

    def test_ambiguous_write(self):
        self.gh.side_effect = [self.repo, TimeoutError(), self.repo]
        with self.assertRaises(TimeoutError):
            self.attempt()
        self.assertFalse(self.attempt())
        self.assertEqual(self.gh.call_count, 3)
