"""Upgrade behaviour without a checkout migration or network access."""
import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.scripts import executor, rules


class RuntimeRules(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(contextlib.chdir(self.root))
        self.local = self.root / ".agentwhale"
        self.local.mkdir()
        self.team = self.local / "TEAM.md"

    def test_upgrade_keeps_stock_copy_and_uses_new_defaults(self):
        v61 = rules.DEFAULTS.read_text(encoding="utf8").replace(
            "10 by default (local `max_rejections` can lower this)", "2")
        a, b = v61.index("## Owner decisions"), v61.index("## Only the owner")
        v60 = (v61[:a] + v61[b:]).replace(
            "Keep owner credentials separate from workers. Use the owner session for planning approvals.",
            "The owner merges from a separate account.")
        for text, version in ((v60, "0.6.0"), (v61, "0.6.1")):
            data = text.replace("\n", "\r\n").encode()
            self.team.write_bytes(data)
            new = self.root / "installed.md"
            new.write_text("New team defaults")
            with patch.object(rules, "DEFAULTS", new):
                result = rules.resolve()
                self.assertEqual(result["legacy_template"], version)
                self.assertEqual(result["sources"], ["plugin"])
                self.assertTrue(result["chat_approvals"])
                self.assertIn("New team defaults", result["text"])
                self.assertEqual(data, self.team.read_bytes())

    def test_custom_rules_preserved_in_worker_prompt(self):
        self.team.write_text("Require human signoff.")
        extra = self.local / "overrides.md"
        extra.write_text("Use the staging database.")
        result = rules.resolve()
        self.assertIsNone(result["legacy_template"])
        self.assertFalse(result["chat_approvals"])
        cfg = dict(rules_fingerprint=result["fingerprint"])
        job = dict(role="pm", kind="discovery")
        prompt = executor.request(job, cfg, {})
        self.assertIn("Require human signoff.", prompt)
        self.assertIn("Use the staging database.", prompt)
        self.assertIn("Owner decisions", prompt)
        extra.write_text("New scope")
        with self.assertRaisesRegex(ValueError, "rules changed"):
            executor.request(job, cfg, {})

    def test_reject_unsafe_or_invalid_local_configuration(self):
        policy = self.local / "policy.toml"
        for value in ('chat_approvals = "true"', "unknown = 1"):
            policy.write_text(value)
            with self.assertRaises(ValueError):
                rules.resolve()
        policy.write_text("chat_approvals = false")
        self.team.hardlink_to(policy)
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            rules.resolve()
