"""Offline reference examples for paired statistics and their public CLI."""
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats


class StatsTests(unittest.TestCase):
    def test_bootstrap_determinism_and_constant_effect(self):
        kwargs = dict(n_resamples=300, seed=42)
        result = stats.paired_bootstrap_ci([10, 10, 10], [12, 12, 12], **kwargs)
        self.assertEqual(result, stats.paired_bootstrap_ci([10] * 3, [12] * 3, **kwargs))
        self.assertEqual(result['ci'], {'mean_diff': [2, 2], 'median_diff': [2, 2], 'rel_pct': [20, 20]})
        self.assertEqual(result['rel_delta'], .2)

    def test_bootstrap_aggregate_ratio_and_median(self):
        result = stats.paired_bootstrap_ci([1, 100, 3], [2, 90, 6], n_resamples=300)
        self.assertAlmostEqual(result['rel_delta'], -6 / 104)
        self.assertEqual(result['median_diff'], 1)
        self.assertEqual(result['baseline_median'], 3)
        self.assertAlmostEqual(result['candidate_mean'], 98 / 3)
        self.assertLessEqual(result['ci']['mean_diff'][0], result['mean_diff'])
        self.assertGreaterEqual(result['ci']['mean_diff'][1], result['mean_diff'])

    def test_bootstrap_empty_single_and_undefined_ratio(self):
        for b, c in (([], []), ([1], [2]), ([0, 0], [1, 2])):
            r = stats.paired_bootstrap_ci(b, c, n_resamples=20)
            if len(b) < 2:
                self.assertEqual(r['ci']['mean_diff'], [None, None])
            if not sum(b):
                self.assertIsNone(r['rel_delta'])
                self.assertEqual(r['ci']['rel_pct'], [None, None])

    def test_invalid_pairs(self):
        for function in (stats.paired_bootstrap_ci, stats.exact_paired_permutation_test, stats.wilcoxon_signed_rank):
            for b, c in (([1], []), ([math.nan], [0]), ([0], [math.inf]), ([True], [0]), (['1'], [0])):
                with self.subTest(function=function.__name__, samples=(b, c)):
                    with self.assertRaises(ValueError):
                        function(b, c)

    def test_invalid_parameters(self):
        for options in ({'alpha': 0}, {'alpha': 1}, {'n_resamples': 0}, {'n_resamples': True}):
            with self.assertRaises(ValueError):
                stats.paired_bootstrap_ci([1], [2], **options)
        with self.assertRaises(ValueError):
            stats.exact_paired_permutation_test([1], [2], n_mc=0)

    def test_exact_permutation_known_values(self):
        for candidate, p in (([1, 2, 3], .25), ([1, -2, 3], .75), ([0, 0, 0], 1)):
            result = stats.exact_paired_permutation_test([0] * 3, candidate)
            self.assertEqual(result['p_value'], p)
            self.assertTrue(result['exact'])
        self.assertIsNone(stats.exact_paired_permutation_test([], [])['p_value'])

    def test_permutation_scale_invariance(self):
        self.assertEqual(stats.exact_paired_permutation_test([0] * 3, [1e-14, 2e-14, 3e-14])['p_value'], .25)

    def test_mc_permutation_deterministic_and_nonzero(self):
        a = stats.exact_paired_permutation_test([0] * 17, [1] * 17, n_mc=200)
        self.assertFalse(a['exact'])
        self.assertGreater(a['p_value'], 0)
        self.assertEqual(a, stats.exact_paired_permutation_test([0] * 17, [1] * 17, n_mc=200))

    def test_exact_wilcoxon_no_ties(self):
        r = stats.wilcoxon_signed_rank([0] * 3, [1, 2, 3])
        self.assertEqual((r['w_plus'], r['w_minus'], r['statistic'], r['p_value']), (6, 0, 0, .25))
        self.assertEqual(stats.wilcoxon_signed_rank([0] * 3, [1, -2, 3])['p_value'], .75)

    def test_exact_wilcoxon_ties_and_zeros(self):
        r = stats.wilcoxon_signed_rank([0] * 4, [1, 1, -2, 0])
        self.assertEqual((r['w_plus'], r['w_minus'], r['p_value']), (3, 3, 1))
        self.assertEqual(r['nonzero_n'], 3)
        self.assertEqual(stats.wilcoxon_signed_rank([0] * 3, [1, 1, 2])['p_value'], .25)
        self.assertEqual(stats.wilcoxon_signed_rank([1], [1])['p_value'], 1)
        self.assertIsNone(stats.wilcoxon_signed_rank([], [])['p_value'])

    def test_large_wilcoxon_no_ties_and_ties(self):
        # W+=153, mean=76.5, variance=446.25; continuity correction .5.
        r = stats.wilcoxon_signed_rank([0] * 17, list(range(1, 18)))
        self.assertFalse(r['exact'])
        self.assertAlmostEqual(r['p_value'], math.erfc(76 / math.sqrt(2 * 446.25)))
        # All 17 absolute differences tie: rank=9, variance=17*9^2/4.
        r = stats.wilcoxon_signed_rank([0] * 17, [1] * 17)
        self.assertAlmostEqual(r['p_value'], math.erfc(76 / math.sqrt(2 * 344.25)))
        r = stats.wilcoxon_signed_rank([0] * 18, [1, -1] * 9)
        self.assertEqual(r['p_value'], 1)

    def test_wilson_reference_values(self):
        r = stats.wilson_interval(5, 10)
        self.assertAlmostEqual(r['ci_low'], .236593090512564, places=12)
        self.assertAlmostEqual(r['ci_high'], .763406909487436, places=12)
        self.assertAlmostEqual(stats.wilson_interval(0, 10)['ci_low'], 0)
        self.assertAlmostEqual(stats.wilson_interval(10, 10)['ci_high'], 1)
        self.assertIsNone(stats.wilson_interval(0, 0)['rate'])
        for args in ((2, 1), (-1, 2), (1.0, 2), (True, 2)):
            with self.assertRaises(ValueError):
                stats.wilson_interval(*args)

    def test_payback_outcomes(self):
        for wb, wc, rb, rc, reads, status in (
                ([10], [9], [5], [5], 0, 'immediate'),
                ([10], [15], [5], [3], 3, 'recoverable'),
                ([10], [15], [5], [5], None, 'never_recovers'),
                ([10], [9], [5], [6], None, 'reader_regressed'),
                ([10], [15], [], [], None, 'unknown'),
                ([], [], [1], [0], None, 'unknown')):
            with self.subTest(status=status):
                r = stats.payback_summary(wb, wc, rb, rc, n_resamples=50)
                self.assertEqual((r['payback_reads'], r['status']), (reads, status))
                if reads is not None:
                    self.assertEqual(r['finite_p5_p95'], [reads, reads])
                    self.assertEqual(r['prob_recoverable'], 1)
                elif status == 'unknown':
                    self.assertIsNone(r['prob_recoverable'])
                else:
                    self.assertEqual(r['prob_recoverable'], 0)

    def test_payback_bootstrap_determinism(self):
        args = ([10, 20], [20, 10], [10, 20], [5, 10])
        r = stats.payback_summary(*args, n_resamples=100)
        self.assertEqual(r, stats.payback_summary(*args, n_resamples=100))
        self.assertGreater(r['prob_immediate'], 0)
        self.assertLess(r['prob_immediate'], 1)
        self.assertEqual(r['prob_recoverable'], 1)

    @staticmethod
    def report():
        return {'attempts': [dict(case='case', repeat=i, arm=arm, state='passed',
                                  writer_eff01=w, writer_eff10=w * 2,
                                  reader_eff01=r, reader_eff10=r * 2)
                             for i in range(2) for arm, w, r in (('plain', 10, 5), ('baseline', 15, 3))]}

    def test_summary_runner_and_archive(self):
        data = self.report()
        result = stats.summarize_report(data)
        archive = {'hosts': [{'host': '?', 'runs': data['attempts']}]}
        self.assertEqual(result, stats.summarize_report(archive))
        self.assertEqual(result['paired_units'], 2)
        self.assertEqual(result['writer']['eff01']['bootstrap']['mean_diff'], 5)
        self.assertEqual(result['reader']['eff10']['bootstrap']['mean_diff'], -4)
        self.assertEqual(result['payback']['eff01']['payback_reads'], 3)
        self.assertEqual(result['pass_rates']['plain']['rate'], 1)

    def test_summary_missing_and_ambiguous_are_not_zero_filled(self):
        data = self.report()
        data['attempts'][0].pop('reader_eff01')
        data['attempts'].append(dict(data['attempts'][2]))
        r = stats.summarize_report(data)
        self.assertEqual(r['paired_units'], 1)
        self.assertEqual(r['unpaired_or_ambiguous_units'], 1)
        self.assertEqual(r['reader']['eff01']['bootstrap']['n'], 0)
        self.assertEqual(r['payback']['eff01']['status'], 'unknown')

    def test_summary_recomputes_costs_and_respects_hosts(self):
        costs = dict(uncached_input_tokens=10, cached_input_tokens=20, output_tokens=3)
        data = {'hosts': [{'host': host, 'runs': [dict(case='x', arm=arm, writer_costs=costs)]}
                          for host, arm in (('one', 'plain'), ('two', 'baseline'))]}
        self.assertEqual(stats.summarize_report(data)['paired_units'], 0)
        data['hosts'][0]['runs'].append(dict(case='x', arm='baseline', writer_costs=costs))
        self.assertEqual(stats.summarize_report(data)['writer']['eff01']['bootstrap']['baseline_mean'], 24)

    def test_summary_empty(self):
        r = stats.summarize_report({'attempts': []})
        self.assertEqual(r['paired_units'], 0)
        self.assertIsNone(r['writer']['eff01']['permutation']['p_value'])

    def test_cli_json_and_markdown(self):
        # Use the tracked archive as a real entrypoint input, without temp files.
        root = Path(__file__).resolve().parent
        path = root / 'results/2026-11-29-pitfall-to-reuse-v5.27.json'
        command = [sys.executable, str(root / 'stats.py'), str(path), '--baseline-arm', 'baseline', '--candidate-arm', 'candidate']
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)['paired_units'], 14)
        markdown = subprocess.run(command + ['--markdown'], capture_output=True, text=True, check=True)
        self.assertIn('| Arm |', markdown.stdout)
        self.assertIn('Wilson 95% CI', markdown.stdout)


if __name__ == '__main__':
    unittest.main()
