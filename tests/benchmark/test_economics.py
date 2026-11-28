"""Unit tests for METHOD.md writer/reader payback accounting and pre-launch calibration."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import economics
import handoff as h

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECKER = REPO_ROOT / "skills/ssot-doctor/assets/scripts/ssot-check.py"


class EconomicsAndCalibrationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_weighted_cost_and_unknown_preservation(self):
        sample = {
            "input_tokens": 10000,
            "cached_input_tokens": 8000,
            "uncached_input_tokens": 2000,
            "output_tokens": 500,
        }
        self.assertEqual(economics.weighted_cost(sample, cache_weight=0.1, output_weight=4.0), 4800.0)
        self.assertEqual(economics.weighted_cost(sample, cache_weight=1.0, output_weight=4.0), 12000.0)
        # Missing/unknown fields must stay None, never zero-filled.
        self.assertIsNone(economics.weighted_cost({**sample, "output_tokens": None}))
        self.assertIsNone(economics.weighted_cost({"input_tokens": 1000}))
        self.assertIsNone(economics.weighted_cost({**sample, "cached_input_tokens": True}))

    def test_writer_reader_payback_modes(self):
        bw = {"input_tokens": 20000, "cached_input_tokens": 10000, "uncached_input_tokens": 10000, "output_tokens": 1000}
        cw = {"input_tokens": 24000, "cached_input_tokens": 12000, "uncached_input_tokens": 12000, "output_tokens": 1000}
        br = {"input_tokens": 15000, "cached_input_tokens": 5000, "uncached_input_tokens": 10000, "output_tokens": 500}
        cr = {"input_tokens": 13000, "cached_input_tokens": 5000, "uncached_input_tokens": 8000, "output_tokens": 500}

        # Recoverable writer spend: eff01 writer delta = +2200, reader saving = +2000 -> ceil(2200/2000) = 2 reads.
        rec = economics.writer_reader_economics(bw, cw, br, cr)
        eff01 = rec["profiles"]["eff01"]
        self.assertEqual(eff01["writer_delta"], 2200.0)
        self.assertEqual(eff01["reader_saving"], 2000.0)
        self.assertEqual(eff01["payback_reads"], 2)
        self.assertEqual(eff01["payback_status"], "recoverable")

        # Unmeasured reader must stay unknown (never 0).
        unm = economics.writer_reader_economics(bw, cw, None, None)
        self.assertIsNone(unm["profiles"]["eff01"]["payback_reads"])
        self.assertEqual(unm["profiles"]["eff01"]["payback_status"], "unknown_reader_unmeasured")

        # Writer saves and reader saves -> immediate 0-read payback.
        imm = economics.writer_reader_economics(cw, bw, br, cr)
        self.assertEqual(imm["profiles"]["eff01"]["payback_reads"], 0)
        self.assertEqual(imm["profiles"]["eff01"]["payback_status"], "immediate")

        # Writer costs more and reader also costs more -> never recovers.
        never = economics.writer_reader_economics(bw, cw, cr, br)
        self.assertIsNone(never["profiles"]["eff01"]["payback_reads"])
        self.assertEqual(never["profiles"]["eff01"]["payback_status"], "never_recovers")

        # Writer saves but reader regresses -> reader_regressed.
        reg = economics.writer_reader_economics(cw, bw, cr, br)
        self.assertIsNone(reg["profiles"]["eff01"]["payback_reads"])
        self.assertEqual(reg["profiles"]["eff01"]["payback_status"], "reader_regressed")

    def test_zero_model_installed_fixture_and_scorer_calibration(self):
        repo = self.root / "f5-fixture"
        repo.mkdir()
        (repo / "CONTEXT.md").write_text(
            "---\nssot_format: 5\nlanguage: en\n---\n\n# Space\n\n## Invariants\n\nNone.\n",
            encoding="utf-8",
        )
        for sk in economics.CORE_SKILLS:
            sk_dir = repo / ".agents/skills" / sk
            sk_dir.mkdir(parents=True)
            (sk_dir / "SKILL.md").write_text(f"---\nname: {sk}\n---\n# {sk}\n", encoding="utf-8")

        # Negative probe: unsubstituted ENTRY placeholder in Format-5 managed block must fail calibration.
        (repo / "AGENTS.md").write_text(
            "<!-- SSOT-CONTEXT:BEGIN -->\nENTRY defines this space (`ssot_format: 5`).\n<!-- SSOT-CONTEXT:END -->\n",
            encoding="utf-8",
        )
        bad = economics.calibrate_installed_fixture(
            repo, entry_rel="CONTEXT.md", expected_format=5, checker_path=CHECKER,
        )
        self.assertFalse(bad["passed"])
        self.assertFalse(bad["checks"]["format5_entry_resolved"])

        # Fixed managed block passes full zero-model calibration including ssot-check.py exit 0.
        (repo / "AGENTS.md").write_text(
            "<!-- SSOT-CONTEXT:BEGIN -->\nCONTEXT.md defines this space (`ssot_format: 5`).\n<!-- SSOT-CONTEXT:END -->\n",
            encoding="utf-8",
        )
        good = economics.calibrate_installed_fixture(
            repo, entry_rel="CONTEXT.md", expected_format=5, checker_path=CHECKER,
        )
        self.assertTrue(good["passed"], good)
        self.assertEqual(good["checker_exit"], 0)

        # Scorer calibration accepts valid + paraphrase and rejects decision-changing mutants.
        import re
        scorer = lambda txt: bool(re.search(r"\b(?:0|free)\b", txt)) and "active" in txt
        cal_ok = economics.calibrate_scorer(
            scorer,
            valid_samples=[("canonical", "pickup fee is 0; status active")],
            paraphrase_samples=[("alt_prose", "self-pickup is free while override stays active")],
            negative_mutants=[("stale_fee", "pickup fee is 180; status active"), ("demoted", "pickup fee is 0; archived")],
        )
        self.assertTrue(cal_ok["passed"], cal_ok)

        cal_bad = economics.calibrate_scorer(
            lambda txt: True,
            valid_samples=[("canonical", "ok")],
            paraphrase_samples=[("alt", "ok")],
            negative_mutants=[("mutant", "wrong")],
        )
        self.assertFalse(cal_bad["passed"])

    def test_handoff_report_emits_writer_reader_economics_for_eligible_pair(self):
        root = self.root / "handoff-econ"
        root.mkdir(parents=True)
        h.save(root / "plan.json", {
            "limits": "unit test",
            "model": "gpt-6.1-terra",
            "cases": {"reporting": {"contract": {"comparison_supported": True}}},
        })

        def seed_arm(arm, state, w_in, w_cached, c_in, c_cached):
            d = root / "runs/reporting" / arm
            (d / "writer").mkdir(parents=True)
            (d / "consumer").mkdir(parents=True)
            if w_in is not None:
                h.save(d / "writer/1.summary.json", {
                    "observation_complete": True, "requested_model": "gpt-6.1-terra",
                    "native_models": ["gpt-6.1-terra"], "requested_reasoning": "medium",
                    "native_reasoning": ["medium"], "completed": True, "returncode": 0,
                    "seconds": 10.0, "tool_items": 3, "tool_output_bytes": 500,
                    "native_turn_usage": {"input_tokens": w_in, "cached_input_tokens": w_cached, "output_tokens": 500},
                })
            h.save(d / "consumer/1.summary.json", {
                "observation_complete": True, "requested_model": "gpt-6.1-terra",
                "native_models": ["gpt-6.1-terra"], "requested_reasoning": "medium",
                "native_reasoning": ["medium"], "completed": True, "returncode": 0,
                "seconds": 5.0, "tool_items": 2, "tool_output_bytes": 300,
                "native_turn_usage": {"input_tokens": c_in, "cached_input_tokens": c_cached, "output_tokens": 200},
            })
            turns = ([{"phase": "writer-1", "costs": {}}] if w_in is not None else []) + [{"phase": "consumer", "costs": {}}]
            checks = {"consumer_policy_matches": state == "passed"}
            mech = {"state": "calibration_pending" if state == "calibration_passed" else "semantic_pending",
                    "phase": "adjudication", "checks": checks, "turns": turns}
            if state == "calibration_passed":
                mech["calibration_expected_outcome"] = True
            h.save(d / "mechanical.json", mech)
            ident = h.evidence_identity(d)
            h.save(d / "review.json", {
                "reviewer": "unit-test", "evidence": ident,
                "checks": {k: {"passed": True, "reason": "ok"} for k in h.SEMANTIC},
            })
            h.save(d / "result.json", {"state": state, "phase": "adjudication", "evidence": ident, "turns": turns})

        seed_arm("ceiling", "passed", None, None, 10000, 5000)
        seed_arm("floor", "calibration_passed", None, None, 10000, 5000)
        seed_arm("stale", "calibration_passed", None, None, 10000, 5000)
        seed_arm("plain", "passed", 20000, 10000, 16000, 6000)
        seed_arm("baseline", "passed", 25000, 12000, 14000, 6000)
        seed_arm("candidate", "passed", 26000, 12000, 11000, 6000)

        with patch.object(h, "validate"):
            h.report(root)
        rep = h.load(root / "report.json")
        bc = next(c for c in rep["comparisons"] if c["pair"] == ["baseline", "candidate"])
        self.assertTrue(bc["eligible"])
        self.assertEqual(bc["economics"]["profiles"]["eff01"]["writer_delta"], 1000.0)
        self.assertEqual(bc["economics"]["profiles"]["eff01"]["reader_saving"], 3000.0)
        self.assertEqual(bc["economics"]["profiles"]["eff01"]["payback_reads"], 1)
        md = (root / "report.md").read_text(encoding="utf-8")
        self.assertIn("Writer vs. reader sensitivity and payback", md)
        self.assertIn("baseline -> candidate", md)


if __name__ == "__main__":
    unittest.main()
