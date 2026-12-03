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


def _binary_pairs(baseline_pass, candidate_pass):
    b, c = list(baseline_pass), list(candidate_pass)
    if len(b) != len(c):
        raise ValueError('paired samples must have equal lengths')
    out_b, out_c = [], []
    for name, src, dst in (('baseline_pass', b, out_b), ('candidate_pass', c, out_c)):
        for x in src:
            if isinstance(x, bool):
                dst.append(int(x))
            elif type(x) is int and x in (0, 1):
                dst.append(x)
            else:
                raise ValueError(f'{name} must contain booleans or 0/1 integers')
    return out_b, out_c


def _exact_mcnemar_tail(n10, n01):
    nd = n10 + n01
    if nd == 0:
        return 1.0
    k = min(n10, n01)
    if nd <= 1000:
        tail = sum(math.comb(nd, i) for i in range(k + 1))
        return min(1.0, math.ldexp(2.0 * tail, -nd))
    lg_nd = math.lgamma(nd + 1)
    log2 = math.log(2.0)
    tail = sum(math.exp(lg_nd - math.lgamma(i + 1) - math.lgamma(nd - i + 1) - nd * log2)
               for i in range(k + 1))
    return min(1.0, 2.0 * tail)


def exact_mcnemar_test(baseline_pass, candidate_pass):
    """Exact two-sided McNemar test on matched binary pass/fail outcomes.

    n10 counts candidate wins (candidate=1, baseline=0); n01 counts baseline wins
    (candidate=0, baseline=1). pass_diff is candidate_rate - baseline_rate.
    """
    b, c = _binary_pairs(baseline_pass, candidate_pass)
    n = len(b)
    n11 = sum(x == 1 and y == 1 for x, y in zip(b, c))
    n10 = sum(x == 0 and y == 1 for x, y in zip(b, c))
    n01 = sum(x == 1 and y == 0 for x, y in zip(b, c))
    n00 = sum(x == 0 and y == 0 for x, y in zip(b, c))
    if not n:
        return dict(n=0, n11=0, n10=0, n01=0, n00=0, discordant=0,
                    baseline_rate=None, candidate_rate=None, pass_diff=None,
                    p_value=None, exact=True)
    b_rate = sum(b) / n
    c_rate = sum(c) / n
    return dict(n=n, n11=n11, n10=n10, n01=n01, n00=n00, discordant=n10 + n01,
                baseline_rate=b_rate, candidate_rate=c_rate, pass_diff=c_rate - b_rate,
                p_value=_exact_mcnemar_tail(n10, n01), exact=True)


def holm_bonferroni(p_values):
    """Step-down Holm-Bonferroni multiple-comparison adjustment.

    Accepts a mapping {label: p} or a sequence [p, ...]. Preserves None entries
    as unobserved (excluded from family size m); rejects invalid p-values.
    """
    is_mapping = isinstance(p_values, dict)
    items = list(p_values.items()) if is_mapping else list(enumerate(p_values))
    valid = []
    for idx, (key, p) in enumerate(items):
        if p is None:
            continue
        if isinstance(p, bool) or not isinstance(p, (int, float)) or not math.isfinite(p) or not 0.0 <= p <= 1.0:
            raise ValueError(f'invalid p-value for {key!r}: {p!r}')
        valid.append((float(p), idx, key))
    m = len(valid)
    valid.sort(key=lambda row: (row[0], row[1]))
    adjusted = {}
    running_max = 0.0
    for rank, (p, _, key) in enumerate(valid):
        value = min(1.0, max(running_max, p * (m - rank)))
        running_max = value
        adjusted[key] = value
    if is_mapping:
        return {key: (None if p is None else adjusted[key]) for key, p in items}
    return [None if p is None else adjusted[idx] for idx, p in items]


def cluster_paired_permutation_test(case_ids, baseline, candidate, *,
                                    max_exact_n=16, n_mc=20000, seed=20261201):
    """Cluster-robust paired sign-flip permutation test aggregated by independent case_id.

    Averages matched pairs within each case before permuting cluster signs so
    within-case repeats cannot masquerade as independent task generalization.
    """
    ids = list(case_ids)
    raw_b, raw_c = list(baseline), list(candidate)
    if not (len(ids) == len(raw_b) == len(raw_c)):
        raise ValueError('case_ids, baseline and candidate must have equal lengths')
    b = [int(x) if isinstance(x, bool) else x for x in raw_b]
    c = [int(x) if isinstance(x, bool) else x for x in raw_c]
    b, c = _pairs(b, c)
    _positive_int(max_exact_n, 'max_exact_n')
    _positive_int(n_mc, 'n_mc')
    clusters = {}
    for cid, bv, cv in zip(ids, b, c):
        clusters.setdefault(cid, []).append((bv, cv))
    ordered = sorted(clusters, key=lambda key: (str(type(key).__name__), str(key)))
    cb = [statistics.mean(x for x, _ in clusters[cid]) for cid in ordered]
    cc = [statistics.mean(y for _, y in clusters[cid]) for cid in ordered]
    diffs = {cid: y - x for cid, x, y in zip(ordered, cb, cc)}
    perm = exact_paired_permutation_test(cb, cc, max_exact_n=max_exact_n, n_mc=n_mc, seed=seed)
    return dict(n_clusters=len(ordered), n_units=len(ids),
                winning_clusters=sum(d > 0 for d in diffs.values()),
                losing_clusters=sum(d < 0 for d in diffs.values()),
                tied_clusters=sum(d == 0 for d in diffs.values()),
                observed_mean_diff=perm['observed_mean_diff'],
                p_value=perm['p_value'], exact=perm['exact'],
                cluster_diffs=diffs)


def _prob(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f'{name} must be a finite probability in [0, 1]')
    return float(value)


def exact_mcnemar_power(n, p10, p01, alpha=0.05):
    """Exact trinomial power of two-sided exact McNemar test on n matched pairs.

    p10 is P(candidate=1, baseline=0); p01 is P(candidate=0, baseline=1).
    directional_power requires both two-sided p < alpha and n10 > n01.
    """
    _positive_int(n, 'n')
    p10 = _prob(p10, 'p10')
    p01 = _prob(p01, 'p01')
    if p10 + p01 > 1.0 + 1e-12:
        raise ValueError('p10 + p01 must not exceed 1')
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or not 0.0 < alpha < 1.0:
        raise ValueError('alpha must be between zero and one')
    p_disc = p10 + p01
    p_tie = max(0.0, 1.0 - p_disc)
    if p_disc <= 0.0:
        return dict(n=n, p10=p10, p01=p01, alpha=float(alpha),
                    directional_power=0.0, two_sided_power=0.0,
                    expected_n10=0.0, expected_n01=0.0)
    q = p10 / p_disc
    lg = [math.lgamma(i + 1) for i in range(n + 1)]
    log_disc = math.log(p_disc)
    log_tie = math.log(p_tie) if p_tie > 0.0 else None
    log_q = math.log(q) if q > 0.0 else None
    log_1mq = math.log(1.0 - q) if q < 1.0 else None
    power_dir = 0.0
    power_two = 0.0
    for nd in range(1, n + 1):
        if n > nd and p_tie == 0.0:
            continue
        log_p_nd = lg[n] - lg[nd] - lg[n - nd] + nd * log_disc + ((n - nd) * log_tie if n > nd else 0.0)
        if log_p_nd < -700.0:
            continue
        p_nd = math.exp(log_p_nd)
        if p_nd < 1e-15:
            continue
        # Critical k_crit: largest k <= nd // 2 with exact two-sided p(nd - k, k) < alpha.
        # Because exact_mcnemar_tail(nd - k, k) increases monotonically in k, binary search or
        # cumulative scan finds the exact boundary.
        k_crit = -1
        if nd <= 1000:
            cum = 0
            for k in range(nd // 2 + 1):
                cum += math.comb(nd, k)
                if math.ldexp(2.0 * cum, -nd) < alpha:
                    k_crit = k
                else:
                    break
        else:
            log2 = math.log(2.0)
            cum = 0.0
            for k in range(nd // 2 + 1):
                cum += math.exp(lg[nd] - lg[k] - lg[nd - k] - nd * log2)
                if 2.0 * cum < alpha:
                    k_crit = k
                else:
                    break
        if k_crit < 0:
            continue
        # Ensure directional split does not count ties (2*k == nd always has p == 1 >= alpha).
        p_up = 0.0
        p_lo = 0.0
        for k in range(k_crit + 1):
            if p01 == 0.0:
                if k == 0:
                    p_up += 1.0
            elif p10 == 0.0:
                if k == 0:
                    p_lo += 1.0
            else:
                comb_log = lg[nd] - lg[k] - lg[nd - k]
                p_up += math.exp(comb_log + (nd - k) * log_q + k * log_1mq)
                p_lo += math.exp(comb_log + k * log_q + (nd - k) * log_1mq)
        power_dir += p_nd * p_up
        power_two += p_nd * (p_up + p_lo)
    return dict(n=n, p10=p10, p01=p01, alpha=float(alpha),
                directional_power=min(1.0, power_dir),
                two_sided_power=min(1.0, power_two),
                expected_n10=n * p10, expected_n01=n * p01)


def min_detectable_p10(n, p01, alpha=0.05, target_power=0.80, *, tol=1e-4):
    """Minimum candidate-win probability p10 achieving >= target_power directional McNemar power."""
    _positive_int(n, 'n')
    p01 = _prob(p01, 'p01')
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or not 0.0 < alpha < 1.0:
        raise ValueError('alpha must be between zero and one')
    if isinstance(target_power, bool) or not isinstance(target_power, (int, float)) or not math.isfinite(target_power) or not 0.0 < target_power < 1.0:
        raise ValueError('target_power must be between zero and one')
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) or not math.isfinite(tol) or tol <= 0.0:
        raise ValueError('tol must be positive and finite')
    hi = 1.0 - p01
    if hi <= 0.0:
        return dict(n=n, p01=p01, alpha=float(alpha), target_power=float(target_power),
                    achievable=False, min_p10=None, min_net_delta=None, achieved_power=0.0)
    max_pwr = exact_mcnemar_power(n, hi, p01, alpha)['directional_power']
    if max_pwr < target_power:
        return dict(n=n, p01=p01, alpha=float(alpha), target_power=float(target_power),
                    achievable=False, min_p10=None, min_net_delta=None, achieved_power=max_pwr)
    lo = 0.0
    while hi - lo > tol:
        mid = (lo + hi) / 2.0
        if exact_mcnemar_power(n, mid, p01, alpha)['directional_power'] >= target_power:
            hi = mid
        else:
            lo = mid
    achieved = exact_mcnemar_power(n, hi, p01, alpha)['directional_power']
    return dict(n=n, p01=p01, alpha=float(alpha), target_power=float(target_power),
                achievable=True, min_p10=hi, min_net_delta=hi - p01, achieved_power=achieved)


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
