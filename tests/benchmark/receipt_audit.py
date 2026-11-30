#!/usr/bin/env python3
"""Audit recorded phase costs without changing the source receipt."""
from __future__ import annotations
import argparse
import json
from pathlib import Path


def audit(receipt: dict, rejudge: bool = False) -> dict:
    report = {'hosts': [], 'discrepancies': [], 'missing_planned_phases': []}
    counts = {'writers': 0, 'readers': 0}
    for host in receipt.get('hosts', []):
        name = host.get('host', '?')
        runs = host.get('runs', [])
        phases = []
        totals = {}
        for run in runs:
            arm, case = run.get('arm'), run.get('case')
            for phase in ('writer', 'reader'):
                costs = run.get(phase + '_costs')
                if not isinstance(costs, dict):
                    # These three cases have a planned cold successor in this suite.
                    if phase == 'reader' and str(case).startswith(('r1_', 'r2_', 'r7_')):
                        report['missing_planned_phases'].append({'host': name, 'case': case, 'arm': arm, 'phase': phase})
                    elif phase == 'writer':
                        report['missing_planned_phases'].append({'host': name, 'case': case, 'arm': arm, 'phase': phase})
                    continue
                counts[phase + 's'] += 1
                uncached, cached, output = (costs.get(k) for k in ('uncached_input_tokens', 'cached_input_tokens', 'output_tokens'))
                if any(not isinstance(v, (int, float)) for v in (uncached, cached, output)):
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
                    declared = run.get(phase + '_' + key)
                    if declared is not None and abs(declared - actual) > 1e-6:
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
                    if declared is not None and abs(declared - values[key]) > 1e-6:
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('--rejudge', action='store_true')
    args = parser.parse_args()
    print(json.dumps(audit(json.loads(args.receipt.read_text(encoding='utf-8')), args.rejudge), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
