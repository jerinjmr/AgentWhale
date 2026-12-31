"""Retrospectives stay in the current project and never publish raw input."""
from contextlib import closing
import json
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

import test_coordinate as workflow
from core.scripts import coordinate as flow, quality, retro, team


class Retrospective(unittest.TestCase):
    setUp = workflow.WorkflowTests.setUp
    api = workflow.WorkflowTests.api
    pages = workflow.WorkflowTests.pages
    plan = workflow.WorkflowTests.plan
    call = workflow.WorkflowTests.call
    blocked = workflow.WorkflowTests.blocked
    reports = workflow.WorkflowTests.reports

    def finish(self):
        self.plan()
        self.call("sprint 4")
        self.reports()
        self.call("implementation 6")
        self.merged.add(6)
        return self.call("continue")

    def close(self, result, blocked=False):
        with patch.object(flow.approval, "identity", return_value="owner"):
            return (self.blocked if blocked else self.call)(
                "decide close --owner-confirmed --report " + result["report_id"])

    def test_owner_only_and_idempotent(self):
        result = self.finish()
        self.assertFalse(retro.FILE.exists())
        self.blocked("decide close --owner-confirmed --report stale")
        self.assertFalse(retro.FILE.exists())
        closed = self.close(result)
        review = closed["decisions"][-1]["retrospective"]
        self.assertEqual(review["mode"], "automatic")
        self.assertEqual(retro.context(), [retro.PRACTICES["evidence"][1]])
        before = retro.FILE.read_bytes()
        retro.record(review)
        self.assertEqual(before, retro.FILE.read_bytes())

    def test_legacy_sprint_requires_explicit_scope(self):
        self.finish()
        with closing(sqlite3.connect(".git/agentwhale-v1.sqlite")) as db, db:
            state = json.loads(db.execute("SELECT data FROM workflow").fetchone()[0])
            for key in ("sprint_report", "sprint_offset", "closed", "planned"):
                state.pop(key)
            db.execute("UPDATE workflow SET data=?", (json.dumps(state),))
        self.blocked("retro 5")
        result = self.call("retro 4")
        self.assertEqual(result["sprint_report"]["completed"], [4])
        self.blocked("retro 4")
        self.blocked("release")
        self.assertTrue(self.close(result)["closed"])

    def test_private_inputs_never_become_lessons(self):
        private = "ExampleCorp Staff Jane jane@example.test https://internal.test"
        report = dict(evidence=[dict(attempts=1, body=private)], defects=[private], risks=[private])
        Path(".agentwhale/quality.toml").write_text('retrospective="team"')
        votes = [dict(role=r, job=i, summary=private, verdict="PASS", lessons=["integration"])
                 for i, r in enumerate(retro.ROLES)]
        for invalid in (votes[:-1], votes[:-1] + [votes[0]],
                        votes[:-1] + [dict(votes[-1], verdict="REVISE")]):
            with self.assertRaises(ValueError):
                retro.review(report, invalid)
        with self.assertRaises(ValueError):
            team.decision(dict(votes[0], lessons=[private]), "retro")
        review = retro.review(report, votes)
        self.assertNotIn(private, json.dumps(review))
        retro.record(review)
        self.assertNotIn(private, retro.FILE.read_text())
        self.assertIn(retro.PRACTICES["integration"][1], retro.context())

    def test_policy_refresh_and_pending_team(self):
        result = self.finish()
        file = Path(".agentwhale/quality.toml")
        file.write_text('retrospective="team"')
        self.close(result, blocked=True)
        result = self.call("continue")
        self.assertEqual(result["sprint_report"]["retrospective"]["status"], "pending")
        self.close(result, blocked=True)
        file.write_text('retrospective="disabled"')
        self.assertTrue(self.close(self.call("continue"))["closed"])
        self.assertFalse(retro.FILE.exists())
        file.write_text('retrospective=true')
        with self.assertRaises(ValueError):
            quality.policy()

    def test_preserve_custom_content_and_refuse_link(self):
        retro.FILE.parent.mkdir(exist_ok=True)
        retro.FILE.write_text("Keep this guidance\n")
        review = retro.review(dict(evidence=[], defects=[], risks=["risk"]))
        retro.record(review)
        self.assertTrue(retro.FILE.read_text().startswith("Keep this guidance\n"))
        self.assertNotIn("Keep this guidance", str(retro.context()))
        Path("linked").hardlink_to(retro.FILE)
        with self.assertRaises(ValueError):
            retro.record(review)
