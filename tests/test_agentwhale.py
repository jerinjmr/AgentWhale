import contextlib
import io
import json
import sqlite3
import subprocess
import tempfile
import tomllib
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from core.scripts import budget, agentwhale
from core.templates import gate


class Packages(unittest.TestCase):
    def test_roles(self):
        roles = set("pm architect tech-lead dev reviewer qa release".split())
        for folder, pattern in (("plugins/claude-code/agents", "*.md"), ("plugins/codex/skills", "*/SKILL.md")):
            paths = [p for p in Path(folder).glob(pattern) if p.parent.name not in ("agentwhale-init", "agentwhale")]
            self.assertEqual(len(paths), 7)
            for p in paths:
                role = p.parent.name if p.name == "SKILL.md" else p.stem
                text = p.read_text(encoding="utf8")
                self.assertIn("name: " + role + "\n", text)
                self.assertIn(".agentwhale/TEAM.md", text)
                self.assertNotIn("remove --force", text)
            self.assertEqual({p.parent.name if p.name=="SKILL.md" else p.stem for p in paths}, roles)
        for role in ("dev", "reviewer", "qa"):
            worker = tomllib.loads(Path(f"plugins/codex/agents/{role}.toml").read_text(encoding="utf8"))
            self.assertIn(worker["developer_instructions"].strip(),
                          Path(f"plugins/codex/skills/{role}/SKILL.md").read_text(encoding="utf8"))

    def test_manifests(self):
        versions = set()
        for marketplace, manifest in [(".claude-plugin", ".claude-plugin"), (".agents/plugins", ".codex-plugin"),
                                      (".cursor-plugin", ".cursor-plugin"), (".github/plugin", "")]:
            catalog = json.loads(Path(marketplace, "marketplace.json").read_text())
            self.assertEqual(catalog["name"], "jerinjmr")
            entry = catalog["plugins"][0]
            self.assertEqual(entry["name"], "agentwhale")
            source = entry["source"]
            root = source if isinstance(source, str) else source["path"]
            metadata = json.loads(Path(root, manifest, "plugin.json").read_text())
            self.assertEqual(metadata["name"], entry["name"])
            self.assertEqual(metadata["repository"], "https://github.com/jerinjmr/AgentWhale")
            if manifest == ".codex-plugin":
                self.assertEqual(metadata["interface"]["displayName"], "AgentWhale")
            versions.add(metadata["version"])
        self.assertEqual(len(versions), 1)

    def test_init(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp).resolve()
            agentwhale.init(root, "both", ["test"])
            project = root / ".agentwhale/project.md"
            project.write_text("mine")
            agentwhale.init(root, "both", ["other"])
            self.assertEqual(project.read_text(), "mine")
            self.assertEqual((root / ".gitignore").read_text().count(".worktrees/"), 1)
            self.assertEqual(len(list((root / ".codex/agents").glob("*.toml"))), 3)
            self.assertEqual(json.loads((root / ".agentwhale/checks.json").read_text()), ["test"])

    def test_protection(self):
        rules = agentwhale.ruleset(["test"], 42)
        self.assertEqual(rules["bypass_actors"], [])
        self.assertTrue(rules["rules"][2]["parameters"]["require_code_owner_review"])
        self.assertEqual(rules["rules"][3]["parameters"]["required_status_checks"][0]["integration_id"], 42)


class Gates(unittest.TestCase):
    def test_ci(self):
        success = dict(name="test", app={"slug": "github-actions"}, status="completed", conclusion="success")
        checks = [success]
        with patch.object(gate, "pages", side_effect=[checks, [{"context":"x","state":"success"},
                                                               {"context":"x","state":"pending"}]]):
            gate.verify_ci("sha", ["test"])
        for runs, statuses in [([], []), ([dict(success, status="queued")], []),
                               ([dict(success, conclusion="skipped")], []),
                               ([dict(success, app={"slug":"other"})], []),
                               (checks, [{"context":"external","state":"pending"}]),
                               (checks+[dict(success, name="lint", conclusion="failure")], [])]:
            with patch.object(gate, "pages", side_effect=[runs, statuses]), self.assertRaises(SystemExit):
                gate.verify_ci("sha", ["test"])

    def test_dependencies(self):
        pr = dict(merged=True, baseRefName="main", repository={"nameWithOwner":"a/b"}, url="pr")
        for reason, links in [("NOT_PLANNED", [pr]), ("COMPLETED", []),
                              ("COMPLETED", [dict(pr, merged=False)]), ("COMPLETED", [pr])]:
            issue = dict(state="CLOSED", stateReason=reason, closedByPullRequestsReferences={"nodes":links})
            with patch.object(gate, "gh", side_effect=[{"nameWithOwner":"a/b"},
                                                       {"data":{"repository":{"issue":issue}}}]):
                if reason=="COMPLETED" and links==[pr]:
                    self.assertEqual(gate.dependency("1", "main"), "pr")
                else:
                    with self.assertRaises(SystemExit):
                        gate.dependency("1", "main")

    def test_release(self):
        with (
            patch.object(gate, "gh", return_value={"defaultBranchRef":{"name":"main"}}),
            patch.object(Path, "read_text", return_value='["test"]'),
            patch.object(gate, "verify_ci"),
        ):
            for responses in [[[1]], [[], {"commit":{"sha":"a"}}, [], {"commit":{"sha":"b"}}]]:
                with patch.object(gate, "api", side_effect=responses), self.assertRaises(SystemExit):
                    gate.gate("release", None)


class Budget(unittest.TestCase):
    def test_cached_tokens(self):
        record = dict(type="turn.completed", usage=dict(input_tokens=10, cached_input_tokens=6, output_tokens=3))
        self.assertEqual(budget.codex_cost(json.dumps(record), list(map(Decimal, [2,1,4]))), 26)
        with self.assertRaises(ValueError):
            budget.codex_cost("", [])

    def test_shared_cap_and_rollover(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("create table settings(cap); insert into settings values(100);"
                         "create table runs(week,tool,cost,state);")
        budget.reserve(db, "w1", "claude", 75)
        with self.assertRaises(SystemExit):
            budget.reserve(db, "w1", "codex", 26)
        budget.reserve(db, "w2", "codex", 100)

    def test_launch_and_reconciliation(self):
        def launch(*args):
            with patch("sys.argv", ["budget.py", *args]), contextlib.ExitStack() as stack:
                budget.main(stack)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(Path, "home", return_value=Path(tmp)),
            patch.object(subprocess, "run") as run,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            launch("limit", "2")
            run.return_value.stdout = '{"total_cost_usd":0.25,"result":"done"}'
            launch("claude", "1", "review")
            self.assertIn("--max-budget-usd", run.call_args.args[0])
            run.return_value.stdout = '{}'
            with self.assertRaises(KeyError):
                launch("codex", "1.75", "review", "--model", "demo", "--rates", "1", "1", "1")
            with self.assertRaises(SystemExit):
                launch("claude", "0.01", "blocked")
            self.assertEqual(run.call_count, 2)
