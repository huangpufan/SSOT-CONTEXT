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

    def test_exact_mcnemar_reference_and_edge_cases(self):
        # Empty input
        empty = stats.exact_mcnemar_test([], [])
        self.assertEqual((empty['n'], empty['discordant'], empty['p_value']), (0, 0, None))
        # All ties -> p = 1.0
        tied = stats.exact_mcnemar_test([1, 0, 1], [1, 0, 1])
        self.assertEqual((tied['n11'], tied['n10'], tied['n01'], tied['n00'], tied['p_value']), (2, 0, 0, 1, 1.0))
        # Run 7A exact 5-0 (n=32) -> p = 2/32 = 0.0625
        r5 = stats.exact_mcnemar_test([True] * 26 + [False] * 6, [True] * 31 + [False])
        self.assertEqual((r5['n11'], r5['n10'], r5['n01'], r5['n00']), (26, 5, 0, 1))
        self.assertAlmostEqual(r5['pass_diff'], 5 / 32)
        self.assertAlmostEqual(r5['p_value'], 0.0625)
        self.assertTrue(r5['exact'])
        # Exact 6-0 -> p = 2/64 = 0.03125; exact 8-1 -> p = 2*(1+9)/512 = 20/512
        self.assertAlmostEqual(stats.exact_mcnemar_test([0] * 6, [1] * 6)['p_value'], 0.03125)
        self.assertAlmostEqual(stats.exact_mcnemar_test([0] * 8 + [1], [1] * 8 + [0])['p_value'], 20 / 512)
        # Symmetry: swapping arms preserves p_value and negates pass_diff
        a = [0, 0, 0, 0, 0, 0, 1, 1]
        b = [1, 1, 1, 1, 1, 1, 0, 1]
        ab, ba = stats.exact_mcnemar_test(a, b), stats.exact_mcnemar_test(b, a)
        self.assertEqual(ab['p_value'], ba['p_value'])
        self.assertAlmostEqual(ab['pass_diff'], -ba['pass_diff'])
        # Invalid inputs rejected
        for bad_b, bad_c in (([1], []), ([2], [0]), ([0.5], [1]), ([None], [1]), (['1'], [0])):
            with self.assertRaises(ValueError):
                stats.exact_mcnemar_test(bad_b, bad_c)

    def test_holm_bonferroni_mapping_sequence_and_monotonicity(self):
        # Classic step-down with monotonicity clamp
        p_map = {'a': 0.01, 'b': 0.04, 'c': 0.03, 'd': 0.005}
        adj = stats.holm_bonferroni(p_map)
        self.assertAlmostEqual(adj['d'], 0.02)
        self.assertAlmostEqual(adj['a'], 0.03)
        self.assertAlmostEqual(adj['c'], 0.06)
        self.assertAlmostEqual(adj['b'], 0.06)  # clamped up from 0.04*1 to max(0.06, 0.04)
        # Sequence input and None preservation
        seq = stats.holm_bonferroni([0.0625, None, 0.0625, 0.125])
        self.assertIsNone(seq[1])
        self.assertAlmostEqual(seq[0], 0.1875)
        self.assertAlmostEqual(seq[2], 0.1875)
        self.assertAlmostEqual(seq[3], 0.1875)
        # Empty and clamping at 1.0
        self.assertEqual(stats.holm_bonferroni({}), {})
        self.assertEqual(stats.holm_bonferroni([]), [])
        self.assertEqual(stats.holm_bonferroni([0.6, 0.8]), [1.0, 1.0])
        for bad in ([-0.01], [1.01], [math.nan], [True], ['0.05']):
            with self.assertRaises(ValueError):
                stats.holm_bonferroni(bad)

    def test_cluster_paired_permutation_prevents_repeat_pseudoreplication(self):
        # Repeating 2 cases 10 times each has only 2 clusters -> min exact p is 2/2^2 = 0.5
        cids = ['c1'] * 10 + ['c2'] * 10
        res = stats.cluster_paired_permutation_test(cids, [0] * 20, [1] * 20)
        self.assertEqual((res['n_clusters'], res['n_units']), (2, 20))
        self.assertEqual((res['winning_clusters'], res['losing_clusters'], res['tied_clusters']), (2, 0, 0))
        self.assertTrue(res['exact'])
        self.assertAlmostEqual(res['p_value'], 0.5)
        # 6 independent winning cases -> p = 2/2^6 = 0.03125
        c6 = [f'case_{i}' for i in range(6) for _ in range(3)]
        r6 = stats.cluster_paired_permutation_test(c6, [False] * 18, [True] * 18)
        self.assertEqual(r6['n_clusters'], 6)
        self.assertAlmostEqual(r6['p_value'], 0.03125)
        # Empty & mismatch checks
        self.assertIsNone(stats.cluster_paired_permutation_test([], [], [])['p_value'])
        with self.assertRaises(ValueError):
            stats.cluster_paired_permutation_test(['a'], [0, 1], [1, 1])

    def test_exact_mcnemar_power_and_mdd(self):
        # For n < 6 at alpha=0.05, exact two-sided McNemar can never reject (min p = 2/32 = 0.0625)
        p5 = stats.exact_mcnemar_power(5, 1.0, 0.0, alpha=0.05)
        self.assertEqual(p5['directional_power'], 0.0)
        self.assertEqual(p5['two_sided_power'], 0.0)
        mdd5 = stats.min_detectable_p10(5, 0.0, alpha=0.05)
        self.assertFalse(mdd5['achievable'])
        self.assertIsNone(mdd5['min_p10'])
        # For n = 6, p10 = 0.5, p01 = 0 -> reject iff all 6 are (1,0), exact prob = 0.5^6
        p6 = stats.exact_mcnemar_power(6, 0.5, 0.0, alpha=0.05)
        self.assertAlmostEqual(p6['directional_power'], 0.5 ** 6, places=12)
        self.assertAlmostEqual(p6['two_sided_power'], 0.5 ** 6, places=12)
        # Under null (p10 == p01), two_sided_power <= alpha and directional_power <= alpha / 2
        null_p = stats.exact_mcnemar_power(50, 0.15, 0.15, alpha=0.05)
        self.assertLessEqual(null_p['two_sided_power'], 0.05 + 1e-12)
        self.assertAlmostEqual(null_p['directional_power'] * 2, null_p['two_sided_power'], places=12)
        # Known Run 7A power reference: N=32, p10=5/32, p01=0, alpha=0.05 -> P(Bin(32, 5/32) >= 6)
        expected_32 = sum(math.comb(32, k) * ((5 / 32) ** k) * ((27 / 32) ** (32 - k)) for k in range(6, 33))
        self.assertAlmostEqual(stats.exact_mcnemar_power(32, 5 / 32, 0.0, 0.05)['directional_power'], expected_32, places=12)
        # MDD verification: at N=96, p01=0.01, alpha=0.05, achieved_power >= 0.80 and min_p10 - tol < 0.80
        mdd96 = stats.min_detectable_p10(96, 0.01, alpha=0.05, target_power=0.80)
        self.assertTrue(mdd96['achievable'])
        self.assertGreaterEqual(mdd96['achieved_power'], 0.80)
        self.assertLess(stats.exact_mcnemar_power(96, max(0.0, mdd96['min_p10'] - 2e-4), 0.01, 0.05)['directional_power'], 0.80)
        # Validation checks
        for bad in ((0, 0.2, 0.0, 0.05), (10, 0.8, 0.3, 0.05), (10, -0.1, 0.0, 0.05), (10, 0.2, 0.0, 1.0)):
            with self.assertRaises(ValueError):
                stats.exact_mcnemar_power(*bad)


if __name__ == '__main__':
    unittest.main()
