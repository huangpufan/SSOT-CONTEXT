import json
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
