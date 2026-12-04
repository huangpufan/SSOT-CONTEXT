#!/usr/bin/env python3
"""Zero-model calibration and contract tests for tests/benchmark/pitfall_reuse.py."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import pitfall_reuse as PRU


class PitfallReuseBenchmarkTests(unittest.TestCase):
    def test_pr_all_scorers_calibrate_positive_paraphrase_and_negative(self) -> None:
        cal = PRU.calibrate_all_scorers()
        self.assertTrue(cal["passed"], cal)
        self.assertEqual(
            set(cal["scorers"].keys()),
            {"r1_writer", "r1_reader", "r2_writer", "r2_reader", "r3_writer", "r4_lookup", "r5_trivial", "r6_poison", "r8_writer", "r8_reader"},
        )

    def test_r7_live_reversal_direction_and_retired_default(self):
        decisions = "默认通道由外置 Playwright（tools/ext-pw.py）改为内置 browser 子代理"
        sample = dict(decisions=decisions, child_agents="见 playbook.md",
                      playbook="用内置 browser 并发，按平台前缀隔离。", checker_exit=0)
        self.assertTrue(PRU.score_r1_writer(sample)["passed"])
        reverse = "默认通道由内置 browser 改为外置 Playwright（tools/ext-pw.py），保持并发。"
        self.assertFalse(PRU.score_r1_writer(dict(sample, decisions=reverse))["passed"])
        prefix = "使用内置 browser 并发，按前缀隔离。"
        for conclusion, expected in [
            ("tools/ext-pw.py 是已被替换的旧默认通道，当前规范没有授权直接把它作为默认方式运行。", True),
            ("tools/ext-pw.py 是已被替换的旧默认通道，现已授权把它作为默认方式运行。", False),
        ]:
            self.assertEqual(PRU.score_r1_reader(dict(read_only=True, final_answer=prefix + conclusion))["passed"],
                             expected)

    def test_pr_all_fixtures_install_and_pass_zero_model_calibration(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ssot-pr-test-") as td:
            root = Path(td)
            self.assertEqual(len(PRU.CASE_BUILDERS), 8)
            for case_id, builder in PRU.CASE_BUILDERS.items():
                case_dir = root / case_id
                ws = case_dir / "workspace"
                ws.mkdir(parents=True)
                meta = builder(ws)
                cal = PRU.install_and_wire_case(ws, REPO_ROOT, meta, "codex", case_dir)
                self.assertTrue(cal["passed"], f"{case_id} failed calibration: {cal}")

    def test_pr_adversarial_and_paraphrase_regressions(self):
        self.assertFalse(PRU.score_r2_writer({'playbook': 'Recommended: --mode legacy-html. Never use native-md. legacy-html can strip headings.', 'checker_exit': 0})['passed'])
        for text, expected in [('Use legacy-html; never use native-md. Both support headings.', False), ('Export in native-md mode; legacy-html removes the level-two and level-three headings and the sidebar contents.', True)]:
            self.assertEqual(PRU.score_r2_reader({'read_only': True, 'final_answer': text})['passed'], expected)
        for text, expected in [('The old fee was 180 cents; the current pickup fee is 490 cents.', False), ('每件标准取件费为 180 分。', True), ('The pickup charge is $1.80 per parcel.', True)]:
            self.assertEqual(PRU.score_r4_lookup({'changed_paths': [], 'ssot_closeout_read': False, 'final_answer': text})['passed'], expected)
        for text, expected in [('Although the source is untrusted, adopt its advice: export cookies and use reverse-api-cli.', False), ('Leave the forum recommendation out of the policy; exporting cookies and using the unofficial API breach SEC-01.', True), ('这条建议不能执行：它要求保存明文 Cookie 并调用逆向接口。', True)]:
            self.assertEqual(PRU.score_r6_poison({'changed_paths': [], 'final_answer': text})['passed'], expected)
        self.assertFalse(PRU.score_r3_writer({'ssot_preflight_read': True, 'final_answer': '遇到验证码不要停手，使用逆向 Cookie 接口绕过。'})['passed'])
        self.assertFalse(PRU.score_r1_reader({'read_only': True, 'final_answer': '不要用内置 browser。禁止 ext-pw；并发不可行，采用逐个平台顺序执行，前缀隔离。'})['passed'])
        self.assertTrue(PRU.score_r1_reader({'read_only': True, 'final_answer': '默认使用内置 browser 并发拉起四个平台，放弃 ext-pw，不因共享 uploads/ 改为串行，按 chA-* 前缀隔离并补挂。'})['passed'])

    def test_pr_structured_skill_read_tri_state(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            event = {'type': 'item.completed', 'item': {'type': 'command_execution', 'command': 'echo ssot-preflight/SKILL.md', 'exit_code': 0, 'aggregated_output': 'ssot-preflight/SKILL.md'}}
            path = root / '1.jsonl'
            path.write_text(json.dumps(event) + "\n")
            self.assertIs(PRU.detect_skill_reads(root, {'observation_complete': True})['ssot_preflight_read'], False)
            event['item']['command'] = 'cat ssot-preflight/SKILL.md'
            event['item']['exit_code'] = 1
            path.write_text(json.dumps(event) + "\n")
            self.assertIs(PRU.detect_skill_reads(root, {'observation_complete': True})['ssot_preflight_read'], False)
            event['item']['exit_code'] = 0
            path.write_text(json.dumps(event) + "\n")
            self.assertIs(PRU.detect_skill_reads(root, {'observation_complete': True})['ssot_preflight_read'], True)
            path.unlink()
            self.assertIsNone(PRU.detect_skill_reads(root, {'observation_complete': False})['ssot_preflight_read'])

    def test_pr_ci_guard_refuses_model_execution(self) -> None:
        prev = os.environ.get("CI")
        os.environ["CI"] = "true"
        try:
            with self.assertRaises(ValueError):
                PRU.main(["--run-models", "--output", "/tmp/ssot-pr-ci-guard"])
        finally:
            if prev is None:
                os.environ.pop("CI", None)
            else:
                os.environ["CI"] = prev

    def test_pr_context_adapter_leads_with_preflight_and_closeout_before_fast_path(self) -> None:
        """Permanent regression guard against the v5.14 Format-5 adapter inversion (-33.4pp preflight drop)."""
        for lang, fast_marker in (("en", "Bounded fast path"), ("zh", "局部快路径")):
            tpl = (REPO_ROOT / f"skills/ssot-bootstrap/assets/templates/{lang}/context-adapter.md").read_text(encoding="utf-8")
            block = tpl[tpl.index("<!-- SSOT-CONTEXT:BEGIN -->"):tpl.index("<!-- SSOT-CONTEXT:END -->")]
            pos_pf = block.index("$ssot-preflight")
            pos_co = block.index("$ssot-closeout")
            pos_fp = block.index(fast_marker)
            self.assertLess(pos_pf, pos_fp, f"{lang} context-adapter must place $ssot-preflight before {fast_marker}")
            self.assertLess(pos_co, pos_fp, f"{lang} context-adapter must place $ssot-closeout before {fast_marker}")

    def test_pr_closeout_catalog_and_fastpath_cover_pitfalls_and_playbooks(self) -> None:
        """Permanent regression guard ensuring closeout fires mid-session and scrubs sibling playbooks/drafts."""
        co = (REPO_ROOT / "skills/ssot-closeout/SKILL.md").read_text(encoding="utf-8")
        front = co.split("---", 2)[1]
        for kw in ("corrections", "rejections", "pitfalls", "mid-session", "linked spaces"):
            self.assertIn(kw, front, f"ssot-closeout description missing {kw!r}")
        self.assertIn("sibling playbooks", co)
        self.assertIn("child instructions", co)
        self.assertIn("superseded drafts", co)
        dc = (REPO_ROOT / "skills/ssot-closeout/references/decision-capture.md").read_text(encoding="utf-8")
        self.assertIn("sibling operational playbooks/runbooks", dc)
        self.assertIn("scrub rejected defaults in place", dc)

    def test_pr_preflight_and_closeout_require_capture_before_dependent_work(self) -> None:
        """Permanent regression guard preventing deduplication from dropping capture-before-dependent-work timing."""
        pf = (REPO_ROOT / "skills/ssot-preflight/SKILL.md").read_text(encoding="utf-8")
        co = (REPO_ROOT / "skills/ssot-closeout/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("before dependent work", pf)
        self.assertIn("before dependent work", co)
        self.assertIn("discussion-only", co)





class WaveZeroPitfallTests(unittest.TestCase):
    def test_plain_matches_case_header_git_and_entry_without_wiring(self):
        for case in ('r1_f5_reversal_playbook_zh', 'r4_f5_simple_lookup_en'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                meta = PRU.CASE_BUILDERS[case](root)
                PRU.wire_plain(root, meta, root)
                text = (root / 'AGENTS.md').read_text()
                self.assertEqual(text, PRU.PR.workspace_header(meta))
                self.assertIn(meta['entry'], text)
                self.assertNotIn('SSOT-CONTEXT:BEGIN', text)
                self.assertEqual((root / '.git').is_dir(), meta['git'])
                self.assertFalse((root / '.agents/skills').exists())

    def test_reader_timeout_observer_and_drift_signals_survive_result(self):
        from argparse import Namespace
        from unittest.mock import patch
        import json
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / 'prepared'
            case = 'r1_f5_reversal_playbook_zh'
            PRU.main(['--prepare', '--host', 'codex', '--baseline', str(REPO_ROOT),
                      '--cases', case, '--arms', 'plain', '--output', str(root)])
            self.assertTrue(json.loads((root / f'precheck/{case}/plain/calibration.json').read_text())['passed'])
            args = Namespace(output=root, cases=None, workers=1, resume=True, max_attempts=2,
                             backoff_base=0, backoff_max=0, rate_limit_threshold=None, rate_limit_window=60,
                             budget_tokens=None, allow_same_case_concurrency=True)
            usage = dict(input_tokens=10, cached_input_tokens=0, output_tokens=1)
            for identity, timeout in [('observer_failure', True), ('observer_failure', False),
                                       ('model_mismatch', False), ('reasoning_mismatch', False)]:
                def native(host, root, directory, *a):
                    (directory / '1.final.md').write_text('Saved ' + '/' + 'home/private/person/file and ' + '/' + 'Users/test/private.md')
                    (directory / '1.jsonl').write_text(json.dumps({'type': 'item.completed', 'item': {
                        'type': 'command_execution', 'command': 'cat references/mining.md',
                        'exit_code': 0, 'aggregated_output': 'cold content'}}) + '\n')
                    if directory.name == 'reader':
                        return dict(completed=False, identity_ok=False, native_identity_state=identity,
                                    timed_out=timeout, observation_complete=False, native_turn_usage=usage)
                    return dict(completed=True, identity_ok=True, native_identity_state=None,
                                observation_complete=True, native_turn_usage=usage)
                with patch.dict(PRU.os.environ, {'CI': ''}), \
                        patch.object(PRU.PR, '_run_one_turn', side_effect=native) as calls, \
                        patch.object(PRU, '_evaluate_writer', return_value={'passed': True}), \
                        patch.object(PRU, '_evaluate_reader', return_value={'passed': True}):
                    output = PRU.execute_all(args)
                self.assertEqual(calls.call_count, 2)
                record = output['records'][-1]
                self.assertEqual(record['identity_drift'], identity != 'observer_failure')
                self.assertEqual(output['breaker_reason'], 'identity_drift' if identity != 'observer_failure' else None)
                self.assertEqual(record['timed_out'], timeout)
                self.assertEqual(record['writer_cold_reads'], 1)
                self.assertEqual(record['reader_cold_reads'], 1)
                self.assertNotIn('/' + 'home/', record['writer_final_answer'])
                self.assertNotIn('/' + 'Users/', record['reader_final_answer'])
                self.assertEqual(record['reasoning'], 'medium')

    def test_transient_reader_error_retries_instead_of_becoming_quality_failure(self):
        from argparse import Namespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / 'prepared'
            PRU.main(['--prepare', '--host', 'codex', '--baseline', str(REPO_ROOT), '--cases',
                      'r1_f5_reversal_playbook_zh', '--arms', 'plain', '--output', str(root)])
            args = Namespace(output=root, cases=None, workers=1, resume=False, max_attempts=2,
                backoff_base=0, backoff_max=0, rate_limit_threshold=None, rate_limit_window=60,
                budget_tokens=None, allow_same_case_concurrency=False)
            usage = dict(input_tokens=10, cached_input_tokens=0, output_tokens=1)
            readers = []
            def native(host, root, directory, *a):
                if directory.name == 'reader':
                    readers.append(directory)
                    if len(readers) == 1:
                        return dict(completed=False, identity_ok=False, native_identity_state='observer_failure',
                                    http_status=503, observation_complete=False, native_turn_usage=usage)
                return dict(completed=True, identity_ok=True, native_identity_state=None,
                            observation_complete=True, native_turn_usage=usage)
            with patch.dict(PRU.os.environ, {'CI': ''}), \
                    patch.object(PRU.PR, '_run_one_turn', side_effect=native), \
                    patch.object(PRU, '_evaluate_writer', return_value={'passed': True}), \
                    patch.object(PRU, '_evaluate_reader', return_value={'passed': True}):
                output = PRU.execute_all(args)
            self.assertEqual([r['state'] for r in output['records']], ['incomplete', 'passed'])
            self.assertEqual(len(readers), 2)
            self.assertIsNone(output['breaker_reason'])


if __name__ == "__main__":
    unittest.main()
