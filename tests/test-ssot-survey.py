#!/usr/bin/env python3
"""Offline CLI contract tests for the confined repository survey."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / 'tools/ssot-survey.py'


class SurveyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=TOOL.parent.parent)
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def run_tool(self, *args, code=0):
        result = subprocess.run([sys.executable, '-B', str(TOOL), str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def git(self, *args):
        return subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null', '-C', str(self.root), *args], capture_output=True, text=True, check=True).stdout.strip()

    def test_documents_commands_and_determinism(self):
        self.write('README.md', '# Intro\nText\n## Work\nMore\n```md\n# Fake\n```\n### Deep\n你好\n')
        self.write('decisions/one.md', '# Decision\n')
        self.write('notes-history.md', '# History\n')
        self.write('SSOT/README.md', '---\nssot_format: 4\nlanguage: en\n---\n# Entry\n<!-- SSOT-CONTEXT:BEGIN -->\n')
        self.write('node_modules/ignore.md', '# Invisible\n')
        self.write('.github/workflows/test.yml', 'jobs:\n  test:\n    steps:\n      - name: Tests\n        run: |\n          python -m unittest\n          make check\n      - run: npm run lint\n')
        self.write('Makefile', 'test:\n\tpython -m unittest\nbuild:\n\t@echo build\n')
        self.write('package.json', '{"scripts":{"test":"node --test","lint":"eslint ."}}')
        self.write('pyproject.toml', '[tool.pytest.ini_options]\n[tool.ruff]\n[build-system]\n[tool.poe.tasks]\nverify = "pytest -q"\n')
        self.write('Cargo.toml', '[package]\nname="example"\n')
        self.write('go.mod', 'module example.org/app\n')
        self.write('tox.ini', '[testenv]\ncommands =\n    python -m unittest\n    ruff check .\n')
        self.write('tests/fixtures/binary.gz', 'x').write_bytes(b'\x00\xff')
        self.write('justfile', 'lint:\n    ruff check .\n')
        data = self.run_tool()
        self.assertEqual(data, self.run_tool())
        self.assertEqual(data['schema_version'], 1)
        self.assertEqual(data['repo_root_name'], self.root.name)
        docs = {x['path']: x for x in data['documents']}
        self.assertNotIn('node_modules/ignore.md', docs)
        self.assertEqual([h['title'] for h in docs['README.md']['headings']], ['Intro', 'Work', 'Deep'])
        self.assertEqual(docs['README.md']['headings'][0]['end_line'], 9)
        self.assertTrue(docs['decisions/one.md']['is_cold'])
        self.assertTrue(docs['notes-history.md']['is_cold'])
        self.assertTrue(docs['SSOT/README.md']['has_managed_block'])
        self.assertEqual(data['existing_ssot']['ssot_format'], '4')
        commands = {x['command'] for x in data['ci_and_commands']}
        self.assertTrue({'python -m unittest\nmake check', 'npm run lint', 'node --test', 'eslint .', 'echo build', 'ruff check .', 'cargo test', 'go test ./...', 'pytest -q', 'python -m unittest\nruff check .'}.issubset(commands), commands)

    def test_hidden_skills_and_instruction_chains(self):
        self.write('.agents/skills/ssot-doctor/SKILL.md', '---\nname: ssot-doctor\ndescription: Check memory\n---\n# Doctor\n')
        self.write('.codex/skills/project/SKILL.md', '---\nname: project\ndescription: Build project\n---\n')
        self.write('AGENTS.md', 'a' * 20000)
        self.write('src/AGENTS.override.md', '中' * 5000)
        self.write('src/CLAUDE.md', 'hello')
        data = self.run_tool()
        self.assertEqual([s['classification'] for s in data['hidden_skills']], ['managed_ssot', 'repo_local_project_skill'])
        chain = next(x for x in data['codex_instruction_chain']['chains'] if x['directory'] == 'src')
        self.assertEqual(chain['total_bytes'], 35005)
        self.assertTrue(chain['exceeds_limit'])
        self.assertTrue(data['codex_instruction_chain']['any_exceeds_limit'])

    def test_git_protections_no_hooks(self):
        self.git('init', '-q')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.write('src/auth.py', 'pass\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'fix: prevent duplicate authentication')
        first = self.git('rev-parse', 'HEAD')
        self.write('src/auth.py', '# restored\n')
        self.write('tests/test_guard.py', 'assert True  # invariant: never duplicate\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'revert: restore compatibility')
        marker = self.root / 'hook-was-run'
        hook = self.write('.git/hooks/fsmonitor', '#!/bin/sh\ntouch "' + str(marker) + '"\n')
        hook.chmod(0o755)
        self.git('config', 'core.fsmonitor', str(hook))
        data = self.run_tool()
        self.assertFalse(marker.exists())
        self.assertTrue(data['is_git_repo'])
        self.assertEqual(data['head_sha'], self.git('rev-parse', 'HEAD'))
        records = data['protection_candidates']['by_module']['src']
        self.assertEqual({r['kind'] for r in records}, {'fix', 'revert'})
        self.assertIn(first[:10], {r['sha'] for r in records})
        self.assertEqual(len(data['protection_candidates']['test_guards']), 1)
        short = self.run_tool('--max-commits', '1')
        self.assertEqual(len(short['protection_candidates']['by_module']['src']), 1)

    def test_unsafe_entries_bounded_reads_and_output(self):
        self.write('README.md', '# Safe\n')
        external = tempfile.TemporaryDirectory(dir=TOOL.parent.parent)
        self.addCleanup(external.cleanup)
        outside = Path(external.name) / 'secret.md'
        outside.write_text('# DO NOT DISCLOSE')
        (self.root / 'escape.md').symlink_to(outside)
        (self.root / 'linked').symlink_to(self.root, target_is_directory=True)
        os.mkfifo(self.root / 'pipe.md')
        with (self.root / 'large.md').open('wb') as stream:
            stream.truncate(4 * 1024 * 1024 + 1)
        self.write('invalid.md', 'x').write_bytes(b'\xff')
        data = self.run_tool(code=3)
        gaps = {g['path'] for g in data['skipped_or_unreadable']}
        self.assertEqual(gaps, {'escape.md', 'linked', 'pipe.md', 'large.md', 'invalid.md'})
        self.assertNotIn(str(self.root), json.dumps(data))
        self.assertNotIn('DO NOT DISCLOSE', json.dumps(data))
        self.run_tool('--out', '.ssot-work/survey.json', code=3)
        self.assertTrue((self.root / '.ssot-work/survey.json').is_file())
        self.assertFalse((self.root / '.gitignore').exists())
        before = (self.root / '.ssot-work/survey.json').read_bytes()
        self.run_tool('--out', '.ssot-work/survey.json', code=3)
        self.assertEqual(before, (self.root / '.ssot-work/survey.json').read_bytes())
        self.run_tool('--out', '../leak.json', code=2)
        self.run_tool('--out', 'README.md', code=2)

    def test_output_and_root_symlinks_refused(self):
        directory = self.root / 'real'
        directory.mkdir()
        (self.root / '.ssot-work').symlink_to(directory, target_is_directory=True)
        self.run_tool('--out', '.ssot-work/survey.json', code=3)
        self.assertFalse((directory / 'survey.json').exists())
        result = subprocess.run([sys.executable, '-B', str(TOOL), str(self.root / '.ssot-work')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(str(self.root), result.stdout)

    def test_read_only_and_markdown(self):
        self.write('README.md', '# One\n')
        before = sorted(str(x.relative_to(self.root)) for x in self.root.rglob('*'))
        self.run_tool()
        self.assertEqual(before, sorted(str(x.relative_to(self.root)) for x in self.root.rglob('*')))
        result = subprocess.run([sys.executable, '-B', str(TOOL), str(self.root), '--markdown'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn('# Repository survey', result.stdout)
        self.assertIn('README.md', result.stdout)


if __name__ == '__main__':
    unittest.main()
