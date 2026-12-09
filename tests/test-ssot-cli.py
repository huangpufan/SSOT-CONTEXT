"""Test the executable hub from disposable external checkouts and caller roots."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
HUB = TOOLS / 'ssot'


class Cli(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / 'home'
        self.home.mkdir()
        self.work = self.root / 'project'
        self.work.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), SSOT_LANG='en')
        self.env.pop('PYTHONDONTWRITEBYTECODE', None)
        self.alias = self.root / 'wrapper link'
        self.alias.symlink_to(HUB)

    def call(self, *argv):
        return subprocess.run(argv, cwd=self.work, env=self.env, capture_output=True, timeout=20)

    def hub(self, *args):
        return self.call(self.alias, *args)

    def test_read_commands_match_legacy_from_outside(self):
        (self.work / 'CONTEXT.md').write_text('---\nssot_format: 5\n---\n# Ops\n[owner](doc.md)')
        (self.work / 'doc.md').write_text('Status')
        (self.work / 'log.jsonl').write_text('')
        cases = [('check', ROOT / 'skills/ssot-doctor/assets/scripts/ssot-check.py', ['CONTEXT.md']),
                 ('layers', TOOLS / 'ssot-layers.py', ['.']),
                 ('search', TOOLS / 'ssot-search.py', ['Status']),
                 ('impact', TOOLS / 'ssot-impact.py', ['--symbol', 'absent']),
                 ('drift', TOOLS / 'ssot-drift-scan.py', ['--commands-only']),
                 ('backlinks', TOOLS / 'ssot-backlinks.py', ['--source', 'CONTEXT.md', 'doc.md']),
                 ('shard', TOOLS / 'ssot-shard.py', ['CONTEXT.md', '--by-owner']),
                 ('survey', TOOLS / 'ssot-survey.py', ['.']),
                 ('audit', TOOLS / 'ssot-session-audit.py', ['--host', 'codex', 'log.jsonl'])]
        for name, backend, args in cases:
            with self.subTest(name=name):
                extra = ['shard'] if name == 'shard' else []
                native = ['--format', 'json'] if name == 'audit' else ['--json']
                direct = self.call(sys.executable, '-B', backend, *extra, *native, *args)
                via = self.hub('--json', name, *args)
                self.assertEqual((via.returncode, via.stdout, via.stderr),
                                 (direct.returncode, direct.stdout, direct.stderr))
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), ['CONTEXT.md', 'doc.md', 'log.jsonl'])

    def test_installed_cli_from_consumer(self):
        env = dict(self.env, SOURCE_DIR=str(ROOT))
        # 1. Default --quickstart installs the lean 4-file core toolkit (check, layers, search).
        install = subprocess.run(['bash', ROOT / 'install.sh', '--quickstart', '--agent', 'codex',
                                  '--scope', 'project', '--lang', 'en'], cwd=self.root,
                                 env=env, capture_output=True, timeout=20)
        self.assertEqual(install.returncode, 0, install.stderr)
        agent = self.root / '.agents'
        hub = agent / 'ssot-tools/ssot'
        entry = self.work / 'CONTEXT.md'
        entry.write_text('---\nssot_format: 5\nlanguage: en\n---\n'
                         '# Ops\n[Owner](owner.md)\n\n## Invariants\n\nNone.\n')
        (self.work / 'owner.md').write_text('# Rules\nDispatchToken\n')
        (self.work / 'log.jsonl').write_text('')
        self.env['SSOT_SKILLS_DIR'] = str(self.root / 'absent')
        core_help = json.loads(self.call(sys.executable, hub, '--help', '--json').stdout)
        self.assertEqual(set(core_help['commands']), {'check', 'layers', 'search'})
        for args in [('check', entry.name), ('layers',), ('search', 'DispatchToken')]:
            with self.subTest(core_args=args):
                result = self.call(sys.executable, hub, *args, '--json')
                self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))
                output = json.loads(result.stdout)
                if args[0] == 'search':
                    self.assertEqual(output['results'][0]['path'], 'owner.md')
        # Uninstalled extra tools fail cleanly with an actionable opt-in hint.
        extra_miss = self.call(sys.executable, hub, 'shard', entry.name, '--by-owner')
        self.assertEqual(extra_miss.returncode, 3)
        self.assertIn(b'--with-extra-tools', extra_miss.stderr)
        # 2. --with-extra-tools installs all optional extra tools while still omitting sync-blocks from --help.
        install_extra = subprocess.run(['bash', ROOT / 'install.sh', '--quickstart', '--with-extra-tools',
                                        '--agent', 'codex', '--scope', 'project', '--lang', 'en'],
                                       cwd=self.root, env=env, capture_output=True, timeout=20)
        self.assertEqual(install_extra.returncode, 0, install_extra.stderr)
        extra_help = json.loads(self.call(sys.executable, hub, '--help', '--json').stdout)
        self.assertEqual(set(extra_help['commands']), {'audit', 'check', 'layers', 'shard', 'impact',
                                                       'backlinks', 'drift', 'survey', 'search'})
        for args in [('check', entry.name), ('layers',), ('search', 'DispatchToken'),
                     ('impact', '--path', 'owner.md'), ('drift', '--commands-only', '--entry', entry.name),
                     ('backlinks', '--source', entry.name, 'owner.md'), ('survey', '.'),
                     ('shard', entry.name, '--by-owner'), ('audit', '--host', 'codex', 'log.jsonl')]:
            with self.subTest(args=args):
                result = self.call(sys.executable, hub, *args, '--json')
                self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))
                output = json.loads(result.stdout)
                if args[0] == 'search':
                    self.assertEqual(output['results'][0]['path'], 'owner.md')
        # Installed toolkits must not execute an unrelated neighboring installer.
        (agent / 'install.sh').write_text('touch UNEXPECTED')
        for options, stream, hint in [([], 'stderr', ' --sync-all'), (['--json', '--check'], 'stdout', ' --check-all')]:
            result = self.call(hub, 'sync-blocks', *options)
            self.assertEqual(result.returncode, 3)
            message = getattr(result, stream).decode()
            if '--json' in options:
                message = json.loads(message)['stderr']
            self.assertIn('/path/to/install.sh' + hint, message)
        self.assertFalse((self.work / 'UNEXPECTED').exists())
        override = self.root / 'other skills'
        (agent / 'skills').rename(override)
        self.env['SSOT_SKILLS_DIR'] = str(override)
        result = self.call(hub, 'check', entry.name)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_catalog_and_help(self):
        names = json.loads(self.hub('--json', '--help').stdout)
        self.assertEqual(names['schema'], 1)
        self.assertEqual(set(names['commands']), {'audit', 'check', 'layers', 'shard', 'impact', 'backlinks',
                                                 'drift', 'sync-blocks', 'survey', 'search'})
        for name in names['commands']:
            with self.subTest(name=name):
                help_text = self.hub(name, '--help')
                self.assertEqual(help_text.returncode, 0, help_text.stderr)
                self.assertIn(b'usage', help_text.stdout.lower())
        self.assertIn(b'--host', self.hub('audit', '--help').stdout)
        self.assertFalse(list(self.root.rglob('__pycache__')))

    def test_literal_arguments_and_json_positions(self):
        (self.work / 'CONTEXT.md').write_text('[option](--json)')
        args = ['backlinks', '--source', 'CONTEXT.md', '--', '--json']
        text = self.hub(*args)
        self.assertEqual(text.returncode, 0)
        self.assertIn(b'--json', text.stdout)
        after = self.hub(args[0], '--json', *args[1:])
        self.assertEqual(after.stdout, self.hub('--json', *args).stdout)
        self.assertTrue(json.loads(after.stdout))
        self.hub('search', '--', '$(touch SENTINEL)')
        self.assertFalse((self.work / 'SENTINEL').exists())
        self.assertEqual(self.hub('audit', '--json', '--format', 'text').returncode, 2)

    def test_sync_modes_real_files_and_idempotence(self):
        template = (ROOT / 'skills/ssot-bootstrap/assets/templates/en/adapter-thin.md').read_bytes()
        begin, end = b'<!-- SSOT-CONTEXT:BEGIN -->', b'<!-- SSOT-CONTEXT:END -->'
        block = template[template.index(begin):template.index(end)+len(end)]
        correct = b'Local preface  \n' + block + b'\n  Local tail'
        for file, select in [('AGENTS.md', []), ('-file.md', ['--file=-file.md'])]:
            target = self.work / file
            target.write_bytes(correct.replace(end, b'stale\n' + end))
            stale = self.hub('sync-blocks', '--json', '--check', *select)
            self.assertNotEqual(stale.returncode, 0)
            self.assertEqual(json.loads(stale.stdout)['exit_code'], stale.returncode)
            sync = self.hub('sync-blocks', '--json', *select)
            self.assertEqual(sync.returncode, 0, sync.stdout)
            self.assertEqual(set(json.loads(sync.stdout)), {'command', 'exit_code', 'stdout', 'stderr'})
            self.assertEqual(target.read_bytes(), correct)
            stamp = target.stat().st_mtime_ns
            self.assertEqual(self.hub('sync-blocks', '--check', *select).returncode, 0)
            self.assertEqual(self.hub('sync-blocks', *select).returncode, 0)
            self.assertEqual(target.stat().st_mtime_ns, stamp)
        for switch in ('--uninstall', '--upgrade', '--install', '--check-all'):
            self.assertEqual(self.hub('sync-blocks', switch).returncode, 2)

    def test_checkout_with_spaces_missing_child_and_no_bytecode(self):
        isolated = self.root / 'checkout with spaces' / 'tools'
        isolated.mkdir(parents=True)
        hub = isolated / 'ssot'
        shutil.copy2(HUB, hub)
        self.alias.unlink()
        self.alias.symlink_to(hub)
        self.assertEqual(self.hub('search', 'x').returncode, 3)
        (isolated / 'helper.py').write_text('VALUE=7')
        (isolated / 'ssot-search.py').write_text(
            'import helper, json, os, sys\nprint(json.dumps([os.getcwd(), sys.argv[1:], helper.VALUE]))')
        result = self.hub('search', '--json', 'literal ; touch x', '--', '--json')
        self.assertEqual(json.loads(result.stdout), [str(self.work), ['--json', 'literal ; touch x', '--', '--json'], 7])
        self.assertFalse(list(self.root.rglob('__pycache__')))


if __name__ == '__main__':
    unittest.main()
