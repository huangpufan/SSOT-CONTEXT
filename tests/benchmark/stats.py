#!/usr/bin/env python3
"""Dependency-free paired statistics. CIs are linear-interpolated percentiles.

Pairs are host/case/repeat/attempt units, never cross-host or zero-filled.
Bootstrap intervals describe these observed pairs, not unseen task populations.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path
import random
import statistics


def _pairs(baseline, candidate):
    b, c = list(baseline), list(candidate)
    if len(b) != len(c):
        raise ValueError('paired samples must have equal lengths')
    if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x)
           for x in b + c):
        raise ValueError('samples must contain finite numbers')
    return b, c


def _positive_int(value, name):
    if type(value) is not int or value < 1:
        raise ValueError(f'{name} must be a positive integer')


def _percentile(values, q):
    if not values:
        return None
    values = sorted(values)
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def _interval(values, alpha):
    return [_percentile(values, alpha / 2), _percentile(values, 1 - alpha / 2)]


def paired_bootstrap_ci(baseline, candidate, *, n_resamples=10000, alpha=0.05, seed=20261201):
    """Resample intact pairs; relative deltas use sums, not mean pair ratios.

    Relative CI draws with non-positive baseline sums are undefined and omitted;
    rel_pct_resamples discloses that denominator. Point rel_delta is a fraction.
    """
    b, c = _pairs(baseline, candidate)
    _positive_int(n_resamples, 'n_resamples')
    if not isinstance(alpha, (int, float)) or not 0 < alpha < 1:
        raise ValueError('alpha must be between zero and one')
    n = len(b)
    d = [y - x for x, y in zip(b, c)]
    result = {'n': n, 'mean_diff': statistics.mean(d) if n else None,
              'median_diff': statistics.median(d) if n else None,
              'baseline_mean': statistics.mean(b) if n else None,
              'baseline_median': statistics.median(b) if n else None,
              'candidate_mean': statistics.mean(c) if n else None,
              'candidate_median': statistics.median(c) if n else None,
              'rel_delta': (sum(c) - sum(b)) / sum(b) if sum(b) > 0 else None,
              'ci': {'mean_diff': [None, None], 'median_diff': [None, None],
                     'rel_pct': [None, None]}, 'rel_pct_resamples': 0}
    if n < 2:
        return result
    rng = random.Random(seed)
    draws = {'mean_diff': [], 'median_diff': [], 'rel_pct': []}
    for _ in range(n_resamples):
        indices = [rng.randrange(n) for _ in range(n)]
        ds = [d[i] for i in indices]
        draws['mean_diff'].append(statistics.mean(ds))
        draws['median_diff'].append(statistics.median(ds))
        bs = sum(b[i] for i in indices)
        if bs > 0:
            draws['rel_pct'].append(100 * (sum(c[i] for i in indices) - bs) / bs)
    result['ci'] = {key: _interval(values, alpha) for key, values in draws.items()}
    result['rel_pct_resamples'] = len(draws['rel_pct'])
    return result


def exact_paired_permutation_test(baseline, candidate, *, max_exact_n=16, n_mc=20000, seed=20261201):
    b, c = _pairs(baseline, candidate)
    _positive_int(max_exact_n, 'max_exact_n')
    _positive_int(n_mc, 'n_mc')
    d = [y - x for x, y in zip(b, c)]
    n = len(d)
    if not n:
        return {'n': 0, 'observed_mean_diff': None, 'p_value': None, 'exact': False}
    observed = abs(sum(d))
    exact = n <= max_exact_n
    rng = random.Random(seed)
    signs = itertools.product((-1, 1), repeat=n) if exact else (
        [rng.choice((-1, 1)) for _ in d] for _ in range(n_mc))
    def extreme_sum(sign):
        value = abs(sum(s * x for s, x in zip(sign, d)))
        return value >= observed or math.isclose(value, observed, rel_tol=1e-12, abs_tol=0)

    extreme = sum(extreme_sum(sign) for sign in signs)
    # Plus-one correction prevents a spurious zero p-value in Monte Carlo.
    p = extreme / (2 ** n) if exact else (extreme + 1) / (n_mc + 1)
    return {'n': n, 'observed_mean_diff': statistics.mean(d), 'p_value': p, 'exact': exact}


def wilcoxon_signed_rank(baseline, candidate):
    """Wilcox zero convention; ties get midranks, including in exact tests."""
    b, c = _pairs(baseline, candidate)
    d = sorted((y - x for x, y in zip(b, c) if y != x), key=abs)
    k = len(d)
    ranks, tie_term = [], 0
    i = 0
    while i < k:
        j = i + 1
        while j < k and abs(d[j]) == abs(d[i]):
            j += 1
        ranks.extend([(i + 1 + j) / 2] * (j - i))
        tie_term += (j - i) ** 3 - (j - i)
        i = j
    wp = sum(r for r, x in zip(ranks, d) if x > 0)
    wm = sum(ranks) - wp
    exact = 0 < k <= 16
    if not k:
        p = 1.0 if b else None
    elif exact:
        observed = abs(wp - wm)
        p = sum(abs(sum(s * r for s, r in zip(sign, ranks))) >= observed - 1e-12
                for sign in itertools.product((-1, 1), repeat=k)) / (2 ** k)
    else:
        variance = k * (k + 1) * (2 * k + 1) / 24 - tie_term / 48
        z = max(0, abs(wp - k * (k + 1) / 4) - 0.5) / math.sqrt(variance)
        p = math.erfc(z / math.sqrt(2))
    return {'n': len(b), 'nonzero_n': k, 'w_plus': wp, 'w_minus': wm,
            'statistic': min(wp, wm), 'p_value': p, 'exact': exact}


def wilson_interval(successes, total, *, z=1.959963984540054):
    if type(successes) is not int or type(total) is not int or not 0 <= successes <= total:
        raise ValueError('require integer 0 <= successes <= total')
    if not isinstance(z, (int, float)) or isinstance(z, bool) or not math.isfinite(z) or z <= 0:
        raise ValueError('z must be positive and finite')
    if not total:
        return dict(passed=successes, total=total, rate=None, ci_low=None, ci_high=None)
    rate = successes / total
    denom = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / denom
    half = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total ** 2)) / denom
    return dict(passed=successes, total=total, rate=rate,
                ci_low=max(0., center - half), ci_high=min(1., center + half))


def _payback(delta, saving):
    if delta is None or saving is None:
        return None, 'unknown'
    if delta <= 0:
        return (0, 'immediate') if saving >= 0 else (None, 'reader_regressed')
    if saving > 0:
        return math.ceil(delta / saving), 'recoverable'
    return None, 'never_recovers'


def payback_summary(writer_base, writer_cand, reader_base, reader_cand, *, n_resamples=5000, seed=20261201):
    """Bootstrap writer and reader pairs independently; unknowns stay unknown.

    prob_recoverable includes immediate outcomes (all finite paybacks). Finite
    quantiles are conditional on recovery and include zero-read outcomes.
    """
    wb, wc = _pairs(writer_base, writer_cand)
    rb, rc = _pairs(reader_base, reader_cand)
    _positive_int(n_resamples, 'n_resamples')
    wd = [c - b for b, c in zip(wb, wc)]
    rs = [b - c for b, c in zip(rb, rc)]
    delta = statistics.mean(wd) if wd else None
    saving = statistics.mean(rs) if rs else None
    reads, status = _payback(delta, saving)
    result = dict(writer_delta=delta, reader_saving=saving, payback_reads=reads, status=status,
                  prob_immediate=None, prob_recoverable=None, finite_median=None,
                  finite_p5_p95=[None, None], finite_resamples=0)
    if not wd or not rs:
        return result
    rng = random.Random(seed)
    finite, immediate = [], 0
    for _ in range(n_resamples):
        value, label = _payback(statistics.mean(rng.choices(wd, k=len(wd))),
                                statistics.mean(rng.choices(rs, k=len(rs))))
        immediate += label == 'immediate'
        if value is not None:
            finite.append(value)
    result.update(prob_immediate=immediate / n_resamples, prob_recoverable=len(finite) / n_resamples,
                  finite_median=statistics.median(finite) if finite else None,
                  finite_p5_p95=[_percentile(finite, .05), _percentile(finite, .95)],
                  finite_resamples=len(finite))
    return result


def summarize_report(report_data, *, baseline_arm='plain', candidate_arm='baseline', seed=20261201):
    from receipt_audit import normalize_hosts
    hosts = normalize_hosts(report_data)
    arms, units = {}, {}
    for host in hosts:
        for run in host['runs']:
            arm = run.get('arm')
            arms.setdefault(arm, []).append(run)
            key = (host['host'], run.get('case'), run.get('repeat', 0), run.get('attempt', 0))
            units.setdefault(key, {}).setdefault(arm, []).append(run)
    rates = {}
    for arm, runs in arms.items():
        passed = sum(run.get('semantic_passed', run.get('state', run.get('raw_state')) == 'passed') is True
                     for run in runs)
        rates[arm] = wilson_interval(passed, len(runs))
    paired = [(v[baseline_arm][0], v[candidate_arm][0]) for v in units.values()
              if len(v.get(baseline_arm, [])) == len(v.get(candidate_arm, [])) == 1]

    def values(phase, metric):
        pairs = []
        for b, c in paired:
            vs = []
            for run in (b, c):
                value = run.get(f'{phase}_{metric}')
                if value is None:
                    costs = run.get(f'{phase}_costs')
                    if isinstance(costs, dict):
                        tokens = [costs.get(k) for k in ('uncached_input_tokens', 'cached_input_tokens', 'output_tokens')]
                        if all(isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0 for x in tokens):
                            value = tokens[0] + (0.1 if metric == 'eff01' else 1) * tokens[1] + 4 * tokens[2]
                vs.append(value)
            if all(isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0 for x in vs):
                pairs.append(vs)
        return ([v[0] for v in pairs], [v[1] for v in pairs])

    out = dict(baseline_arm=baseline_arm, candidate_arm=candidate_arm, pass_rates=rates,
               paired_units=len(paired), unpaired_or_ambiguous_units=len(units) - len(paired),
               writer={}, reader={}, payback={})
    for metric in ('eff01', 'eff10'):
        for phase in ('writer', 'reader'):
            b, c = values(phase, metric)
            out[phase][metric] = dict(bootstrap=paired_bootstrap_ci(b, c, seed=seed),
                                      permutation=exact_paired_permutation_test(b, c, seed=seed),
                                      wilcoxon=wilcoxon_signed_rank(b, c))
        out['payback'][metric] = payback_summary(*values('writer', metric), *values('reader', metric), seed=seed)
    out['pairing'] = 'Host/case/repeat/attempt; ambiguous or missing arms excluded; pass rates count all recorded attempts.'
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--baseline-arm', default='plain')
    parser.add_argument('--candidate-arm', default='baseline')
    parser.add_argument('--markdown', action='store_true')
    args = parser.parse_args()
    result = summarize_report(json.loads(args.report.read_text(encoding='utf-8')),
                              baseline_arm=args.baseline_arm, candidate_arm=args.candidate_arm)
    if not args.markdown:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return
    print(f"Paired comparison: {args.candidate_arm} minus {args.baseline_arm}\n")
    print('| Arm | Passed / total | Wilson 95% CI |\n|---|---|---|')
    for arm, rate in result['pass_rates'].items():
        print(f"| {arm} | {rate['passed']} / {rate['total']} | {rate['ci_low']} – {rate['ci_high']} |")
    print('\nFull statistics (relative CIs in percent; costs in weighted tokens):\n')
    print('```json\n' + json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n```')


if __name__ == '__main__':
    main()
