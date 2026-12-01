#!/usr/bin/env python3
"""Black-box coverage of the drift proposal CLI, using local repositories only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / 'tools/ssot-drift-scan.py'
F4 = '---\nssot_format: 4\nreviewed_through: {}\n---\n'
F5 = '---\nssot_format: 5\n---\n'
HEADER = '| ID | Kind | Rule | Explained in | Status | Source |\n|---|---|---|---|---|---|\n'


def register(count):
    return HEADER + ''.join(f'| FAULT-{n} | rule | Keep | owner | confirmed | user |\n'
                            for n in range(count))


class DriftScan(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'space'
        self.root.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                        GIT_AUTHOR_NAME='Tester', GIT_COMMITTER_NAME='Tester',
                        GIT_AUTHOR_EMAIL='tester@example.test', GIT_COMMITTER_EMAIL='tester@example.test')

    def write(self, path, body):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding='utf-8')
        return target

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, env=self.env).decode().strip()

    def commit(self, message):
        self.git('add', '-A')
        self.git('commit', '-qm', message)
        return self.git('rev-parse', 'HEAD')

    def repo(self, routes=''):
        self.git('init', '-q')
        self.write('src/live.py', 'pass\n')
        self.write('src/gone.py', 'gone\n')
        self.write('src/old.py', 'rename me\n')
        self.write('SSOT/README.md', F4.format('') + routes)
        base = self.commit('initial')
        self.write('SSOT/README.md', F4.format(base) + routes)
        return base

    def invoke(self, *args, env=None):
        return subprocess.run([str(CLI), '--root', str(self.root), *args],
                              env=env or self.env, check=True, capture_output=True).stdout

    def report(self, *args):
        return json.loads(self.invoke('--json', *args))

    def test_modified_deleted_renamed_and_routed_owner(self):
        self.repo('[owner](../docs/owner.md)\n')
        self.write('docs/owner.md', '# Deployment\n## Recovery\n'
                   '[live](../src/live.py#parts)\n[old](../src/old.py)\n'
                   '[new](../src/new.py)\n[removed]: ../src/gone.py\n'
                   '```md\n[example](../src/live.py)\n```\n'
                   '`[example](../src/gone.py)`\n')
        self.git('mv', 'src/old.py', 'src/new.py')
        (self.root / 'src/gone.py').unlink()
        self.write('src/live.py', 'pass # changed locally\n')
        rows = self.report()['linked_drift']
        self.assertEqual([(r['line'], r['linked_path'], r['status'][0]) for r in rows],
                         [(3, 'src/live.py', 'M'), (4, 'src/old.py', 'R'),
                          (5, 'src/new.py', 'R'), (6, 'src/gone.py', 'D')])
        self.assertEqual(rows[1]['to'], 'src/new.py')
        self.assertTrue(all(r['owner'] == 'docs/owner.md' and r['heading'] == 'Recovery' for r in rows))
        self.assertIn(b'src/gone.py (D) <- docs/owner.md:6 [Recovery]', self.invoke())

    def test_protection_subject_body_code_and_watermark(self):
        base = self.repo()
        for message in ['fix: bounds', 'revert: bounds', 'maintenance\n\nPrevent a regression.']:
            self.write('src/live.py', message)
            self.commit(message)
        self.write('manual.md', 'only prose')
        self.commit('hotfix: spelling')
        self.write('src/live.py', 'prefix: should not match')
        self.commit('prefix: ordinary edit')
        rows = self.report('--since', base)['protections']
        self.assertEqual([r['subject'] for r in rows], ['maintenance', 'revert: bounds', 'fix: bounds'])
        self.assertTrue(all(r['standing'] == 'candidate-only, requires review' and
                            r['files'] == ['src/live.py'] for r in rows))
        self.assertEqual(self.report('--since', 'HEAD')['protections'], [])

    def test_hidden_skills_exact_paths_tokens_and_inventory(self):
        self.write('SSOT/ops.md', 'Old rule')
        self.write('SSOT/stable.md', 'STABLE-181')
        self.repo()
        self.write('SSOT/ops.md', 'Review FAULT-180')
        (self.root / 'src/gone.py').unlink()
        for name, content in [('by-id', 'see FAULT-180'),
                              ('by-path', 'removed `src/gone.py`'),
                              ('by-link', '[relative](../../../src/gone.py)'),
                              ('unrelated', 'STABLE-181 FAULT-1800 src/gone.py.bak'),
                              ('ssot-external', 'FAULT-180')]:
            self.write(f'.agents/skills/{name}/SKILL.md', content)
        rows = self.report()['skills']
        found = {r['path'].split('/')[2]: r for r in rows}
        self.assertEqual(set(found), {'by-id', 'by-path', 'by-link', 'unrelated'})
        self.assertEqual(found['by-id']['shared_ids'], {'FAULT-180': ['SSOT/ops.md']})
        for name in ('by-path', 'by-link'):
            self.assertEqual(found[name]['changed_paths'], ['src/gone.py'])
        self.assertFalse(found['unrelated']['flagged'])
        self.assertEqual(rows[-1], found['unrelated'])

    def test_structural_thresholds_bilingual_cold_and_tables(self):
        self.repo()
        dated = ''.join(f'- 2026-08-0{n} note\n' for n in range(1, 6))
        self.write('SSOT/ops.md', '## Large\n' + '界' * 2100 + '\n## Timeline\n' + dated +
                   '## 历史记录（冷读）\n' + dated + 'old' * 2200 + '\n')
        self.write('SSOT/archive/old.md', '## Large\n' + dated)
        self.write('SSOT/retired.md', '---\nssot_tier: cold\n---\n## Retired\n' + dated)
        self.write('SSOT/rules.md', '## Invariants\n' + register(55))
        self.write('SSOT/small.md', '## Invariants\n' + register(49))
        self.write('SSOT/sample.md', '## Examples\n```md\n## Fake\n' + dated + '```\n')
        rows = self.report()['structure']
        self.assertEqual([r.get('heading', r['kind']) for r in rows], ['Large', 'Timeline', 'invariant table'])
        self.assertGreater(rows[0]['bytes'], 6144)
        self.assertEqual(rows[1]['dated'], 5)
        self.assertEqual(rows[2]['rows'], 55)
        self.assertIn('tools/ssot-shard.py', rows[2]['proposal'])

    def test_format5_non_git_direct_owners_and_named_entry(self):
        self.write('maps/start.md', F5 + '[operations](../notes/ops.md)\n')
        self.write('notes/ops.md', '## Active\n' + 'a' * 6150 + '\n[more](unselected.md)\n')
        self.write('notes/unselected.md', '## Unselected\n' + 'b' * 7000)
        self.write('.agents/skills/local/SKILL.md', 'FAULT-180')
        report = self.report('--entry', 'maps/start.md')
        self.assertEqual(report['coverage']['format'], '5')
        self.assertEqual(report['coverage']['owners_read'], 2)
        self.assertEqual([r['owner'] for r in report['structure']], ['notes/ops.md'])
        self.assertEqual(len(report['skills']), 1)
        self.assertIn('not a Git repository root', report['coverage']['unknowns'])
        self.assertEqual(report['linked_drift'], [])
        self.assertEqual(report['protections'], [])

    def test_unknown_and_nonancestor_revisions_keep_local_results(self):
        self.repo()
        self.write('CONTEXT.md', F5 + '## Notes\n' + 'x' * 6160)
        tree = self.git('rev-parse', 'HEAD^{tree}')
        unrelated = self.git('commit-tree', tree, '-m', 'separate history')
        for args, reason in [((), 'missing'), (('--since', 'bogus'), 'unknown revision'),
                             (('--since', unrelated), 'ancestor')]:
            with self.subTest(args=args):
                report = self.report('--entry', 'CONTEXT.md', *args)
                self.assertEqual(report['coverage']['git'], 'unknown')
                self.assertTrue(any(reason in m for m in report['coverage']['unknowns']))
                self.assertEqual(len(report['structure']), 1)

    def test_symlink_and_restricted_subtree(self):
        self.repo('[link](via/outer.md) [excluded](../restricted/never.md)\n')
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        (outside / 'outer.md').write_text('## SENTINEL\n' + 'x' * 6600)
        (self.root / 'SSOT/via').symlink_to(outside, target_is_directory=True)
        (self.root / 'SSOT/alias.md').symlink_to(outside / 'outer.md')
        self.write('restricted/never.md', '## SENTINEL\n' + 'x' * 6600)
        self.write('restricted/private.py', 'pass')
        self.write('SSOT/withheld/bloat.md', '## SENTINEL\n' + 'x' * 6600)
        self.write('.agents/skills/private/SKILL.md', 'SENTINEL')
        self.commit('guard: restricted file')
        report = self.report('--exclude', 'restricted', '--exclude', 'SSOT/withheld',
                             '--exclude', '.agents/skills/private')
        self.assertEqual(report['coverage']['owners_read'], 1)
        self.assertTrue(any('SSOT/alias.md' in m for m in report['coverage']['unknowns']))
        self.assertFalse(report['structure'] or report['skills'] or report['protections'])
        self.assertNotIn('SENTINEL', json.dumps(report))

    def test_excluded_paths_are_never_opened(self):
        # Audit the actual CLI process. A forbidden directory list/open raises
        # immediately, even if a future implementation filters its output later.
        self.write('CONTEXT.md', F5 + '[secret](sealed/never.md)\n')
        self.write('sealed/never.md', 'private')
        self.write('.agents/skills/ssot-managed/SKILL.md', 'private')
        audit = """
import os, runpy, sys
def check(event, args):
    if event == 'open' and isinstance(args[0], str):
        if set(args[0].split('/')) & {'sealed', 'ssot-managed'}:
            raise AssertionError('restricted open')
sys.addaudithook(check)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
        output = subprocess.check_output([sys.executable, '-B', '-c', audit, str(CLI), '--json',
                                          '--root', str(self.root), '--exclude', 'sealed'])
        self.assertEqual(json.loads(output)['coverage']['owners_read'], 1)

    def test_top_ten_and_unicode_byte_limit(self):
        self.repo()
        for i in range(12):
            self.write('src/live.py', str(i))
            self.commit('fix: ' + '界' * 200 + str(i))
        report = self.report('--top-k', '10')
        self.assertTrue(report['coverage']['more_protections'])
        self.assertEqual(len(report['protections']), 10)
        self.assertEqual(len(self.report()['protections']), 5)
        self.assertLess(len(self.invoke('--top-k', '10')), 3000)

    def test_exact_byte_threshold_and_dated_subheadings(self):
        title = '## Limit\n'
        self.write('CONTEXT.md', F5 + '[exact](exact.md) [over](over.md) [dates](dates.md)')
        self.write('exact.md', title + 'x' * (6144 - len(title)))
        self.write('over.md', title + 'x' * (6145 - len(title)))
        self.write('dates.md', '## Timeline\n' + ''.join(
            f'### 2026-01-0{i} change\n' for i in range(1, 6)))
        rows = self.report()['structure']
        self.assertEqual([(r['owner'], r['dated']) for r in rows],
                         [('dates.md', 5), ('over.md', 0)])
        self.assertEqual(rows[1]['bytes'], 6145)

    def test_mixed_commit_preserves_literal_paths_and_exclusions(self):
        self.repo()
        name = 'src/with space\nand newline.py'
        self.write(name, 'pass')
        self.write('[sealed]/private.py', 'private')
        self.write('docs.md', 'manual')
        self.commit('guard: mixed change')
        row, = self.report('--exclude', '[sealed]')['protections']
        self.assertEqual(row['files'], [name])
        self.assertEqual(row['file_count'], 1)
        self.assertIn(b'with space\\x0aand newline.py', self.invoke('--exclude', '[sealed]'))

    def test_digest_byte_budget_with_all_sections_full(self):
        self.repo()
        for i in range(10):
            self.write('src/live.py', str(i))
            self.commit('fix: ' + '界' * 110 + str(i))
            self.write(f'SSOT/owner-{i}.md', '## ' + '文' * 100 +
                       '\n[code](../src/live.py)\n' + '文' * 2100)
            self.write(f'.agents/skills/{"技" * 25}{i}/SKILL.md', 'src/live.py')
        # A missing routed owner supplies a real coverage gap alongside the hits.
        self.write('SSOT/README.md', F4.format(self.git('rev-list', '--max-parents=0', 'HEAD'))
                   + '[missing](' + '文' * 70 + '.md)')
        result = self.report('--top-k', '10')
        self.assertTrue(all(len(result[g]) == 10 for g in ('skills', 'structure', 'protections', 'linked_drift')))
        output = self.invoke('--top-k', '10')
        self.assertLess(len(output), 3000)
        self.assertIn('Unknowns:', output.decode())

    def test_read_only_determinism_and_git_environment(self):
        self.repo('[selected](../src/live.py)\n')
        self.write('src/live.py', 'different')
        def snapshot():
            return {p.relative_to(self.root): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).digest())
                    for p in self.root.rglob('*') if p.is_file()}
        before = snapshot()
        env = dict(self.env, GIT_DIR='/nonexistent', GIT_WORK_TREE='/nonexistent',
                   GIT_COMMON_DIR='/nonexistent')
        first = self.invoke('--json', env=env)
        self.assertTrue(json.loads(first)['linked_drift'])
        self.assertEqual(self.invoke('--json'), first)
        self.assertEqual(snapshot(), before)

    def test_unsafe_git_pointer_and_custom_filter(self):
        self.repo()
        self.git('config', 'filter.touch.clean', 'touch unexpected')
        self.write('.gitattributes', '*.py filter=touch\n')
        self.write('src/live.py', 'changed')
        report = self.report()
        self.assertFalse((self.root / 'unexpected').exists())
        self.assertEqual(report['coverage']['diff'], 'committed HEAD')
        (self.root / '.git').rename(self.root / 'metadata')
        (self.root / '.git').symlink_to(self.root / 'metadata', target_is_directory=True)
        self.assertIn('unsafe Git metadata', self.report()['coverage']['unknowns'])


if __name__ == '__main__':
    unittest.main()
