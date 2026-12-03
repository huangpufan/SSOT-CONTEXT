#!/usr/bin/env python3
"""Regression tests for the aggregate-only session audit."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / 'tools' / 'ssot-session-audit.py'
CANARIES = ['SECRET_canary_7', 'user_canary_7', '/private/canary_7', 'prompt canary seven',
            'output_canary_7', 'repo_canary_7', 'session-canary-seven']


def meta(sid='session-canary-seven', source='cli'):
    return {'type': 'session_meta', 'payload': {'id': sid, 'source': source}}


def ctx():
    return {'type': 'turn_context', 'payload': {'turn_id': 'turn-canary'}}


def call(cid, command):
    return {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'exec_command',
                                                  'call_id': cid, 'arguments': json.dumps({'cmd': command})}}


def output(cid, text, status=0):
    return {'type': 'response_item', 'payload': {'type': 'function_call_output', 'call_id': cid,
            'output': json.dumps({'exit_code': status, 'output': text})}}


class SessionAuditPrivacyRegression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, events):
        path = self.root / name
        path.write_text(''.join(json.dumps(e) + '\n' for e in events))
        return path

    def run_audit(self, *paths, host='codex', fmt='json'):
        proc = subprocess.run([sys.executable, '-B', str(TOOL), '--host', host, '--format', fmt,
                               *map(str, paths)], capture_output=True, text=True, timeout=20)
        for value in CANARIES + [str(self.root)]:
            self.assertNotIn(value, proc.stdout + proc.stderr)
        return proc, json.loads(proc.stdout) if fmt == 'json' else proc.stdout

    def test_session_audit_resume_privacy_and_observations(self):
        path = self.write('one', [meta(), ctx(), call('a', 'cat skills/ssot-preflight/SKILL.md'),
            output('a', 'output_canary_7 SECRET_canary_7'), call('b', 'cat SSOT/README.md'),
            output('b', 'Warning: output truncated'), call('c', 'python3 tools/ssot-check.py'),
            output('c', 'drift detected', 1), {'type': 'event_msg', 'payload': {'text': ' '.join(CANARIES)}}])
        resume = self.write('two', [meta(), ctx(), call('a', 'cat skills/ssot-preflight/SKILL.md'),
                                    output('a', 'output_canary_7 SECRET_canary_7')])
        for fmt in ('json',):
            proc, data = self.run_audit(path, path, resume, fmt=fmt)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual((data['files_supplied'], data['files_unique'], data['deduplicated_resumed_turns']), (3, 2, 1))
            self.assertEqual(data['eligible_sessions'], 1)
            obs = data['observations']
            self.assertEqual(obs['activation']['observed'], 1)
            self.assertEqual(obs['entry_truncation']['observed'], 1)
            self.assertEqual(obs['managed_block_drift']['observed'], 1)
            self.assertEqual(obs['checker_runs']['invocations_observed'], 1)
            self.assertEqual(obs['checker_runs']['nonzero_exit_observed'], 1)
            self.assertFalse(obs['checker_runs']['tampering_inferred'])
            for k in ('counterfactual', 'billed_usd', 'human_review_minutes'):
                self.assertEqual(data[k], 'unknown')

    def test_session_audit_text_is_readable_and_fixed_vocabulary(self):
        path = self.write('text', [meta(), ctx(), call('a', 'cat skills/ssot-preflight/SKILL.md'),
            output('a', ' '.join(CANARIES)), call('b', 'cat SSOT/README.md'),
            output('b', 'truncated'), call('c', 'python3 ssot-check.py'), output('c', 'drift', 1)])
        proc, rendered = self.run_audit(path, path, fmt='text')
        self.assertEqual(proc.returncode, 0)
        with self.assertRaises(json.JSONDecodeError):
            json.loads(rendered)
        for fragment in ('host: codex', 'files_supplied: 2', 'files_unique: 1',
                         'files_unreadable_or_malformed: 0', 'eligible_sessions: 1',
                         'observable_sessions: 1', 'sessions_by_role:', 'consumer: 1',
                         'deduplicated_resumed_turns: 0', 'activation:', 'entry_truncation:',
                         'managed_block_drift:', 'checker_runs:', 'observed: 1',
                         'nonzero_exit_observed: 1', 'unknown_by_reason:',
                         'counterfactual: unknown', 'billed_usd: unknown', 'human_review_minutes: unknown'):
            self.assertIn(fragment, rendered)
        self.assertNotIn('dsh_unclassified_observations:', rendered)
        self.assertNotIn('activation_unobservable: 0', rendered)

    def test_session_audit_dsh_direct_read_and_call_id_aliases(self):
        for tool in ('read', 'file_read'):
            for key in ('toolCallId', 'tool_call_id'):
                with self.subTest(tool=tool, key=key):
                    path = self.write('direct-read', [{'type': 'session', 'id': CANARIES[-1]},
                        {'type': 'tool/call', 'data': {key: 'r', 'name': tool,
                            'arguments': {'file_path': 'skills/ssot-preflight/SKILL.md'}}},
                        {'type': 'tool/result', 'data': {key: 'r', 'message': {'content': ' '.join(CANARIES), 'isError': False}}}])
                    _, data = self.run_audit(path, host='dsh')
                    self.assertEqual(data['dsh_unclassified_observations']['activation_observed'], 1)
                    self.assertEqual(data['unknown_by_reason']['dsh_pairing_unavailable'], 0)
                    _, rendered = self.run_audit(path, host='dsh', fmt='text')
                    self.assertIn('dsh_unclassified_observations:', rendered)
                    self.assertIn('activation_observed: 1', rendered)
                    self.assertIn('dsh_role_unavailable: 1', rendered)

    def test_session_audit_roles_unknowns_and_echo(self):
        paths = [self.write('consumer', [meta('consumer'), ctx(), call('a', 'echo skills/ssot-preflight/SKILL.md'), output('a', 'hello')]),
                 self.write('worker', [meta('worker', {'subagent': {}}), ctx()]),
                 self.write('unknown', [meta('unknown', 'future'), ctx()]),
                 self.write('missing', [meta('', 'cli')]),
                 self.write('conflict', [meta('a'), meta('b')])]
        _, data = self.run_audit(*paths)
        self.assertEqual(data['sessions_by_role'], {'consumer': 1, 'worker': 1, 'unknown_role': 1})
        self.assertEqual(data['observations']['activation']['observed'], 0)
        self.assertEqual(data['observations']['entry_truncation']['unknown'], 1)
        self.assertEqual(data['observations']['managed_block_drift']['unknown'], 1)
        self.assertEqual(data['unknown_by_reason']['missing_session_id'], 1)
        self.assertEqual(data['unknown_by_reason']['conflicting_session_id'], 1)

    def test_session_audit_failures_are_redacted(self):
        bad = self.root / 'user_canary_7'
        bad.write_text(' '.join(CANARIES))
        archive = self.root / 'bad.zstd'
        archive.write_bytes(b'invalid ' + CANARIES[0].encode())
        link = self.root / 'link'
        link.symlink_to(self.write('valid-log', [meta(), ctx()]))
        for fmt in ('json', 'text'):
            for path, host in ((bad, 'codex'), (self.root / 'missing', 'codex'),
                               (self.root, 'codex'), (link, 'codex'), (archive, 'dsh')):
                proc, data = self.run_audit(path, host=host, fmt=fmt)
                self.assertEqual(proc.returncode, 3)
                if fmt == 'json':
                    self.assertEqual(data['files_unreadable_or_malformed'], 1)
                else:
                    self.assertIn('files_unreadable_or_malformed: 1', data)

    def test_audit_through_directory_alias(self):
        (self.root / 'logs').mkdir()
        path = self.write('logs/session', [meta(), ctx()])
        alias = self.root / 'archive'
        alias.symlink_to(path.parent, target_is_directory=True)
        proc, data = self.run_audit(alias / path.name, path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(data['eligible_sessions'], 1)
        self.assertEqual(data['files_unique'], 1)

    def test_session_audit_dsh_capabilities_and_no_writes(self):
        events = [{'type': 'session', 'id': CANARIES[-1]},
                  {'type': 'user/message', 'data': {'source': {'kind': 'skill-catalog'}, 'content': CANARIES[3]}},
                  {'type': 'tool/call', 'data': {'id': 'c', 'name': 'bash', 'arguments': {'command': 'cat skills/ssot-doctor/SKILL.md'}}},
                  {'type': 'tool/result', 'data': {'id': 'c', 'message': {'content': 'output_canary_7', 'isError': False}}},
                  {'type': 'tool/call', 'data': {'id': 'd', 'name': 'bash', 'arguments': {'command': 'python3 ssot-check.py'}}}]
        path = self.write('dsh.jsonl', events)
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        _, data = self.run_audit(path, host='dsh')
        self.assertEqual(data['eligible_sessions'], 0)
        self.assertEqual(data['dsh_unclassified_observations']['activation_observed'], 1)
        self.assertEqual(data['dsh_unclassified_observations']['checker_invocations_observed'], 1)
        self.assertEqual(data['unknown_by_reason']['dsh_checker_exit_unavailable'], 1)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        if shutil.which('zstd'):
            archive = self.root / 'valid.zstd'
            archive.write_bytes(subprocess.run(['zstd', '-c'], input=path.read_bytes(), capture_output=True, check=True).stdout)
            _, compressed = self.run_audit(archive, host='dsh')
            self.assertEqual(compressed['dsh_unclassified_observations'], data['dsh_unclassified_observations'])


if __name__ == '__main__':
    unittest.main()
