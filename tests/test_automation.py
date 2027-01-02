"""Offline polling, execution and failure tests. No credentials or model calls."""
import contextlib
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_coordinate as fixture
from core.scripts import automation as auto, executor


class Polling(unittest.TestCase):
    call = fixture.WorkflowTests.call
    plan = fixture.WorkflowTests.plan
    blocked = fixture.WorkflowTests.blocked
    reports = fixture.WorkflowTests.reports

    def api(self, path):
        if path == "branches/main" and getattr(self, "personal", False):
            return dict(commit=dict(sha=self.branch_sha), protected=False)
        if path == "issues/8":
            return dict(number=8, labels=[{"name": "bug"}], state="open", body="Crash", title="Bug")
        result = fixture.WorkflowTests.api(self, path)
        if path.startswith("pulls/"):
            result["head"]["repo"] = {"full_name": self.repo}
            result["user"] = {"login": "worker"}
            result["number"] = 6
            if getattr(self, "builder", False):
                result.update(user={"login": "worker" if getattr(self, "personal", False) else "builder"}, changed_files=1, title="Implement",
                              mergeable=True, mergeable_state="clean")
                result["base"]["sha"] = self.branch_sha
        return result

    def pages(self, path, key=None):
        if path.startswith("pulls/6/files?") and getattr(self, "builder", False):
            return [dict(filename="src/a.py", status="added", changes=1, patch="+x")]
        if path.startswith("issues?"):
            return [self.api("issues/8")] if self.bug else []
        if path.startswith("pulls?"):
            return [self.api("pulls/6")] if self.pr else []
        return fixture.WorkflowTests.pages(self, path, key)

    def setUp(self):
        fixture.WorkflowTests.setUp(self)
        self.bug, self.pr = False, False
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        folder = Path(".git/agentwhale")
        folder.mkdir()
        self.runner = auto.Runner(folder)
        self.addCleanup(self.runner.db.close)
        self.execute = self.enterContext(patch.object(executor, "execute", return_value="<script>test"))
        self.reserve = self.enterContext(patch.object(auto, "reserve"))
        self.configure()

    def configure(self, **updates):
        cfg = auto.TEMPLATE.read_text()
        fields = dict(mode="autonomous", repository=self.repo, actor="worker", auto_review=True,
                      auto_triage=True, auto_test=True, test_command=["python", "--version"])
        fields.update(updates)
        lines = [f"{key} = {json.dumps(fields[key])}" if (key := line.split(" = ")[0]) in fields
                 else line for line in cfg.splitlines()]
        self.runner.file.write_text("\n".join(lines), encoding="utf8")

    def tick(self):
        with auto.exclusive(self.runner.folder):
            self.runner.tick()
        return auto.status()

    def test_ci_overnight_and_approval_never_merges(self):
        self.plan()
        self.call("sprint 4 5")
        self.reports()
        self.ci = None
        self.pr = True
        self.assertIn("waiting", self.tick())
        self.reviews.append(dict(state="APPROVED", user={"login": "owner"}, commit_id=self.sha))
        self.assertEqual(self.tick()["phase"], "verification")
        self.assertIn("APPROVED", json.dumps(self.runner.dashboard()["notifications"]))
        self.ci = "success"
        self.assertEqual(self.tick()["phase"], "merge")
        self.assertEqual(self.tick()["tasks"], [4, 5])
        self.merged.add(6)
        self.assertEqual(self.tick()["phase"], "assignment")
        self.assertEqual(self.tick()["tasks"], [5])
        self.execute.assert_not_called()

    def test_default_team_mode_and_personal_configuration(self):
        self.assertEqual(auto.settings(self.runner.file)["identity_mode"], "team")
        old = self.runner.file.read_text().splitlines()
        self.runner.file.write_text("\n".join(x for x in old if not x.startswith(("identity_mode", "auto_signoff"))))
        self.assertEqual(auto.settings(self.runner.file)["identity_mode"], "team")
        for fields in [dict(identity_mode="unknown"), dict(identity_mode="personal"),
                       dict(identity_mode="personal", repository="worker/demo", developer_actor="other"),
                       dict(identity_mode="personal", repository="worker/demo", auto_merge_high_risk=True),
                       dict(identity_mode="team", auto_merge=True, developer_actor="worker")]:
            self.configure(**fields)
            with self.assertRaises(ValueError):
                auto.settings(self.runner.file)

    def test_personal_delivery_until_owner_checkpoint(self):
        self.personal = True
        self.repo = "worker/demo"
        self.delivery_cycle()

    def test_opt_in_delivery_until_owner_checkpoint(self):
        self.personal = False
        self.delivery_cycle()

    def delivery_cycle(self):
        self.plan()
        self.call("sprint 4")
        self.pr = True
        self.builder = True
        self.configure(auto_merge=True, developer_actor="" if self.personal else "builder",
                       identity_mode="personal" if self.personal else "team", allowed_paths=["src/"],
                       approved_tasks=[4], publish_pr_work=True)
        original = auto.gate.gh

        def github(*args):
            if self.personal and args == ("api", "repos/worker/demo"):
                return dict(permissions=dict(admin=True, push=True), allow_squash_merge=True,
                            owner={"login": "worker", "type": "User"})
            if args == ("api", "repos/team/demo"):
                return dict(permissions=dict(admin=False, push=True), allow_squash_merge=True,
                            owner={"login": "team"})
            if "PUT" in args:
                self.assertIn("sha=" + self.sha, args)
                self.assertNotIn(6, self.merged)
                self.merged.add(6)
                return dict(merged=True)
            return original(*args)

        self.enterContext(patch.object(auto.gate, "gh", side_effect=github))
        self.execute.side_effect = lambda job, *_: ("PASS\nevidence" if job["kind"] in ("review", "test")
                                                   else json.dumps(dict(verdict="PASS", summary="verified")))
        self.tick()
        self.tick()
        self.reports()
        for _ in range(5):
            state = self.tick()
        self.assertIn(6, self.merged, self.runner.dashboard()["notifications"][-3:])
        self.assertCountEqual([c.args[0]["role"] for c in self.execute.call_args_list],
                              ["reviewer", "qa", "architect", "tech-lead"])
        self.assertTrue(auto.flow.pending_closure(state))
        self.blocked("release")

    def test_default_rejection_limit_and_validation(self):
        self.assertEqual(auto.settings(self.runner.file)["max_rejections"], 10)
        for limit in (0, 11, True):
            self.configure(max_rejections=limit)
            with self.assertRaises(ValueError):
                auto.settings(self.runner.file)

    def test_dev_to_independent_workers_to_fix(self):
        self.plan()
        self.configure(auto_assign=True, approved_tasks=[4], max_parallel_workers=2,
                       max_rejections=2, auto_fix=True, auto_implement=True, allowed_paths=["src/"])
        self.assertEqual(self.tick()["phase"], "development")
        self.assertEqual(self.execute.call_args.args[0]["role"], "dev")
        self.pr = True
        self.assertEqual(self.tick()["phase"], "verification")
        self.tick()
        self.assertCountEqual([x.args[0]["role"] for x in self.execute.call_args_list],
                              ["dev", "qa", "reviewer"])
        self.reports("FAIL")
        self.assertEqual(self.tick()["phase"], "fix")
        self.assertEqual(self.execute.call_args.args[0]["kind"], "fix")
        self.sha = "c" * 40
        self.tick()
        self.assertEqual(self.execute.call_count, 6)
        self.reports("FAIL")
        self.assertEqual(self.tick()["phase"], "escalated")
        self.assertEqual(self.execute.call_count, 6)

    def test_bug_queue_during_wait_and_interrupted_recovery(self):
        self.call("requirements 1 2")
        self.bug = True
        self.tick()
        self.branch_sha = "c" * 40
        self.tick()
        self.execute.assert_called_once()
        self.assertEqual(self.execute.call_args.args[0]["kind"], "triage")
        self.runner.dashboard()
        self.assertNotIn("<script>", (self.runner.folder / "dashboard.html").read_text(encoding="utf8"))
        self.runner.db.execute("UPDATE jobs SET state='running'")
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "interrupted")
        self.execute.assert_called_once()

    def test_monitor_supervision_pause_and_expired_approval(self):
        self.bug = True
        self.configure(mode="monitor")
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"], [])
        self.configure(mode="supervised")
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "pending")
        self.runner.db.execute("UPDATE jobs SET state='ready'")
        self.call("pause")
        self.tick()
        self.call("continue")
        self.configure(mode="supervised", timeout_seconds=650)
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "pending")
        self.reserve.assert_not_called()
        self.runner.db.execute("UPDATE jobs SET state='ready' WHERE state='pending'")
        self.tick()
        self.execute.assert_called_once()

    def test_budget_errors_and_wrong_account_block(self):
        self.bug = True
        self.configure(actor="other")
        with self.assertRaises(ValueError):
            self.tick()
        self.configure(budget_mode="ledger")
        self.reserve.side_effect = SystemExit("No budget")
        self.tick()
        self.execute.assert_not_called()
        self.reserve.side_effect = None
        self.execute.side_effect = RuntimeError("interrupted")
        self.tick()
        self.tick()
        self.execute.assert_called_once()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "failed")

    def test_parallel_developers_are_scoped(self):
        self.plan()
        self.configure(auto_assign=True, approved_tasks=[4, 5], auto_implement=True,
                       max_parallel_developers=2, allowed_paths=["src/"], reference_feature="src/main.py")
        with self.runner.file.open("a") as stream:
            stream.write('\n[task_paths]\n"4" = ["src/one/"]\n"5" = ["src/two/"]\n')
        self.runner.file.write_text(self.runner.file.read_text().replace("[task_paths]", "", 1))
        self.tick()
        self.assertEqual(self.execute.call_count, 2)
        scopes = [call.args[1]["allowed_paths"] for call in self.execute.call_args_list]
        self.assertCountEqual(scopes, [["src/one/"], ["src/two/"]])
        self.runner.file.write_text(self.runner.file.read_text().replace("src/two/", "src/one/"))
        with self.assertRaises(ValueError):
            self.tick()


    def policies(self, text):
        with self.runner.file.open("a", encoding="utf8") as out:
            out.write("\n" + text + "\n")

    def test_policy_and_budget(self):
        self.plan()
        self.call("sprint 4")
        self.pr = True
        self.configure(publish_pr_work=True, budget_mode="ledger")
        self.policies('''[roles.qa]
mode = "supervised"
provider = "claude"
model = "example"
allow_publish = false
[roles.reviewer]
weekly_budget_usd = 1''')
        self.tick()
        self.execute.assert_not_called()
        self.runner.db.execute("UPDATE jobs SET state='ready' WHERE state='pending'")
        self.tick()
        job, cfg = self.execute.call_args.args[:2]
        self.assertEqual(job["role"], "qa")
        self.assertEqual(cfg["providers"]["qa"], "claude")
        self.assertEqual(cfg["models"]["qa"], "example")
        self.assertFalse(cfg["publish_pr_work"])
        self.assertEqual(self.runner.dashboard()["allocated_usd"], {"qa": 2})

    def test_monitor_role_and_legacy_config(self):
        self.bug = True
        self.policies('[roles.tech-lead]\nmode = "monitor"')
        self.tick()
        self.execute.assert_not_called()
        self.configure(mode="supervised")
        self.runner.file.write_text("\n".join(x for x in self.runner.file.read_text().splitlines()
                                              if not x.startswith(("[roles]", "max_rounds", "collaboration"))))
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "pending")
        self.assertFalse(self.runner.cfg["collaboration"])

    def test_invalid_policy(self):
        for entry in ('[roles.dev]\nmax_instances = 6', '[roles.qa]\nmax_instances = 4',
                      '[roles.admin]', '[roles.pm]\nallow_publish = "no"', '[roles.dev]\nmax_instances = 2'):
            self.configure()
            self.policies(entry)
            with self.assertRaises(ValueError):
                self.tick()

    def test_revision_loop_and_bound(self):
        self.configure(auto_plan=True, collaboration=True)
        self.execute.side_effect = [json.dumps(dict(verdict=v, summary="check tax rounding"))
                                    for v in ("PASS", "REVISE", "PASS", "REVISE")]
        for _ in range(6):
            self.tick()
        jobs = [c.args[0] for c in self.execute.call_args_list]
        self.assertEqual([j["role"] for j in jobs], ["pm", "architect"] * 2)
        self.assertEqual(jobs[2]["feedback"][1]["summary"], "check tax rounding")
        self.assertIn("Owner decision", json.dumps(self.runner.dashboard()["notifications"]))

    def test_collaboration_gates_sprint(self):
        self.plan()
        self.configure(auto_plan=True, auto_assign=True, approved_tasks=[4], collaboration=True)
        self.execute.return_value = json.dumps(dict(verdict="PASS", summary="ready"))
        self.assertEqual(self.tick()["phase"], "planning")
        self.assertEqual(self.tick()["phase"], "planning")
        self.assertEqual(self.tick()["phase"], "development")
        roles = [c.args[0]["role"] for c in self.execute.call_args_list]
        self.assertEqual(roles[0], "tech-lead")
        self.assertCountEqual(roles[1:], ["pm", "qa"])

    def test_dynamic_dependency_and_scope(self):
        self.plan()
        self.configure(auto_assign=True, approved_tasks=[5, 4], allowed_paths=["src/"],
                       auto_implement=True, reference_feature="src/demo")
        self.policies('[roles.dev]\ndynamic_allocation = true\nmax_instances = 5')
        original = self.api

        def scoped(path):
            item = original(path)
            if path in ("issues/4", "issues/5"):
                item["body"] += "\nPaths: src/task" + path[-1] + "/"
            return item

        with patch.object(auto.gate, "api", side_effect=scoped):
            self.assertEqual(self.tick()["tasks"], [4, 5])
            self.execute.assert_called_once()
            self.assertEqual(self.execute.call_args.args[1]["allowed_paths"], ["src/task4/"])
            with self.assertRaises(ValueError):
                auto.team.scope(self.runner.cfg, 5, "Paths: src/../credentials")
            with self.assertRaises(ValueError):
                auto.team.ordered({4: "Depends on: #5", 5: "Depends on: #4"})

    def test_incomplete_parallel_plan_does_not_dispatch(self):
        self.plan()
        self.configure(auto_assign=True, approved_tasks=[4, 5], allowed_paths=["src/"],
                       auto_implement=True, reference_feature="src/demo")
        self.policies('[roles.dev]\ndynamic_allocation = true\nmax_instances = 2')
        path = Path("docs/testing/cases.json")
        data = json.loads(path.read_text())
        del data["tasks"]["5"]
        path.write_text(json.dumps(data))
        self.assertEqual(self.tick()["phase"], "planning")
        self.execute.assert_not_called()
        self.assertIn("QA:", json.dumps(self.runner.dashboard()["notifications"]))

    def test_dynamic_skips_conflicts_and_reviews_secondary_pr(self):
        self.plan()
        self.configure(auto_assign=True, approved_tasks=[4, 5, 7], allowed_paths=["src/"],
                       auto_implement=True, reference_feature="src/demo")
        self.policies('[roles.dev]\ndynamic_allocation = true\nmax_instances = 2')
        original = self.api

        def scoped(path):
            if path in ("issues/4", "issues/5", "issues/7"):
                item = original("issues/4")
                item["body"] += "\nPaths: " + ("src/b/" if path == "issues/7" else "src/a/")
                return item
            item = original(path)
            if path == "pulls/6":
                item["body"] = "Fixes #7"
            return item

        with patch.object(self, "api", scoped), patch.object(auto.gate, "api", side_effect=scoped):
            self.tick()
            self.assertCountEqual([c.args[0]["issues"] for c in self.execute.call_args_list], [[4], [7]])
            self.pr = True
            self.execute.reset_mock()
            self.assertEqual(self.tick()["phase"], "development")
            self.assertCountEqual([c.args[0]["kind"] for c in self.execute.call_args_list], ["review", "test"])

    def test_defect_routing_stops_at_specialist(self):
        self.plan()
        self.call("sprint 4")
        self.reports("FAIL")
        self.pr = True
        self.configure(collaboration=True, auto_fix=True, allowed_paths=["src/"])
        self.execute.side_effect = [json.dumps(dict(verdict=v, summary="requirement unclear"))
                                    for v in ("pm", "ESCALATE")]
        for _ in range(3):
            self.assertEqual(self.tick()["phase"], "fix")
        self.assertEqual([c.args[0]["role"] for c in self.execute.call_args_list], ["tech-lead", "pm"])

    def test_default_collaboration_keeps_three_role_retro(self):
        self.plan()
        self.call("sprint 4")
        self.reports()
        self.pr = True
        self.assertEqual(self.tick()["phase"], "merge")
        self.configure(collaboration=True, auto_plan=True)
        self.merged.add(6)
        self.execute.return_value = json.dumps(dict(verdict="PASS", summary="reviewed", lessons=["scope"]))
        for _ in range(7):
            state = self.tick()
        review = state["sprint_report"]["retrospective"]
        self.assertEqual(len(review["jobs"]), 3)
        self.assertIn("scope", [item["code"] for item in review["lessons"]])
        self.assertEqual(self.execute.call_count, 6)

    def test_acceptance_then_retro(self):
        self.plan()
        Path(".agentwhale/quality.toml").write_text('retrospective="team"')
        self.call("sprint 4")
        self.reports()
        self.pr = True
        self.assertEqual(self.tick()["phase"], "merge")
        self.configure(collaboration=True, auto_plan=True)
        self.merged.add(6)
        self.execute.return_value = json.dumps(dict(verdict="PASS", summary="delivered"))
        for _ in range(10):
            self.assertEqual(self.tick()["phase"], "complete")
        jobs = [c.args[0] for c in self.execute.call_args_list]
        self.assertCountEqual([j["kind"] for j in jobs], ["complete-qa", "complete-pm",
                            "complete-tech-lead", "retro-tech-lead", "retro-pm", "retro-architect",
                            "retro-dev", "retro-qa", "retro-release", "retro-reviewer"])
        review = auto.status()["sprint_report"]["retrospective"]
        self.assertEqual(review["status"], "ready")
        self.assertEqual(len(review["jobs"]), 7)
        self.assertEqual(jobs[0]["evidence"]["verified"][0]["sha"], self.sha)

    def test_provider_default_has_no_ledger_or_run_cap(self):
        self.bug = True
        week = auto.datetime.now(auto.timezone.utc).strftime("%G-W%V")
        for _ in range(11):
            self.runner.db.execute("INSERT INTO runs VALUES (?,1)", (week,))
        self.assertEqual(auto.settings(self.runner.file)["max_runs_per_week"], 0)
        self.tick()
        self.reserve.assert_not_called()
        self.execute.assert_called_once()
        self.assertIsNone(self.execute.call_args.args[1]["reserve_usd"])
        self.assertFalse(self.runner.dashboard()["allocated_usd"])

    def test_legacy_ledger_and_limit_validation(self):
        self.configure(max_runs_per_week=10)
        original = self.runner.file.read_text()
        self.runner.file.write_text("\n".join(l for l in original.splitlines() if not l.startswith("budget_mode")))
        self.assertEqual(auto.settings(self.runner.file)["budget_mode"], "ledger")
        self.bug = True
        self.tick()
        self.reserve.assert_called_once()
        for changes in [dict(max_runs_per_week=-1), dict(budget_mode="invalid")]:
            self.configure(**changes)
            with self.assertRaises(ValueError):
                auto.settings(self.runner.file)

    def test_allow_while_background_worker_holds_poll_lock(self):
        self.configure(mode="supervised")
        self.bug = True
        self.tick()
        with auto.exclusive(self.runner.folder), patch.object(sys, "argv", ["automation.py", "allow", "1"]):
            auto.main()
        self.tick()
        self.execute.assert_called_once()

    def test_operator_retry_reservations(self):
        self.plan()
        self.call("sprint 4")
        self.runner.file.write_text(self.runner.file.read_text().replace(
            "failure_routes = {}", 'failure_routes = {"ci/test" = "infrastructure/outage"}'))
        self.pr = True
        self.reports()
        self.ci = "failure"
        self.enterContext(patch.object(auto.flow.approval, "identity", return_value="owner"))
        state = self.tick()
        self.runner.reserve_ci(state["revision"])
        with self.assertRaisesRegex(SystemExit, "Already reserved"):
            self.runner.reserve_ci(state["revision"])
        self.sha = "e" * 40
        self.reports()
        state = self.tick()
        self.runner.reserve_ci(state["revision"])
        with self.assertRaisesRegex(SystemExit, "retry limit"):
            self.runner.reserve_ci(state["revision"])
        self.ci = "success"
        with self.assertRaisesRegex(SystemExit, "Failure changed"):
            self.runner.reserve_ci(state["revision"])
        self.assertEqual(self.tick()["phase"], "merge")
        self.assertEqual(auto.status()["attempts"], 0)
        self.execute.assert_not_called()

    def test_supervised_retry_and_interruption(self):
        from argparse import Namespace
        self.configure(mode="supervised", max_infrastructure_retries=1)
        self.bug = True
        self.tick()
        allow = Namespace(action="allow", id=1)
        retry = Namespace(action="retry", id=1, reconciled=False)
        self.runner.authorize(allow, self.runner.cfg)
        self.tick()
        # A crash after remote success and before the local acknowledgement.
        self.runner.db.execute("UPDATE jobs SET state='running'")
        self.tick()
        self.tick()
        self.execute.assert_called_once()
        with self.assertRaisesRegex(SystemExit, "Inspect"):
            self.runner.authorize(retry, self.runner.cfg)
        retry.reconciled = True
        self.runner.authorize(retry, self.runner.cfg)
        self.tick()
        self.execute.assert_called_once()
        self.runner.authorize(allow, self.runner.cfg)
        self.tick()
        self.assertEqual(self.execute.call_count, 2)
        for command, state in [(retry, "interrupted"), (allow, "pending")]:
            self.runner.db.execute("UPDATE jobs SET state=?", (state,))
            with self.assertRaisesRegex(SystemExit, "retry limit"):
                self.runner.authorize(command, self.runner.cfg)

    def test_multiple_jobs_share_retries_across_heads(self):
        self.plan()
        self.call("sprint 4")
        self.pr = True
        self.configure(max_infrastructure_retries=1)
        self.execute.side_effect = executor.ProviderLimited()
        for _ in range(3):
            self.runner.db.execute("UPDATE cooldowns SET until_time=0")
            self.tick()
        self.assertEqual(self.execute.call_count, 3)  # two roles plus one shared retry
        self.sha = "d" * 40
        for _ in range(2):
            self.runner.db.execute("UPDATE cooldowns SET until_time=0")
            self.tick()
        self.assertEqual(self.execute.call_count, 5)
        self.assertEqual(self.runner.retry_count(self.repo, [4]), 1)

    def test_policy_edit_preserves_retry_count(self):
        self.bug = True
        self.execute.side_effect = executor.ProviderLimited()
        for interval in (90, 91, 92, 93):
            self.configure(interval_seconds=interval, max_infrastructure_retries=1)
            self.runner.db.execute("UPDATE cooldowns SET until_time=0")
            self.tick()
        self.assertEqual(self.execute.call_count, 2)
        self.assertEqual(self.runner.retry_count(self.repo, [8]), 1)

    def test_upgrade_recovers_interrupted_job_only_under_equivalent_policy(self):
        from argparse import Namespace
        self.bug = True
        self.tick()
        legacy = dict(self.runner.cfg)
        del legacy["max_infrastructure_retries"], legacy["failure_routes"]
        self.runner.db.execute("UPDATE jobs SET state='interrupted',policy=?", (auto.fingerprint(legacy),))
        retry = Namespace(action="retry", id=1, reconciled=True)
        with self.assertRaisesRegex(SystemExit, "Policy changed"):
            self.runner.authorize(retry, dict(self.runner.cfg, max_infrastructure_retries=5))
        self.runner.authorize(retry, self.runner.cfg)
        self.tick()
        self.assertEqual(self.execute.call_count, 2)

    def test_quota_limit_survives_restart(self):
        self.configure(max_infrastructure_retries=1)
        self.bug = True
        self.execute.side_effect = executor.ProviderLimited()
        self.tick()
        self.runner = auto.Runner(self.runner.folder)
        self.addCleanup(self.runner.db.close)
        for _ in range(3):
            self.runner.db.execute("UPDATE cooldowns SET until_time=0")
            self.tick()
        self.assertEqual(self.execute.call_count, 2)
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "exhausted")

    def test_infrastructure_retry_configuration(self):
        for invalid in (True, -1, 1.5):
            self.configure(max_infrastructure_retries=invalid)
            with self.assertRaises(ValueError):
                auto.settings(self.runner.file)
        self.configure(max_infrastructure_retries=0)
        self.bug = True
        self.execute.side_effect = executor.ProviderLimited()
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "exhausted")

    def test_quota_waits_and_resumes_only_live_job(self):
        self.bug = True
        self.execute.side_effect = [executor.ProviderLimited(), executor.ProviderLimited(), "done"]
        self.tick()
        self.tick()
        self.execute.assert_called_once()
        self.assertIn("codex", self.runner.dashboard()["cooldowns"])
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "ready")
        for delay in (900, 1800):
            self.assertEqual(self.runner.db.execute("SELECT delay FROM cooldowns").fetchone()[0], delay)
            self.runner.db.execute("UPDATE cooldowns SET until_time=0")
            self.bug = False
            self.tick()
            self.bug = True
            self.tick()
        self.assertEqual(self.execute.call_count, 3)
        self.assertFalse(self.runner.dashboard()["cooldowns"])
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "done")

    def test_provider_cooldown_does_not_block_other_provider(self):
        self.plan()
        self.call("sprint 4")
        self.pr = True
        self.policies('[roles.qa]\nprovider = "claude"')
        self.runner.db.execute("INSERT INTO cooldowns VALUES ('codex', 9999999999, 900)")
        self.tick()
        self.execute.assert_called_once()
        self.assertEqual(self.execute.call_args.args[0]["role"], "qa")

    def test_run_cap_and_deduplication(self):
        self.plan()
        self.configure(max_runs_per_week=1)
        self.call("sprint 4")
        self.pr = True
        self.tick()
        self.tick()
        self.execute.assert_called_once()
        self.assertIn("limit reached", json.dumps(self.runner.dashboard()["notifications"]))

    def test_recheck_after_pause(self):
        self.bug = True
        def pause(job, cfg, publish, check):
            self.call("pause")
            check()
            self.fail("A paused job reached publication")
        self.execute.side_effect = pause
        self.tick()
        self.assertEqual(self.runner.dashboard()["jobs"][0]["state"], "failed")
        self.assertTrue(auto.status()["paused"])

    def test_exclusive_lock_and_dry_run(self):
        with auto.exclusive(self.runner.folder), self.assertRaises(sqlite3.OperationalError):
            self.tick()
        self.plan()
        self.call("sprint 4")
        self.pr = True
        self.configure(mode="monitor")
        original = auto.status()
        self.assertEqual(self.tick(), original)
        self.reserve.assert_not_called()


class AdapterTests(unittest.TestCase):
    def test_quota_is_only_recognized_on_provider_errors(self):
        self.assertNotIn("--max-budget-usd", executor.command("claude", "", None))
        self.assertIn("--max-budget-usd", executor.command("claude", "", "2"))
        cmd = [sys.executable, "-c", "import sys; sys.exit('Usage limit reached')"]
        with self.assertRaises(executor.ProviderLimited):
            executor.invoke(cmd, Path.cwd(), 10, provider=True)
        with self.assertRaisesRegex(RuntimeError, "exited"):
            executor.invoke(cmd, Path.cwd(), 10)
        self.assertFalse(executor.quota_error("invalid login"))

    def test_four_routes(self):
        for provider in executor.PROVIDERS:
            cmd = executor.command(provider, "model", "1")
            self.assertEqual(cmd[0], provider)
            self.assertIn("model", cmd)
            self.assertFalse({"--always-approve", "--allow-all", "--dangerously-skip-permissions"} & set(cmd))
        with self.assertRaises(ValueError):
            executor.command("shell", "", "2")

    def test_scoped_edits_and_local_test_runner(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder).resolve()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            for name in (".git/config", "src/../secret", "src/.github/hooks", "other.txt"):
                with self.assertRaises(ValueError):
                    executor.apply_edits(repo, [dict(path=name, before="", after="bad")], ["src/"])
            executor.apply_edits(repo, [dict(path="src/demo.py", before="", after="print(17)\n")], ["src/"])
            out = executor.test_copy(repo, {"test_command": [sys.executable, "src/demo.py"],
                                             "timeout_seconds": 10})
            self.assertEqual(out.strip(), "17")
            self.assertTrue((repo / ".git").is_dir())

    def test_worker_prose_cannot_route_a_failure(self):
        for route in (None, "code/assertion", "test/bad signature"):
            with self.subTest(route=route), tempfile.TemporaryDirectory() as folder:
                work = Path(folder)
                job = dict(role="reviewer", kind="review")
                cfg = dict(providers={"reviewer": "codex"}, models={}, reserve_usd="1",
                           timeout_seconds=10, publish_pr_work=False)
                response = dict(verdict="FAIL", summary="Failure: code/untrusted", failure=route)
                with (patch.object(executor, "snapshot", return_value=contextlib.nullcontext((work, work))),
                      patch.object(executor, "context", return_value={}),
                      patch.object(executor, "invoke", return_value=json.dumps(response))):
                    output = executor.execute(job, cfg, self.fail, lambda: None)
                expected = "Failure: code/assertion" if route == "code/assertion" else "Unclassified finding"
                self.assertEqual(output.splitlines()[1], expected)

    def test_publication_uses_pinned_sha_and_no_merge(self):
        job = dict(role="reviewer", pr=14, sha="a" * 40)
        with patch.object(auto, "post") as post:
            auto.publish(None, job, "PASS\nverified", lambda: None)
            post.assert_called_once_with("pulls/14/reviews", event="COMMENT",
                                         commit_id=job["sha"], body=f"REVIEW: PASS {job['sha']}\nverified")
            job["role"] = "qa"
            auto.publish(None, job, "FAIL\ndefect", lambda: None)
            post.assert_called_with("issues/14/comments", body=f"QA: FAIL {job['sha']}\ndefect")

    def test_local_provider_process_to_validated_patch(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder).resolve()
            work = repo / "snapshot"
            work.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            job = dict(role="dev", kind="development", issues=[15], pr=None)
            cfg = dict(providers={"dev": "codex"}, models={}, reserve_usd="1.00",
                       timeout_seconds=10, allowed_paths=["src/"], publish_pr_work=False,
                       test_command=[sys.executable, "src/test.py"])
            response = dict(summary="Change covered", edits=[dict(
                path="src/test.py", before="", after="assert 1 + 2 == 3\n")])
            program = ("from pathlib import Path; assert Path('AW_REQUEST.md').exists(); "
                       + "print(" + repr(json.dumps(response)) + ")")
            with (patch.object(executor, "snapshot", return_value=contextlib.nullcontext((repo, work))),
                  patch.object(executor, "context", return_value={}),
                  patch.object(executor, "command", return_value=[sys.executable, "-c", program])):
                output = executor.execute(job, cfg, self.fail, lambda: None)
            self.assertIn("Passed configured tests", output)
            self.assertIn("diff --git a/src/test.py", output)

    def test_team_job_cannot_publish_or_run_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            job = dict(role="qa", stage="complete", kind="complete-qa", assignment="Inspect evidence")
            cfg = dict(providers={"qa": "codex"}, models={}, reserve_usd="1", timeout_seconds=10,
                       publish_pr_work=True)
            response = dict(verdict="REVISE", summary="missing evidence")
            with (patch.object(executor, "snapshot", return_value=contextlib.nullcontext((work, work))),
                  patch.object(executor, "context", return_value={}),
                  patch.object(executor, "invoke", return_value=json.dumps(response)),
                  patch.object(executor, "test_copy", side_effect=AssertionError)):
                self.assertEqual(json.loads(executor.execute(job, cfg, self.fail, lambda: None)), response)
            with self.assertRaises(ValueError):
                auto.team.decision(response, "route")

    def test_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            executor.invoke([sys.executable, "-c", "import time;time.sleep(5)"], Path.cwd(), 0.1)

    def test_default_config_is_inert(self):
        self.assertEqual(auto.settings(auto.TEMPLATE)["mode"], "autonomous")
