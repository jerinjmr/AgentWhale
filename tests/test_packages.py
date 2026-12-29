"""Test what directory reviewers receive, away from the source tree."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest
from zipfile import ZipFile

from tools import package


class PackageTests(unittest.TestCase):
    def test_switch_clients_in_one_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            local = repo / ".agentwhale"
            files = {}
            for host in ("cursor", "codex", "copilot", "claude-code"):
                skill = "init" if host == "claude-code" else "agentwhale-init"
                script = package.ROOT / "plugins" / host / "skills" / skill / "scripts/agentwhale.py"
                platform = "claude" if host == "claude-code" else host
                subprocess.run([sys.executable, script, "init", platform, "--check", "test",
                                "--check", "package"], cwd=repo, capture_output=True, check=True)
                if not files:
                    (local / "project.md").write_text("project decisions")
                    files = {p: p.read_bytes() for p in local.iterdir()}
                self.assertEqual({p: p.read_bytes() for p in local.iterdir()}, files)
            self.assertEqual(json.loads((local / "checks.json").read_bytes()), ["test", "package"])
            self.assertEqual(len(list((repo / ".codex/agents").glob("*.toml"))), 3)
            self.assertEqual((repo / ".gitignore").read_text().splitlines().count(".worktrees/"), 1)

    def test_delivery(self):
        package.build()
        dist = package.ROOT / "dist"
        sums = (dist / "SHA256SUMS").read_bytes()
        package.build()
        self.assertEqual(sums, (dist / "SHA256SUMS").read_bytes())
        self.assertEqual(len(sums.splitlines()), 4)
        for line in sums.decode().splitlines():
            digest, name = line.split()
            archive = dist / name
            self.assertEqual(digest, hashlib.sha256(archive.read_bytes()).hexdigest())
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                plugin = Path(tmp) / "installed plugin"
                with ZipFile(archive) as z:
                    for entry in z.namelist():
                        self.assertTrue((plugin / entry).resolve().is_relative_to(plugin.resolve()))
                    z.extractall(plugin)
                host, = [key for key in package.CLIENTS if name.startswith(f"agentwhale-{key}-")]
                self.check_metadata(plugin, host, name)
                self.check_setup(plugin, host)

    def check_metadata(self, plugin, host, filename):
        meta = json.loads((plugin / package.MANIFESTS[host]).read_bytes())
        self.assertTrue(filename.endswith(f"-{meta['version']}.zip"))
        for doc in package.POLICIES:
            self.assertEqual((plugin / doc).read_bytes(), package.content(package.ROOT / doc))
        if host == "claude-code":
            roles = {p.stem for p in (plugin / "agents").glob("*.md")}
            assets = {meta["icon"]: 512}
        elif host in ("copilot", "cursor"):
            suffix = ".agent.md" if host == "copilot" else ".md"
            roles = {p.name.removesuffix(suffix) for p in (plugin / "agents").glob("*.md")}
            assets = {meta["logo"] if host == "cursor" else "assets/logo.png": 512}
        else:
            skills = {p.parent.name for p in (plugin / "skills").glob("*/SKILL.md")}
            roles = skills - {"agentwhale-init", "agentwhale"}
            self.assertTrue((plugin / meta["onboardingSkill"]).is_file())
            self.assertTrue(meta["requires_local_executor"])
            ui = meta["interface"]
            assets = {ui["logo"]: 512, ui["composerIcon"]: 128}
        self.assertEqual(roles, set(package.ROLES))
        entry = "coordinate" if host == "claude-code" else "agentwhale"
        folder = plugin / "skills" / entry
        skill = (folder / "SKILL.md").read_text(encoding="utf8")
        self.assertIn("name: " + entry, skill)
        self.assertNotIn("{{", skill)
        for verb in ("start", "status", "pause", "continue", "sprint", "release"):
            self.assertIn(f"**{verb}**", skill)
        for name in ("coordinate.py", "rules.py", "TEAM.md", "gate.py", "client.txt", "automation.py", "automation.toml", "executor.py", "budget.py"):
            self.assertTrue((folder / "scripts" / name).is_file())
        for role in roles:
            if host == "codex":
                path = plugin / "skills" / role / "SKILL.md"
            else:
                suffix = ".agent.md" if host == "copilot" else ".md"
                path = plugin / "agents" / (role + suffix)
            header, body = path.read_bytes().decode().split("---\n")[1:3]
            self.assertTrue(header.startswith(f"name: {role}\n"))
            self.assertTrue(json.loads(header.splitlines()[1].removeprefix("description: ")))
            self.assertIn(".agentwhale/TEAM.md", body)
            self.assertNotIn("{{", body)
            if role == "tech-lead":
                self.assertIn("If delegation is unavailable", body)
                self.assertEqual("agentwhale:dev" in body, host == "claude-code")
            if host == "codex" and role in package.WORKERS:
                config = tomllib.loads((plugin / "agents" / f"{role}.toml").read_text())
                self.assertEqual(config["developer_instructions"], body.strip())
        for path, size in assets.items():
            image = (plugin / path).read_bytes()
            self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", image[16:24]), (size, size))

    def check_setup(self, plugin, host):
        repo = plugin.parent / "sample project"
        repo.mkdir()
        subprocess.run(["git", "init", "-q"], check=True, cwd=repo)
        skill = "init" if host == "claude-code" else "agentwhale-init"
        setup = plugin / "skills" / skill / "scripts/agentwhale.py"

        def run(*args, check=True):
            return subprocess.run([sys.executable, *args], cwd=repo, check=check,
                                  capture_output=True, text=True)

        platform = "claude" if host == "claude-code" else host
        skill_doc = (setup.parents[1] / "SKILL.md").read_bytes().decode()
        self.assertIn(f"init {platform} --check test", skill_doc)
        self.assertNotIn("{{", skill_doc)
        init = [setup, "init", platform, "--check"]
        self.assertNotEqual(run(*init, " ", check=False).returncode, 0)
        (repo / ".gitignore").write_text("local.env")
        run(*init, "unit tests")
        local = repo / ".agentwhale"
        project = local / "project.md"
        project.write_text("owner edits")
        ignore = (repo / ".gitignore").read_text()
        run(*init, "different")
        self.assertEqual(project.read_text(), "owner edits")
        self.assertEqual(json.loads((local / "checks.json").read_bytes()), ["unit tests"])
        self.assertEqual((repo / ".gitignore").read_text(), ignore)
        self.assertIn("local.env", ignore.splitlines())
        self.assertIn(".worktrees/", ignore.splitlines())
        workers = {p.stem for p in (repo / ".codex/agents").glob("*.toml")}
        self.assertEqual(workers, set(package.WORKERS) if host == "codex" else set())
        for script in ("agentwhale.py", "budget.py", "gate.py"):
            self.assertFalse((local / script).exists())
        self.assertFalse((local / "TEAM.md").exists())
        runtime = plugin / "skills" / ("coordinate" if host == "claude-code" else "agentwhale") / "scripts"
        resolved = json.loads(run(runtime / "coordinate.py", "rules").stdout)
        self.assertEqual(resolved["sources"], ["plugin"])
        self.assertIn("Owner decisions", resolved["text"])
        self.assertEqual(json.loads(run(runtime / "rules.py").stdout), resolved)
        run(runtime / "gate.py", "--help")
        run(runtime / "budget.py", "--help")
        if host == "codex":
            for worker in workers:
                profile = (repo / ".codex/agents" / (worker + ".toml")).read_text()
                self.assertIn("installed AgentWhale " + worker + " skill", profile)
                self.assertNotIn("TEAM.md", profile)
        (local / "overrides.md").write_text("Only work on the billing module.")
        saved = {f.name: f.read_bytes() for f in local.iterdir()}
        rules = json.loads(run(runtime / "coordinate.py", "rules").stdout)
        self.assertIn("billing module", rules["text"])
        self.assertEqual(saved, {f.name: f.read_bytes() for f in local.iterdir()})
        ignore_file = repo / ".gitignore"
        ignore_file.unlink()
        ignore_file.hardlink_to(project)
        result = run(*init, "test", check=False)
        self.assertIn("Unsafe target", result.stderr)
        self.assertEqual(project.read_text(), "owner edits")
