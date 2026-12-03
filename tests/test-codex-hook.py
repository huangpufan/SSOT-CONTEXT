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

    def invoke_codex(self, payload, *modes, **extra):
        env = dict(os.environ, **extra)
        result = subprocess.run(['bash', str(HOOK), *modes], cwd='/tmp', input=payload if isinstance(payload, str) else json.dumps(payload),
                                text=True, capture_output=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        return json.loads(result.stdout)

    def test_precompact_is_advisory(self):
        event = {'hook_event_name': 'PreCompact', 'cwd': str(self.root)}
        self.assertEqual(self.invoke_codex(event, 'pre-compact'), {})
        checker = self.root / 'checker.py'
        marker = self.root / 'ran'
        checker.write_text(f'open({str(marker)!r}, "w").close()')
        doc = self.root / 'SSOT/README.md'
        doc.write_text('# Dirty')
        for trigger in ('auto', 'manual'):
            result = self.invoke_codex(dict(event, trigger=trigger), 'pre-compact', SSOT_CHECKER=str(checker))
            self.assertIn('SSOT/README.md', result['systemMessage'])
            self.assertFalse(marker.exists())
        self.assertIn('systemMessage', self.invoke_codex(event, 'pre-compact', SSOT_DIR='SSOT/README.md',
                      SSOT_CHECKER='missing', SSOT_HOOK_STRICT='1'))
        self.assertEqual(self.invoke_codex(dict(event, stop_hook_active=True), 'stop'), {})

    def test_pretool_decisions(self):
        docs = self.root / 'docs'
        docs.mkdir()
        private = self.root / 'restricted'
        private.mkdir()
        (docs / 'alias').symlink_to(private, target_is_directory=True)
        (docs / 'leaf').symlink_to(private / 'future')
        def event(tool='Bash', args=None, cwd=None):
            return dict(hook_event_name='PreToolUse', cwd=str(cwd or self.root), tool_name=tool,
                        tool_input=args if args is not None else {'command':'git status'})
        policy = dict(SSOT_HOOK_ROOT=str(self.root), SSOT_HOOK_RESTRICTED_PATHS='["restricted","private/claims"]')
        def decide(payload, denied, **overrides):
            result = self.invoke_codex(payload, 'pre-tool', **{**policy, **overrides})
            if denied:
                output = result['hookSpecificOutput']
                self.assertEqual((output['hookEventName'], output['permissionDecision']), ('PreToolUse','deny'))
                self.assertLess(len(output['permissionDecisionReason']), 100)
                self.assertNotIn('restricted', output['permissionDecisionReason'])
            else:
                self.assertEqual(result, {})
        for bad in ('oops', 'x' * 140000, event(cwd='/does-not-exist'), dict(event(), hook_event_name='Stop')):
            decide(bad, True)
        for bad in ('oops', '{}', '["../oops"]', '["a\\u0000b"]'):
            decide(event(), True, SSOT_HOOK_RESTRICTED_PATHS=bad)
        for off in ('','[]'):
            decide('bad json', False, SSOT_HOOK_RESTRICTED_PATHS=off)
        for cmd in ('cat docs/policy.md', 'cat restricted-neighbor', 'git status -- docs/policy.md',
                    'git status --short -- docs/policy.md', 'rg --files docs',
                    'cat docs/policy.md > docs/new', """python3 -c "from pathlib import Path; print(Path('docs/policy.md').read_text())" """):
            decide(event(args={'command':cmd.strip()}), False)
        for cmd in ('cat restricted', 'cat docs/alias/item', 'cat docs/leaf', 'cat docs/a > restricted/new',
                    'cat docs/../restricted/a', 'cat $target', 'eval cmd', 'unknown docs/a',
                    'git status', 'git status --short', 'git status --porcelain', 'git status -- restricted',
                    'cat docs/a | opaque', 'cat private', 'rg word', 'python3 -c "import os"'):
            decide(event(args={'command':cmd}), True)
        for cmd in ('ls .','find .','rg --files .','grep -r word .','tar cf out .','cp . docs/copy','tree .','cat .'):
            decide(event(args={'command':cmd}), True)
        decide(event(cwd=docs, args={'command':'cat ../restricted/x'}), True)
        decide(event(cwd=docs, args={'command':'cat report.md'}), False)
        def patch(headers):
            return event('apply_patch', {'command':'*** Begin Patch\n' + headers + '\n*** End Patch'})
        decide(patch('*** Update File: docs/policy.md\n@@\n-old\n+new'), False)
        for headers in ('*** Update File: docs/a\n*** Move to: restricted/b','*** Delete File: restricted/a',
                        '*** Add File: docs/a\n+text\n*** Update File: restricted/b'):
            decide(patch(headers), True)
        decide(event('mcp__filesystem__read_file', {'path':'docs/policy.md'}), False)
        decide(event('mcp__filesystem__read_multiple_files', {'paths':['docs/a','restricted/b']}), True)
        decide(event('opaque', {'path':'docs/a'}), True)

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
