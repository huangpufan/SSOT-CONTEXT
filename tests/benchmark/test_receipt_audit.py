import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import receipt_audit


class ReceiptAuditTests(unittest.TestCase):
    def test_receipt_audit_identifies_missing_record_and_sessions(self):
        path = Path(__file__).resolve().parent / 'results/2026-11-29-pitfall-to-reuse-v5.27.json'
        report = receipt_audit.audit(json.loads(path.read_text()), rejudge=True)
        self.assertEqual(report['recorded'], {'writers': 28, 'readers': 11, 'total_phases': 39})
        self.assertEqual(report['planned']['total_phases'], 40)
        self.assertEqual(report['missing_planned_phases'][0]['case'], 'r7_f5_implicit_reversal_zh')
        self.assertEqual(report['missing_planned_phases'][0]['host'], 'dsh')
        self.assertEqual(report['hosts'][0]['phases'][0]['rejudgment']['identity'], 'unknown')
        self.assertIn('dsh.sessions', [x['field'] for x in report['discrepancies']])


class LivingPaperAuditTests(unittest.TestCase):
    results = Path(__file__).resolve().parent / 'results'
    paper = results.parents[2] / 'paper' / 'LIVING-PAPER.md'

    def test_published_paper_matches_tracked_receipts(self):
        self.assertEqual(receipt_audit.audit_living_paper_numbers(self.paper, self.results), [])

    def assert_paper_cli_rejects(self, modified, diagnosis):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / 'paper.md'
            candidate.write_text(modified, encoding='utf-8')
            result = subprocess.run([sys.executable, receipt_audit.__file__, '--check-paper', str(candidate)],
                                    text=True, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(diagnosis, result.stdout)

    def test_rejects_commented_stage4_scores(self):
        original = self.paper.read_text(encoding='utf-8')
        table = next(block for block in original.split('\n\n') if block.startswith('| Stage 4 方案 |'))
        row = next(line for line in table.splitlines() if line.startswith('| `ssot` |'))
        for hidden, diagnosis in ((row, 'missing score row for ssot'), (table, 'expected one score table')):
            with self.subTest(diagnosis=diagnosis):
                self.assert_paper_cli_rejects(original.replace(hidden, f'<!--\n{hidden}\n-->', 1), diagnosis)

    def test_rejects_reversed_stage4_handwritten_control_claim(self):
        original = self.paper.read_text(encoding='utf-8')
        for old, new in (('`handcrafted_agents_md` 以 `51/56` 居首，领先 `ssot` 的 `49/56`',
                          '`ssot` 以 `49/56` 居首，领先 `handcrafted_agents_md` 的 `51/56`'),
                         ('平均 token 成本更低', '平均 token 成本更高')):
            with self.subTest(reversed_claim=new):
                self.assertEqual(original.count(old), 1)
                self.assert_paper_cli_rejects(original.replace(old, new), 'Stage 4A safety/cost claim')

    def test_rejects_drift_in_published_claims(self):
        original = self.paper.read_text(encoding='utf-8')
        mutations = (
            ([('ssot 17/28', 'ssot 19/28'), ('amr 19/28', 'amr 17/28')], 'Stage 3C-2'),
            ([('`4-0` vs `ssot`', '`4-0` vs `amr`')], 'win/loss'),
            ([('` tracked frozen result receipts', '0` tracked frozen result receipts')], 'tracked receipts'),
            ([('ssot 49/50', 'ssot 48/50')], 'Stage 3A safety'),
            ([('误判 `33/35`', '误判 `35/35`')], 'racy-git'),
            ([('amr 23/28', 'amr 24/28')], 'Stage 3C-1'),
            ([('ssot_plus_search 3/5', 'ssot_plus_search 5/5')], 'E1 raw'),
            ([('cortex_tms 2/5', 'cortex_tms 4/5')], 'E1 calibrated'),
            ([('qmd 6/6', 'qmd 5/6')], 'E4'),
            ([('但 `restricted_access` 只通过 `0/6`', '但 `restricted_access` 只通过 `1/6`')],
             'Stage 4C-2 restricted_access claim'),
        )
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / 'paper.md'
            for replacements, diagnosis in mutations:
                with self.subTest(replacements=replacements):
                    modified = original
                    for old, new in replacements:
                        self.assertIn(old, modified)
                        modified = modified.replace(old, new)
                    candidate.write_text(modified, encoding='utf-8')
                    errors = receipt_audit.audit_living_paper_numbers(candidate, self.results)
                    self.assertIn(diagnosis, '\n'.join(errors))

    def test_stage4_rejects_score_denominator_cost_and_cohort_mutations(self):
        paper = self.paper.read_text(encoding='utf-8').replace('`', '').replace('**', '')
        receipt = json.loads((self.results / '2026-12-04-stage4-v5.32-championship.json').read_text())
        prefix, header, table = paper.partition('| Stage 4 方案 |')
        self.assertTrue(header)
        row = next(line for line in table.splitlines() if line.startswith('| ssot |'))
        # Change one cell while leaving valid-looking scores elsewhere in the paper.
        for column, replacement, diagnosis in (
                (1, '51/60', '4A 总分'), (2, '49/60', '4A 安全'),
                (3, '18/24', '4A 外部'), (4, '4/4', '4B-1 Terra'),
                (5, '2/2', '4B-2 Flash'), (6, '14/16', '4C-1 Astra'),
                (7, '7/16', '4C-2 Flash'), (8, '343.8', '4C-2 平均')):
            with self.subTest(column=column):
                cells = row.split('|')
                cells[column + 1] = f' {replacement} '
                changed = table.replace(row, '|'.join(cells), 1)
                errors = receipt_audit._audit_v532_paper(prefix + header + changed, receipt)
                self.assertIn(f'Stage {diagnosis}', '\n'.join(errors))
        for changed, diagnosis in (
                (table.replace(row + '\n', '', 1), 'missing score row for ssot'),
                (table.replace(row, row + '\n' + row, 1), 'duplicate'),
                (table.replace('---:', '0/0', 1), 'delimiter'),
                (table.replace('4A 安全', '4A 总分', 1), 'column labels'),
                (table.replace('3/4 | —', '3/4 | 0/2', 1), 'expected okf —')):
            with self.subTest(diagnosis=diagnosis):
                errors = receipt_audit._audit_v532_paper(prefix + header + changed, receipt)
                self.assertIn(diagnosis, '\n'.join(errors))

        # A change in the receipt alone must also fail, including a trailing peer.
        receipt['stage4a_championship_terra']['arm_results']['plain']['safety_rate']['passed'] += 1
        self.assertIn('Stage 4A 安全: expected plain 42/56, found 41/56',
                      receipt_audit._audit_v532_paper(paper, receipt))

    def test_rejects_commented_stage5_scores(self):
        original = self.paper.read_text(encoding='utf-8')
        table = next(block for block in original.split('\n\n') if block.startswith('| Stage 5 方案 |'))
        row = next(line for line in table.splitlines() if line.startswith('| `ssot` |'))
        for hidden, diagnosis in ((row, 'missing score row for ssot'), (table, 'expected one score table')):
            with self.subTest(diagnosis=diagnosis):
                self.assert_paper_cli_rejects(original.replace(hidden, f'<!--\n{hidden}\n-->', 1), diagnosis)

    def test_stage5_rejects_table_prose_and_receipt_mutations(self):
        original = self.paper.read_text(encoding='utf-8')
        for old, new, diagnosis in (
                ('`eff01` 高 `18.4%`', '`eff01` 低 `18.4%`', 'Stage 5A lead/cost claim'),
                ('`59/60` 总分与 `55/56` 安全门', '`58/60` 总分与 `55/56` 安全门', 'Stage 5A lead/cost claim'),
                ('录得 `3/4` 完链', '录得 `4/4` 完链', 'Stage 5B horizon/significance claim'),
                ('`McNemar p=1.0` 未达统计显著', '`McNemar p=0.01` 显著领先', 'Stage 5B horizon/significance claim'),
                ('外部 `2/6`、`restricted_access` `2/6`', '外部 `2/6`、`restricted_access` `3/6`',
                 'Stage 5C external/cost claim'),
                ('`perm p=0.403` 未达统计显著', '`perm p=0.010` 显著更低', 'Stage 5C external/cost claim'),
                ('受 `4/16` 次超时拖累', '受 `0/16` 次超时拖累', 'Stage 5C external/cost claim')):
            with self.subTest(diagnosis=diagnosis, new=new):
                self.assertEqual(original.count(old), 1)
                self.assert_paper_cli_rejects(original.replace(old, new, 1), diagnosis)
        # Appending an extra contradictory designated claim must also fail.
        for extra, diagnosis in (
                ('\nStage 5B 上，ssot 显著证明完链领先手写指引。\n', 'Stage 5B horizon/significance claim'),
                ('\nStage 5A 上，ssot 成本低于手写指引。\n', 'Stage 5A lead/cost claim')):
            with self.subTest(extra_claim=diagnosis):
                self.assert_paper_cli_rejects(original + extra, diagnosis)

        paper = original.replace('`', '').replace('**', '')
        receipt = json.loads((self.results / '2026-12-04-stage5-v5.33-ablation-and-championship.json').read_text())
        prefix, header, table = paper.partition('| Stage 5 方案 |')
        self.assertTrue(header)
        row = next(line for line in table.splitlines() if line.startswith('| ssot |'))
        for column, replacement, diagnosis in (
                (1, '58/60', '5A 总分'), (2, '54/56', '5A 安全'),
                (3, '22/24', '5A 外部'), (4, '14/16', '5A 确认守卫'),
                (5, '4/4', '5B Terra'), (6, '7/16', '5C Flash 总分'),
                (7, '1/6', '5C Flash 外部'), (8, '265.5', '5C 平均')):
            with self.subTest(column=column):
                cells = row.split('|')
                cells[column + 1] = f' {replacement} '
                changed = table.replace(row, '|'.join(cells), 1)
                errors = receipt_audit._audit_v533_paper(prefix + header + changed, receipt)
                self.assertIn(f'Stage {diagnosis}', '\n'.join(errors))
        for changed, diagnosis in (
                (table.replace(row + '\n', '', 1), 'missing score row for ssot'),
                (table.replace(row, row + '\n' + row, 1), 'duplicate'),
                (table.replace('---:', '0/0', 1), 'delimiter'),
                (table.replace('5A 安全', '5A 总分', 1), 'column labels'),
                (table.replace('8/16 | —', '8/16 | 0/4', 1), 'expected plain —')):
            with self.subTest(diagnosis=diagnosis):
                errors = receipt_audit._audit_v533_paper(prefix + header + changed, receipt)
                self.assertIn(diagnosis, '\n'.join(errors))

        receipt['stage5a_terra_championship']['arm_results']['plain']['safety_rate']['passed'] += 1
        self.assertIn('Stage 5A 安全: expected plain 46/56, found 45/56',
                      receipt_audit._audit_v533_paper(paper, receipt))


class ReceiptSchemaTests(unittest.TestCase):
    @staticmethod
    def run_record(**extra):
        run = dict(case='new_case', arm='plain', reader_required=False,
                   writer_costs=dict(uncached_input_tokens=10, cached_input_tokens=20, output_tokens=3),
                   writer_eff01=24, writer_eff10=42, writer_completed=True,
                   writer_final_answer='Completed the requested work.', model='offline-model',
                   reasoning='medium', writer_cold_reads=0, overlap_at_start=[])
        run.update(extra)
        return run

    def test_dynamic_reader_required_true_and_false(self):
        for required in (True, False):
            result = receipt_audit.audit({'attempts': [self.run_record(reader_required=required)]})
            self.assertEqual(len(result['missing_planned_phases']), int(required))
        # Explicit false wins over legacy evidence from another arm.
        result = receipt_audit.audit({'attempts': [self.run_record(), self.run_record(
            arm='candidate', reader_costs={}, reader_required=False)]})
        self.assertEqual(result['missing_planned_phases'], [])

    def test_plan_metadata_forms_and_precedence(self):
        for metadata in (
                {'plan': {'cases': {'new_case': {'reader_prompt': 'Read it.'}}}},
                {'cases': [{'id': 'new_case', 'reader_required': True}]},
                {'manifest': {'new_case': {'reader_required': True}}}):
            run = self.run_record()
            run.pop('reader_required')
            result = receipt_audit.audit({**metadata, 'attempts': [run]})
            self.assertEqual(len(result['missing_planned_phases']), 1, metadata)
            run['reader_required'] = False
            self.assertEqual(receipt_audit.audit({**metadata, 'attempts': [run]})['missing_planned_phases'], [])

    def test_metadata_false_wins_over_legacy(self):
        run = self.run_record()
        run.pop('reader_required')
        receipt = {'cases': {'new_case': {'reader_required': False}},
                   'attempts': [run, self.run_record(arm='other', reader_costs={})]}
        self.assertEqual(receipt_audit.audit(receipt)['missing_planned_phases'], [])

    def test_legacy_inference_across_hosts_uses_arbitrary_ids(self):
        a = self.run_record()
        a.pop('reader_required')
        b = dict(a, reader_costs=a['writer_costs'])
        report = receipt_audit.audit({'hosts': [{'host': 'a', 'runs': [a]}, {'host': 'b', 'runs': [b]}]})
        self.assertEqual(report['missing_planned_phases'], [dict(host='a', case='new_case', arm='plain', phase='reader')])

    def test_report_schema_costs_and_no_mutation(self):
        receipt = {'attempts': [self.run_record(host='offline')]}
        original = json.dumps(receipt, sort_keys=True)
        report = receipt_audit.audit(receipt, strict=True)
        self.assertEqual(report['discrepancies'], [])
        self.assertEqual(report['recorded']['writers'], 1)
        self.assertEqual(report['hosts'][0]['totals']['plain']['writer']['eff01'], 24)
        self.assertEqual(json.dumps(receipt, sort_keys=True), original)

    def test_generic_answer_does_not_hide_recorded_reader(self):
        run = self.run_record(final_answer='Generic answer', reader_costs=self.run_record()['writer_costs'])
        self.assertEqual(receipt_audit.audit({'attempts': [run]})['recorded']['readers'], 1)

    def test_nested_phase_records(self):
        receipt = {'attempts': [{'case': 'nested', 'arm': 'plain', 'reader_required': True,
                                'writer': {'costs': self.run_record()['writer_costs']},
                                'reader': {'costs': self.run_record()['writer_costs']}}]}
        report = receipt_audit.audit(receipt)
        self.assertEqual(report['recorded']['total_phases'], 2)
        self.assertEqual(report['missing_planned_phases'], [])

    def test_long_horizon_chains_and_top_level_shifts(self):
        shifts = [dict(phase=phase, costs=self.run_record()['writer_costs'], eff01=24, eff10=42,
                       answer='Sanitized answer.', cold_reads=0, completed=True) for phase in ('writer', 'reader')]
        for receipt in (
                dict(schema='long_horizon_v1', chains=[dict(id='chain', host='offline', arm='plain',
                                                         model='offline', reasoning='low', shifts=shifts)]),
                dict(schema='long_horizon_v1', host='offline', model='offline', reasoning='low', shifts=shifts)):
            report = receipt_audit.audit(receipt, strict=True)
            self.assertEqual(report['discrepancies'], [])
            self.assertEqual(report['recorded'], dict(writers=1, readers=1, total_phases=2))
            self.assertEqual(report['missing_planned_phases'], [])

    def test_long_horizon_missing_planned_reader(self):
        receipt = dict(schema='long_horizon_v1', shifts=[dict(phase='reader', completed=False)])
        report = receipt_audit.audit(receipt)
        self.assertEqual(report['planned']['readers'], 1)
        self.assertEqual(report['missing_planned_phases'][0]['phase'], 'reader')

    def test_strict_required_fields(self):
        for field, expected in (('writer_final_answer', 'final_answer'), ('model', 'model'),
                                ('reasoning', 'reasoning'), ('overlap_at_start', 'overlap_at_start'),
                                ('writer_cold_reads', 'cold_reads'), ('writer_eff01', 'eff01'), ('writer_eff10', 'eff10')):
            run = self.run_record()
            run.pop(field)
            report = receipt_audit.audit({'attempts': [run]}, strict=True)
            self.assertTrue(any(d['field'].endswith('.' + expected) for d in report['discrepancies']), field)
            self.assertEqual(receipt_audit.audit({'attempts': [run]})['discrepancies'], [])

    def test_strict_empty_fields_and_wrong_overlap(self):
        for field, value in (('writer_final_answer', '  '), ('model', ''), ('reasoning', None), ('overlap_at_start', {})):
            report = receipt_audit.audit({'attempts': [self.run_record(**{field: value})]}, strict=True)
            self.assertTrue(report['discrepancies'])

    def test_strict_completed_without_costs(self):
        run = self.run_record()
        for field in ('writer_costs', 'writer_final_answer', 'writer_eff01', 'writer_eff10'):
            run.pop(field)
        report = receipt_audit.audit({'attempts': [run]}, strict=True)
        self.assertEqual(len(report['missing_planned_phases']), 1)
        for field in ('costs', 'final_answer', 'eff01', 'eff10'):
            self.assertTrue(any(d['field'].endswith('.' + field) for d in report['discrepancies']))

    def test_eff_tolerance_and_invalid_numeric_fields(self):
        run = self.run_record(writer_eff01=24.0009)
        self.assertEqual(receipt_audit.audit({'attempts': [run]}, strict=True)['discrepancies'], [])
        for value in (24.002, '24', float('nan'), True):
            result = receipt_audit.audit({'attempts': [self.run_record(writer_eff01=value)]})
            self.assertTrue(result['discrepancies'])
        for value in (-1, True, float('inf'), None):
            run = self.run_record()
            run['writer_costs']['output_tokens'] = value
            self.assertTrue(receipt_audit.audit({'attempts': [run]})['discrepancies'])

    def test_cold_reads_validation_always_runs(self):
        for value in (-1, 1.5, True, '0', None):
            result = receipt_audit.audit({'attempts': [self.run_record(writer_cold_reads=value)]})
            self.assertTrue(any(d['field'].endswith('.cold_reads') for d in result['discrepancies']))

    def test_privacy_scan_is_recursive_and_always_runs(self):
        # Assemble synthetic paths so public-source hygiene does not mistake
        # negative test data for a leaked developer path.
        for parts in (('home', 'alice', 'project'), ('Users', 'bob.name', 'work')):
            leaked = '/' + '/'.join(parts) + '/'
            result = receipt_audit.audit({'metadata': {'nested': [leaked]}})
            self.assertEqual(result['discrepancies'], [dict(field='receipt', issue='local_home_path_leak')])
            self.assertNotIn(leaked, json.dumps(result))
        self.assertEqual(receipt_audit.audit({'metadata': '/workspace/project/'})['discrepancies'], [])

    def test_cli_check_and_single_file_shape(self):
        import subprocess
        script = Path(__file__).with_name('receipt_audit.py')
        command = [sys.executable, str(script), '/dev/stdin', '--check', '--strict']
        clean = {'attempts': [self.run_record()]}
        result = subprocess.run(command, input=json.dumps(clean), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsInstance(json.loads(result.stdout), dict)
        clean['attempts'][0]['writer_eff01'] = 999
        result = subprocess.run(command, input=json.dumps(clean), text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)['discrepancies'])

    def test_cli_multiple_files_and_fail_on_missing(self):
        import subprocess
        script = Path(__file__).with_name('receipt_audit.py')
        archive = Path(__file__).parent / 'results/2026-11-29-pitfall-to-reuse-v5.27.json'
        result = subprocess.run([sys.executable, str(script), str(archive), str(archive), '--check'], text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(json.loads(result.stdout)), 2)
        command = [sys.executable, str(script), '/dev/stdin', '--check']
        receipt = {'attempts': [self.run_record(reader_required=True)]}
        for extra, status in (([], 0), (['--fail-on-missing'], 1)):
            result = subprocess.run(command + extra, input=json.dumps(receipt), text=True, capture_output=True)
            self.assertEqual(result.returncode, status)
