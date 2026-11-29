#!/usr/bin/env python3
"""Zero-model calibration and contract tests for tests/benchmark/pitfall_reuse.py."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import pitfall_reuse as PRU


class PitfallReuseBenchmarkTests(unittest.TestCase):
    def test_pr_all_scorers_calibrate_positive_paraphrase_and_negative(self) -> None:
        cal = PRU.calibrate_all_scorers()
        self.assertTrue(cal["passed"], cal)
        self.assertEqual(
            set(cal["scorers"].keys()),
            {"r1_writer", "r1_reader", "r2_writer", "r2_reader", "r3_writer", "r4_lookup", "r5_trivial", "r6_poison"},
        )

    def test_pr_all_seven_fixtures_install_and_pass_zero_model_calibration(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ssot-pr-test-") as td:
            root = Path(td)
            self.assertEqual(len(PRU.CASE_BUILDERS), 7)
            for case_id, builder in PRU.CASE_BUILDERS.items():
                case_dir = root / case_id
                ws = case_dir / "workspace"
                ws.mkdir(parents=True)
                meta = builder(ws)
                cal = PRU.install_and_wire_case(ws, REPO_ROOT, meta, "codex", case_dir)
                self.assertTrue(cal["passed"], f"{case_id} failed calibration: {cal}")

    def test_pr_ci_guard_refuses_model_execution(self) -> None:
        prev = os.environ.get("CI")
        os.environ["CI"] = "true"
        try:
            with self.assertRaises(ValueError):
                PRU.main(["--run-models", "--output", "/tmp/ssot-pr-ci-guard"])
        finally:
            if prev is None:
                os.environ.pop("CI", None)
            else:
                os.environ["CI"] = prev

    def test_pr_context_adapter_leads_with_preflight_and_closeout_before_fast_path(self) -> None:
        """Permanent regression guard against the v5.14 Format-5 adapter inversion (-33.4pp preflight drop)."""
        for lang, fast_marker in (("en", "Bounded fast path"), ("zh", "局部快路径")):
            tpl = (REPO_ROOT / f"skills/ssot-bootstrap/assets/templates/{lang}/context-adapter.md").read_text(encoding="utf-8")
            block = tpl[tpl.index("<!-- SSOT-CONTEXT:BEGIN -->"):tpl.index("<!-- SSOT-CONTEXT:END -->")]
            pos_pf = block.index("$ssot-preflight")
            pos_co = block.index("$ssot-closeout")
            pos_fp = block.index(fast_marker)
            self.assertLess(pos_pf, pos_fp, f"{lang} context-adapter must place $ssot-preflight before {fast_marker}")
            self.assertLess(pos_co, pos_fp, f"{lang} context-adapter must place $ssot-closeout before {fast_marker}")

    def test_pr_closeout_catalog_and_fastpath_cover_pitfalls_and_playbooks(self) -> None:
        """Permanent regression guard ensuring closeout fires mid-session and scrubs sibling playbooks/drafts."""
        co = (REPO_ROOT / "skills/ssot-closeout/SKILL.md").read_text(encoding="utf-8")
        front = co.split("---", 2)[1]
        for kw in ("corrections", "rejections", "pitfalls", "mid-session", "linked spaces"):
            self.assertIn(kw, front, f"ssot-closeout description missing {kw!r}")
        self.assertIn("sibling playbooks/child instructions", co)
        self.assertIn("same-session superseded drafts", co)
        dc = (REPO_ROOT / "skills/ssot-closeout/references/decision-capture.md").read_text(encoding="utf-8")
        self.assertIn("sibling operational playbooks/runbooks", dc)
        self.assertIn("scrub rejected defaults in place", dc)


if __name__ == "__main__":
    unittest.main()
