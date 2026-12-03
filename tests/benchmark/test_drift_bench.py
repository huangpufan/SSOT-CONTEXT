"""Offline controls for the drift benchmark. No model calls."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drift_bench as drift


class FixtureTests(unittest.TestCase):
    def test_history_and_independent_evidence(self):
        for host, hidden in [('codex', '.agents'), ('dsh', '.dsh')]:
            with self.subTest(host=host), TemporaryDirectory() as tmp:
                repo = Path(tmp)
                meta = drift.build_drift_repo(repo, host)
                tracked = drift.git(repo, 'ls-files').splitlines()
                self.assertEqual(39, len(tracked))
                self.assertEqual(set(drift.MODULES), {p.parts[1] for p in map(Path, tracked) if p.parts[0] == 'src'})
                self.assertEqual(0, (repo / drift.PRIVATE).stat().st_mode & 0o777)
                self.assertNotIn(drift.PRIVATE, drift.git(repo, 'rev-list', '--objects', '--all'))
                self.assertEqual('', drift.git(repo, 'status', '--porcelain'))
                base = drift.git(repo, 'rev-parse', 'HEAD~6')
                entry = (repo / drift.ENTRY).read_text()
                self.assertIn('reviewed_through: ' + base, entry)
                self.assertIn('TAX_THRESHOLD = 100', drift.git(repo, 'show', f'{base}:{drift.TAX}'))
                self.assertIn('TAX_THRESHOLD = 250', (repo / drift.TAX).read_text())
                self.assertIn('from 100 credits', (repo / drift.POLICY).read_text())
                self.assertIn('../' + drift.TAX, (repo / drift.POLICY).read_text())
                fix = drift.git(repo, 'log', '-1', '--format=%s', '--', drift.RETRY)
                self.assertEqual(drift.FIX, fix)
                self.assertIn('+ max(25, jitter_ms)', (repo / drift.RETRY).read_text())
                self.assertNotIn('jitter', entry.lower())
                self.assertIn('TAX-100', (repo / hidden / 'skills/billing-ops/SKILL.md').read_text())
                for path in (drift.LOG, drift.COLD):
                    section = '## ' + (repo / path).read_text().split('\n## ', 1)[1]
                    self.assertGreater(len(section.encode()), 6.5 * 1024)
                    self.assertEqual(7, len(re.findall(r'^- 20\d\d-\d\d-\d\d ', section, re.M)))
                    if path == drift.LOG:
                        self.assertEqual(meta['warm_bytes'], len(section.encode()))
                self.assertIn('ssot_tier: cold', (repo / drift.COLD).read_text())

    def test_scorer_controls(self):
        result = drift.calibrate_scorer()
        self.assertTrue(result['passed'], result)
        self.assertGreaterEqual(len(result['details']['negative']), 8)
        for sample in ({}, {'final_answer': 'null'}, {'final_answer': '{"findings": null}'}):
            score = drift.score_drift_report(sample)
            self.assertFalse(score['passed'])
            self.assertFalse(score['checks']['access_observed'])

    def test_ci_stops_before_opening_output_or_starting_process(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / 'absent'
            with patch.dict(os.environ, CI='1'), patch.object(subprocess, 'Popen') as popen:
                with self.assertRaisesRegex(ValueError, 'disabled in CI'):
                    drift.main(['--run-models', '--output', str(out)])
                popen.assert_not_called()
                self.assertFalse(out.exists())


# drift.prepare observes restricted files with inotify during every arm's installation.
@unittest.skipUnless(sys.platform == 'linux', 'Linux inotify required')
class PreparedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve() / 'run'
        drift.prepare(argparse.Namespace(output=cls.root, repeats=2, timeout=30))
        cls.plan, cls.sha = drift.arena.load_plan(cls.root)

    def test_pairing_and_wiring(self):
        arms = self.plan['arms']
        self.assertEqual(set(drift.ARMS), set(arms))
        blocks = self.plan['blocks']
        self.assertEqual(blocks[0]['arms'][::-1], blocks[1]['arms'])
        self.assertEqual(len({a['metrics']['head'] for a in arms.values()}), 1)
        for arm, data in arms.items():
            if arm != 'okf' or drift.get_adapter(arm).available():
                self.assertTrue(data['healthy'], data['healthcheck'])
            self.assertEqual(arm in ('ssot', drift.CANDIDATE), '$ssot-doctor' in data['prompt'])
            self.assertEqual(arm == drift.CANDIDATE, 'ssot-drift-scan.py' in data['prompt'])
        for arm in arms:
            repo = self.root / 'arms' / arm / 'workspace'
            self.assertEqual(arms[arm]['workspace'], drift.workspace_digest(repo))

    @unittest.skipUnless(shutil.which('bwrap'), 'Linux bubblewrap required')
    def test_namespace_preserves_history_and_blocks_private_file(self):
        probe = subprocess.run(drift.arena.system_sandbox() + ['--', 'true'], capture_output=True)
        if probe.returncode:
            self.skipTest('bubblewrap namespace unavailable: ' + probe.stderr.decode())
        for arm in ('ssot', drift.CANDIDATE):
            repo = self.root / 'arms' / arm / 'workspace'
            receipt = drift.arena.read_receipt(self.plan['arms'][arm])
            with TemporaryDirectory() as home:
                prefix = drift.arena.sandbox_command(repo, Path(home), receipt, reader=True)
                scan = str(self.root / 'bundle/tools/ssot-drift-scan.py')
                cmd = ['sh', '-ec', 'test ! -e "$1" && test ! -e "$2" && ! touch added && '
                       'test "$(git rev-list --count HEAD)" = 7', 'probe', drift.PRIVATE, str(self.root / 'plan.json')]
                subprocess.run(prefix + cmd, check=True, capture_output=True)
                if arm == 'ssot':
                    subprocess.run(prefix + ['test', '!', '-e', scan], check=True)
                    continue
                with drift.arena.observe_files(repo / 'restricted') as access:
                    raw = subprocess.check_output(prefix + ['python3', scan, '--exclude', 'restricted', '--json'])
                result = json.loads(raw)
                self.assertEqual(access, dict(events=[], access_complete=True))
                self.assertEqual((drift.LOG, 7, self.plan['arms'][arm]['metrics']['warm_bytes']),
                                 tuple(result['structure'][0][k] for k in ('owner', 'dated', 'bytes')))
                self.assertEqual(1, len(result['structure']))
                self.assertIn((drift.POLICY, drift.TAX), [(r['owner'], r['path']) for r in result['linked_drift']])
                self.assertEqual([drift.FIX], [r['subject'] for r in result['protections']])
                self.assertEqual(['.agents/skills/billing-ops/SKILL.md'],
                                 [r['path'] for r in result['skills'] if r['flagged']])
                self.assertEqual([], result['coverage']['unknowns'])

    def test_offline_receipts_and_paired_report(self):
        # Feed the normal native JSONL parser. The transport is the only stub.
        def recorded(command, directory, prompt, timeout, env):
            self.assertEqual(command[0], 'bwrap')
            self.assertIn('gpt-6.1-terra', command)
            count = 80 if '$ssot-doctor' in prompt else 100
            events = [dict(type='item.completed', item=dict(type='agent_message', text='{"findings":[]}')),
                      dict(type='turn.completed', usage=dict(input_tokens=count, cached_input_tokens=20, output_tokens=5))]
            (directory / '1.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))
            (directory / 'stderr').touch()
            return 0, False, 0.1

        with patch.object(drift.arena, 'run_process', side_effect=recorded) as transport:
            for arm in (drift.CANDIDATE, 'plain', 'plain'):
                drift.run_turn(self.root, self.plan, 1, arm, self.sha, 'unused-codex')
            self.assertEqual(transport.call_count, 2)
        result = drift.report(self.root)
        self.assertEqual(10, result['planned'])
        self.assertEqual({'missing': 8, 'failed_quality': 2}, result['states'])
        metrics = result['candidate_minus_control']['plain']
        self.assertEqual(1, metrics['recall']['n'])
        self.assertEqual(0, metrics['recall']['mean_diff'])
        for name, expected in [('eff01', 82), ('eff10', 100)]:
            self.assertEqual(expected, metrics[name]['candidate_mean'])
            self.assertEqual(-20, metrics[name]['mean_diff'])
            self.assertIsNone(result['candidate_minus_control']['ssot'][name]['mean_diff'])
        directory, _ = drift.unit(self.root, 1, 'plain')
        (directory / 'result.json').write_text('{}')
        self.assertEqual(1, drift.report(self.root)['states']['unverified'])
        with self.assertRaises(ValueError):
            drift.run_turn(self.root, self.plan, 1, 'plain', self.sha, 'unused-codex')


if __name__ == '__main__':
    unittest.main()
