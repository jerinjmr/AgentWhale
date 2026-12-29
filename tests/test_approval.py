"""Exercise GitHub planning decisions with the real coordinator and simulated GitHub responses."""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_coordinate as fixture
from core.scripts import coordinate as flow
from core.templates import gate


class OwnerApproval(unittest.TestCase):
    call = fixture.WorkflowTests.call

    def setUp(self):
        fixture.WorkflowTests.setUp(self)
        self.labels += ["spec-review", "custom"]
        self.owner = "team"
        self.body = "Initial scope"
        self.clean = True
        self.admin = True
        self.files = 1
        self.writes = []
        self.fail_label = False
        self.review = ""
        gate.gh.side_effect = self.gh
        self.call("requirements 1 2")

    def api(self, path):
        result = fixture.WorkflowTests.api(self, path)
        if path.startswith("pulls/"):
            result["head"]["repo"] = {"full_name": self.repo}
            result["base"]["sha"] = self.branch_sha
            result.update(title="Plan", body="Planning", changed_files=self.files,
                          mergeable_state="clean" if self.clean else "blocked")
        if path == "issues/2":
            result.update(number=2, body=self.body, title="Story", updated_at="today")
        return result

    def pages(self, path, key=None):
        return fixture.WorkflowTests.pages(self, path, key)

    def gh(self, *args):
        if args[0] == "repo":
            return dict(nameWithOwner=self.repo, defaultBranchRef={"name": "main"})
        if args[0] == "pr":
            return dict(reviewDecision=self.review, closingIssuesReferences=[])
        if args == ("api", "user"):
            return dict(login=self.owner)
        if args == ("api", "repos/team/demo"):
            return dict(full_name=self.repo, default_branch="main", permissions={"admin": self.admin},
                        owner=dict(type="User", login="team"))
        self.assertEqual(args[:2], ("api", "--method"))
        self.writes.append(args[2:])
        if args[2] == "PUT":
            self.assertIn(f"sha={self.sha}", args)
            self.merged.add(int(args[3].split("/")[-2]))
            return {"merged": True, "sha": "c" * 40}
        if self.fail_label:
            raise RuntimeError("limited")
        if args[2] == "POST":
            self.assertIn("labels[]=approved", args)
            self.labels.append("approved")
        else:
            self.assertTrue(args[3].endswith("/labels/spec-review"))
            self.labels.remove("spec-review")
        return []

    def approve(self, token):
        return self.call("approve --owner-confirmed --token " + token)

    def history(self):
        return flow.run(flow.arguments(["approvals"]))

    def test_preview_merge_labels_and_continue(self):
        preview = self.call("preview")
        self.assertEqual(preview["replace_spec_review_with_approved"], [2])
        self.assertFalse(self.writes)
        self.approve(preview["token"])
        self.assertEqual(self.labels, ["story", "custom", "approved"])
        self.assertEqual(self.history()[0]["action"], "completed")
        self.assertEqual(self.history()[-1]["detail"]["actor"], "team")
        with self.assertRaises(ValueError):
            self.approve(preview["token"])
        self.assertEqual(self.call("continue")["phase"], "architecture")
        self.call("design 3")
        self.approve(self.call("preview")["token"])
        self.assertEqual(self.call("continue")["phase"], "planning")
        self.assertEqual([r[0] for r in self.writes], ["PUT", "POST", "DELETE", "PUT"])
        with self.assertRaises(ValueError):
            self.call("preview")

    def test_changed_plans_block_writes(self):
        for field, new in (("body", "changed"), ("sha", "a0" * 20), ("branch_sha", "0" * 40),
                           ("owner", "another"), ("admin", False), ("ci", "failure"),
                           ("clean", False), ("files", 2), ("review", "CHANGES_REQUESTED"),
                           ("labels", ["story", "spec-review", "blocked"])):
            with self.subTest(field=field):
                preview = self.call("preview")
                old = getattr(self, field)
                setattr(self, field, new)
                with self.assertRaises((ValueError, SystemExit)):
                    self.approve(preview["token"])
                setattr(self, field, old)
                self.assertEqual(self.history()[0]["action"], "stopped")
                self.assertFalse(self.writes)

    def test_unrelated_change_or_unconfirmed_request_is_blocked(self):
        with patch.object(gate, "pages", return_value=[dict(filename="src/main.py", status="added")]):
            with self.assertRaises(ValueError):
                self.call("preview")
        token = self.call("preview")["token"]
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            self.call("approve --token " + token)
        self.assertFalse(self.writes)

    def test_expiry_replacement_pause_and_revision(self):
        old = self.call("preview")
        current = self.call("preview")
        with self.assertRaises(ValueError):
            self.approve(old["token"])
        with patch.object(flow.approval.time, "time", return_value=1), self.assertRaises(ValueError):
            self.approve(current["token"])
        preview = self.call("preview")
        self.call("pause")
        with self.assertRaises(SystemExit):
            flow.run(flow.arguments(["approve", "--at", "2", "--owner-confirmed", "--token", preview["token"]]))
        with self.assertRaises(ValueError):
            self.approve(preview["token"])
        self.assertFalse(self.writes)

    def test_project_policy_changes_invalidate_consent(self):
        token = self.call("preview")["token"]
        Path(".agentwhale/overrides.md").write_text("Use two reviewers")
        with self.assertRaisesRegex(ValueError, "Plan changed"):
            self.approve(token)
        for name, content in (("policy.toml", "chat_approvals = false"), ("TEAM.md", "Owner only")):
            path = Path(".agentwhale") / name
            path.write_text(content)
            with self.assertRaisesRegex(ValueError, "manual approval"):
                self.call("preview")
            path.unlink()
        self.assertFalse(self.writes)

    def test_partial_failure_audited_and_not_replayed(self):
        self.fail_label = True
        token = self.call("preview")["token"]
        with self.assertRaises(RuntimeError):
            self.approve(token)
        self.assertEqual([r["action"] for r in self.history()[:3]], ["stopped", "label requested", "merged"])
        with self.assertRaises(ValueError):
            self.approve(token)
        self.assertEqual([r[0] for r in self.writes], ["PUT", "POST"])
        self.assertEqual(self.call("status")["phase"], "requirements")
