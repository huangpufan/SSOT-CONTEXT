"""End-to-end routing, graph evidence, confinement and coverage contracts."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from contextlib import closing

CLI = Path(__file__).resolve().parents[1] / 'tools/ssot-impact.py'
IMPACT = runpy.run_path(str(CLI))
HEADER = ('## Invariants\n| ID | Kind | Rule | Explained in | Status | Source |\n'
          '|---|---|---|---|---|---|\n')


class Impact(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'repo'
        self.put('CONTEXT.md', '---\nssot_format: 5\n---\n')

    def put(self, path, value):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value)
        return file

    def cli(self, *args, code=0):
        run = subprocess.run([CLI, '--root', self.root, '--json', *args], capture_output=True, timeout=10)
        self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
        return run.stdout

    def rows(self, *args, **kwargs):
        return json.loads(self.cli(*args, **kwargs))['results']

    def test_deleted_path_bidirectional_links_and_shortest_chain(self):
        self.put('CONTEXT.md', '[ops][policy]\n[policy]: ops.md\n')
        self.put('ops.md', '[deleted](src/old.py)\n[cycle](guide.md)')
        self.put('guide.md', '[owner](ops.md)')
        self.put('other.md', '[three](guide.md)')
        self.put('unrelated.md', 'Ordinary playbook')
        args = ['--path', 'src/old.py', '--owner', 'guide.md', '--owner', 'other.md', '--owner', 'unrelated.md']
        rows = self.rows(*args)
        self.assertEqual({r['path'] for r in rows}, {'ops.md', 'guide.md', 'CONTEXT.md'})
        row = next(r for r in rows if r['path'] == 'CONTEXT.md')
        self.assertEqual((row['kind'], row['line']), ('backlink', 1))
        self.assertEqual(row['via'][-2:], ['ops.md', 'CONTEXT.md'])
        self.assertEqual(self.rows(*args, '--hops', '0'), [r for r in rows if not r['depth']])

    def test_invariant_shard_retired_and_hidden_skill(self):
        self.put('SSOT/README.md', HEADER + r'| INV-10 | rule | a\|b | docs | confirmed | user |' + '\n')
        self.put('SSOT/invariants/payment.md', HEADER + '| INV-10 | rule | Scoped | docs | confirmed | user |\n'
                 '## History (cold)\n| INV-90 | rule | Old | docs | retired | user |')
        self.put('SSOT/info.md', 'INV-100')
        self.put('.agents/skills/grant/SKILL.md', 'Maintain INV-10')
        self.put('.agents/skills/ssot-grant/SKILL.md', 'INV-10')
        rows = self.rows('--invariant', 'INV-10')
        self.assertEqual([(r['kind'], r['line']) for r in rows],
                         [('hidden_skill', 1), ('invariant_row', 4), ('invariant_row', 4)])
        self.assertEqual(self.rows('--invariant', 'INV-90')[0]['resolution'], 'retired')

    def test_python_names_and_alias_shadow(self):
        self.put('src/govern.py', 'async def 授权():\n    pass\nclass Policy:\n    def 授权(self): pass\n'
                 'from remote import 授权 as grant\ngrant()\nobj.授权()\n'
                 'def local(grant):\n    grant()\n# 授权\nexample = "授权"')
        rows = self.rows('--symbol', '授权')
        self.assertEqual([(r['line'], r['resolution']) for r in rows if r['kind'] == 'definition'],
                         [(1, '授权'), (4, 'Policy.授权')])
        self.assertEqual([r['line'] for r in rows if r['kind'] == 'lexical_reference'], [6, 7])
        self.assertEqual(next(r['line'] for r in rows if r['kind'] == 'import'), 5)

    def test_non_python_tokens_and_imports(self):
        examples = {
            'js': 'export function metric() {}\nimport {metric} from "x";\nmetric()\n// metric\n"metric"\n',
            'ts': 'interface metric {}\nimport type {metric} from "x";\nref(metric)\n/* metric */\n`metric`',
            'go': 'func metric() {}\nimport "org/metric"\nmetric()\n// metric\n`metric`',
            'rs': 'fn metric() {}\nuse crate::metric;\nmetric();\n/* metric */\nr#"metric"#',
            'sh': 'metric() { :; }\nsource metric\nmetric\n# metric\necho "metric"',
        }
        for ext, value in examples.items():
            self.put('src/module.' + ext, value)
        rows = self.rows('--symbol', 'metric')
        for ext in examples:
            with self.subTest(ext=ext):
                self.assertEqual([(r['kind'], r['line']) for r in rows if r['path'].endswith('.' + ext)],
                                 [('definition', 1), ('import', 2), ('lexical_reference', 3)])

    def test_no_code_execution_syntax_gap_and_limit(self):
        self.put('src/module.py', 'raise AssertionError("never import")\ndef found(): pass\nfound()')
        self.put('src/syntax.py', 'def broken(')
        report = json.loads(self.cli('--symbol', 'found', '--limit', '1', code=3))
        self.assertTrue(report['truncated'])
        self.assertEqual(report['counts']['total'], 2)
        self.assertTrue(any('src/syntax.py' in g for g in report['gaps']))
        self.assertEqual(len(report['results']), 1)

    def test_exclusions_win_on_explicit_inputs_and_every_hop(self):
        self.put('CONTEXT.md', '[owner](ops.md) [secret](restricted/data.md)')
        self.put('ops.md', 'tracked [secret](restricted/data.md) [private](sealed/doc.md)')
        self.put('restricted/data.md', 'tracked')
        self.put('sealed/doc.md', 'tracked')
        self.put('.hidden/data.py', 'tracked()')
        self.put('src/good.py', 'tracked()')
        self.put('.agents/skills/unused/SKILL.md', 'tracked')
        self.put('.agents/skills/telemetry/SKILL.md', '[ops](../../../ops.md)')
        rows = self.rows('--symbol', 'tracked', '--source', '.', '--owner', 'restricted/data.md',
                         '--exclude', 'sealed', '--skill', '.agents/skills/telemetry/SKILL.md')
        self.assertEqual({r['path'] for r in rows},
                         {'ops.md', 'CONTEXT.md', 'src/good.py', '.agents/skills/telemetry/SKILL.md'})
        self.assertEqual(next(r['via'] for r in rows if r['path'].endswith('SKILL.md')),
                         ['ops.md', '.agents/skills/telemetry/SKILL.md'])

    def test_order_and_unsafe_nodes(self):
        files = [('src/b.py', 'mark()'), ('src/a.py', 'def mark(): pass')]
        for path, text in files:
            self.put(path, text)
        first = self.cli('--symbol', 'mark')
        for path, text in files[::-1]:
            (self.root / path).unlink()
            self.put(path, text)
        self.assertEqual(first, self.cli('--symbol', 'mark'))
        (self.root / 'src/a.py').unlink()
        (self.root / 'src/a.py').symlink_to(self.root / 'src/b.py')
        os.mkfifo(self.root / 'src/fifo.py')
        alias = self.root.parent / 'parent alias'
        alias.symlink_to(self.root.parent, target_is_directory=True)
        self.root = alias / self.root.name
        partial = json.loads(self.cli('--symbol', 'mark', code=3))
        self.assertEqual([r['path'] for r in partial['results']], ['src/b.py'])
        self.assertEqual(len(partial['gaps']), 2)

    def test_replacement_between_selection_and_open(self):
        self.put('ops.md', 'ok')
        secret = self.put('restricted/doc.md', 'protected')
        with closing(IMPACT['_COMMON'].Tree.from_scan_root(self.root)) as tree:
            scope = IMPACT['Corpus'](tree, [])
            self.assertEqual(scope.collect(['ops.md'], lambda p: True), {'ops.md'})
            (self.root / 'ops.md').unlink()
            (self.root / 'ops.md').symlink_to(secret)
            self.assertIsNone(scope.read('ops.md'))
            self.assertTrue(scope.gaps)

    def test_usage_and_explicit_source_selection(self):
        self.put('src/module.py', 'selected()')
        self.put('custom/module.py', 'selected()')
        self.assertEqual([r['path'] for r in self.rows('--symbol', 'selected', '--source', 'custom')],
                         ['custom/module.py'])
        for args in [[], ['--symbol', 'x', '--path', 'y'], ['--path', '../outside'],
                     ['--symbol', 'two words'], ['--path', 'x', '--hops', '3']]:
            self.cli(*args, code=2)
        self.assertFalse(list(self.root.rglob('__pycache__')))

    def test_python_rebound_import_alias_clears_stale_mapping(self):
        self.put('src/rebind.py', 'from a import target as fn\nfrom b import other as fn\nfn()\n')
        rows = self.rows('--symbol', 'target')
        lines = [(r['kind'], r['line']) for r in rows]
        self.assertEqual(lines, [('import', 1)])


def measure():
    """Time the real executable including startup, parsing, JSON and process exit."""
    import math
    import platform
    import statistics
    import time

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        owners = root / 'SSOT'
        owners.mkdir()
        src = root / 'src'
        src.mkdir()
        (owners / 'README.md').write_text('---\nssot_format: 4\n---\n' +
                                         ''.join(f'[owner](doc{i}.md)\n' for i in range(95)))
        for i in range(95):
            (owners / f'doc{i}.md').write_text('## Procedure\nmetric\n[related](doc0.md)\n')
        for i in range(32):
            (src / f'm{i}.py').write_text('def metric(): pass\n')
        files = [p for p in root.rglob('*') if p.is_file()]
        print(platform.node(), platform.machine(), platform.python_version(), len(files), 'files,',
              sum(p.stat().st_size for p in files), 'bytes', flush=True)
        for cold, count in [(False, 100), (True, 20)]:
            for query, total in [('absent', 0), ('metric', 128)]:
                command = [CLI, '--root', root, '--symbol', query, '--limit', '512', '--json']
                def invoke():
                    start = time.perf_counter_ns()
                    data = subprocess.check_output(command)
                    elapsed = (time.perf_counter_ns() - start) / 1e6
                    report = json.loads(data)
                    assert report['counts']['total'] == total, report['counts']
                    return elapsed
                invoke()
                samples = []
                for _ in range(count):
                    if cold:
                        for path in files:
                            with path.open('rb') as stream:
                                os.fsync(stream.fileno())
                                os.posix_fadvise(stream.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                    samples.append(invoke())
                print(f'{"fixture eviction advised" if cold else "warm"} {query} n={count} '
                      f'p50={statistics.median(samples):.2f} ms '
                      f'p95={sorted(samples)[math.ceil(count*.95)-1]:.2f} ms', flush=True)


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--measure']:
        measure()
    else:
        unittest.main()
