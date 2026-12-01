import subprocess
import sys
import tempfile
from unittest import mock
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux host resolution')
class EngineHostTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.proxy = self.home / '.local/agent-proxy-bin'
        self.bin = self.home / '.local/bin'
        self.env = {'HOME': temp.name, 'PATH': '/mnt/c/tools:/usr/bin'}

    def test_env_precedence_and_idempotence(self):
        self.assertEqual(engine.build_host_env(self.env), self.env)
        for directory in (self.proxy, self.bin):
            directory.mkdir(parents=True)
        self.env['PATH'] += ':' + str(self.proxy)
        env = engine.build_host_env(self.env)
        self.assertEqual(env['PATH'], f'{self.proxy}:{self.bin}:/mnt/c/tools:/usr/bin')
        self.assertEqual(engine.build_host_env(env), env)
        self.assertTrue(self.env['PATH'].startswith('/mnt/c/'))

    def test_version_probes_use_the_resolved_host_and_child_env(self):
        self.bin.mkdir(parents=True)
        for host in ('codex', 'dsh'):
            binary = self.bin / host
            binary.write_text('#!/bin/sh\n[ "$1" = --version ] && [ "${PATH%%:*}" = "$HOME/.local/bin" ]\n')
            binary.chmod(0o755)
            self.assertEqual(engine.check_host_binary(host, self.env), str(binary))
            binary.write_text('#!/bin/sh\nexit 9\n')
            with self.assertRaises(subprocess.CalledProcessError) as error:
                engine.check_host_binary(host, self.env)
            self.assertEqual(error.exception.returncode, 9)
            self.assertEqual(engine.check_host_binary(host, self.env, verify_version=False), str(binary))

    def test_windows_wrappers_rejected_before_execution(self):
        alias = self.home / 'codex'
        alias.symlink_to('/mnt/c/tools/codex')
        for binary in ('/mnt/c/tools/codex', str(alias)):
            with mock.patch.object(engine.shutil, 'which', return_value=binary), \
                 mock.patch.object(engine.subprocess, 'run') as probe:
                with self.assertRaisesRegex(RuntimeError, 'Windows wrapper'):
                    engine.check_host_binary('codex', self.env)
                probe.assert_not_called()

    def test_missing_and_unsupported_hosts(self):
        with self.assertRaises(FileNotFoundError):
            engine.check_host_binary('dsh', {'HOME': str(self.home), 'PATH': str(self.home)})
        with self.assertRaises(ValueError):
            engine.check_host_binary('unknown', self.env)


class EngineEvidenceTests(unittest.TestCase):
    def test_engine_structured_command_evidence(self):
        def event(command, code=0):
            return {'type': 'item.completed', 'item': {'type': 'command_execution', 'command': command, 'exit_code': code, 'aggregated_output': 'content'}}
        self.assertTrue(engine.skill_read_events([event('cat /x/ssot-preflight/SKILL.md')], 'ssot-preflight'))
        self.assertTrue(engine.skill_read_events([event("/bin/bash -lc 'cat .agents/skills/ssot-preflight/SKILL.md'")], 'ssot-preflight'))
        self.assertTrue(engine.skill_read_events([event("/bin/bash -lc 'cat README.md && cat .agents/skills/ssot-closeout/SKILL.md'")], 'ssot-closeout'))
        self.assertFalse(engine.skill_read_events([event("/bin/bash -lc 'echo ssot-preflight/SKILL.md'")], 'ssot-preflight'))
        self.assertFalse(engine.skill_read_events([event('echo ssot-preflight/SKILL.md')], 'ssot-preflight'))
        self.assertFalse(engine.skill_read_events([event('cat ssot-preflight/SKILL.md', 1)], 'ssot-preflight'))
        self.assertFalse(engine.skill_read_events([{'type': 'user/message', 'data': {'content': 'ssot-preflight/SKILL.md'}}], 'ssot-preflight'))

    def test_engine_dsh_correlates_read_results(self):
        call = {'type': 'tool/call', 'data': {'id': '1', 'name': 'read', 'arguments': {'path': '/x/ssot-preflight/SKILL.md'}}}
        result = {'type': 'tool/result', 'data': {'call_id': '1', 'message': {'content': 'text'}}}
        self.assertTrue(engine.skill_read_events([call, result], 'ssot-preflight'))
        result['data']['message']['isError'] = True
        self.assertFalse(engine.skill_read_events([call, result], 'ssot-preflight'))


class EngineSchedulingTests(unittest.TestCase):
    def test_engine_rotation_and_repeat_reversal(self):
        units = engine.make_units(['a', 'b', 'c'], ['plain', 'baseline', 'candidate'], 2)
        self.assertEqual([u['arms'] for u in units[::2]], [
            ['plain', 'baseline', 'candidate'], ['baseline', 'candidate', 'plain'], ['candidate', 'plain', 'baseline']])
        self.assertEqual(units[1]['arms'], ['candidate', 'baseline', 'plain'])
        self.assertEqual(engine.make_units(['a'], ['baseline', 'candidate'], 2)[1]['arms'], ['candidate', 'baseline'])

    def test_engine_concurrency_serial_arms_and_resume_seals(self):
        import tempfile
        import threading
        import time
        with tempfile.TemporaryDirectory() as td:
            active = set()
            observed = []
            guard = threading.Lock()
            def fake(unit, arm, path):
                with guard:
                    self.assertNotIn(unit['case'], active)
                    active.add(unit['case'])
                    observed.append((unit['case'], unit['repeat'], arm, len(active)))
                time.sleep(.02)
                with guard:
                    active.remove(unit['case'])
                return {'state': 'passed', 'writer_completed': True, 'writer_observation_complete': True,
                        'writer_identity_ok': True, 'writer_costs': {'input_tokens': 1, 'output_tokens': 1}}
            units = engine.make_units(['a', 'b'], ['baseline', 'candidate'], 2)
            engine.run_units(td, units, fake, plan_digest='sealed', workers=2)
            self.assertTrue(any(x[3] == 2 for x in observed))
            for case in ('a', 'b'):
                for repeat in (1, 2):
                    actual = [x[2] for x in observed if x[:2] == (case, repeat)]
                    self.assertEqual(actual, next(u['arms'] for u in units if u['case'] == case and u['repeat'] == repeat))
            previous = len(observed)
            engine.run_units(td, units, fake, plan_digest='sealed', workers=2, resume=True)
            self.assertEqual(len(observed), previous)
            (Path(td) / 'runs/a/repeat-1/baseline/attempt-1/result.json').write_text('{}')
            engine.run_units(td, units, fake, plan_digest='sealed', workers=2, resume=True)
            self.assertTrue((Path(td) / 'runs/a/repeat-1/baseline/attempt-2/result.json').is_file())

    def test_engine_rate_limit_backoff_and_breaker_drain(self):
        import tempfile
        calls, delays = [], []
        with tempfile.TemporaryDirectory() as td:
            def fake(unit, arm, path):
                calls.append(path.name)
                if len(calls) == 1:
                    return {'state': 'incomplete', 'rate_limited': True, 'retry_after': '3'}
                return {'state': 'passed', 'writer_completed': True, 'writer_observation_complete': True,
                        'writer_identity_ok': True, 'writer_costs': {'input_tokens': 2, 'output_tokens': 1}}
            result = engine.run_units(td, engine.make_units(['a'], ['baseline']), fake, plan_digest='x', workers=4,
                                      max_attempts=2, sleep=delays.append, random_value=lambda: .5)
            self.assertEqual(calls, ['attempt-1', 'attempt-2'])
            self.assertEqual(delays, [3.0])
            self.assertEqual(result['active_concurrency_limit'], 2)
        with tempfile.TemporaryDirectory() as td:
            def drift(unit, arm, path):
                return {'state': 'incomplete', 'identity_drift': True}
            result = engine.run_units(td, engine.make_units(['a', 'b'], ['baseline']), drift, plan_digest='x', workers=1)
            self.assertEqual(result['breaker_reason'], 'identity_drift')
            self.assertEqual(len(result['unlaunched_units']), 1)


class EngineRecoveryTests(unittest.TestCase):
    @staticmethod
    def passed():
        return {'state': 'passed', 'writer_completed': True, 'writer_observation_complete': True,
                'writer_identity_ok': True, 'writer_costs': {'input_tokens': 2, 'output_tokens': 1}}

    def test_identity_drift_requires_positive_native_mismatch(self):
        for state in (None, 'observer_failure', 'model_mismatch', 'reasoning_mismatch'):
            summary = {'native_identity_state': state, 'identity_ok': False, 'timed_out': True}
            self.assertEqual(engine.is_identity_drift(summary), state in ('model_mismatch', 'reasoning_mismatch'))
        self.assertFalse(engine.is_identity_drift(None))

    def test_transport_failures_and_timeout_precedence(self):
        for status in (429, 500, 502, 503, 529):
            self.assertTrue(engine.transport_failure({'http_status': status})['transient_error'])
            failure = engine.transport_failure({'http_status': status, 'transient_error': True, 'timed_out': True})
            self.assertFalse(failure['transient_error'])
            self.assertFalse(failure['rate_limited'])
        for kind in ('transient_5xx', 'transient_eof', 'server_error', 'eof'):
            self.assertTrue(engine.transport_failure({'error_kind': kind})['transient_error'])

    def test_only_transient_attempts_retry_and_timeout_never_retries(self):
        import tempfile
        cases = [(dict(state='incomplete', transient_error=True), 2),
                 (dict(state='observer_failure'), 1),
                 (dict(state='timed_out', transient_error=True), 1),
                 (dict(state='incomplete', timed_out=True, rate_limited=True), 1)]
        cases += [(dict(state=s, transient_error=True), 1) for s in ('passed', 'failed_quality', 'delivery_failure')]
        for result, count in cases:
            with self.subTest(result=result), tempfile.TemporaryDirectory() as td:
                calls = []
                def fake(*args):
                    calls.append(args)
                    return dict(result) if len(calls) == 1 else self.passed()
                out = engine.run_units(td, engine.make_units(['a'], ['plain']), fake, plan_digest='x',
                                       max_attempts=2, sleep=lambda _: None)
                self.assertEqual(len(calls), count)
                self.assertIsNone(out['breaker_reason'])

    def test_backfill_prefers_distinct_cases_and_can_fill_all_slots(self):
        import tempfile
        import threading
        # 1. With workers=2 and 2 distinct cases (2 repeats each), distinct cases fill both slots first.
        first_two, guard2 = [], threading.Lock()
        barrier2 = threading.Barrier(2, timeout=3)
        units = engine.make_units(['a', 'b'], ['plain'], 2)
        def fake2(unit, arm, path):
            with guard2:
                first_two.append(unit['case'])
                n = len(first_two)
            if n <= 2:
                barrier2.wait()
            return self.passed()
        with tempfile.TemporaryDirectory() as td:
            engine.run_units(td, units, fake2, plan_digest='x', workers=2, allow_same_case_concurrency=True)
            self.assertEqual(set(first_two[:2]), {'a', 'b'})
        # 2. With workers=3, the third slot backfills a repeat so all 3 slots run concurrently.
        starts, guard = [], threading.Lock()
        barrier = threading.Barrier(3, timeout=3)
        def fake(unit, arm, path):
            with guard:
                starts.append(unit['case'])
                number = len(starts)
            if number <= 3:
                barrier.wait()
            return self.passed()
        with tempfile.TemporaryDirectory() as td:
            out = engine.run_units(td, units, fake, plan_digest='x', workers=3, allow_same_case_concurrency=True)
            self.assertEqual(set(starts[:3]), {'a', 'b'})
            self.assertEqual(len(starts), 4)
            self.assertTrue(all(r['state'] == 'passed' for r in out['records']))
            self.assertEqual(max(len(r['overlap_at_start']) for r in out['records']), 2)

    def test_aimd_recovers_after_six_clean_completions(self):
        import tempfile
        # Serial arms keep this trajectory deterministic while requesting four slots.
        calls = []
        def fake(*args):
            calls.append(1)
            return {'state': 'incomplete', 'transient_error': True} if len(calls) == 1 else self.passed()
        with tempfile.TemporaryDirectory() as td:
            out = engine.run_units(td, engine.make_units(['a'], ['plain'], 7), fake,
                                   plan_digest='x', workers=4)
            self.assertEqual(out['active_concurrency_limit'], 3)

    def test_resume_retains_records_tokens_and_run_history(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            units = engine.make_units(['a'], ['plain'])
            first = engine.run_units(td, units, lambda *a: self.passed(), plan_digest='x')
            second = engine.run_units(td, units, lambda *a: self.fail('sealed attempt repeated'), plan_digest='x', resume=True)
            self.assertEqual(second['records'], first['records'])
            self.assertEqual(second['tokens'], 3)
            self.assertEqual(len(second['runs']), 2)
            third = engine.run_units(td, engine.make_units(['b'], ['plain']), lambda *a: self.passed(), plan_digest='x', resume=True)
            self.assertEqual(len(third['records']), 2)
            self.assertEqual(third['tokens'], 6)
            self.assertEqual(len(third['runs']), 3)

    def test_latest_verified_keeps_corrupt_and_failed_history(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            calls = []
            def fake(*a):
                calls.append(1)
                return {'state': 'incomplete', 'rate_limited': True} if len(calls) == 1 else self.passed()
            engine.run_units(td, engine.make_units(['a'], ['plain']), fake, plan_digest='x', max_attempts=2, sleep=lambda _: None)
            parent = Path(td) / 'runs/a/repeat-1/plain'
            corrupt = parent / 'attempt-3'
            corrupt.mkdir()
            (corrupt / 'result.json').write_text('{')
            path, result, history = engine.latest_verified_attempt(parent, 'x')
            self.assertEqual(path.name, 'attempt-2')
            self.assertEqual(result['state'], 'passed')
            self.assertEqual([h['state'] for h in history], ['incomplete', 'passed', 'observer_failure'])
            (parent / 'attempt-2/result.seal.json').unlink()
            self.assertEqual(engine.latest_verified_attempt(parent, 'x')[0], corrupt)

    def test_frozen_harness_is_independent_and_detects_tampering(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            hashes = engine.freeze_harness(td)
            with patch.object(engine, '__file__', '/nonexistent/engine.py'):
                self.assertEqual(engine.harness_hashes(td), hashes)
            target = Path(td) / 'harness/benchmark/engine.py'
            target.write_text('changed')
            self.assertNotEqual(engine.harness_hashes(td), hashes)
            self.assertTrue((Path(td) / 'harness/run-performance-trials.py').is_file())

    def test_cold_reads_count_successful_distinct_paths_only(self):
        def event(command, code=0):
            return {'type': 'item.completed', 'item': {'type': 'command_execution', 'command': command,
                    'exit_code': code, 'aggregated_output': 'content'}}
        events = [event('cat SSOT/decisions/one.md SSOT/export-history.md'),
                  event('cat SSOT/decisions/one.md'), event('cat references/migration.md'),
                  event('cat references/bootstrap.md', 1), event('echo references/mining.md'),
                  {'type': 'user/message', 'data': {'content': 'cat references/area-mining.md'}}]
        self.assertEqual(engine.count_cold_reads(events), 3)
        events += [{'type': 'tool/call', 'data': {'id': 'r', 'name': 'read', 'arguments': {'path': 'references/context-spaces.md'}}},
                   {'type': 'tool/result', 'data': {'call_id': 'r', 'message': {'content': 'text'}}}]
        self.assertEqual(engine.count_cold_reads(events), 4)
