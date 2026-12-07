#!/usr/bin/env python3
"""Offline end-to-end sharder, verifier, safety and rollback contracts."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / 'tools/ssot-shard.py'
CHECK = REPO / 'skills/ssot-doctor/assets/scripts/ssot-check.py'
SPEC = importlib.util.spec_from_file_location('shard', TOOL)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
HEADER = MODULE.HEADER


class ShardTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=REPO)
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, str(TOOL), *map(str, args), '--json'], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return json.loads(run.stdout)

    def git(self, *args):
        return subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null', '-C', str(self.root), *args], capture_output=True, text=True, check=True).stdout.strip()

    def fixture(self, mode='prefix', count=220):
        self.git('init', '-q')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.write('seed', 'repository\n')
        self.git('add', 'seed')
        self.git('commit', '--allow-empty', '-qm', 'initial')
        head = self.git('rev-parse', 'HEAD')
        rows = []
        for i in range(count):
            group = ['auth', 'billing', 'storage', 'routing', 'events', 'access', 'logging', 'config', 'data', 'deploy', 'cache'][i // 20]
            if mode == 'topic' and i % 20 == 0:
                rows.append('\n### ' + group.title() + '\n\n' + HEADER)
            prefix = 'INV' if mode == 'owner' else 'REG' if mode == 'topic' else group.upper()
            rule = f'Rule {i:03d}: preserve the established scope and its authorized boundary. ' + 'The caller keeps the original identity under repeated execution; ' * 7
            status = 'retired' if i >= count - 4 else 'candidate' if i % 11 == 0 else 'confirmed'
            source = '[Retirement](../docs/retirement.md#decision), 2026-11-01' if status == 'retired' else 'user, 2026-10-01'
            rows.append(f'| {prefix}-{i:03d} | product promise | {rule} | [Owner](../docs/{group}.md#rules) | {status} | {source} |\n')
            self.write(f'docs/{group}.md', '# ' + group.title() + '\n\n## Rules\n\nProtect the established caller identity.\n')
        self.write('docs/retirement.md', '# Retirement\n\n## Decision\n\nUser retired the old policies.\n')
        before = '---\nssot_format: 4\nlanguage: en\nreviewed_through: ' + head + '\n---\n\n# Project\n\nA service for preserving identity.\n\n## Map\n\n- [Owners](../docs/auth.md#rules)\n\n## Task routes\n\nRead the owners for identity changes.\n\n## Open questions\n\nPENDING: keep the temporary exception until 2027-01-01; 未批准，保留临时边界。\n\n## Invariants\n\nConfirmed constraints bind future changes.\n\n' + ('' if mode == 'topic' else HEADER) + ''.join(rows) + '\n## Later section\n\nPreserve this prose verbatim.\n'
        self.write('SSOT/README.md', before)
        return before

    def tree_bytes(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob('*') if p.is_file() and '.git' not in p.parts}

    def test_mega_entry_all_grouping_modes_and_checker(self):
        for mode in ('prefix', 'owner', 'topic'):
            with self.subTest(mode=mode):
                if (self.root / 'SSOT').exists():
                    shutil.rmtree(self.root / 'SSOT')
                before = self.fixture(mode)
                self.assertGreater(len(before.encode()), 100000)
                saved = self.root / 'before'
                if saved.exists():
                    shutil.rmtree(saved)
                shutil.copytree(self.root / 'SSOT', saved)
                result = self.cli('shard', 'SSOT', '--by-' + mode, '--apply')
                self.assertTrue(result['applied'])
                self.assertTrue(result['proof']['passed'])
                self.assertEqual(result['proof']['invariants_before'], 220)
                self.assertEqual(result['proof']['invariants_after'], 220)
                self.assertGreater(result['entry_reduction_pct'], 80)
                self.assertEqual(result['checker']['errors'], 0)
                self.assertEqual(result['checker']['warnings'], 0)
                entry = (self.root / 'SSOT/README.md').read_text()
                self.assertEqual(entry[:entry.index('## Invariants')], before[:before.index('## Invariants')])
                self.assertTrue(entry.endswith('\n## Later section\n\nPreserve this prose verbatim.\n'))
                self.assertIn('- [', entry)
                self.assertNotIn('| Topic', entry)
                shard_paths = sorted((self.root / 'SSOT/invariants').glob('*.md'))
                self.assertTrue(shard_paths)
                combined = '\n'.join(p.read_text() for p in shard_paths)
                self.assertIn('../../docs/auth.md#rules', combined)
                self.assertIn('ssot_tier: cold', (self.root / 'SSOT/invariants/retired.md').read_text())
                proof = self.cli('verify-compaction', '--before', saved, '--after', self.root / 'SSOT')
                self.assertTrue(proof['passed'])
                self.assertEqual(proof['invariants_after'], 220)
                check = subprocess.run([sys.executable, '-B', str(CHECK), 'SSOT', '--json'], cwd=self.root, capture_output=True, text=True)
                checked = json.loads(check.stdout)
                self.assertEqual(check.returncode, 0, checked)
                self.assertEqual((checked['errors'], checked['warnings']), (0, 0), checked)
                # A second apply is idempotent and does not lose linked shards.
                snapshot = self.tree_bytes()
                again = self.cli('shard', 'SSOT', '--by-' + mode, '--apply')
                self.assertEqual(again['files_to_write'], [])
                self.assertEqual(self.tree_bytes(), snapshot)

    def simple(self, extra='', rules=None, name='SSOT/README.md'):
        if rules is None:
            rules = [f'| AUTH-{i:02d} | product promise | Keep identity {i} | [Owner](owner.md#rules) | confirmed | user, 2026-01-01 |\n' for i in range(1, 5)]
        self.write(str(Path(name).parent / 'owner.md'), '# Owner\n\n## Rules\n\nIdentity must remain stable.\n')
        return self.write(name, '---\nssot_format: 5\nlanguage: en\n---\n\n# Space\n\n' + extra + '\n## Invariants\n\n' + HEADER + ''.join(rules) + '\n## Open questions\n\nNo open questions.\n')

    def test_dry_run_cross_cutting_and_format5(self):
        self.simple(name='space/ENTRY.md')
        snapshot = self.tree_bytes()
        dry = self.cli('shard', 'space/ENTRY.md', '--cross-cutting', 'AUTH-01')
        self.assertFalse(dry['applied'])
        self.assertEqual(snapshot, self.tree_bytes())
        self.assertGreater(dry['entry_reduction_pct'], 0)
        result = self.cli('shard', 'space/ENTRY.md', '--apply', '--cross-cutting', 'AUTH-01')
        self.assertTrue(result['proof']['passed'])
        entry = (self.root / 'space/ENTRY.md').read_text()
        self.assertIn('| AUTH-01 |', entry)
        self.assertNotIn('| AUTH-02 |', entry)
        shard = (self.root / 'space/invariants/auth.md').read_text()
        self.assertIn('[Owner](../owner.md#rules)', shard)

    def test_escaped_pipes_code_references_links_and_reverse_routes(self):
        rules = [f'| AUTH-{i:02d} | process rule | Keep `x|y` and a\\|b intact | [Owner][ref] | confirmed | [Source](https://example.org/a(b)) user, 2026-01-01 |\n' for i in range(1, 4)]
        entry = self.simple(rules=rules, extra='<a id="auth-01"></a>\n\n[ref]: owner.md#rules\n')
        self.write('SSOT/owner.md', '# Owner\n\n## Rules\n\nSee [register](README.md#invariants) and [rule][specific].\n\n[specific]: README.md#auth-01\n\n```md\n[example](README.md#auth-01)\n```\n')
        result = self.cli('shard', 'SSOT', '--apply')
        self.assertTrue(result['proof']['passed'])
        text = (self.root / 'SSOT/invariants/auth.md').read_text()
        self.assertIn('`x\\|y` and a\\|b', text)
        self.assertIn('[Owner](../owner.md#rules)', text)
        self.assertIn('https://example.org/a(b)', text)
        self.assertIn('<a id="auth-01"></a>', text)
        owner_text = (self.root / 'SSOT/owner.md').read_text()
        self.assertIn('invariants/auth.md#auth-01', owner_text)
        self.assertIn('README.md#invariants', owner_text)
        self.assertIn('[specific]: invariants/auth.md#auth-01', owner_text)
        self.assertIn('[example](README.md#auth-01)', owner_text)

    def test_verifier_detects_losses_mutations_retired_and_markers(self):
        original = self.simple(extra='Temporary exception until 2027-01-01.\n\nPENDING proposal: retain old behavior.\n\n未批准：保留临时例外，截至 2027-01-01。\n', rules=[
            '| AUTH-01 | process rule | Keep caller identity | [Owner](owner.md#rules) | confirmed | user, 2026-01-01 |\n',
            '| AUTH-02 | process rule | Keep candidate | [Owner](owner.md#rules) | candidate | inferred, 2026-01-01 |\n',
            '| OLD-01 | process rule | Keep history | [Owner](owner.md#rules) | retired | user, 2026-01-01 |\n'])
        text = original.read_text()
        before = self.write('before.md', text)
        after = self.write('after.md', text)
        self.assertTrue(self.cli('verify-compaction', '--before', before, '--after', after)['passed'])
        variants = {
            'drop confirmed': '\n'.join(line for line in text.split('\n') if not line.startswith('| AUTH-01')),
            'mutate confirmed': text.replace('Keep caller identity', 'May discard caller identity'),
            'candidate status': text.replace('| candidate |', '| confirmed |'),
            'source changed': text.replace('user, 2026-01-01', 'user, 2026-02-01'),
            'drop retired': '\n'.join(line for line in text.split('\n') if not line.startswith('| OLD-01')),
            'flatten date': text.replace('2027-01-01', '2026-01-01'),
            'drop pending': text.replace('PENDING proposal: retain old behavior.', ''),
            'drop exception': text.replace('Temporary exception until 2027-01-01.', ''),
            'drop Chinese': text.replace('未批准：保留临时例外，截至 2027-01-01。', '')}
        for name, altered in variants.items():
            with self.subTest(name=name):
                after.write_text(altered)
                result = self.cli('verify-compaction', '--before', before, '--after', after, code=3)
                self.assertFalse(result['passed'])
                self.assertTrue(result['missing_ids'] or result['mutated_confirmed_ids'] or result['lost_active_markers'])

    def test_retirement_needs_cold_dated_decision_and_preserved_rule(self):
        before = self.write('before/README.md', '## Invariants\n\n' + HEADER + '| A-01 | process rule | Keep identity | [Owner](owner.md) | confirmed | user, 2026-01-01 |\n')
        after = self.write('after/retired.md', '---\nssot_tier: cold\n---\n\n## Invariants\n\n' + HEADER + '| A-01 | process rule | Keep identity | [Owner](owner.md) | retired | [Decision](decision.md), 2026-02-01 |\n')
        self.assertTrue(self.cli('verify-compaction', '--before', before.parent, '--after', after.parent)['passed'])
        after.write_text(after.read_text().replace('2026-02-01', 'unknown'))
        self.assertFalse(self.cli('verify-compaction', '--before', before.parent, '--after', after.parent, code=3)['passed'])

    def test_symlink_special_file_and_invalid_table_rejected(self):
        entry = self.simple()
        saved = self.tree_bytes()
        external = tempfile.TemporaryDirectory(dir=REPO)
        self.addCleanup(external.cleanup)
        secret = Path(external.name) / 'secret.md'
        secret.write_text('# Secret must remain private\n')
        (self.root / 'SSOT/unsafe.md').symlink_to(secret)
        self.cli('shard', 'SSOT', '--apply', code=3)
        (self.root / 'SSOT/unsafe.md').unlink()
        os.mkfifo(self.root / 'SSOT/pipe.md')
        self.cli('shard', 'SSOT', '--apply', code=3)
        (self.root / 'SSOT/pipe.md').unlink()
        self.assertEqual(saved, self.tree_bytes())
        entry.write_text(entry.read_text().replace('| AUTH-01 |', '| broken |'))
        self.cli('shard', 'SSOT', '--apply', code=3)
        self.assertFalse((self.root / 'SSOT/invariants').exists())

    def test_standalone_dry_run_no_bytecode_and_checker_unavailable(self):
        self.simple()
        tools = self.root / 'tools'
        tools.mkdir()
        for name in ('_ssot_common.py', 'ssot-shard.py', 'ssot-survey.py'):
            shutil.copyfile(REPO / 'tools' / name, tools / name)
        before = self.tree_bytes()
        run = subprocess.run([sys.executable, str(tools / 'ssot-shard.py'), 'shard', 'SSOT', '--dry-run'], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(before, self.tree_bytes())
        run = subprocess.run([sys.executable, str(tools / 'ssot-shard.py'), 'shard', 'SSOT', '--apply'], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(json.loads(run.stdout)['checker']['status'], 'unavailable')

    def test_post_write_verification_failure_rolls_back(self):
        self.simple()
        tree = MODULE.Tree(str(self.root))
        try:
            texts = MODULE.load_selection(tree, 'SSOT/README.md', tree.files())
            updates, _ = MODULE.plan_shards(texts, 'SSOT/README.md', 'prefix', 3, [])
            before = self.tree_bytes()
            original_write = MODULE.atomic_write
            corrupted = []
            def corrupt_once(tree, path, text):
                if path.endswith('invariants/auth.md') and not corrupted:
                    corrupted.append(path)
                    text = text.replace('Keep identity 1', 'Lose identity 1')
                return original_write(tree, path, text)
            with patch.object(MODULE, 'atomic_write', side_effect=corrupt_once):
                with self.assertRaisesRegex(ValueError, 'lossless verification failed'):
                    MODULE.apply(tree, self.root, texts, updates, 'SSOT/README.md')
            self.assertEqual(before, self.tree_bytes())
        finally:
            tree.close()

    def test_checker_failure_and_write_failure_roll_back(self):
        entry = self.simple()
        # Missing anchor is detected by the real checker after writes.
        entry.write_text(entry.read_text().replace('owner.md#rules', 'owner.md#missing'))
        before = self.tree_bytes()
        self.cli('shard', 'SSOT', '--apply', code=3)
        self.assertEqual(before, self.tree_bytes())
        self.assertFalse((self.root / 'SSOT/invariants').exists())
        entry.write_text(entry.read_text().replace('#missing', '#rules'))
        tree = MODULE.Tree(str(self.root))
        try:
            texts = MODULE.load_selection(tree, 'SSOT/README.md', tree.files())
            updates, result = MODULE.plan_shards(texts, 'SSOT/README.md', 'prefix', 3, [])
            self.assertTrue(result['proof']['passed'])
            before = self.tree_bytes()
            real_write = MODULE.atomic_write
            calls = []
            def failing(tree, path, text):
                calls.append(path)
                if len(calls) == 2:
                    raise OSError('injected write failure')
                return real_write(tree, path, text)
            with patch.object(MODULE, 'atomic_write', side_effect=failing):
                with self.assertRaises(OSError):
                    MODULE.apply(tree, self.root, texts, updates, 'SSOT/README.md')
            self.assertEqual(before, self.tree_bytes())
        finally:
            tree.close()


if __name__ == '__main__':
    unittest.main()
