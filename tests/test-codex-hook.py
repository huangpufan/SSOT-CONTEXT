#!/usr/bin/env python3
"""Offline checks of the Codex Stop hook protocol."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOK = Path(__file__).resolve().parent.parent / 'tools/ssot-codex-hook.sh'


class CodexStopProtocolTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        subprocess.run(['git', '-C', str(self.root), 'config', 'user.email', 'test@example.com'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'config', 'user.name', 'Test'], check=True)
        (self.root / 'SSOT').mkdir()
        (self.root / 'SSOT/README.md').write_text('# Entry\n')
        subprocess.run(['git', '-C', str(self.root), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'commit', '-qm', 'initial'], check=True)

    def tearDown(self):
        self.temp.cleanup()

    def invoke_codex(self, payload, **extra):
        env = dict(os.environ, **extra)
        result = subprocess.run(['bash', str(HOOK)], cwd='/tmp', input=json.dumps(payload),
                                text=True, capture_output=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return json.loads(result.stdout)

    def test_codex_bsd_readlink_and_global_checkers(self):
        tools = self.root / 'hook-copy'
        tools.mkdir()
        for name in ('ssot-codex-hook.sh', 'ssot-hook-common.sh'):
            shutil.copy2(HOOK.parent / name, tools / name)
        bindir = self.root / 'bin'
        bindir.mkdir()
        stub = bindir / 'readlink'
        stub.write_text('#!/bin/sh\ncase "$1" in -*) exit 1;; esac\nexec /usr/bin/readlink "$@"\n')
        stub.chmod(0o755)
        home = self.root / 'home'
        home.mkdir()
        env = {**os.environ, 'HOME': str(home), 'PATH': str(bindir) + os.pathsep + os.environ['PATH'],
               'SSOT_HOOK_ALWAYS': '1'}
        for key in ('SSOT_CHECKER', 'CODEX_HOME', 'CLAUDE_CONFIG_DIR', 'DSH_HOME', 'SSOT_DIR', 'SSOT_HOOK_STRICT'):
            env.pop(key, None)
        def run(**extra):
            result = subprocess.run(['bash', str(tools / 'ssot-codex-hook.sh')], cwd=self.root,
                                    input=json.dumps({'cwd': str(self.root)}), text=True,
                                    capture_output=True, env={**env, **extra})
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        for variable in ('CODEX_HOME', 'CLAUDE_CONFIG_DIR', 'DSH_HOME'):
            location = self.root / variable
            checker = location / 'skills/ssot-doctor/assets/scripts/ssot-check.py'
            checker.parent.mkdir(parents=True)
            marker = self.root / 'marker'
            checker.write_text(f'from pathlib import Path\nPath({str(marker)!r}).write_text("ran")\n')
            for strict in ('0', '1'):
                marker.unlink(missing_ok=True)
                self.assertEqual(run(**{variable: str(location), 'SSOT_HOOK_STRICT': strict}), {})
                self.assertTrue(marker.exists())
        self.assertEqual(run(SSOT_DIR='missing/child'), {})
        (self.root / 'escape').symlink_to(self.root.parent / 'outside')
        self.assertEqual(run(SSOT_DIR='escape/missing')['decision'], 'block')

    def test_codex_stop_active_and_clean(self):
        (self.root / 'SSOT/README.md').unlink()
        self.assertEqual(self.invoke_codex({'cwd': str(self.root), 'stop_hook_active': True}), {})
        self.assertEqual(self.invoke_codex({'cwd': '/tmp'}), {})

    def test_codex_deleted_entry_and_cwd(self):
        (self.root / 'SSOT/README.md').unlink()
        result = self.invoke_codex({'cwd': str(self.root)})
        self.assertEqual(result['decision'], 'block')
        self.assertTrue(result['reason'])

    def test_codex_json_reason_and_strict(self):
        checker = self.root / 'checker.py'
        checker.write_text('import sys\nprint(\'中文 "quoted"\\nsecond\')\nsys.exit(1)\n')
        result = self.invoke_codex({'cwd': str(self.root)}, SSOT_CHECKER=str(checker), SSOT_HOOK_ALWAYS='1')
        self.assertIn('中文 "quoted"\nsecond', result['reason'])
        result = self.invoke_codex({'cwd': str(self.root)}, SSOT_CHECKER='missing', SSOT_HOOK_ALWAYS='1', SSOT_HOOK_STRICT='1')
        self.assertEqual(result['decision'], 'block')

    def test_codex_format5_deleted_and_gitless(self):
        entry = self.root / 'context.md'
        entry.write_text('# Context\n')
        subprocess.run(['git', '-C', str(self.root), 'add', 'context.md'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'commit', '-qm', 'context'], check=True)
        entry.unlink()
        self.assertEqual(self.invoke_codex({'cwd': str(self.root)}, SSOT_DIR='context.md')['decision'], 'block')
        space = self.root.parent / (self.root.name + '-space')
        space.mkdir()
        self.addCleanup(space.rmdir)
        entry = space / 'context.md'
        entry.write_text('# Space\n')
        self.addCleanup(entry.unlink)
        checker = self.root / 'checker.py'
        checker.write_text('import sys; print("space error"); sys.exit(1)')
        result = self.invoke_codex({'cwd': str(space)}, SSOT_DIR='context.md', SSOT_CHECKER=str(checker))
        self.assertIn('space error', result['reason'])

    def test_codex_rename_is_relevant(self):
        doc = self.root / 'original.md'
        doc.write_text('# Original')
        subprocess.run(['git', '-C', str(self.root), 'add', 'original.md'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'commit', '-qm', 'document'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'mv', 'original.md', 'renamed.md'], check=True)
        checker = self.root / 'checker.py'
        checker.write_text('import sys; print("rename checked"); sys.exit(1)')
        result = self.invoke_codex({'cwd': str(self.root)}, SSOT_CHECKER=str(checker))
        self.assertIn('rename checked', result['reason'])

    def test_codex_symlink_escape(self):
        (self.root / 'SSOT/README.md').unlink()
        (self.root / 'SSOT/README.md').symlink_to('/tmp/external-entry')
        self.assertEqual(self.invoke_codex({'cwd': str(self.root)})['decision'], 'block')


if __name__ == '__main__':
    unittest.main()
