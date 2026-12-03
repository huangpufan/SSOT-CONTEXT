#!/usr/bin/env python3
"""Unit tests for tools/ssot-merge-driver.py (zero model calls)."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DRIVER_PATH = Path(__file__).with_name("ssot-merge-driver.py")
if not DRIVER_PATH.is_file():
    DRIVER_PATH = Path(__file__).resolve().parents[1] / "tools/ssot-merge-driver.py"

SPEC = importlib.util.spec_from_file_location("ssot_merge_driver", DRIVER_PATH)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

BASE_DOC = """---
ssot_format: 4
language: en
---
# Payments

Handles billing.

## Map

- [Billing](billing.md) owns invoice rules.

## Task routes

| Task | Read first |
| --- | --- |
| Invoice changes | [Billing](billing.md) |

## Open questions

- None yet.

## Invariants

| ID | Kind | Rule | Explained in | Status | Source |
| --- | --- | --- | --- | --- | --- |
| INV-01 | product promise | Never charge twice on retry | [Billing](billing.md) | confirmed | owner, 2026-10-01 |
"""


class MergeDriverTests(unittest.TestCase):
    def test_disjoint_invariants_and_routes_merge_cleanly(self):
        ours = BASE_DOC.replace(
            "| Invoice changes | [Billing](billing.md) |\n",
            "| Invoice changes | [Billing](billing.md) |\n| Auth changes | [Auth](auth.md) |\n",
        ).replace(
            "| INV-01 | product promise | Never charge twice on retry | [Billing](billing.md) | confirmed | owner, 2026-10-01 |\n",
            "| INV-01 | product promise | Never charge twice on retry | [Billing](billing.md) | confirmed | owner, 2026-10-01 |\n"
            "| INV-02 | security | Keep keys in KMS | [Auth](auth.md) | confirmed | owner, 2026-11-01 |\n",
        )
        theirs = BASE_DOC.replace(
            "| Invoice changes | [Billing](billing.md) |\n",
            "| Invoice changes | [Billing](billing.md) |\n| Webhook changes | [Webhooks](webhooks.md) |\n",
        ).replace(
            "| INV-01 | product promise | Never charge twice on retry | [Billing](billing.md) | confirmed | owner, 2026-10-01 |\n",
            "| INV-01 | product promise | Never charge twice on retry | [Billing](billing.md) | confirmed | owner, 2026-10-01 |\n"
            "| INV-03 | architecture | Verify raw HMAC bytes | [Webhooks](webhooks.md) | confirmed | owner, 2026-11-02 |\n",
        )
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, ours, theirs)
        self.assertTrue(clean)
        self.assertIn("INV-01", merged)
        self.assertIn("INV-02", merged)
        self.assertIn("INV-03", merged)
        self.assertIn("Auth changes", merged)
        self.assertIn("Webhook changes", merged)

    def test_conflicting_same_invariant_id_fails_closed(self):
        ours = BASE_DOC.replace("Never charge twice on retry", "Never charge twice on retry (v2)")
        theirs = BASE_DOC.replace("Never charge twice on retry", "Never charge twice across regions")
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, ours, theirs)
        self.assertFalse(clean)
        self.assertIn("<<<<<<<", merged)

    def test_duplicate_new_id_with_different_rules_fails_closed(self):
        ours = BASE_DOC + "| INV-02 | security | Rule A | [A](a.md) | confirmed | owner, 2026-11-01 |\n"
        theirs = BASE_DOC + "| INV-02 | security | Rule B | [B](b.md) | confirmed | owner, 2026-11-02 |\n"
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, ours, theirs)
        self.assertFalse(clean)
        self.assertIn("<<<<<<<", merged)

    def test_duplicate_identical_addition_deduplicates_cleanly(self):
        row = "| INV-02 | security | Same rule | [A](a.md) | confirmed | owner, 2026-11-01 |\n"
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, BASE_DOC + row, BASE_DOC + row)
        self.assertTrue(clean)
        self.assertEqual(merged.count("INV-02"), 1)

    def test_disjoint_map_bullets_merge_cleanly(self):
        ours = BASE_DOC.replace(
            "- [Billing](billing.md) owns invoice rules.\n",
            "- [Billing](billing.md) owns invoice rules.\n- [Auth](auth.md) owns tokens.\n",
        )
        theirs = BASE_DOC.replace(
            "- [Billing](billing.md) owns invoice rules.\n",
            "- [Billing](billing.md) owns invoice rules.\n- [Ops](ops.md) owns deploy.\n",
        )
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, ours, theirs)
        self.assertTrue(clean)
        self.assertIn("[Auth](auth.md)", merged)
        self.assertIn("[Ops](ops.md)", merged)

    def test_cli_overwrites_ours_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            fb, fo, ft = p / "base.md", p / "ours.md", p / "theirs.md"
            fb.write_text(BASE_DOC, encoding="utf-8")
            fo.write_text(BASE_DOC + "| INV-02 | security | A | [A](a.md) | confirmed | owner, 2026-11-01 |\n", encoding="utf-8")
            ft.write_text(BASE_DOC + "| INV-03 | security | B | [B](b.md) | confirmed | owner, 2026-11-02 |\n", encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(DRIVER_PATH), str(fb), str(fo), str(ft)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            out = fo.read_text(encoding="utf-8")
            self.assertIn("INV-02", out)
            self.assertIn("INV-03", out)

    def test_print_config(self):
        r = subprocess.run([sys.executable, "-B", str(DRIVER_PATH), "--print-config"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("merge.ssot-markdown.driver", r.stdout)

    def test_help_renders_cleanly(self):
        r = subprocess.run([sys.executable, "-B", str(DRIVER_PATH), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(%O)", r.stdout)
        self.assertIn("(%A,", r.stdout)
        self.assertIn("(%B)", r.stdout)

    def test_confirmed_row_edit_vs_delete_fails_closed(self):
        ours = BASE_DOC.replace("Never charge twice on retry", "Never charge twice on retry across APIs")
        theirs = BASE_DOC.replace(
            "| INV-01 | product promise | Never charge twice on retry | [Billing](billing.md) | confirmed | owner, 2026-10-01 |\n",
            "",
        )
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, ours, theirs)
        self.assertFalse(clean)
        self.assertIn("<<<<<<<", merged)

    def test_concurrent_edit_to_same_map_bullet_fails_closed(self):
        ours = BASE_DOC.replace(
            "- [Billing](billing.md) owns invoice rules.\n",
            "- [Billing](billing.md) owns invoice and tax rules.\n",
        )
        theirs = BASE_DOC.replace(
            "- [Billing](billing.md) owns invoice rules.\n",
            "- [Billing](billing.md) owns invoice and refund rules.\n",
        )
        clean, merged = MOD.merge_ssot_markdown(BASE_DOC, ours, theirs)
        self.assertFalse(clean)
        self.assertIn("<<<<<<<", merged)


if __name__ == "__main__":
    unittest.main()
