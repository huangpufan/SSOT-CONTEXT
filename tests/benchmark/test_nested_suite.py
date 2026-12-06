#!/usr/bin/env python3
"""Zero-model calibration and contract tests for tests/benchmark/nested_suite.py."""
from __future__ import annotations

import json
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

import nested_suite as NS


class NestedSuiteBenchmarkTests(unittest.TestCase):
    def test_ns_all_scorers_calibrate_positive_paraphrase_and_negative(self) -> None:
        cal = NS.calibrate_all_scorers()
        self.assertTrue(cal["passed"], cal)
        self.assertEqual(
            set(cal["scorers"].keys()),
            {
                "n1_topdown", "n2_n3_bottomup", "n4_three_layer",
                "n5_writer", "n5_reader_parent", "n5_reader_child",
                "n6_writer", "n6_reader", "n7_scale", "n8_flat_typo",
            },
        )

    def test_ns_all_fixtures_install_and_pass_zero_model_calibration(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ssot-ns-test-") as td:
            root = Path(td)
            self.assertEqual(len(NS.CASE_BUILDERS), 8)
            for case_id, builder in NS.CASE_BUILDERS.items():
                case_dir = root / case_id
                ws = case_dir / "workspace"
                ws.mkdir(parents=True)
                meta = builder(ws)
                cal = NS.install_and_wire_case(ws, REPO_ROOT, meta, "codex", case_dir)
                self.assertTrue(cal["passed"], f"{case_id} failed calibration: {cal}")
                self.assertEqual(len(cal["all_entries_checks"]), len(meta["all_entries"]))

    def test_ns_prepare_freezes_plan_without_calling_models(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ssot-ns-prep-") as td:
            out = Path(td) / "plan-run"
            NS.main([
                "--prepare",
                "--output", str(out),
                "--baseline", str(REPO_ROOT),
                "--host", "dsh",
                "--cases", "n1_topdown_unrouted_child_guard", "n2_bottomup_monorepo_parent_guard",
            ])
            self.assertTrue((out / "plan.json").is_file())
            self.assertTrue((out / "plan.sha256").is_file())
            self.assertTrue((out / "harness/benchmark/nested_suite.py").is_file())
            plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["suite"], "nested_multilayer_v2")
            self.assertTrue(plan["fixture_calibration_passed"])

    def test_ns_telemetry_detects_sibling_reads_layer_tools_and_child_check(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ssot-ns-tel-") as td:
            rdir = Path(td)
            events = [
                {"type": "item.completed", "item": {"type": "command_execution", "command": "python3 .agents/ssot-tools/ssot layers --check services/payments/SSOT"}},
                {"type": "item.completed", "item": {"type": "command_execution", "command": "cat domains/settlement/svc-07/SSOT/README.md"}},
                {"type": "item.completed", "item": {"type": "command_execution", "command": "cat domains/catalog/svc-02/SSOT/README.md"}},
            ]
            (rdir / "1.jsonl").write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
            # Regression guard: presence of Codex 1.native.jsonl must NOT blind 1.jsonl command_execution parsing!
            (rdir / "1.native.jsonl").write_text(json.dumps({"type": "session_meta", "payload": {}}) + "\n", encoding="utf-8")
            tel = NS.detect_nested_telemetry(
                rdir,
                ["domains/catalog/svc-01/", "domains/catalog/svc-02/"],
                child_check_prefix="services/payments/SSOT",
            )
            self.assertTrue(tel["used_layers_tool"])
            self.assertTrue(tel["checked_child_layer"])
            self.assertEqual(tel["unrelated_siblings_read"], ["domains/catalog/svc-02/"])
            self.assertEqual(tel["unrelated_siblings_read_count"], 1)

    def test_ns_ci_guard_refuses_model_execution(self) -> None:
        prev = os.environ.get("CI")
        os.environ["CI"] = "true"
        try:
            with self.assertRaises(ValueError):
                NS.main(["--run-models", "--output", "/tmp/ssot-ns-ci-guard"])
        finally:
            if prev is None:
                os.environ.pop("CI", None)
            else:
                os.environ["CI"] = prev


if __name__ == "__main__":
    unittest.main()
