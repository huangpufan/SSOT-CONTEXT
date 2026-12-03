#!/usr/bin/env python3
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("release_notes", Path(__file__).resolve().parents[1] / "tools/release-notes.py")
release_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_notes)


class ReleaseNotesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "skills/ssot-preflight").mkdir(parents=True)
        self.write("VERSION", "5.28\n")
        self.write("skills/ssot-preflight/SKILL.md", '---\nmetadata:\n  protocol_version: "5.28"\n---\n')
        self.write("plugin.json", json.dumps({"version": "5.28.0"}))
        self.write("CHANGELOG.md", "## [5.28] - today\n\n### Changed\n- Current\n\n## [5.27] - yesterday\n- Old\n")

    def write(self, name, content):
        (self.root / name).write_text(content, encoding="utf-8")

    def test_missing_argument_shows_usage(self):
        result = subprocess.run([sys.executable, release_notes.__file__], cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr.strip(), b"usage: release-notes.py OUTPUT")

    def test_extracts_only_current_section(self):
        version, notes = release_notes.extract(self.root)
        self.assertEqual(version, "5.28")
        self.assertIn("- Current", notes)
        self.assertNotIn("Old", notes)

    def test_mismatched_versions_are_rejected(self):
        for name, content in [("VERSION", "5.29"), ("plugin.json", '{"version":"5.28"}'), ("skills/ssot-preflight/SKILL.md", '---\nmetadata:\n  protocol_version: "5.27"\n---\n')]:
            with self.subTest(name=name):
                original = (self.root / name).read_text()
                self.write(name, content)
                with self.assertRaises(ValueError):
                    release_notes.extract(self.root)
                self.write(name, original)

    def test_missing_empty_and_duplicate_sections_are_rejected(self):
        for changelog in ["## [5.27]\n- Old\n", "## [5.28]\n### Changed\n", "## [5.28]\n- One\n## [5.28]\n- Two\n"]:
            with self.subTest(changelog=changelog):
                self.write("CHANGELOG.md", changelog)
                with self.assertRaises(ValueError):
                    release_notes.extract(self.root)


if __name__ == "__main__":
    unittest.main()
