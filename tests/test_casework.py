"""Exercise coordinator checkpoints against synthetic tasks, PRs and evidence."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import test_coordinate as fixture
from core.scripts import automation, casework as qa, coordinate as flow


class CaseWorkflow(unittest.TestCase):
    api = fixture.WorkflowTests.api
    pages = fixture.WorkflowTests.pages
    call = fixture.WorkflowTests.call
    blocked = fixture.WorkflowTests.blocked
    reports = fixture.WorkflowTests.reports

    def setUp(self):
        fixture.WorkflowTests.setUp(self)
        fixture.WorkflowTests.plan(self)
        self.folder = Path(".git").resolve()
        self.device = dict(device="physical", auth="live", database="local")
        self.case = dict(id="LOGIN", task=4, story=2, criterion="sign in", expected="home",
                         preconditions="signed out", steps=["sign in"], environment=self.device)
        self.data = dict(criteria=["sign in"], cases=[self.case],
                         tasks={"4": {"criteria": ["sign in"]}, "5": {"nonfunctional": "format docs"}})
        self.doc = qa.PLAN.parent / "functional/LOGIN.md"
        self.doc.parent.mkdir()
        self.doc.write_text("# Login")
        self.save()

    def save(self):
        qa.PLAN.write_text(json.dumps(self.data))

    def start(self, release=False):
        if release:
            self.case.update(gate="release", deferrable=True)
            self.save()
        item = self.call("sprint 4")["qa_plan"]["4"]["checks"][0]
        self.row = dict(id="LOGIN", sha=self.sha, definition=item["definition"], method="manual",
                        environment=self.device, status="passed", actual="home", evidence="run-7")
        self.reports()

    def test_plan_gaps(self):
        qa.PLAN.unlink()
        self.blocked("sprint 4")
        self.data["cases"] = []
        self.save()
        self.blocked("sprint 4")
        self.data["cases"] = [self.case, self.case]
        self.save()
        self.blocked("sprint 4")
        self.data["cases"].pop()
        self.save()
        self.doc.unlink()
        self.blocked("sprint 4")
        self.doc.write_text("edited")
        self.start()
        self.case["expected"] = "dashboard"
        self.save()
        self.blocked("implementation 6")
        self.assertEqual(self.doc.read_text(), "edited")

    def test_latest_matching_result_only(self):
        self.start()
        self.assertIn("waiting", self.call("implementation 6"))
        for changes, expected in [
            (dict(sha="b"*40), "stale"), (dict(environment=dict(self.device, auth="mock")), "wrong environment"),
            (dict(status="Not Executed", owner="qa", action="run", target="next", reason="device"), "not executed"),
            (dict(status="Skipped", owner="qa", action="run", target="next", reason="device"), "skipped"),
        ]:
            qa.record(self.folder, dict(self.row, **changes))
            state = self.call("continue")
            self.assertEqual(state["verification"]["cases"][0]["outcome"]["status"], expected)
            self.assertEqual((state["phase"], state["attempts"]), ("verification", 0))
        qa.record(self.folder, self.row)
        self.assertEqual(self.call("continue")["phase"], "merge")
        self.assertEqual(len(qa.history(self.folder)), 5)
        qa.record(self.folder, dict(self.row, status="failed"))
        self.assertNotEqual(self.call("continue")["phase"], "merge")

    def test_failed_and_incomplete_records(self):
        self.start()
        for changes in (dict(status="blocked"), dict(actual=""), dict(method="unknown")):
            with self.assertRaises(SystemExit):
                qa.record(self.folder, dict(self.row, **changes))
        qa.record(self.folder, dict(self.row, actual="token=sample someone@example.test", extra="secret"))
        text = json.dumps(qa.history(self.folder))
        for word in ("sample", "someone", "extra"):
            self.assertNotIn(word, text)

    def finish(self):
        self.start(release=True)
        self.deferred = dict(self.row, status="blocked", owner="qa", action="rerun", target="Sprint 2",
                             reason="offline", prerequisites="phone", consequence="login unverified",
                             mitigation="hold release", follow_up="#77")
        qa.record(self.folder, self.deferred)
        result = self.call("implementation 6")
        self.assertEqual(result["phase"], "merge")
        self.assertEqual(result["verification"]["functional"], "incomplete")
        self.merged.add(6)
        state = self.call("continue")
        self.risk = state["sprint_report"]["outstanding"][0]
        self.cmd = "decide accept-risks --owner-confirmed --note wait --report " + state["report_id"]
        return state

    def test_no_silent_waiver_and_carry(self):
        state = self.finish()
        self.blocked("decide close --owner-confirmed --report " + state["report_id"])
        self.blocked(self.cmd)
        cmd = self.cmd + " --risk " + self.risk["key"]
        with patch.object(flow.approval, "identity", side_effect=ValueError("unauthorized")):
            with self.assertRaises(ValueError):
                self.call(cmd)
        with patch.object(flow.approval, "identity", return_value="owner"):
            closed = self.call(cmd)
        self.assertEqual(closed["planning_preview"], [self.risk])
        self.blocked(cmd)
        self.blocked("release")
        active = self.call("sprint 5")
        self.assertEqual(active["active_qa"], [self.risk])
        self.assertEqual(active["tasks"], [5])
        qa.record(self.folder, dict(self.row, sha=self.branch_sha))
        self.assertFalse(flow.sprint_report(active)["outstanding"])
        self.case["expected"] = "changed"
        self.save()
        self.assertEqual(flow.sprint_report(active)["outstanding"][0]["status"], "stale")

    def test_stale_approval(self):
        self.finish()
        qa.record(self.folder, self.row)
        self.blocked(self.cmd + " --risk " + self.risk["key"])
        self.assertEqual(self.call("continue")["sprint_report"]["outstanding"], [])

    def test_publication(self):
        self.start()
        job = dict(role="qa", pr=6, sha=self.sha, issues=[4])
        with patch.object(automation, "post") as post:
            with self.assertRaises(ValueError):
                automation.publish(None, job, "PASS\nOK", lambda: None)
            post.assert_not_called()

    def test_repeated_deferral_deduplicates_and_preserves_origin(self):
        self.finish()
        with patch.object(flow.approval, "identity", return_value="owner"):
            closed = self.call(self.cmd + " --risk " + self.risk["key"])
        self.assertEqual(self.call("plan-check 5")["carry"], closed["carry"])
        s = self.call("sprint 5")
        qa.record(self.folder, dict(self.deferred, sha=self.branch_sha, target="Sprint 3"))
        for _ in range(2):
            outstanding = flow.sprint_report(s)["outstanding"]
            self.assertEqual(len(outstanding), 1)
            self.assertEqual(outstanding[0]["source_sprint"], 1)
            self.assertEqual(outstanding[0]["target"], "Sprint 3")
            self.assertEqual(outstanding[0]["follow_up"], "#77")

    def test_release_requires_candidate_and_explicit_scope_change(self):
        self.finish()
        with patch.object(flow.approval, "identity", return_value="owner"):
            self.call(self.cmd + " --risk " + self.risk["key"])
            self.blocked("release")
            closed = self.call("retire-case " + self.risk["key"] + " --owner-confirmed --note removed")
            self.assertEqual(closed["decisions"][-1]["removed"], self.risk)
            self.assertEqual(closed["carry"], [])

    def test_nonwaivable_and_rework(self):
        self.start()
        qa.record(self.folder, self.row)
        self.call("implementation 6")
        self.merged.add(6)
        self.call("continue")
        qa.record(self.folder, dict(self.row, status="failed"))
        state = self.call("continue")
        risk = state["sprint_report"]["outstanding"][0]
        self.assertFalse(risk["waivable"])
        opts = " --owner-confirmed --note revise --report " + state["report_id"]
        self.blocked("decide accept-risks --risk " + risk["key"] + opts)
        with patch.object(flow.approval, "identity", return_value="owner"):
            self.assertEqual(self.call("decide rework 5" + opts)["tasks"], [5])

    def test_verdict_replan_and_stale_definition(self):
        self.start()
        qa.record(self.folder, self.row)
        command = "verdict 4 " + self.sha
        self.assertEqual(self.call(command)["verdict"], "PASS")
        self.doc.write_text("revised login steps")
        self.blocked(command)
        with patch.object(flow.approval, "identity", return_value="owner"):
            self.call("replan --owner-confirmed")
        self.assertEqual(self.call(command)["verdict"], "BLOCKED")

    def test_gaps_in_secondary_task_fail_before_dispatch(self):
        self.data["tasks"]["5"] = {"criteria":["other"]}
        self.data["criteria"].append("other")
        self.save()
        self.blocked("sprint 4 5")
        self.assertEqual(self.call("status")["phase"], "planning")

    def test_release_candidate_rechecks_even_after_a_pass(self):
        self.start(release=True)
        qa.record(self.folder, self.row)
        self.call("implementation 6")
        self.merged.add(6)
        state = self.call("continue")
        with patch.object(flow.approval, "identity", return_value="owner"):
            self.call("decide close --owner-confirmed --report " + state["report_id"])
        self.blocked("release")
        qa.record(self.folder, dict(self.row, sha=self.branch_sha))
        self.assertEqual(self.call("release")["candidate"], self.branch_sha)
        qa.record(self.folder, dict(self.row, sha=self.branch_sha, status="failed"))
        self.blocked("continue")

    def test_migrate_rejected_pr_and_import_prior_release_check_once(self):
        self.data["tasks"]["4"] = {"nonfunctional": "fixture"}
        self.data["tasks"]["5"] = {"criteria": ["sign in"]}
        self.case.update(task=5, gate="release", deferrable=True)
        self.data["prior_checks"] = [dict(task=5, story=2, id="LOGIN", source_sprint=1,
            reason="not run", owner="QA", action="test", target="review", prerequisites="device",
            mitigation="hold", consequence="unknown", follow_up="#8")]
        self.save()
        self.call("sprint 4")
        self.reports("FAIL")
        s = self.call("implementation 6")
        s.update(sprint=2, done=[5])
        args = flow.arguments(["replan", "--owner-confirmed", "--import-carry", "--at", str(s["revision"])])
        with patch.object(flow.approval, "identity", return_value="owner"):
            flow.advance(s, args)
            flow.advance(s, args)
        self.assertEqual((s["phase"], s["reports"]["qa"], s["attempts"]), ("fix", "FAIL", 1))
        self.assertEqual(len(s["active_qa"]), 1)
        self.assertFalse(s["active_qa"][0]["waivable"])

    def test_blocked_plan_can_be_inspected_without_authorizing_work(self):
        self.tasks.append("blocked")
        self.assertIn("4", self.call("plan-check 4")["proposed"])
        self.blocked("sprint 4")
        self.tasks.remove("blocked")
        self.start()
        self.tasks.append("blocked")
        with patch.object(flow.approval, "identity", return_value="owner"):
            state = self.call("replan --owner-confirmed")
        self.assertEqual(state["tasks"], [4])
        self.blocked("continue")
        self.blocked("implementation 6")
        self.blocked("verdict 4 " + self.sha)
