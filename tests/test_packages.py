"""Test what directory reviewers receive, away from the source tree."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from tools import package


class PackageTests(unittest.TestCase):
    def test_delivery(self):
        package.build()
        dist = package.ROOT / "dist"
        sums = (dist / "SHA256SUMS").read_bytes()
        package.build()
        self.assertEqual(sums, (dist / "SHA256SUMS").read_bytes())
        self.assertEqual(len(sums.splitlines()), 2)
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
                host = "claude" if "claude-code" in name else "codex"
                self.check_metadata(plugin, host, name)
                self.check_setup(plugin, host)

    def check_metadata(self, plugin, host, filename):
        meta = json.loads((plugin / f".{host}-plugin/plugin.json").read_bytes())
        self.assertTrue(filename.endswith(f"-{meta['version']}.zip"))
        for doc in package.POLICIES:
            self.assertEqual((plugin / doc).read_bytes(), package.content(package.ROOT / doc))
        if host == "claude":
            roles = {p.stem for p in (plugin / "agents").glob("*.md")}
            assets = {meta["icon"]: 512}
        else:
            skills = {p.parent.name for p in (plugin / "skills").glob("*/SKILL.md")}
            roles = skills - {"agentwhale-init"}
            self.assertTrue((plugin / meta["onboardingSkill"]).is_file())
            self.assertTrue(meta["requires_local_executor"])
            ui = meta["interface"]
            assets = {ui["logo"]: 512, ui["composerIcon"]: 128}
        self.assertEqual(roles, set(package.ROLES))
        for path, size in assets.items():
            image = (plugin / path).read_bytes()
            self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", image[16:24]), (size, size))

    def check_setup(self, plugin, host):
        repo = plugin.parent / "sample project"
        repo.mkdir()
        subprocess.run(["git", "init", "-q"], check=True, cwd=repo)
        skill = "init" if host == "claude" else "agentwhale-init"
        setup = plugin / "skills" / skill / "scripts/agentwhale.py"

        def run(*args, check=True):
            return subprocess.run([sys.executable, *args], cwd=repo, check=check,
                                  capture_output=True, text=True)

        init = [setup, "init", host, "--check"]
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
            run(local / script, "--help")
        ignore_file = repo / ".gitignore"
        ignore_file.unlink()
        ignore_file.hardlink_to(project)
        result = run(*init, "test", check=False)
        self.assertIn("Unsafe target", result.stderr)
        self.assertEqual(project.read_text(), "owner edits")
