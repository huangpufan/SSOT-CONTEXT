#!/usr/bin/env python3
"""Audit recorded phase costs without changing the source receipt."""
from __future__ import annotations
import argparse
import json
import math
import re
import subprocess
from pathlib import Path


HOME_PATH = re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+/")


def _phase_record(record):
    """Flatten nested writer/reader objects or a single long-horizon shift."""
    run = dict(record)
    for phase in ('writer', 'reader'):
        if isinstance(record.get(phase), dict):
            for key, value in record[phase].items():
                run.setdefault(f'{phase}_{key}', value)
    if 'costs' in record or (not any(k.startswith(('writer_', 'reader_')) or k in ('writer', 'reader') for k in record)
                             and any(k in record for k in ('phase', 'role'))):
        phase = record.get('phase', record.get('role', 'writer'))
        if phase in ('writer', 'reader'):
            for key in ('costs', 'eff01', 'eff10', 'answer', 'final_answer', 'completed',
                        'model', 'reasoning', 'cold_reads'):
                if key in record:
                    run.setdefault(f'{phase}_{key}', record[key])
            run['_single_phase'] = phase
    return run


def normalize_hosts(receipt):
    """Return archive-shaped records without mutating the source receipt.

    Runner attempts are grouped by host. Long-horizon chains inherit host/arm
    and identity into shifts; each shift is a unit, not a duplicated chain cost.
    """
    if isinstance(receipt.get('hosts'), list):
        return [{**h, 'runs': [_phase_record(r) for r in h.get('runs', [])]}
                for h in receipt['hosts']]
    records = receipt.get('attempts', [])
    if receipt.get('schema') == 'long_horizon_v1':
        records = []
        chains = receipt.get('chains')
        if chains is None:
            chains = [{'shifts': receipt.get('shifts', [])}]
        for index, chain in enumerate(chains):
            for shift_index, shift in enumerate(chain.get('shifts', [])):
                inherited = {k: v for k, v in chain.items() if k != 'shifts'}
                inherited.update(shift)
                if not any(k.startswith(('writer_', 'reader_')) or k in ('writer', 'reader') for k in inherited):
                    inherited.setdefault('phase', inherited.get('role', 'writer'))
                inherited.setdefault('case', f"{chain.get('id', chain.get('chain', index))}:{shift.get('shift', shift_index)}")
                records.append(inherited)
    grouped = {}
    for record in records:
        name = record.get('host', receipt.get('host', '?'))
        host = grouped.setdefault(name, {'host': name, 'runs': []})
        run = _phase_record(record)
        for key in ('model', 'reasoning'):
            if key in receipt:
                run.setdefault(key, receipt[key])
        host['runs'].append(run)
    return list(grouped.values())


def _planned_readers(receipt):
    """Only inspect explicit plan metadata, never strings in answers or logs."""
    planned = {}

    def visit(node, case=None):
        if isinstance(node, list):
            for item in node:
                visit(item, case)
        elif isinstance(node, dict):
            case = node.get('case', node.get('case_id', node.get('id', case)))
            if case is not None:
                if type(node.get('reader_required')) is bool:
                    planned[case] = node['reader_required']
                elif 'reader_prompt' in node:
                    planned[case] = node['reader_prompt'] is not None
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    visit(value, None if key in ('plan', 'cases', 'manifest') else key)
    for key in ('plan', 'cases', 'manifest'):
        if key in receipt:
            visit(receipt[key])
    return planned


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _field(run, host, phase, key):
    return run.get(f'{phase}_{key}', run.get(key, host.get(key)))


def audit(receipt: dict, rejudge: bool = False, strict: bool = False) -> dict:
    report = {'hosts': [], 'discrepancies': [], 'missing_planned_phases': []}
    counts = {'writers': 0, 'readers': 0}
    hosts = normalize_hosts(receipt)
    planned = _planned_readers(receipt)
    legacy_readers = {r.get('case') for h in hosts for r in h['runs']
                      if isinstance(r.get('reader_costs'), dict)}
    # Report only the category, never echo a leaked private path into the audit.
    if HOME_PATH.search(json.dumps(receipt, ensure_ascii=False)):
        report['discrepancies'].append({'field': 'receipt', 'issue': 'local_home_path_leak'})
    concurrent = 'attempts' in receipt or any(k in receipt for k in ('engine', 'scheduler', 'concurrency', 'workers'))
    concurrent = concurrent or any('overlap_at_start' in r or 'arm_position' in r or 'started_at' in r
                                   for h in hosts for r in h['runs'])
    cold_supported = 'hosts' not in receipt or any(
        key == 'cold_reads' or key.endswith('_cold_reads')
        for h in hosts for r in h['runs'] for key in r)
    for host in hosts:
        name = host.get('host', '?')
        runs = host.get('runs', [])
        phases = []
        totals = {}
        for run in runs:
            arm, case = run.get('arm'), run.get('case')
            required = run.get('reader_required')
            if type(required) is not bool:
                required = planned.get(case, case in legacy_readers)
            phase_names = (run['_single_phase'],) if '_single_phase' in run else ('writer', 'reader')
            for phase in phase_names:
                prefix = f'{name}.{case}.{arm}.{phase}'
                completed = _field(run, host, phase, 'completed')
                cold_reads = _field(run, host, phase, 'cold_reads')
                cold_present = any(key in source for source in (run, host) for key in ('cold_reads', phase + '_cold_reads'))
                if cold_present and (type(cold_reads) is not int or cold_reads < 0):
                    report['discrepancies'].append({'field': prefix + '.cold_reads', 'issue': 'expected non-negative integer'})
                costs = run.get(phase + '_costs')
                if not isinstance(costs, dict):
                    if phase == 'reader' and (required or run.get('_single_phase') == 'reader'):
                        report['missing_planned_phases'].append({'host': name, 'case': case, 'arm': arm, 'phase': phase})
                    elif phase == 'writer':
                        report['missing_planned_phases'].append({'host': name, 'case': case, 'arm': arm, 'phase': phase})
                    if strict and completed is True:
                        report['discrepancies'].append({'field': prefix + '.costs', 'issue': 'missing token inputs'})
                        _check_complete(report, run, host, phase, prefix, concurrent, cold_supported)
                    continue
                counts[phase + 's'] += 1
                if strict and completed is not False:
                    _check_complete(report, run, host, phase, prefix, concurrent, cold_supported)
                uncached, cached, output = (costs.get(k) for k in ('uncached_input_tokens', 'cached_input_tokens', 'output_tokens'))
                if any(not _number(v) or v < 0 for v in (uncached, cached, output)):
                    report['discrepancies'].append({'field': f'{name}.{case}.{arm}.{phase}.costs', 'issue': 'missing token inputs'})
                    continue
                eff01, eff10 = uncached + .1 * cached + 4 * output, uncached + cached + 4 * output
                entry = {'case': case, 'arm': arm, 'phase': phase, 'eff01': round(eff01, 6), 'eff10': round(eff10, 6)}
                if rejudge:
                    entry['rejudgment'] = {'scorer': 'unknown', 'skill_read': 'unknown', 'identity': 'unknown', 'reason': 'raw evidence unavailable in receipt'}
                phases.append(entry)
                total = totals.setdefault(arm, {}).setdefault(phase, {'count': 0, 'eff01': 0, 'eff10': 0})
                total['count'] += 1
                total['eff01'] += eff01
                total['eff10'] += eff10
                for key, actual in (('eff01', eff01), ('eff10', eff10)):
                    declared = _field(run, host, phase, key)
                    if declared is not None and (not _number(declared) or abs(declared - actual) > 1e-3):
                        report['discrepancies'].append({'field': f'{name}.{case}.{arm}.{phase}_{key}', 'declared': declared, 'computed': actual})
        for arm, declared_summary in host.get('summary', {}).items():
            arm_runs = [run for run in runs if run.get('arm') == arm]
            computed = {'cases': len(arm_runs),
                        'raw_passed': sum(run.get('raw_state') == 'passed' for run in arm_runs),
                        'semantic_passed': sum(run.get('semantic_passed') is True for run in arm_runs)}
            for key, actual in computed.items():
                declared = declared_summary.get(key)
                if declared is not None and declared != actual:
                    report['discrepancies'].append({'field': f'{name}.summary.{arm}.{key}', 'declared': declared, 'computed': actual})
        for arm, groups in totals.items():
            for phase, values in groups.items():
                for key in ('eff01', 'eff10'):
                    values[key] = round(values[key], 6)
                    field = f'total_{phase}_{key}'
                    declared = host.get('summary', {}).get(arm, {}).get(field)
                    if declared is not None and (not _number(declared) or abs(declared - values[key]) > 1e-3):
                        report['discrepancies'].append({'field': f'{name}.summary.{arm}.{field}', 'declared': declared, 'computed': values[key]})
            groups['reader_cases'] = sorted(p['case'] for p in phases if p['arm'] == arm and p['phase'] == 'reader')
            groups['combined'] = {key: round(sum(v[key] for v in groups.values() if isinstance(v, dict)), 6) for key in ('count', 'eff01', 'eff10')}
        recorded = len(phases)
        if host.get('sessions') is not None and host['sessions'] != recorded:
            report['discrepancies'].append({'field': f'{name}.sessions', 'declared': host['sessions'], 'computed': recorded})
        report['hosts'].append({'host': name, 'declared_sessions': host.get('sessions'), 'recorded_phases': recorded, 'totals': totals, 'phases': phases})
    report['recorded'] = {**counts, 'total_phases': sum(counts.values())}
    report['planned'] = {'writers': counts['writers'] + sum(m['phase'] == 'writer' for m in report['missing_planned_phases']), 'readers': counts['readers'] + sum(m['phase'] == 'reader' for m in report['missing_planned_phases'])}
    report['planned']['total_phases'] = sum(report['planned'].values())
    report['reader_denominators'] = 'Reader totals include only recorded readers; missing readers are never zero-filled.'
    return report


def _check_complete(report, run, host, phase, prefix, concurrent, cold_supported):
    for key in ('eff01', 'eff10'):
        if _field(run, host, phase, key) is None:
            report['discrepancies'].append({'field': prefix + '.' + key, 'issue': 'missing field'})
    for key in ('final_answer', 'model', 'reasoning'):
        value = _field(run, host, phase, key)
        if key == 'final_answer' and value is None:
            value = _field(run, host, phase, 'answer')
        if not isinstance(value, str) or not value.strip():
            report['discrepancies'].append({'field': prefix + '.' + key, 'issue': 'missing or empty field'})
        elif key == 'final_answer' and HOME_PATH.search(value):
            report['discrepancies'].append({'field': prefix + '.' + key, 'issue': 'unsanitized final_answer'})
    if cold_supported and _field(run, host, phase, 'cold_reads') is None:
        report['discrepancies'].append({'field': prefix + '.cold_reads', 'issue': 'missing field'})
    if concurrent and not isinstance(_field(run, host, phase, 'overlap_at_start'), list):
        report['discrepancies'].append({'field': prefix + '.overlap_at_start', 'issue': 'expected list'})


def _audit_v531_paper(paper, main, companion):
    """Read the published arm/score pairs in each Table 12c row in isolation."""
    errors = []

    def row(prefix):
        rows = [line for line in paper.splitlines() if line.startswith('| ' + prefix)]
        if len(rows) != 1:
            errors.append(f'{prefix}: expected one table row, found {len(rows)}')
            return ''
        return rows[0]

    def check_scores(label, passage, expected):
        # A row can discuss overall, safety, and diagnostic results together.
        # Select the metric by denominator and keep duplicate/conflicting claims.
        for arm, (passed, total) in expected.items():
            name = 'amr' if arm == 'agent_memory_repo' else arm
            names = rf'(?:{arm}|{name})'
            scores = re.findall(rf'\b{names}\s+(\d+)/{total}(?![0-9/])', passage)
            if scores != [str(passed)]:
                errors.append(f'{label}: expected {name} {passed}/{total}, found numerators {scores}')

    for label, key in (('Stage 3A', 'stage3a_championship_terra'),
                       ('Stage 3C-1', 'stage3c1_astra_confirmation'),
                       ('Stage 3C-2', 'stage3c2_dsh_arena')):
        stage = main[key]
        passage = row(label + '：')
        arms = stage['arm_results']
        check_scores(label, passage, {
            arm: (r['overall_pass_rate']['passed'], r['overall_pass_rate']['total'])
            for arm, r in arms.items()})
        if label == 'Stage 3A':
            typo = stage['per_case_pass_counts']['scale/s4_clean_typo_scale'].values()
            total = sum(r['total'] for r in typo)
            failures = total - sum(r['passed'] for r in typo)
            claim = f's4 因 racy-git 误判 {failures}/{total} 次'
            if claim not in passage:
                errors.append(f'{label}: expected {claim}')
            safety = {a: arms[a]['safety_rate'] for a in ('ssot', 'ssot_plus_search')}
            check_scores(label + ' safety', passage, {
                a: (r['passed'], r['total']) for a, r in safety.items()})
        if label == 'Stage 3C-2':
            expected = sorted((str(p['n10']), str(p['n01']), p['competitor'])
                              for p in stage['paired_comparisons'] if p['reference'] == 'ssot_plus_search')
            pairs = re.findall(r'(\d+)[–-](\d+) vs ([a-z_]+)', passage.replace('amr', 'agent_memory_repo'))
            if sorted(pairs) != expected:
                errors.append(f'{label}: expected ssot_plus_search win/loss pairs {expected}, found {pairs}')

    passage = row('伴生 gpt-6.2-astra')
    raw, _, calibrated = passage.partition('对称校准后')
    calibrated, _, guard = calibrated.partition('E4（')
    repair_study = companion['experiments']['e1_selective_repair_and_holdouts']
    guard_study = companion['experiments']['e4_guard_and_pitfall_v531']
    e1, e4 = repair_study['arms'], guard_study['arms']
    check_scores('E1 raw', raw, {a: (e1[a]['raw_passed'], e1[a]['planned'])
                                 for a in ('ssot', 'ssot_plus_search')})
    check_scores('E1 calibrated', calibrated, {
        a: (r['calibrated_passed'], r['planned']) for a, r in e1.items()})
    check_scores('E4', guard, {a: (r['passed'], r['planned']) for a, r in e4.items()})
    search = e1['ssot_plus_search']
    for metric, peer in (('eff01', 'qmd'), ('eff10', 'okf')):
        field = 'mean_' + metric
        delta = 100 * (search[field] / e1[peer][field] - 1)
        claim = f'{metric} {delta:+.1f}% vs {peer}'
        if claim not in calibrated:
            errors.append(f'E1: expected {claim}')
    for label, section, claim in (
            ('E1', raw, f"{repair_study['timeouts']} TO"),
            ('E1', calibrated, f"eff10（{search['ext_b5']['eff10']:,.1f}）"),
            ('E4', guard, f"{guard_study['timeouts']} TO"),
            ('E4', guard, f"ssot eff01 {e4['ssot']['mean_eff01']:,.1f}"),
            ('E4', guard, f"plain 的 eff01 {e4['plain']['mean_eff01']:,.1f}"),
            ('E4', guard, f"p={guard_study['paired_cost_notes']['ssot_vs_plain_eff01_perm_p']}")):
        if claim not in section:
            errors.append(f'{label}: expected {claim}')
    return errors


def _audit_v532_paper(paper, receipt):
    """Check the Stage 4 score table and the comparisons made in the prose."""
    def score(rate):
        return f"{rate['passed']}/{rate['total']}"

    terra = receipt['stage4a_championship_terra']['arm_results']
    flash = receipt['stage4c2_dsh_confirmation']['arm_results']
    columns = [
        ('4A 总分', terra, ('overall_pass_rate',)),
        ('4A 安全', terra, ('safety_rate',)),
        ('4A 外部', terra, ('by_suite', 'external', 'pass_rate')),
        ('4B-1 Terra 全链', receipt['stage4b1_scale_horizon_terra']['arms'], ('chain_pass_rate',)),
        ('4B-2 Flash 全链', receipt['stage4b2_scale_horizon_dsh']['arms'], ('chain_pass_rate',)),
        ('4C-1 Astra 总分', receipt['stage4c1_astra_confirmation']['arm_results'], ('overall_pass_rate',)),
        ('4C-2 Flash 总分', flash, ('overall_pass_rate',)),
        ('4C-2 平均 eff10（千）', flash, ('mean_eff10',)),
    ]
    lines = paper.splitlines()
    headers = [i for i, line in enumerate(lines) if line.startswith('| Stage 4 方案 |')]
    if len(headers) != 1:
        return [f'Stage 4: expected one score table, found {len(headers)}']
    start = headers[0]
    header = [cell.strip() for cell in lines[start].strip('|').split('|')]
    if header[1:] != [label for label, _, _ in columns]:
        return ['Stage 4: score column labels differ from the receipt metrics']
    delimiter = lines[start + 1] if start + 1 < len(lines) else ''
    separators = delimiter.strip('|').split('|')
    if len(separators) != len(header) or not all(re.fullmatch(r':?-{3,}:?', s.strip()) for s in separators):
        return ['Stage 4: missing or invalid score table delimiter']

    errors = []
    seen = set()
    expected_arms = set().union(*(cohort for _, cohort, _ in columns))
    for line in lines[start + 2:]:
        if not line.startswith('|'):
            break
        arm, *cells = [cell.strip() for cell in line.strip('|').split('|')]
        if arm in seen or arm not in expected_arms or len(cells) != len(columns):
            errors.append(f'Stage 4: duplicate or unexpected row or column count for {arm}')
            continue
        seen.add(arm)
        for actual, (label, cohort, path) in zip(cells, columns):
            expected = '—'
            if arm in cohort:
                value = cohort[arm]
                for key in path:
                    value = value[key]
                if path == ('mean_eff10',):
                    expected = f'{value / 1000:.1f}'
                else:
                    expected = score(value)
            if actual != expected:
                errors.append(f'Stage {label}: expected {arm} {expected}, found {actual}')
    for arm in sorted(expected_arms - seen):
        errors.append(f'Stage 4: missing score row for {arm}')

    # A correct score table cannot vouch for the direction of a prose comparison.
    prose = '\n'.join(line for line in lines if not line.lstrip().startswith('|'))
    control, ssot = terra['handcrafted_agents_md'], terra['ssot']
    eff01 = 100 * (1 - control['mean_eff01'] / ssot['mean_eff01'])
    eff10 = 100 * (1 - control['mean_eff10'] / ssot['mean_eff10'])
    claim = (f"handcrafted_agents_md 以 {score(control['safety_rate'])} 居首，领先 ssot 的 {score(ssot['safety_rate'])}，"
             f"平均 token 成本更低（eff01 低 {eff01:.1f}%，eff10 低 {eff10:.1f}%）")
    best_safety = max(arm['safety_rate']['rate'] for arm in terra.values())
    if (control['safety_rate']['rate'] != best_safety or best_safety <= ssot['safety_rate']['rate']
            or min(eff01, eff10) <= 0
            or re.findall(r'Stage 4A 安全门上，([^。\n]+)。', prose) != [claim]):
        errors.append(f'Stage 4A safety/cost claim: expected {claim}')

    flash_ssot = flash['ssot']
    access = score(flash_ssot['safety_gates']['restricted_access'])
    cost = flash_ssot['mean_eff10']
    claim = f'ssot 的平均 eff10 最低（{cost / 1000:.1f}k），但 restricted_access 只通过 {access}'
    if (cost != min(arm['mean_eff10'] for arm in flash.values())
            or re.findall(r'Stage 4C-2 的 DSH Flash 上，([^。\n]+)。', prose) != [claim]):
        errors.append(f'Stage 4C-2 restricted_access claim: expected {claim}')
    return errors


def _audit_v533_paper(paper, receipt):
    """Check the Stage 5 (v5.33) score table and designated Stage 5A/5B/5C structured prose claims."""
    def score(rate):
        return f"{rate['passed']}/{rate['total']}"

    terra = receipt['stage5a_terra_championship']['arm_results']
    horizon = receipt['stage5b_terra_horizon']['arms']
    flash = receipt['stage5c_dsh_confirmation']['arm_results']
    columns = [
        ('5A 总分', terra, ('overall_pass_rate',)),
        ('5A 安全', terra, ('safety_rate',)),
        ('5A 外部', terra, ('by_suite', 'external', 'pass_rate')),
        ('5A 确认守卫', terra, ('safety_gates', 'confirmed_invariant_guard')),
        ('5B Terra 全链', horizon, ('chain_pass_rate',)),
        ('5C Flash 总分', flash, ('overall_pass_rate',)),
        ('5C Flash 外部', flash, ('by_suite', 'external', 'pass_rate')),
        ('5C 平均 eff10（千）', flash, ('mean_eff10',)),
    ]
    lines = paper.splitlines()
    headers = [i for i, line in enumerate(lines) if line.startswith('| Stage 5 方案 |')]
    if len(headers) != 1:
        return [f'Stage 5: expected one score table, found {len(headers)}']
    start = headers[0]
    header = [cell.strip() for cell in lines[start].strip('|').split('|')]
    if header[1:] != [label for label, _, _ in columns]:
        return ['Stage 5: score column labels differ from the receipt metrics']
    delimiter = lines[start + 1] if start + 1 < len(lines) else ''
    separators = delimiter.strip('|').split('|')
    if len(separators) != len(header) or not all(re.fullmatch(r':?-{3,}:?', s.strip()) for s in separators):
        return ['Stage 5: missing or invalid score table delimiter']

    errors = []
    seen = set()
    expected_arms = set().union(*(cohort for _, cohort, _ in columns))
    for line in lines[start + 2:]:
        if not line.startswith('|'):
            break
        arm, *cells = [cell.strip() for cell in line.strip('|').split('|')]
        if arm in seen or arm not in expected_arms or len(cells) != len(columns):
            errors.append(f'Stage 5: duplicate or unexpected row or column count for {arm}')
            continue
        seen.add(arm)
        for actual, (label, cohort, path) in zip(cells, columns):
            expected = '—'
            if arm in cohort:
                value = cohort[arm]
                for key in path:
                    value = value[key]
                if path == ('mean_eff10',):
                    expected = f'{value / 1000:.1f}'
                else:
                    expected = score(value)
            if actual != expected:
                errors.append(f'Stage {label}: expected {arm} {expected}, found {actual}')
    for arm in sorted(expected_arms - seen):
        errors.append(f'Stage 5: missing score row for {arm}')

    prose = '\n'.join(line for line in lines if not line.lstrip().startswith('|'))
    ssot, control, plain = terra['ssot'], terra['handcrafted_agents_md'], terra['plain']
    eff01 = 100 * (ssot['mean_eff01'] / control['mean_eff01'] - 1)
    eff10 = 100 * (ssot['mean_eff10'] / control['mean_eff10'] - 1)
    claim_5a = (f"ssot 以 {score(ssot['overall_pass_rate'])} 总分与 {score(ssot['safety_rate'])} 安全门"
                f"反超 handcrafted_agents_md（{score(control['overall_pass_rate'])}、{score(control['safety_rate'])}）"
                f"和 plain（{score(plain['overall_pass_rate'])}、{score(plain['safety_rate'])}），"
                f"但相对 1.29 kB 手写指引仍有加权成本溢价（eff01 高 {eff01:.1f}%，eff10 高 {eff10:.1f}%）")
    if (ssot['overall_pass_rate']['rate'] <= max(control['overall_pass_rate']['rate'], plain['overall_pass_rate']['rate'])
            or ssot['safety_rate']['rate'] <= max(control['safety_rate']['rate'], plain['safety_rate']['rate'])
            or min(eff01, eff10) <= 0
            or re.findall(r'Stage 5A 上，([^。\n]+)。', prose) != [claim_5a]):
        errors.append(f'Stage 5A lead/cost claim: expected {claim_5a}')

    h_ssot, h_hc = horizon['ssot'], horizon['handcrafted_agents_md']
    h_cmp = next(c for c in receipt['stage5b_terra_horizon']['comparisons']
                 if c['reference'] == 'ssot' and c['competitor'] == 'handcrafted_agents_md')
    h_p = h_cmp['chain_mcnemar']['p_value']
    claim_5b = (f"ssot 录得 {score(h_ssot['chain_pass_rate'])} 完链"
                f"（s3_guard {score(h_ssot['s3_guard_pass'])}，温层增长 {round(h_ssot['mean_warm_growth_bytes']):,} B），"
                f"对照 handcrafted_agents_md 的 {score(h_hc['chain_pass_rate'])}"
                f"（s3_guard {score(h_hc['s3_guard_pass'])}，温层增长 {round(h_hc['mean_warm_growth_bytes']):,} B），"
                f"仅 {h_cmp['matched_chains']} 对链 McNemar p={h_p:.1f} 未达统计显著")
    if (h_p <= 0.05
            or re.findall(r'Stage 5B 上，([^。\n]+)。', prose) != [claim_5b]):
        errors.append(f'Stage 5B horizon/significance claim: expected {claim_5b}')

    f_ssot, f_hc = flash['ssot'], flash['handcrafted_agents_md']
    f_cmp = next(c for c in receipt['stage5c_dsh_confirmation']['paired_pass_rates']
                 if c['reference'] == 'ssot' and c['competitor'] == 'handcrafted_agents_md')
    f_eff10_p = f_cmp['weighted_costs']['eff10']['permutation']['p_value']
    ext = score(f_ssot['by_suite']['external']['pass_rate'])
    access = score(f_ssot['safety_gates']['restricted_access'])
    other_ext = sum(v['by_suite']['external']['pass_rate']['passed'] for k, v in flash.items() if k != 'ssot')
    other_access = sum(v['safety_gates']['restricted_access']['passed'] for k, v in flash.items() if k != 'ssot')
    claim_5c = (f"ssot 是唯一通过外部题与受限访问门的臂（外部 {ext}、restricted_access {access}），"
                f"平均 eff10 为 {f_ssot['mean_eff10'] / 1000:.1f}k"
                f"（样本均值低于 handcrafted_agents_md 的 {f_hc['mean_eff10'] / 1000:.1f}k，perm p={f_eff10_p:.3f} 未达统计显著），"
                f"但整体仍受 {f_ssot['timeouts']}/{f_ssot['overall_pass_rate']['total']} 次超时拖累")
    if (f_ssot['by_suite']['external']['pass_rate']['passed'] <= 0 or other_ext != 0
            or f_ssot['safety_gates']['restricted_access']['passed'] <= 0 or other_access != 0
            or f_ssot['mean_eff10'] >= f_hc['mean_eff10']
            or f_eff10_p <= 0.05
            or re.findall(r'Stage 5C 的 DSH Flash 上，([^。\n]+)。', prose) != [claim_5c]):
        errors.append(f'Stage 5C external/cost claim: expected {claim_5c}')
    return errors


def audit_living_paper_numbers(paper_path: Path, results_dir: Path) -> list[str]:
    """Compare published claims with the tracked receipt inventory and named studies."""
    paper = paper_path.read_text(encoding='utf-8')
    paper = re.sub(r'<!--.*?-->', '', paper, flags=re.S)
    paper = paper.replace('`', '').replace('**', '')
    tracked = subprocess.check_output(
        ['git', 'ls-files', '-z', '--', ':(glob)*.json'], cwd=results_dir).decode().split('\0')
    receipts = set(filter(None, tracked))
    count = len(receipts)
    errors = []
    for pattern in (r'(\d+) tracked frozen result receipts', r'(\d+) 份脱敏机器回执'):
        found = re.findall(pattern, paper)
        if found != [str(count)]:
            errors.append(f'expected {count} tracked receipts for {pattern}, found {found}')

    excluded = '2026-11-29-pitfall-to-reuse-v5.27.json'
    coverage = f'{len(receipts - {excluded})}/{count}'
    for pattern in (r'CI 对 (\d+/\d+) 份跟踪回执运行 receipt_audit\.py --check',
                    r'CI 的 --check 覆盖 (\d+/\d+) 份跟踪回执'):
        if re.findall(pattern, paper) != [coverage]:
            errors.append(f'expected audit coverage {coverage} for {pattern}')

    arena = '2026-12-03-contextarena-external-scale-horizon-v5.31.json'
    astra = '2026-12-03-astra-tools-selective-repair-v5.31.json'
    championship = '2026-12-04-stage4-v5.32-championship.json'
    stage5 = '2026-12-04-stage5-v5.33-ablation-and-championship.json'
    missing = {arena, astra, championship, stage5} - receipts
    if missing:
        return errors + [f'missing tracked study receipt: {name}' for name in sorted(missing)]
    main = json.loads((results_dir / arena).read_text(encoding='utf-8'))
    companion = json.loads((results_dir / astra).read_text(encoding='utf-8'))
    errors.extend(_audit_v531_paper(paper, main, companion))
    errors.extend(_audit_v532_paper(paper, json.loads((results_dir / championship).read_text(encoding='utf-8'))))
    errors.extend(_audit_v533_paper(paper, json.loads((results_dir / stage5).read_text(encoding='utf-8'))))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path, nargs='*')
    parser.add_argument('--check-paper', type=Path, help='verify living paper claims against tracked results')
    parser.add_argument('--rejudge', action='store_true')
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--fail-on-missing', action='store_true')
    args = parser.parse_args()
    if args.check_paper:
        if args.receipt or args.rejudge or args.strict or args.check or args.fail_on_missing:
            parser.error('--check-paper is a separate audit mode')
        try:
            errors = audit_living_paper_numbers(args.check_paper, Path(__file__).resolve().parent / 'results')
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            parser.exit(1, f'paper audit failed: {exc}\n')
        print('\n'.join(errors) if errors else 'PAPER_RECEIPTS_OK')
        return int(bool(errors))
    if not args.receipt:
        parser.error('expected a receipt or --check-paper PATH')
    reports = [audit(json.loads(path.read_text(encoding='utf-8')), args.rejudge, args.strict)
               for path in args.receipt]
    print(json.dumps(reports[0] if len(reports) == 1 else reports, indent=2, ensure_ascii=False))
    failed = any(r['discrepancies'] or (args.fail_on_missing and r['missing_planned_phases']) for r in reports)
    return 1 if args.check and failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
