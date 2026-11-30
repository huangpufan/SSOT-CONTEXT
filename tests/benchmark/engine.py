"""Shared, conservative benchmark evidence helpers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shlex


def harness_hashes() -> dict[str, str]:
    base = Path(__file__).resolve().parent
    paths = [base / name for name in ('paired_runner.py', 'pitfall_reuse.py', 'engine.py', 'dsh_transport.py', 'economics.py')]
    paths.append(base.parent / 'run-performance-trials.py')
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def command_reads(command: str, target: str) -> bool:
    """Recognize direct read commands; ambiguous shell programs are not evidence."""
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    if not tokens or any(t in tokens for t in ('|', ';', '&&', '||', '>', '>>')):
        return False
    executable = Path(tokens[0]).name
    if executable in ('python', 'python3') and len(tokens) >= 3 and tokens[1] == '-c':
        source = tokens[2]
        if not re.search(r'\b(?:open|read_text|read_bytes)\s*\(', source):
            return False
        return bool(re.search(r'(?:^|/)' + re.escape(target) + r'/SKILL\.md(?:[\"\']|$)', source)) or any(re.search(r'(?:^|/)'+re.escape(target)+r'/SKILL\.md$', t) for t in tokens[3:])
    if executable not in ('cat', 'sed', 'head', 'tail', 'nl', 'awk'):
        return False
    return any(re.search(r'(?:^|/)'+re.escape(target)+r'/SKILL\.md$', t) for t in tokens[1:])


def skill_read_events(events: list[dict], target: str) -> bool:
    calls = {}
    for event in events:
        if not isinstance(event, dict):
            continue
        item = event.get('item') or {}
        if event.get('type') == 'item.completed' and isinstance(item, dict):
            if (item.get('type') == 'command_execution' and item.get('exit_code') == 0
                    and item.get('aggregated_output') and command_reads(item.get('command', ''), target)):
                return True
        if event.get('type') == 'item.completed' and item.get('type') in ('mcp_tool_call', 'file_read'):
            name = str(item.get('tool', item.get('name', ''))).lower()
            args = item.get('arguments', {})
            result = item.get('result')
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            path = (args.get('path') or args.get('file_path') or '') if isinstance(args, dict) else ''
            if (name in ('read', 'read_file', 'file_read') and result and not item.get('error')
                    and item.get('status') in ('completed', 'success')
                    and re.search(r'(?:^|/)' + re.escape(target) + r'/SKILL\.md$', str(path))):
                return True
        data = event.get('data') or {}
        if not isinstance(data, dict):
            continue
        if event.get('type') == 'tool/call':
            call_id = data.get('id') or data.get('call_id') or data.get('toolCallId') or data.get('tool_call_id')
            if call_id:
                calls[call_id] = data
        if event.get('type') == 'tool/result':
            call_id = data.get('id') or data.get('call_id') or data.get('toolCallId') or data.get('tool_call_id')
            call = calls.get(call_id)
            if not call or data.get('isError') or data.get('error'):
                continue
            msg = data.get('message', {})
            if isinstance(msg, dict) and (msg.get('isError') or msg.get('error')):
                continue
            content = msg.get('content') if isinstance(msg, dict) else msg
            if not content:
                continue
            args = call.get('arguments', {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {'command': args}
            if not isinstance(args, dict):
                continue
            name = str(call.get('name', '')).lower()
            path = args.get('path') or args.get('file_path') or ''
            if name in ('read', 'read_file', 'file_read') and re.search(r'(?:^|/)'+re.escape(target)+r'/SKILL\.md$', str(path)):
                return True
            if name in ('shell', 'bash', 'exec', 'execute', 'command') and command_reads(str(args.get('command', '')), target) and (data.get('exit_code') == 0 or (isinstance(msg, dict) and msg.get('exit_code') == 0)):
                return True
    return False


def make_units(cases, arms, repeats=1):
    """Freeze case rotations; reverse the entire order on each alternate repeat."""
    if repeats < 1 or not arms or len(set(arms)) != len(arms):
        raise ValueError('invalid arms or repeats')
    units = []
    for index, case in enumerate(cases):
        rotation = list(arms[index % len(arms):]) + list(arms[:index % len(arms)])
        for repeat in range(1, repeats + 1):
            units.append({'case': case, 'repeat': repeat,
                          'arms': rotation if repeat % 2 else list(reversed(rotation))})
    return units


def add_engine_arguments(parser):
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--repeats', type=int, default=1)
    parser.add_argument('--arms', nargs='+', choices=('plain', 'baseline', 'candidate'))
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--max-attempts', type=int, default=1)
    parser.add_argument('--backoff-base', type=float, default=1.0)
    parser.add_argument('--backoff-max', type=float, default=60.0)
    parser.add_argument('--rate-limit-threshold', type=int, default=5)
    parser.add_argument('--rate-limit-window', type=float, default=60.0)
    parser.add_argument('--budget-tokens', type=int)


def retry_after(value, now=None):
    from datetime import datetime, timezone
    from email.utils import parsedate_to_datetime
    if value is None:
        return 0.0
    try:
        return max(0.0, float(value))
    except (ValueError, TypeError):
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(0.0, (date - (now or datetime.now(timezone.utc))).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return 0.0


def run_units(root, units, run_arm, *, plan_digest, workers=1, resume=False,
              max_attempts=1, backoff_base=1.0, backoff_max=60.0,
              rate_limit_threshold=5, rate_limit_window=60.0, budget_tokens=None,
              sleep=None, random_value=None):
    """Run independent units concurrently; preserve every attempt and drain on breaker.

    ``run_arm(unit, arm, attempt_dir)`` returns a result with state, phase costs,
    and optional rate_limited/retry_after/identity_drift/sandbox_contamination.
    """
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
    from datetime import datetime, timezone
    import random
    import threading
    import time
    if workers < 1 or max_attempts < 1 or backoff_base < 0 or backoff_max < 0 or rate_limit_threshold < 1 or rate_limit_window <= 0 or (budget_tokens is not None and budget_tokens < 0):
        raise ValueError('invalid scheduler limits')
    sleep = sleep or time.sleep
    random_value = random_value or random.random
    lock = threading.Lock()
    state = {'breaker': None, 'limit': workers, 'tokens': 0, 'rate_events': [], 'active': {}, 'records': []}
    root = Path(root)
    terminal = {'passed', 'failed_quality', 'delivery_failure'}

    def stamp():
        return datetime.now(timezone.utc).isoformat()

    def verified(path):
        try:
            raw = (path / 'result.json').read_bytes()
            seal = json.loads((path / 'result.seal.json').read_text())
            result = json.loads(raw)
            return (seal == {'sha256': hashlib.sha256(raw).hexdigest(), 'plan_sha256': plan_digest}
                    and result.get('state') in terminal and result.get('writer_completed') is True
                    and result.get('writer_observation_complete') is True
                    and result.get('writer_identity_ok') is True and isinstance(result.get('writer_costs'), dict)
                    and (not result.get('reader_required') or (result.get('reader_completed') is True
                         and result.get('reader_observation_complete') is True and result.get('reader_identity_ok') is True
                         and isinstance(result.get('reader_costs'), dict))))
        except (OSError, ValueError, TypeError):
            return False

    def unit_worker(unit):
        for position, arm in enumerate(unit['arms'], 1):
            with lock:
                if state['breaker']:
                    break
            parent = root / 'runs' / unit['case'] / f"repeat-{unit['repeat']}" / arm
            parent.mkdir(parents=True, exist_ok=True)
            existing = sorted((p for p in parent.glob('attempt-*') if p.is_dir() and p.name[8:].isdigit()), key=lambda p: int(p.name[8:]))
            if resume and any(verified(p) for p in existing):
                continue
            if existing and not resume:
                raise ValueError(f'attempt exists: {parent}; use --resume')
            next_attempt = max((int(p.name[8:]) for p in existing), default=0) + 1
            for retry in range(max_attempts):
                with lock:
                    if state['breaker']:
                        break
                    started = stamp()
                    overlap = list(state['active'].values())
                    active_id = (unit['case'], unit['repeat'], arm)
                    state['active'][active_id] = {'case': unit['case'], 'repeat': unit['repeat'], 'arm': arm}
                attempt_dir = parent / f'attempt-{next_attempt + retry}'
                attempt_dir.mkdir()
                try:
                    result = run_arm(unit, arm, attempt_dir)
                    if not isinstance(result, dict):
                        raise TypeError('run_arm must return a result dictionary')
                except Exception as exc:
                    result = {'state': 'infra', 'error': repr(exc)}
                with lock:
                    state['active'].pop(active_id, None)
                    result.update({'case': unit['case'], 'repeat': unit['repeat'], 'arm': arm,
                                   'arm_position': position, 'started_at': started, 'finished_at': stamp(),
                                   'overlap_at_start': overlap})
                    for phase in ('writer', 'reader'):
                        costs = result.get(phase + '_costs') or {}
                        state['tokens'] += sum(costs.get(k, 0) for k in ('input_tokens', 'output_tokens') if isinstance(costs.get(k), int))
                    if result.get('identity_drift'):
                        state['breaker'] = state['breaker'] or 'identity_drift'
                    if result.get('sandbox_contamination'):
                        state['breaker'] = state['breaker'] or 'sandbox_contamination'
                    if budget_tokens is not None and state['tokens'] >= budget_tokens:
                        state['breaker'] = state['breaker'] or 'token_budget_exhausted'
                    if result.get('rate_limited'):
                        now = time.monotonic()
                        state['rate_events'] = [t for t in state['rate_events'] if now - t <= rate_limit_window] + [now]
                        state['limit'] = max(1, state['limit'] // 2)
                        if len(state['rate_events']) >= rate_limit_threshold:
                            state['breaker'] = state['breaker'] or 'sustained_rate_limit'
                    state['records'].append(result)
                    stop = state['breaker']
                raw = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
                (attempt_dir / 'result.json').write_bytes(raw)
                (attempt_dir / 'result.seal.json').write_text(json.dumps({'sha256': hashlib.sha256(raw).hexdigest(), 'plan_sha256': plan_digest}))
                if not result.get('rate_limited') or stop or retry + 1 == max_attempts:
                    break
                delay = max(retry_after(result.get('retry_after')), random_value() * min(backoff_max, backoff_base * (2 ** retry)))
                sleep(delay)
    pending = list(units)
    active = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while pending or active:
            with lock:
                limit, broken = state['limit'], state['breaker']
            while pending and not broken and len(active) < limit:
                active_cases = {unit['case'] for unit in active.values()}
                index = next((i for i, unit in enumerate(pending) if unit['case'] not in active_cases), None)
                if index is None:
                    break
                unit = pending.pop(index)
                active[pool.submit(unit_worker, unit)] = unit
            if not active:
                break
            done, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in done:
                active.pop(future)
                future.result()
    output = {'breaker_reason': state['breaker'], 'active_concurrency_limit': state['limit'],
              'tokens': state['tokens'], 'unlaunched_units': pending, 'records': state['records'],
              'cache_exposure': 'Provider prefix caches may be shared across arms and overlapping units; order and overlap are recorded.'}
    (root / 'scheduler.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    return output


def transport_failure(summary):
    """Extract structured retry and isolation signals from a transport summary."""
    if not isinstance(summary, dict):
        return {}
    status = summary.get("http_status") or summary.get("status_code")
    reason = str(summary.get("error_kind", "")).lower()
    return {"rate_limited": status == 429 or reason in ("rate_limit", "rate_limited", "http_429"),
            "retry_after": summary.get("retry_after"),
            "sandbox_contamination": summary.get("sandbox_contamination") is True}
