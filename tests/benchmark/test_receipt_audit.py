import json
import sys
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
