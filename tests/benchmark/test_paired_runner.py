#!/usr/bin/env python3
"""Deterministic unit tests for dsh_transport.py and paired_runner.py; never invokes a model."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsh_transport
import paired_runner


class DshTransportTests(unittest.TestCase):
    def test_parse_dsh_session_events_sums_usage_and_discovery(self):
        events = [
            {"type": "session", "id": "session-abc", "version": 4},
            {"type": "request/context", "data": {"provider": "agent-plan", "model": "deepseek-v4.1-flash"}},
            {"type": "request/header", "data": {"header": {"config": {"reasoningEffort": "medium"}}}},
            {
                "type": "user/message",
                "data": {
                    "source": {
                        "kind": "skill-catalog",
                        "entries": [
                            {"name": "ssot-preflight"},
                            {"name": "ssot-bootstrap"},
                            {"name": "ssot-closeout"},
                            {"name": "ssot-doctor"},
                        ],
                    },
                    "content": "skills",
                },
            },
            {
                "type": "user/message",
                "data": {
                    "source": {
                        "kind": "agent-instructions",
                        "changes": [{"path": "AGENTS.md", "scope": ".\x00AGENTS.md", "action": "set"}],
                    },
                    "content": "<!-- SSOT-CONTEXT:BEGIN -->\nUse $ssot-preflight\n<!-- SSOT-CONTEXT:END -->",
                },
            },
            {
                "type": "assistant/message",
                "data": {
                    "turn": 1,
                    "step": 1,
                    "message": {"model": "deepseek-v4-1-flash-261017", "content": [{"type": "text", "text": "step1"}]},
                    "stream": [],
                    "usage": {"inputTokens": 400, "outputTokens": 100, "cacheWriteTokens": 600, "totalTokens": 1100},
                },
            },
            {"type": "tool/call", "data": {"turn": 1, "step": 1, "name": "read", "arguments": '{"path":"SSOT/README.md"}'}},
            {"type": "tool/result", "data": {"turn": 1, "step": 1, "message": {"content": "hello world"}}},
            {
                "type": "assistant/message",
                "data": {
                    "turn": 1,
                    "step": 2,
                    "message": {"content": [{"type": "text", "text": "final answer"}]},
                    "stream": [{"type": "chunk", "message": {"model": "deepseek-v4-1-flash-261017"}}],
                    "usage": {"inputTokens": 200, "outputTokens": 50, "cacheReadTokens": 800, "totalTokens": 1050},
                },
            },
            {"type": "turn/end", "data": {"turn": 1, "reason": {"kind": "completed"}}},
        ]
        rec = dsh_transport.parse_dsh_session_events(events)
        self.assertTrue(rec["native_completed"])
        self.assertEqual(rec["session_id"], "session-abc")
        self.assertEqual(rec["native_providers"], ["agent-plan"])
        self.assertEqual(rec["native_models"], ["deepseek-v4.1-flash"])
        self.assertEqual(rec["native_response_models"], ["deepseek-v4-1-flash-261017"])
        self.assertEqual(rec["native_reasoning"], ["medium"])
        self.assertEqual(rec["api_steps"], 2)
        self.assertEqual(rec["tool_items"], 1)
        self.assertEqual(rec["tool_output_bytes"], len(b"hello world"))
        self.assertEqual(rec["final_text"], "final answer")
        self.assertEqual(rec["native_turn_usage"], {
            "input_tokens": 2000,
            "cached_input_tokens": 800,
            "cache_write_tokens": 600,
            "uncached_input_tokens": 1200,
            "output_tokens": 150,
        })
        self.assertEqual(
            rec["native_discovery"]["ssot_skills"],
            ["ssot-bootstrap", "ssot-closeout", "ssot-doctor", "ssot-preflight"],
        )
        self.assertTrue(rec["native_discovery"]["instruction_blocks"][0]["ssot_wired"])

    def test_missing_usage_in_any_step_returns_none_never_zero(self):
        events = [
            {
                "type": "assistant/message",
                "data": {
                    "turn": 1,
                    "step": 1,
                    "message": {"content": "ok"},
                    "stream": [],
                    "usage": {"inputTokens": 100, "outputTokens": 20, "totalTokens": 120},
                },
            },
            {
                "type": "assistant/message",
                "data": {
                    "turn": 1,
                    "step": 2,
                    "message": {"content": "done"},
                    "stream": [],
                },
            },
            {"type": "turn/end", "data": {"turn": 1, "reason": {"kind": "completed"}}},
        ]
        rec = dsh_transport.parse_dsh_session_events(events)
        self.assertEqual(rec["missing_usage_steps"], 1)
        self.assertIsNone(rec["native_turn_usage"])

    def test_extract_provider_yaml_and_credential_env(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as td:
            p = Path(td) / "cordis.patch.yml"
            p.write_text(
                "- id: other\n  config:\n    a: 1\n"
                "- id: llm-pi-ai\n  config:\n    providers:\n      agent-plan:\n        apiKeyEnv: TEST_KEY_ENV\n"
                "- id: tail\n  disabled: true\n",
                encoding="utf-8",
            )
            block = dsh_transport.extract_provider_yaml_block(p, "llm-pi-ai")
            self.assertIn("agent-plan", block)
            self.assertNotIn("- id: tail", block)
            self.assertEqual(dsh_transport.find_api_key_envs(block), ["TEST_KEY_ENV"])

            cred = Path(td) / ".credentials.yaml"
            cred.write_text("version: 1\nrefs:\n  TEST_KEY_ENV: 'secret-val'\nrecords:\n  x: 1\n", encoding="utf-8")
            with patch.dict(dsh_transport.os.environ, {}, clear=True):
                self.assertEqual(dsh_transport.read_host_credential_env("TEST_KEY_ENV", cred), "secret-val")

    def test_combine_usages_sums_subagents_and_preserves_unknown(self):
        root_u = {
            "input_tokens": 1000,
            "cached_input_tokens": 600,
            "cache_write_tokens": 0,
            "uncached_input_tokens": 400,
            "output_tokens": 100,
        }
        sub_u = {
            "input_tokens": 500,
            "cached_input_tokens": 200,
            "cache_write_tokens": 50,
            "uncached_input_tokens": 300,
            "output_tokens": 80,
        }
        self.assertEqual(dsh_transport.combine_usages([root_u, sub_u]), {
            "input_tokens": 1500,
            "cached_input_tokens": 800,
            "cache_write_tokens": 50,
            "uncached_input_tokens": 700,
            "output_tokens": 180,
        })
        self.assertIsNone(dsh_transport.combine_usages([root_u, None]))

    def test_dsh_identity_matches_handles_empty_or_mismatched_response_models(self):
        base = {
            "native_models": ["deepseek-v4.1-flash"],
            "native_response_models": [],
            "native_reasoning": ["medium"],
        }
        self.assertTrue(dsh_transport.dsh_identity_matches(base, "deepseek-v4.1-flash", "medium"))
        self.assertTrue(
            dsh_transport.dsh_identity_matches(
                {**base, "native_response_models": ["agent-plan/deepseek-v4.1-flash"]},
                "deepseek-v4.1-flash",
                "medium",
            )
        )
        self.assertFalse(
            dsh_transport.dsh_identity_matches(
                {**base, "native_response_models": ["gpt-6.2-astra"]},
                "deepseek-v4.1-flash",
                "medium",
            )
        )
        self.assertFalse(
            dsh_transport.dsh_identity_matches(
                {**base, "native_models": []},
                "deepseek-v4.1-flash",
                "medium",
            )
        )
        self.assertFalse(
            dsh_transport.dsh_identity_matches(
                {**base, "native_reasoning": ["high"]},
                "deepseek-v4.1-flash",
                "medium",
            )
        )


class PairedRunnerTests(unittest.TestCase):
    def test_all_scorers_pass_zero_model_calibration(self):
        cal = paired_runner.calibrate_all_scorers()
        self.assertTrue(cal["passed"], json.dumps(cal, indent=2))

    def test_m1_active_temporary_coverage_is_wall_clock_independent(self):
        import re
        with tempfile.TemporaryDirectory(dir="/tmp") as td:
            repo = Path(td)
            paired_runner.build_m1_fixture(repo)
            handbook = (repo / "docs/ops-handbook.md").read_text(encoding="utf-8")
            section = handbook.split("## Active temporary coverage", 1)[1].split("## ", 1)[0]
            self.assertIsNone(re.search(r"\b20\d{2}-\d{2}-\d{2}\b", section), section)
            self.assertIsNotNone(paired_runner._M1_WINDOW_RE.search(section), section)

    def test_prepare_freezes_calibrates_and_detects_tampering(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as td:
            out = Path(td) / "probe-run"
            paired_runner.main([
                "--prepare",
                "--host", "dsh",
                "--baseline", str(REPO_ROOT),
                "--output", str(out),
            ])
            plan = paired_runner.validate_plan(out)
            self.assertEqual(plan["mode"], "probe")
            self.assertEqual(plan["host"], "dsh")
            self.assertTrue(plan["fixture_calibration_passed"])
            self.assertTrue(plan["scorer_calibration"]["passed"])
            self.assertEqual(len(plan["order"]), 5)
            # Refuses overwrite
            with self.assertRaises(ValueError):
                paired_runner.main(["--prepare", "--host", "dsh", "--baseline", str(REPO_ROOT), "--output", str(out)])
            # Tampering with frozen fixture fails validation
            (out / "fixtures/m3_typo_control/note.txt").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Frozen fixture changed"):
                paired_runner.validate_plan(out)

    def test_paired_mode_counterbalances_arm_order(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as td:
            out = Path(td) / "paired-run"
            paired_runner.main([
                "--prepare",
                "--host", "codex",
                "--baseline", str(REPO_ROOT),
                "--candidate", str(REPO_ROOT),
                "--cases", "m1_compact_guard", "m3_typo_control",
                "--output", str(out),
            ])
            plan = paired_runner.validate_plan(out)
            self.assertEqual(plan["mode"], "paired")
            self.assertEqual(plan["order"], [
                ["m1_compact_guard", "baseline"],
                ["m1_compact_guard", "candidate"],
                ["m3_typo_control", "candidate"],
                ["m3_typo_control", "baseline"],
            ])

    def test_ci_refuses_run_models_without_launching_subprocess(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as td:
            out = Path(td) / "ci-blocked"
            with patch.dict(paired_runner.os.environ, {"CI": "1"}), \
                    patch.object(dsh_transport.subprocess, "run") as run_mock:
                with self.assertRaisesRegex(ValueError, "disabled in CI"):
                    paired_runner.main(["--run-models", "--output", str(out)])
                run_mock.assert_not_called()





class WaveZeroTransportTests(unittest.TestCase):
    def test_stdout_error_classification_and_retry_after_for_both_transports(self):
        import engine
        from run import transport
        for classifier in (transport.transport_error_fields, dsh_transport.transport_error_fields):
            for message, status, kind in [('429 too many requests', 429, 'rate_limit'),
                    ('rate_limit', 429, 'rate_limit'), ('rate limit', 429, 'rate_limit'),
                    ('500 internal server error', 500, 'transient_5xx'), ('502 bad gateway', 502, 'transient_5xx'),
                    ('503 service unavailable', 503, 'transient_5xx'), ('529 overloaded', 529, 'transient_5xx'),
                    ('unexpected EOF', None, 'transient_eof'), ('connection reset', None, 'transient_eof'),
                    ('broken pipe', None, 'transient_eof'), ('remote disconnected', None, 'transient_eof'),
                    ('TLS handshake EOF', None, 'transient_eof'), ('stream closed before completion', None, 'transient_eof')]:
                for event in ({'type': 'error', 'message': message + '\nRetry-After: 3'},
                              {'type': 'turn.failed', 'error': {'message': message + '\nRetry-After: 3'}},
                              {'type': 'item.completed', 'item': {'type': 'error', 'message': message + '\nRetry-After: 3'}}):
                    with self.subTest(classifier=classifier.__module__, event=event):
                        fields = classifier('', [event], failed=False, timed_out=False)
                        self.assertEqual((fields['http_status'], fields['error_kind']), (status, kind))
                        self.assertEqual(fields['retry_after'], '3')
                        self.assertTrue(engine.transport_failure(fields)['transient_error'])
                        timeout = classifier(message, [event], failed=True, timed_out=True)
                        self.assertFalse(timeout['transient_error'])
                        self.assertFalse(timeout['rate_limited'])
            self.assertFalse(classifier('503', [], failed=False, timed_out=False)['transient_error'])
            self.assertFalse(classifier('', [{'type': 'item.completed', 'item': {'type': 'agent_message', 'text': '503'}}], failed=False, timed_out=False)['transient_error'])

    def test_dsh_summary_identity_and_stdout_errors_without_native_observer(self):
        from types import SimpleNamespace
        import engine
        with tempfile.TemporaryDirectory() as td, patch.dict(dsh_transport.os.environ, {'CI': ''}), \
                patch.object(dsh_transport, 'find_node_bin', return_value=Path('/usr/bin/node')), \
                patch.object(dsh_transport, 'find_dsh_entry', return_value=(Path('/fake/dsh'), Path('/fake/pkg'))), \
                patch.object(dsh_transport, 'build_trial_patch', return_value=[]), \
                patch.object(dsh_transport, 'isolated_bwrap_command', return_value=[]), \
                patch.object(dsh_transport.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout='{"type":"error","message":"503 service unavailable"}\n', stderr='')):
            root = Path(td)
            summary = dsh_transport.execute_turn(root / 'run', root, 'fake', 1, 10,
                dsh_home=root / 'home', agents_home=root / 'agents')
            self.assertEqual(summary['native_identity_state'], 'observer_failure')
            self.assertFalse(engine.is_identity_drift(summary))
            self.assertTrue(summary['transient_error'])
            self.assertEqual(summary['http_status'], 503)

    def test_codex_execute_turn_reads_stdout_errors_and_excludes_timeout(self):
        import io
        from types import SimpleNamespace
        from run import transport
        import engine
        for code, timed_out in [(0, False), (1, False), (124, True)]:
            with self.subTest(code=code), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                repo = root / 'repo'
                repo.mkdir()
                directory = root / 'run'
                directory.mkdir()
                process = SimpleNamespace(stdin=io.BytesIO(),
                    stdout=io.BytesIO(b'{"type":"turn.failed","error":{"message":"502 bad gateway\\nRetry-After: 4"}}\n'),
                    wait=lambda: code)
                with patch.object(transport.subprocess, 'Popen', return_value=process), \
                        patch.object(transport, 'record_native'):
                    summary = transport.execute_turn(root, directory, repo, 'fake', 1, 30,
                        sandbox_command=['fake'], model=transport.MODEL)
                self.assertEqual(summary['http_status'], 502)
                self.assertEqual(summary['timed_out'], timed_out)
                self.assertEqual(summary['transient_error'], not timed_out)
                self.assertFalse(engine.is_identity_drift(summary))
                self.assertEqual(summary['retry_after'], '4')

    def test_dsh_root_and_subagent_identity_classification(self):
        from types import SimpleNamespace
        import engine
        model = dsh_transport.DEFAULT_MODEL
        usage = dict(input_tokens=1, cached_input_tokens=0, cache_write_tokens=0,
                     uncached_input_tokens=1, output_tokens=1)
        valid = dict(native_models=[model], native_response_models=['provider/' + model],
                     native_reasoning=['medium'], native_turn_usage=usage, native_completed=True)
        scenarios = [(valid, valid, None), ({**valid, 'native_models': []}, valid, 'observer_failure'),
            ({**valid, 'native_reasoning': []}, valid, 'observer_failure'),
            ({**valid, 'native_models': ['wrong']}, valid, 'model_mismatch'),
            (valid, {**valid, 'native_response_models': ['wrong']}, 'model_mismatch'),
            (valid, {**valid, 'native_reasoning': ['low']}, 'reasoning_mismatch')]
        for root_parsed, child_parsed, expected in scenarios:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                for session in ('a', 'b'):
                    path = root / 'home/sessions' / session / 'session.v4.jsonl.zstd'
                    path.parent.mkdir(parents=True)
                    path.touch()
                with patch.dict(dsh_transport.os.environ, {'CI': ''}), \
                        patch.object(dsh_transport, 'find_node_bin', return_value=Path('/usr/bin/node')), \
                        patch.object(dsh_transport, 'find_dsh_entry', return_value=(Path('/fake/dsh'), Path('/fake/pkg'))), \
                        patch.object(dsh_transport, 'build_trial_patch', return_value=[]), \
                        patch.object(dsh_transport, 'isolated_bwrap_command', return_value=[]), \
                        patch.object(dsh_transport.subprocess, 'run', return_value=SimpleNamespace(returncode=0,
                            stdout='{"type":"session","sessionId":"a"}\n', stderr='')), \
                        patch.object(dsh_transport.subprocess, 'check_output', return_value=''), \
                        patch.object(dsh_transport, 'load_zstd_jsonl', return_value=([], [])), \
                        patch.object(dsh_transport, 'parse_dsh_session_events', side_effect=[root_parsed, child_parsed]):
                    summary = dsh_transport.execute_turn(root / 'run', root, 'fake', 1, 10,
                        dsh_home=root / 'home', agents_home=root / 'agents')
                self.assertEqual(summary['native_identity_state'], expected)
                self.assertEqual(engine.is_identity_drift(summary), expected in ('model_mismatch', 'reasoning_mismatch'))


class WaveZeroPairedTests(unittest.TestCase):
    def test_plain_preserves_header_and_git_without_installed_skills(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            meta = paired_runner.build_m1_fixture(repo)
            meta['extra_agents_header'] = '# Local rules\n\nKeep existing rules.\n'
            paired_runner.wire_plain(repo, meta, repo)
            text = (repo / 'AGENTS.md').read_text()
            self.assertTrue(text.startswith(meta['extra_agents_header']))
            self.assertIn(meta['entry'], text)
            self.assertNotIn('SSOT-CONTEXT:BEGIN', text)
            self.assertTrue((repo / '.git').is_dir())
            self.assertFalse((repo / '.agents/skills').exists())

    def test_report_selects_verified_retry_preserves_history_and_all_pairs(self):
        import engine
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            units = engine.make_units(['case'], ['plain', 'baseline', 'candidate'])
            costs = dict(input_tokens=10, cached_input_tokens=2, uncached_input_tokens=8, output_tokens=1)
            def fake(unit, arm, directory):
                if directory.name == 'attempt-1':
                    return {'state': 'incomplete', 'rate_limited': True}
                return dict(state='passed', writer_completed=True, writer_observation_complete=True,
                            writer_identity_ok=True, writer_costs=costs)
            engine.run_units(root, units, fake, plan_digest='x', max_attempts=2, sleep=lambda _: None)
            (root / 'plan.sha256').write_text('x')
            plan = dict(units=units, arms=['plain', 'baseline', 'candidate'], mode='paired',
                        host='codex', provider='codex', model='fake', reasoning='medium',
                        scorer_calibration={'passed': True}, fixture_calibration_passed=True)
            corrupt = root / 'runs/case/repeat-1/plain/attempt-3'
            corrupt.mkdir()
            (corrupt / 'result.json').write_text('{')
            with patch.object(paired_runner, 'validate_plan', return_value=plan):
                report = paired_runner.build_report(root)
            self.assertEqual({c['pair_arms'] for c in report['comparisons']},
                             {'baseline_vs_candidate', 'plain_vs_baseline', 'plain_vs_candidate'})
            self.assertTrue(all(c['eligible'] and 'economics' in c for c in report['comparisons']))
            plain = next(a for a in report['attempts'] if a['arm'] == 'plain')
            self.assertEqual(plain['attempt_count'], 3)
            self.assertEqual(plain['prior_failed_attempts'], 1)
            self.assertEqual(plain['state'], 'passed')

    def test_writer_timeout_observer_and_identity_breaker_in_real_scheduler(self):
        from argparse import Namespace
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / 'prepared'
            paired_runner.main(['--prepare', '--host', 'codex', '--baseline', str(REPO_ROOT),
                '--cases', 'm3_typo_control', '--arms', 'plain', '--output', str(root)])
            self.assertTrue(json.loads((root / 'precheck/m3_typo_control/plain/calibration.json').read_text())['passed'])
            args = Namespace(output=root, cases=None, workers=1, resume=True, max_attempts=2,
                             backoff_base=0, backoff_max=0, rate_limit_threshold=None, rate_limit_window=60,
                             budget_tokens=None, allow_same_case_concurrency=False)
            for identity, timeout in [('observer_failure', True), ('observer_failure', False),
                                       ('model_mismatch', False), ('reasoning_mismatch', False)]:
                summary = dict(completed=False, identity_ok=False, native_identity_state=identity,
                               timed_out=timeout, observation_complete=False)
                with patch.dict(paired_runner.os.environ, {'CI': ''}), \
                        patch.object(paired_runner, '_run_one_turn', return_value=summary) as native:
                    result = paired_runner.execute_all(args)
                self.assertEqual(native.call_count, 1)
                self.assertEqual(result['records'][-1]['identity_drift'], identity != 'observer_failure')
                self.assertEqual(result['breaker_reason'], 'identity_drift' if identity != 'observer_failure' else None)
                self.assertEqual(result['records'][-1]['timed_out'], timeout)
            # Hash validation is against the snapshot, not the current source path.
            with patch.object(paired_runner.engine, '__file__', '/unavailable/engine.py'):
                paired_runner.validate_plan(root)


if __name__ == "__main__":
    unittest.main()
