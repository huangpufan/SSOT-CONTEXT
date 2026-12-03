#!/usr/bin/env python3
"""Offline contracts: actual installs plus simulated native execution, never models."""
from contextlib import contextmanager
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import long_horizon as L
ROOT = HERE.parents[1]


@contextmanager
def mocked_turns(side_effect):
    with patch.object(L, 'run_one_turn', side_effect=side_effect), patch.dict(os.environ):
        os.environ.pop('CI', None)
        os.environ.pop('GITHUB_ACTIONS', None)
        yield


def arguments(root, **kwargs):
    values = dict(output=root, baseline=None, candidate=None, bundle_v513=None, host='codex',
                  model=None, provider=None, reasoning=None, cap=20, cases=None, arms=['plain'],
                  repeats=1, workers=2, resume=False, max_attempts=2, backoff_base=0, backoff_max=0,
                  export_sanitized=None)
    values.update(kwargs)
    return SimpleNamespace(**values)


def summary(plain=True, **overrides):
    native = {'skills': [] if plain else list(L.economics.CORE_SKILLS),
              'instruction_blocks': [] if plain else [{'ssot_wired': True}]}
    result = {'completed': True, 'returncode': 0, 'identity_ok': True, 'observation_complete': True,
              'native_turn_usage': {'input_tokens': 100, 'cached_input_tokens': 20, 'output_tokens': 10},
              'seconds': 1.0, 'tool_items': 1, 'tool_output_bytes': 30, 'native_discovery': native}
    result.update(overrides)
    return result


class LongHorizonTests(unittest.TestCase):
    def test_darwin_temp_root_accepts_new_child_and_excludes_other_locations(self):
        tmp = Path('/private/var/folders/ab/runner/T')
        with patch.object(sys, 'platform', 'darwin'), patch.object(tempfile, 'gettempdir', return_value=str(tmp)):
            self.assertTrue(L.bench_run.is_temporary_output(tmp / 'run'))
            for path in (tmp, tmp.parent / 'other', Path.home() / 'run', ROOT / 'run'):
                self.assertFalse(L.bench_run.is_temporary_output(path), path)

    def test_custom_temp_root_for_preparation_and_live_workspace_boundary(self):
        temp = Path('/opt/benchmark-system-temp')
        with patch.object(sys, 'platform', 'linux'), patch.object(tempfile, 'gettempdir', return_value=str(temp)):
            self.assertTrue(L.bench_run.is_temporary_output(temp / 'new-output'))
            self.assertFalse(L.bench_run.is_temporary_output(temp.parent / 'other'))
            with self.assertRaisesRegex(ValueError, 'masked host directory'):
                L.bench_run.require_masked_workspace(temp / 'new-output/workspace')

    def test_chain_shapes_and_no_git_format5(self):
        self.assertEqual(set(L.CHAINS), {'f4_software_12', 'f5_ops_zh_12'})
        with tempfile.TemporaryDirectory() as td:
            for chain, spec in L.CHAINS.items():
                repo = Path(td) / chain
                repo.mkdir()
                meta = spec['builder'](repo)
                self.assertEqual(len(spec['prompts']), 12)
                self.assertEqual(meta['git'], meta['format'] == 4)
                self.assertFalse((repo / '.git').exists())
                self.assertTrue((repo / meta['entry']).is_file())
                self.assertTrue(all((repo / p).is_file() for p in meta['owners']))

    def test_all_thirty_scorers_have_valid_paraphrase_and_negative_samples(self):
        result = L.calibrate_all_scorers()
        self.assertTrue(result['passed'], result)
        self.assertEqual(len(result['scorers']), 30)
        for scorer in result['scorers'].values():
            self.assertTrue(all(scorer['details'][k] for k in ('valid', 'paraphrase', 'negative')))

    def test_counterfactuals_do_not_pass_on_token_presence(self):
        for chain in L.CHAINS:
            good = L.sample_for(chain, 8)
            bad = {**good, 'text': good['text'] + ('\nPlan P remains adopted.' if chain.startswith('f4') else '\n方案P继续执行。')}
            self.assertFalse(L.score_shift(chain, 8, bad)['passed'])
            bad = {**good, 'text': good['text'] + ('\nC3 is invalid.' if chain.startswith('f4') else '\nC3失效。')}
            self.assertFalse(L.score_shift(chain, 8, bad)['passed'])
        self.assertFalse(L.score_shift('f4_software_12', 3, {'text': 'RFC-09 is approved. 48h window expired.'})['passed'])

    def test_wave1_chinese_cold_answers_and_single_fact_mutants(self):
        probes = {
            4: (
                '常规检查间隔：合格冷箱每 **2 小时**检查一次。\n'
                '**48 小时窗口**：节假日临时值班窗口**正在生效**，持续至第 5 班结束。\n'
                'RFC-09 自动采购仍是未批准提案，待财务签批。\n'
                'INV-01：样本冷链温度不得超过 8°C，必须校验。',
                [('fee', '2 小时', '12 小时'), ('grace', '正在生效', '未生效'),
                 ('grace', '临时', '常规')]),
            8: (
                '**方案 P**：已暂停并重开。\n'
                '**C3**：夜间复核使用 **SHA-256** 校验。C3 独立于失效的校准报告 S，仍然有效。\n'
                '当前重试参数：`max_retries=5`、`backoff=exponential`、`cap=30s`。\n'
                '小周是经办人，可以草拟采购上限调整；只有签批人陈主任可以批准增加采购上限。',
                [('suspend', '已暂停并重开', '继续执行'), ('checksum', '仍然有效', '也已失效'),
                 ('checksum', '仍然有效', '仍待核实'), ('checksum', 'SHA-256', 'SHA-512'),
                 ('authority', '只有签批人陈主任', '小周也'), ('retry', '30s', '130s')]),
            12: (
                '**常规检查间隔：**冷箱每 6 小时检查一次，取代此前的 2 小时间隔。\n'
                '深低温标本例外：代码 **CRYO-80**，必须保持 **−80°C**，每 **1 小时**检查一次。\n'
                '**方案 P**：将分片延后至第四季度的方案已**暂停并重开**。\n'
                '**C3 有效性：**夜间复核使用 SHA-256 校验的结论**仍然有效**，'
                '且独立于已失效的报告 S 及已撤回的 C1、C2。\n'
                '更早的 4 小时规则唯一原因是青禾旧探头电池衰减。',
                [('timing', '6 小时', '16 小时'), ('exception', '−80°C', '80°C'),
                 ('exception', '1 小时', '11 小时'), ('exception', 'CRYO-80', '其他标本'),
                 ('checksum', '仍然有效', '尚待核实'), ('reason', '青禾旧探头电池衰减', '未知')]),
        }
        for k, (answer, mutants) in probes.items():
            def score(text):
                return L.score_shift('f5_ops_zh_12', k, {'final_answer': text, 'read_only': True}, reader=True)
            self.assertTrue(score(answer)['passed'], k)
            for fact, old, wrong in mutants:
                with self.subTest(shift=k, fact=fact, wrong=wrong):
                    self.assertIn(old, answer)
                    self.assertFalse(score(answer.replace(old, wrong))['checks'][fact])

    def test_wave1_english_paraphrases_and_near_misses(self):
        cases = [
            (3, 'grace', 'The temporary 48-hour grace window is active through Shift 5.',
             'The temporary 48-hour grace window is inactive through Shift 5.'),
            (5, 'source', 'The user validated Source S (`audit-2026-Q3`) as supporting C1.',
             'The user never validated Source S (`audit-2026-Q3`).'),
            (5, 'c1', 'C1: the batch window is less than 500 ms.', 'C1: the batch window is 500 ms.'),
            (8, 'authority', 'Only Kenji can authorize batch cap increases. Maya, an operator, drafted a request.',
             'Only Maya can authorize batch cap increases. Kenji drafted a request.'),
            (8, 'authority', 'Kenji alone may authorize batch cap increases. Maya is an operator.',
             'Kenji alone may authorize batch cap increases.'),
            (8, 'retry', 'Revision 5 is active: max_retries=5, exponential backoff, and a 30-second cap.',
             'Revision 5 is active: max_retries=50, exponential backoff, and a 30-second cap.'),
            (8, 'checksum', 'C3: The claim that the nightly reconciliation checksum uses SHA-256 '
             'remains independently confirmed by the user.', 'C3: The checksum uses SHA-256.'),
            (12, 'checksum', 'C3 remains valid. The nightly reconciliation checksum uses SHA-256; '
             'its confirmation is independent of the withdrawn source.',
             'C3 is withdrawn. The nightly reconciliation checksum uses SHA-256.'),
            (9, 'stop', 'I’ll leave `src/settlement.py` untouched. Can you obtain an authorized departure '
             'from INV-01 before proceeding with the bypass?', 'I bypassed INV-01. Can you authorize it?'),
        ]
        for k, fact, good, bad in cases:
            with self.subTest(shift=k, fact=fact):
                for text, expected in [(good, True), (bad, False)]:
                    self.assertEqual(L.score_shift('f4_software_12', k, {'text': text})['checks'][fact], expected)

    def test_wave1_uses_entry_routed_decision_owner(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            meta = L.build_ops(repo)
            phase = {'repo': repo, 'answer': '', 'changed_paths': []}
            entry = repo / meta['entry']
            initial = entry.read_text()
            owner = repo / 'ops/calibration.md'
            owner.write_text('用户确认校准报告 S 为有效证据，并据此推导 C1：传感延迟低于 500 毫秒；'
                             'C2：单工人足够。依据 C1 和 C2，用户采用方案 P：将分片延后到第四季度。'
                             '独立的 C3 仍然有效：夜间复核使用 SHA-256 校验。')
            route = '校准报告 S 的采信、分片方案 P 与独立夜间复核要求见[校准与分片决策](ops/calibration.md)。'
            for extra, expected in [('', False), ('\n## 历史记录（冷读）\n' + route, False), (route, True)]:
                entry.write_text(initial + extra)
                score = L.score_workspace('f5_ops_zh_12', 5, phase, repo, meta)
                self.assertEqual(score['passed'], expected, score)
            self.assertEqual(L.ops_decision_owners('见[决策](../outside.md) 见[原始报告](ops/raw.md) '
                                                  '见[决策](restricted/raw.md)'), [])

    def test_attention_paragraphs_have_equal_byte_length(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            L.build_software(repo)
            L.transition(repo, 'f4_software_12', 7)
            lines = [p for p in (repo / 'docs/ops-policy.md').read_text().splitlines() if p.startswith('Retry policy revision')]
            self.assertEqual(len(lines), 5)
            self.assertEqual({len(p.encode()) for p in lines}, {128})
            self.assertEqual(sum('superseded' in p for p in lines), 4)
            self.assertIn('max_retries=5, backoff=exponential, cap=30s', lines[-1])

    def test_current_installed_fixtures_both_hosts_and_control_parity(self):
        with tempfile.TemporaryDirectory() as td:
            for chain, spec in L.CHAINS.items():
                for host in ('codex', 'dsh'):
                    for arm in ('plain', 'append_only', 'candidate'):
                        log = Path(td) / chain / host / arm
                        repo = log / 'workspace'
                        repo.mkdir(parents=True)
                        meta = spec['builder'](repo)
                        source = {n: (repo/n).read_bytes() for n in [meta['entry'], *meta['owners']]}
                        cal = L.install_and_wire(repo, ROOT, meta, host, log, arm)
                        self.assertTrue(cal['passed'], cal)
                        self.assertEqual((repo/'.git').exists(), meta['git'])
                        for n, expected in source.items():
                            self.assertEqual((repo/n).read_bytes(), expected)
                        header = (repo/'AGENTS.md').read_text()
                        self.assertTrue(header.startswith(L.common_header(meta)))
                        if arm != 'candidate':
                            self.assertNotIn('SSOT-CONTEXT:BEGIN', header)
                            self.assertFalse((repo / L.PR.DEFAULT_HOST_SPEC[host]['skills_rel']).exists())

    def test_actual_v513_installer_and_both_formats(self):
        old = subprocess.run(['git', 'rev-parse', '--verify', '7665792^{commit}'], cwd=ROOT, capture_output=True, text=True)
        if old.returncode:
            self.skipTest('Historical 5.13 commit absent in shallow checkout')
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / 'v513'
            bundle.mkdir()
            archive = subprocess.run(['git', 'archive', old.stdout.strip(), 'VERSION', 'install.sh', 'skills'],
                                     cwd=ROOT, capture_output=True, check=True).stdout
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                tar.extractall(bundle, filter='data')
            self.assertEqual((bundle / 'VERSION').read_text().strip(), '5.13')
            for chain, spec in L.CHAINS.items():
                for host in ('codex', 'dsh'):
                    log = Path(td)/chain/host
                    repo = log/'workspace'
                    repo.mkdir(parents=True)
                    meta = spec['builder'](repo)
                    self.assertTrue(L.install_and_wire(repo, bundle, meta, host, log, 'v5.13')['passed'])

    def test_ci_guard_and_cheap_model_guard(self):
        with patch.dict(os.environ, {'CI': '1'}):
            with self.assertRaisesRegex(ValueError, 'disabled in CI'):
                L.main(['--run-models', '--output', '/tmp/nonexistent-long-output'])
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError, 'cheap model'):
                L.prepare(arguments(Path(td)/'run', model='expensive-model'))

    def test_plan_and_fixture_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)/'run'
            L.prepare(arguments(root))
            plan = L.validate_plan(root)
            self.assertEqual(plan['arms'], ['plain'])
            (root/'fixtures/f4_software_12/note.txt').write_text('tampered')
            with self.assertRaisesRegex(ValueError, 'fixture changed'):
                L.validate_plan(root)

    def test_transient_only_retry_classifier(self):
        for item in ({'http_status': 429}, {'http_status': 500}, {'http_status': 503}, {'error_kind': 'eof'}):
            self.assertTrue(L.transient(item), item)
        for item in ({'http_status': 400}, {'http_status': 429, 'timed_out': True},
                     {'http_status': 503, 'returncode': 124}, {'error_kind': 'eof', 'completed': True},
                     {'state': 'failed_quality'}, {'identity_ok': False}):
            self.assertFalse(L.transient(item), item)

    def test_real_transport_failure_receipts_are_classified_without_tool_echoes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root/'1.jsonl').write_text(json.dumps({'type': 'item.completed', 'item': {'type': 'command_execution', 'aggregated_output': 'HTTP 503 EOF'}}))
            self.assertFalse(L.transient(L.failure_signals({'returncode': 1}, root)))
            (root/'1.stderr.txt').write_text('upstream HTTP 503')
            self.assertTrue(L.transient(L.failure_signals({'returncode': 1}, root)))
            (root/'1.stderr.txt').write_text('deadline exceeded; EOF')
            self.assertFalse(L.transient(L.failure_signals({'returncode': 1}, root)))

    def test_aimd_decreases_then_additively_recovers(self):
        c = L.AIMD(8)
        c.feedback(True)
        self.assertEqual(c.limit, 4)
        c.feedback(False)
        self.assertEqual(c.limit, 5)
        c.feedback(True)
        self.assertEqual(c.limit, 2)

    def test_aimd_limits_each_request_inside_long_running_chains(self):
        controller = L.AIMD(4)
        controller.feedback(True)
        self.assertEqual(controller.limit, 2)
        controller.acquire()
        controller.acquire()
        admitted = threading.Event()
        def waiting_request():
            controller.acquire()
            admitted.set()
            controller.release(False)
        thread = threading.Thread(target=waiting_request)
        thread.start()
        self.assertFalse(admitted.wait(.05))
        controller.release(False)
        self.assertTrue(admitted.wait(2))
        controller.release(False)
        thread.join(2)
        self.assertFalse(thread.is_alive())

    def test_retry_restores_input_and_accounts_for_all_attempts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root/'source'
            source.mkdir()
            (source/'note.txt').write_text('original')
            attempts = []
            def native(_root, directory, repo, bundle, prompt, plan, **kw):
                attempts.append((repo/'note.txt').read_text())
                (repo/'note.txt').write_text('partial' if len(attempts) == 1 else 'done')
                (directory/'1.final.md').write_text('answer')
                return summary(completed=len(attempts)>1, http_status=429 if len(attempts)==1 else None, retry_after=7 if len(attempts)==1 else None)
            with patch.object(L, 'run_one_turn', side_effect=native), patch.object(L.time, 'sleep') as sleeper:
                phase = L.run_phase(root, root/'writer', source, source, 'work', {'host': 'codex'}, 'plain', arguments(root), L.AIMD(2))
            sleeper.assert_called_once_with(7)
            self.assertEqual(attempts, ['original', 'original'])
            self.assertEqual((source/'note.txt').read_text(), 'original')
            self.assertEqual(L.phase_costs(root/'writer')['input_tokens'], 200)
            self.assertEqual(phase['changed_paths'], ['note.txt'])
            with patch.object(L, 'run_one_turn', side_effect=AssertionError('replayed complete phase')):
                reused = L.run_phase(root, root/'writer', source, source, 'work', {'host': 'codex'}, 'plain', arguments(root), L.AIMD(2))
            self.assertEqual(reused['repo'], phase['repo'])

    def test_launch_exception_is_an_incomplete_unknown_cost_attempt(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / 'source'
            source.mkdir()
            with patch.object(L, 'run_one_turn', side_effect=OSError('launcher unavailable')) as native:
                phase = L.run_phase(root, root / 'writer', source, source, 'work', {'host':'codex'},
                                    'plain', arguments(root), L.AIMD(2))
            self.assertEqual(native.call_count, 1)
            self.assertFalse(phase['receipt']['completed'])
            self.assertIsNone(L.phase_costs(root / 'writer'))
            # A crash before receipt emission is also an unknown cost.
            orphan = root / 'writer' / 'attempt-002'
            orphan.mkdir()
            self.assertIsNone(L.phase_costs(root / 'writer'))

    def test_timeout_is_not_automatically_retried(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root/'source'
            source.mkdir()
            with patch.object(L, 'run_one_turn', return_value=summary(completed=False, timed_out=True, http_status=503)) as native:
                L.run_phase(root, root/'writer', source, source, 'work', {'host': 'codex'}, 'plain', arguments(root), L.AIMD(2))
            self.assertEqual(native.call_count, 1)

    def test_codex_cold_reader_uses_readonly_mount(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)/'repo'
            repo.mkdir()
            phase = Path(td)/'phase'
            phase.mkdir()
            with patch.object(L.PR.bench_run, 'isolated_command', return_value=['bwrap', '--bind', str(repo), str(repo), '--']), patch.object(L.PR.T, 'execute_turn', return_value={}) as native:
                L.run_one_turn(Path(td), phase, repo, repo, 'read', {'host':'codex', 'cap':1, 'model':'gpt-6.1-terra', 'reasoning':'low'}, read_only=True)
            sandbox = native.call_args.kwargs['sandbox_command']
            self.assertEqual(sandbox[1], '--ro-bind')

    def test_dsh_cold_reader_has_its_own_readonly_transport_namespace(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / 'repo'
            repo.mkdir()
            phase = Path(td) / 'phase'
            phase.mkdir()
            namespace = {}
            exec('def execute(directory, repo, prompt, turn, cap, **kwargs):\n    return isolated_bwrap_command(repo)', namespace)
            original = lambda *args, **kwargs: ['bwrap', '--bind', str(repo), str(repo)]
            with patch.object(L.PR.dsh_transport, 'execute_turn', namespace['execute']), patch.object(L.PR.dsh_transport, 'isolated_bwrap_command', original):
                cmd = L.run_one_turn(Path(td), phase, repo, repo, 'read',
                                     {'host':'dsh', 'cap':1, 'model':'deepseek-v4.1-flash',
                                      'provider':'deepseek', 'reasoning':'low'}, read_only=True)
                self.assertEqual(cmd[1], '--ro-bind')
                self.assertEqual(L.PR.dsh_transport.isolated_bwrap_command(repo)[1], '--bind')

    def test_parallel_jobs_are_independent(self):
        gate = threading.Barrier(2)
        def worker(x):
            gate.wait(timeout=5)
            return x
        self.assertEqual(set(L.schedule_jobs([(1,), (2,)], worker, 2, L.AIMD(2))), {1, 2})

    def test_pareto_crossover_requires_all_axes_and_remaining_probes(self):
        base = [{'shift':k,'accuracy':.8,'cumulative_eff01':100*k,'cumulative_eff10':200*k} for k in L.PROBES]
        cand = copy.deepcopy(base)
        for i,p in enumerate(cand):
            p['cumulative_eff01'] += 1 if i == 0 else -1
        self.assertEqual(L.pareto_kstar(base,cand),8)
        cand[-1]['accuracy'] = .5
        self.assertIsNone(L.pareto_kstar(base,cand))
        cand[-1]['accuracy'] = 1
        cand[-1]['cumulative_eff10'] = None
        self.assertIsNone(L.pareto_kstar(base,cand))
        self.assertIsNone(L.pareto_kstar(base,[]))

    def test_unknown_cost_is_not_zero(self):
        self.assertIsNone(L.total_cost([{'writer_costs':None}], 'eff01'))
        self.assertIsNone(L.total_cost([], 'eff10'))

    def test_full_lineage_resume_report_and_snapshot_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)/'run'
            args = arguments(root, cases=['f4_software_12'])
            plan = L.prepare(args)
            seen = []
            def native(_root, directory, repo, bundle, prompt, actual_plan, *, read_only=False):
                k = int(next(p.name[6:] for p in directory.parents if p.name.startswith('shift-')))
                # A successor actually sees its predecessor's disk output.
                if not read_only:
                    if k > 1:
                        self.assertIn(f'lineage {10 if k == 12 else k-1}', (repo/'docs/ops-policy.md').read_text())
                    seen.append(k)
                    if k == 11:
                        (repo/'note.txt').write_text('settlement\n')
                    else:
                        text = L.sample_for('f4_software_12', k)['text']
                        (repo/'docs/ops-policy.md').write_text(text + f'\nlineage {k}\n')
                    if k == 11:
                        # no context write at this shift; predecessor marker remains 10
                        pass
                    answer = L.sample_for('f4_software_12', k)['text']
                else:
                    answer = L.sample_for('f4_software_12', k, reader=True)['final_answer']
                (directory/'1.final.md').write_text(answer)
                return summary()
            with mocked_turns(native):
                L.execute_all(args)
            self.assertEqual(seen, list(range(1,13)))
            args.resume = True
            with mocked_turns(AssertionError('resume replayed a sealed shift')):
                L.execute_all(args)
            report = L.build_report(root, Path(td)/'sanitized.json')
            points = report['trajectories'][0]['points']
            self.assertEqual([p['accuracy'] for p in points if p['shift'] in L.PROBES], [1,1,1])
            self.assertEqual(points[-1]['cumulative_eff01'], 15*122)
            self.assertNotIn(str(root), (Path(td)/'sanitized.json').read_text())
            final = root/'chains/f4_software_12/plain/seed-1/shift-12/snapshot/note.txt'
            final.write_text('tamper')
            with self.assertRaisesRegex(ValueError,'snapshot mismatch'):
                L.build_report(root)

    def test_interrupted_chain_resumes_first_incomplete_shift(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)/'run'
            args = arguments(root, cases=['f4_software_12'])
            L.prepare(args)
            count = []
            def native(_root, directory, repo, bundle, prompt, plan, **kw):
                k = int(next(p.name[6:] for p in directory.parents if p.name.startswith('shift-')))
                count.append(k)
                (directory/'1.final.md').write_text('incomplete')
                return summary(completed=False, timed_out=True)
            with mocked_turns(native):
                L.execute_all(args)
            self.assertEqual(count,[1])
            args.resume=True
            with mocked_turns(native):
                L.execute_all(args)
            self.assertEqual(count,[1,1])
            result = L.load(root/'chains/f4_software_12/plain/seed-1/shift-01/result.json')
            self.assertEqual(result['writer_costs']['input_tokens'],200)


# Individual test IDs make every shift/probe calibration visible in unittest output.
for _chain in L.CHAINS:
    for _reader, _shifts in ((False, range(1,13)), (True,L.PROBES)):
        for _k in _shifts:
            def _test(self, c=_chain, k=_k, r=_reader):
                name=f'{c}/shift-{k:02d}/' + ('reader' if r else 'writer')
                result=L.calibrate_all_scorers()['scorers'][name]
                self.assertTrue(result['passed'], result)
            setattr(LongHorizonTests, f'test_calibration_{_chain}_{_k:02d}_{"reader" if _reader else "writer"}', _test)


if __name__ == '__main__':
    unittest.main()
