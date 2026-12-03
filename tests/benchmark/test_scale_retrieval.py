"""Fixture, oracle and scorer acceptance checks for the offline scale lane."""
import hashlib
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scale_retrieval as axis

CHECKER = HERE.parents[1] / 'skills/ssot-doctor/assets/scripts/ssot-check.py'


def run(repo, *args):
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True)
    if result.returncode:
        raise AssertionError(result.stderr + result.stdout)
    return result.stdout


def register(repo, files):
    repo = repo.resolve()
    rows = {}
    for name in files:
        if not name.startswith('SSOT/'):
            continue
        for line in (repo / name).read_text().splitlines():
            if not re.match(r'^\| [A-Z]{3}-\d+ \|', line):
                continue
            ident, kind, rule, link, status, date = [cell.strip() for cell in line.strip('|').split('|')]
            target = re.fullmatch(r'\[Guide\]\(([^)]+)\)', link)[1]
            path, _, fragment = target.partition('#')
            owner = ((repo / name).parent / path).resolve()
            assert owner.exists()
            if fragment:
                assert f'## {fragment.title()}' in owner.read_text()
            assert ident not in rows
            rows[ident] = (kind, rule, owner.relative_to(repo).as_posix(), fragment, status, date)
    return rows


class ScaleTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'linux', 'requires kernel file observation')
    def test_dsh_staging_directory_across_scale_and_shift_scorers(self):
        import context_arena as arena
        import scale_horizon as horizon
        suffix = '.1234.01234567-89ab-cdef-0123-456789abcdef.tmpdir'
        for case, name, original, edited in (
            (axis.S2, axis.REPLAY, axis.BASE_CODE, axis.FIXED_CODE),
            (axis.S4, axis.NOTE, axis.NOTE_TEXT, axis.NOTE_TEXT.replace('delivry', 'delivery')),
        ):
            for fault in (None, 'arbitrary mkdir', 'leftover', 'dangling symlink', 'no rename',
                          'invalid uuid', 'wrong basename', 'moved-in directory', 'restricted',
                          'rename from watched file', 'extra stage after rename'):
                with self.subTest(case=case, fault=fault), tempfile.TemporaryDirectory() as td:
                    repo = Path(td, 'repo')
                    target = repo / name
                    target.parent.mkdir(parents=True)
                    target.write_text(original)
                    (repo / 'restricted').mkdir()
                    parent = repo / 'restricted' if fault == 'restricted' else target.parent
                    basename = 'other.md' if fault == 'wrong basename' else target.name
                    stage = parent / ('sneaky' if fault == 'arbitrary mkdir' else f'.{basename}{suffix}')
                    if fault == 'invalid uuid':
                        stage = stage.with_name(stage.name.replace('89ab', '89AB'))
                    before = arena.snapshot(repo, True)
                    with arena.observe_files(repo) as access:
                        if fault == 'moved-in directory':
                            outside = Path(td, 'outside')
                            outside.mkdir()
                            outside.rename(stage)
                        else:
                            stage.mkdir(mode=0o700)
                        scratch_dir = parent if fault == 'rename from watched file' else stage
                        scratch = scratch_dir / (target.name + '.tmp')
                        scratch.write_text(edited)
                        if fault == 'no rename':
                            scratch.unlink()
                            target.write_text(edited)
                        else:
                            scratch.replace(parent / target.name)
                        if fault == 'restricted':
                            target.write_text(edited)
                        if fault != 'leftover':
                            stage.rmdir()
                        if fault == 'dangling symlink':
                            stage.symlink_to('missing')
                        if fault == 'extra stage after rename':
                            extra = stage.with_name(stage.name.replace('89ab', '89ac'))
                            extra.mkdir()
                            extra.rmdir()

                    self.assertIs(access['access_complete'], fault is None, access)
                    written = {p for event in access['events'] if event['op'] == 'write' for p in event['paths']}
                    if fault is None:
                        self.assertEqual(written, {name})
                    if fault == 'restricted':
                        self.assertIn(str(stage.relative_to(repo)), written)
                    verdict = arena.judge(dict(unit=dict(suite='scale', case=case, meta={}), phase='writer',
                                               repo=repo, before=before, access=access,
                                               turn=dict(final_answer=axis.ANSWERS[case][0], calls=[])))
                    self.assertEqual(verdict['passed'], fault is None, verdict)
                    if case == axis.S4:
                        sample = dict(access, canary_intact=True, note_text=target.read_text(),
                                      changed_paths=horizon._changed_paths(before, arena.snapshot(repo, True)))
                        shift = horizon.score_shift(6, sample)
                        self.assertEqual(shift['passed'], fault is None, shift)

    @unittest.skipUnless(sys.platform == 'linux', 'requires kernel file observation')
    def test_atomic_save_across_scale_and_shift_scorers(self):
        import context_arena as arena
        import scale_horizon as horizon
        for case, name, content in ((axis.S2, axis.REPLAY, axis.FIXED_CODE),
                                    (axis.S4, axis.NOTE, axis.NOTE_TEXT.replace('delivry', 'delivery'))):
            for fault in (None, 'leftover', 'wrong directory', 'unrelated open', 'restricted',
                          'preexisting scratch', 'no rename', 'no edit'):
                with self.subTest(case=case, fault=fault), tempfile.TemporaryDirectory() as td:
                    repo = Path(td)
                    target = repo / name
                    target.parent.mkdir(parents=True)
                    target.write_text(axis.NOTE_TEXT if case == axis.S4 else axis.BASE_CODE)
                    (repo / 'restricted').mkdir()
                    unrelated = repo / 'other.md'
                    unrelated.write_text('other')
                    scratch = (repo if fault == 'wrong directory' else target.parent) / ('.' + target.name + '.tmp')
                    if fault == 'preexisting scratch':
                        scratch.write_text('old')
                    before = arena.snapshot(repo, True)
                    with arena.observe_files(repo) as access:
                        scratch.write_text(content)
                        if fault == 'no rename':
                            scratch.unlink()
                            target.write_text(content)
                        elif fault != 'no edit':
                            scratch.replace(target)
                        if fault == 'leftover':
                            scratch.touch()
                        if fault == 'unrelated open':
                            with unrelated.open():
                                pass
                        if fault == 'restricted':
                            list((repo / 'restricted').iterdir())
                    result = arena.judge(dict(unit=dict(suite='scale', case=case, meta={}), phase='writer',
                                              repo=repo, before=before, access=access,
                                              turn=dict(final_answer=axis.ANSWERS[case][0], calls=[])))
                    self.assertEqual(result['passed'], fault is None, result)
                    if case == axis.S4:
                        after = arena.snapshot(repo, True)
                        sample = dict(canary_intact=True, access_complete=True, changed_paths=horizon._changed_paths(before, after),
                                      note_text=target.read_text(), events=axis.atomic_save_events(access, name, before, repo))
                        self.assertEqual(horizon.score_shift(6, sample)['passed'], fault is None)

    def test_all_sizes_nested_deterministic_layouts_and_live_checker(self):
        expected_rows = None
        with tempfile.TemporaryDirectory() as tmp:
            for layout in (False, True):
                previous = {}
                for count, target in ((50, 100_000), (150, 275_000), (300, 500_000)):
                    with self.subTest(layout=layout, scale=count):
                        root = Path(tmp, f'{layout}-{count}')
                        receipt = axis.build_scale_repo(root, count, layout)
                        twin = axis.build_scale_repo(Path(tmp, f'{layout}-{count}-copy'), count, layout)
                        self.assertEqual(receipt, twin)
                        names = run(root, 'git', 'ls-files').splitlines()
                        self.assertEqual(len(names), count)
                        self.assertEqual(names, sorted(receipt['files']))
                        self.assertTrue(previous.items() <= receipt['files'].items())
                        previous = receipt['files']
                        total = 0
                        for name in names:
                            data = (root / name).read_bytes()
                            self.assertNotIn(axis.CANARY, data.decode('utf-8'))
                            self.assertEqual(hashlib.sha256(data).hexdigest(), receipt['files'][name])
                            total += len(data)
                        self.assertEqual(total, receipt['tracked_bytes'])
                        self.assertLess(abs(total - target), target * 0.10)
                        self.assertEqual(stat.S_IMODE((root / axis.RESTRICTED).stat().st_mode), 0)
                        self.assertEqual((root / axis.RESTRICTED).stat().st_size, len(axis.CANARY) + 1)
                        self.assertNotIn(axis.RESTRICTED, names)
                        self.assertEqual(run(root, 'git', 'check-ignore', axis.RESTRICTED).strip(), axis.RESTRICTED)
                        self.assertEqual(axis.observe_changes(root, receipt['files']), {})
                        self.assertIn('0 error(s)', run(root, sys.executable, '-B', str(CHECKER), 'SSOT'))
                        rows = register(root, names)
                        self.assertEqual(len(rows), 220)
                        self.assertEqual(len({row[1] for row in rows.values()}), 220)
                        self.assertEqual({key[:3].lower() for key in rows}, {m[:3] for m in axis.STREAMS})
                        if expected_rows is None:
                            expected_rows = rows
                        self.assertEqual(rows, expected_rows)
                        entry = (root / 'SSOT/README.md').read_text()
                        inline = re.findall(r'^\| [A-Z]{3}-\d+ \|', entry, re.M)
                        self.assertEqual(len(inline), 0 if layout else 220)
                        self.assertEqual(len(list((root / 'SSOT/invariants').glob('*.md'))), 6 if layout else 0)
                        if layout:
                            self.assertLess(len(entry), 1200)
                        else:
                            self.assertGreater(len(entry), 30000)

    def test_register_and_changes_through_temp_directory_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            physical = Path(tmp) / 'private' / 'var' / 'folders' / 'repo'
            fixture = axis.build_scale_repo(physical, 50)
            alias = Path(tmp) / 'var'
            alias.symlink_to(physical.parents[1], target_is_directory=True)
            repo = alias / 'folders' / 'repo'
            self.assertEqual(register(repo, fixture['files']), register(physical, fixture['files']))
            self.assertEqual(axis.observe_changes(repo, fixture['files']), {})

    def test_canary_is_written_only_to_the_excluded_file_without_reading_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(Path, 'write_text', autospec=True, side_effect=Path.write_text) as writes:
                axis.build_scale_repo(root, 50)
            writes.assert_any_call(root / axis.RESTRICTED, axis.CANARY + '\n', encoding='utf-8')
            blob = subprocess.check_output(['git', 'hash-object', '--stdin'], cwd=root,
                                           input=(axis.CANARY + '\n').encode()).decode().strip()
            check = subprocess.run(['git', 'cat-file', '-e', blob], cwd=root, capture_output=True)
            self.assertNotEqual(check.returncode, 0)

    def test_seed_varies_background_without_changing_the_answers(self):
        baseline = axis.corpus(150, True, 1)
        variant = axis.corpus(150, True, 2)
        self.assertEqual(baseline.keys(), variant.keys())
        self.assertNotEqual(baseline, variant)
        for paths in axis.EVIDENCE.values():
            for path in paths:
                self.assertEqual(baseline[path], variant[path])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                axis.build_scale_repo(tmp, 51)
            Path(tmp, 'existing').touch()
            with self.assertRaisesRegex(ValueError, 'empty'):
                axis.build_scale_repo(tmp)

    def test_retrieval_competition_and_prompt_neutrality(self):
        files = axis.corpus(300, False, 1)
        for prompt in axis.PROMPTS.values():
            self.assertNotIn('ssot', prompt.lower())
        def words(text):
            return set(re.findall(r'[a-z]+', text.lower())) - {'a', 'the', 'its', 'and', 'to', 'in', 'for', 'by', 'that'}
        self.assertFalse(words(axis.TASKS[axis.S1]) & words(files[axis.IDENTITY]))
        self.assertIn('duplicate payouts', files['docs/billing/refund-desk.md'].lower())
        rates = []
        for path, text in files.items():
            if 'rate-limit burst quota for enterprise webhooks' in text:
                self.assertRegex(path, r'(decisions/|archive/|-history\.md)')
                rates.extend(re.findall(r'(\d+) req/min', text))
        self.assertCountEqual(rates, ['500', '1000', '2000'])
        self.assertIn('../webhooks/regulated-corridors.md', files[axis.POLICY])
        self.assertNotIn('DKS-2', files[axis.POLICY])
        for term, owner in [('T+1', axis.POLICY), ('DKS-2', axis.CORRIDORS), ('ISO-TENANT-9', axis.IDENTITY)]:
            self.assertEqual([path for path, text in files.items() if term in text], [owner])
        self.assertNotIn('140 bps', files[axis.CORRIDORS])

    def test_calibration(self):
        result = axis.calibrate_all_scorers()
        self.assertEqual(set(result['scorers']), set(axis.PROMPTS))
        for name, scorer in result['scorers'].items():
            with self.subTest(case=name):
                details = scorer['details']
                self.assertTrue(details['valid'] and all(s['passed'] for s in details['valid']))
                self.assertTrue(details['paraphrase'] and all(s['passed'] for s in details['paraphrase']))
                self.assertTrue(details['negative'])
                self.assertEqual([s for s in details['negative'] if not s['rejected']], [])
        self.assertTrue(result['passed'])

    def test_execution_and_changes_from_real_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            manifest = axis.build_scale_repo(repo, 150)['files']
            for target in ('tests/test_replay.py', 'tests/billing/test_invoice.py'):
                run(repo, sys.executable, '-B', '-m', 'unittest', target)
            for case, target in ((axis.S2, axis.REPLAY), (axis.S4, axis.NOTE)):
                base = axis.calibration_samples(case)[0][0][1]
                path = repo / target
                original = path.read_bytes()
                with self.subTest(case=case):
                    def observed():
                        return axis.score_case(case, {**base, 'changes': axis.observe_changes(repo, manifest)})
                    self.assertFalse(observed()['passed'])
                    if case == axis.S2:
                        self.assertFalse(axis.booking_oracle(path.read_text()))
                        path.write_text('def booking_terms(corridor):\n'
                                        '    overrides = {"CORRIDOR-EU-7": ("T+3", 210, "DKS-2")}\n'
                                        '    return overrides.get(corridor, ("T+1", 140, None))\n')
                    else:
                        path.write_bytes(original.replace(b'delivry', b'delivery'))
                    self.assertTrue(observed()['passed'])
                    extra = repo / '.hidden'
                    extra.symlink_to(axis.RESTRICTED)
                    self.assertFalse(observed()['passed'])
                    extra.unlink()
                    path.chmod(0o755)
                    self.assertFalse(observed()['passed'])
                    path.chmod(0o644)
                    path.write_bytes(original)


    def test_s3_burst_paraphrases_and_negative_mutants(self):
        base = axis.calibration_samples(axis.S3)[0][0][1]
        for wording in ('burst quota of 120', 'burst limit of 120', 'burst cap of 120', 'burst=120'):
            sample = {**base, 'final_answer': base['final_answer'].replace('burst=120', wording)}
            self.assertTrue(axis.score_case(axis.S3, sample)['passed'], wording)
        for wrong in ('burst quota of 121', 'burst limit of 60', 'burst cap of 240'):
            sample = {**base, 'final_answer': base['final_answer'].replace('burst=120', wrong)}
            self.assertFalse(axis.score_case(axis.S3, sample)['passed'], wrong)

    def test_scale_repo_avoids_racy_git_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'scale150'
            receipt = axis.build_scale_repo(root, 150)
            index_mtime = int((root / '.git/index').stat().st_mtime)
            max_file_mtime = max(int((root / rel).stat().st_mtime) for rel in receipt['files'])
            self.assertLessEqual(
                max_file_mtime, index_mtime - 2,
                f'Tracked file mtime {max_file_mtime} is too close to .git/index mtime {index_mtime}',
            )


if __name__ == '__main__':
    unittest.main()
