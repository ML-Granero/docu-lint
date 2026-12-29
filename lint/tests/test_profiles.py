"""Check shared browser and CLI profile behavior without a website checkout."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lint
from engine import config


class Profiles(unittest.TestCase):
    def failures(self, profile, text):
        with tempfile.TemporaryDirectory() as root, patch.object(config, "site", return_value={}):
            path = Path(root) / "example.txt"
            path.write_text(text, encoding="utf-8")
            report = lint.run(path, config.load_rules(profile=profile))
            self.assertEqual(profile, report["profile"])
            return {r["id"] for r in report["results"] if r["status"] == "fail"}

    def test_general(self):
        self.assertFalse(self.failures("general", "# One\n\nA short note."))
        self.assertIn("headings", self.failures("general", "# One\n### Three"))

    def test_blog(self):
        self.assertIn("headings", self.failures("blog", "# One"))

    def test_docs(self):
        self.assertIn("assumed-ease", self.failures("docs", "Simply run the command."))
        self.assertFalse(self.failures("docs", "`Simply run`"))

    def test_structure(self):
        for profile, rule, heading in [("readme", "getting-started", "## Usage"),
                                       ("changelog", "release-heading", "## [1.0.0]")]:
            self.assertIn(rule, self.failures(profile, "# Notes"))
            self.assertNotIn(rule, self.failures(profile, heading))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            config.load_rules(profile="unknown")
