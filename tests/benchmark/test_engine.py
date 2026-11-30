import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine


class EngineEvidenceTests(unittest.TestCase):
    def test_engine_structured_command_evidence(self):
        def event(command, code=0):
            return {'type': 'item.completed', 'item': {'type': 'command_execution', 'command': command, 'exit_code': code, 'aggregated_output': 'content'}}
        self.assertTrue(engine.skill_read_events([event('cat /x/ssot-preflight/SKILL.md')], 'ssot-preflight'))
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
