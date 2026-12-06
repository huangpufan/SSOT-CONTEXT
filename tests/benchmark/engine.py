"""Shared, conservative benchmark evidence helpers."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys


HARNESS_FILES = ('paired_runner.py', 'pitfall_reuse.py', 'nested_suite.py', 'engine.py', 'dsh_transport.py',
                 'economics.py', 'run.py', 'cases.py', 'run-performance-trials.py')


def build_host_env(env=None):
    """Copy the launch environment and prefer installed Linux host tools on PATH."""
    result = dict(os.environ if env is None else env)
    if sys.platform.startswith('linux') and result.get('HOME'):
        local = Path(result['HOME']) / '.local'
        preferred = [str(path) for path in (local / 'agent-proxy-bin', local / 'bin')
                     if path.is_dir()]
        if preferred:
            paths = result.get('PATH', os.defpath).split(os.pathsep)
            result['PATH'] = os.pathsep.join(preferred + [p for p in paths if p not in preferred])
    return result


def check_host_binary(host, env=None, *, verify_version=True):
    """Return the executable path or raise if host resolution or its version probe fails."""
    if host not in ('codex', 'dsh'):
        raise ValueError(f'unsupported benchmark host: {host}')
    env = build_host_env(env)
    binary = shutil.which(host, path=env.get('PATH', os.defpath))
    if binary is None:
        raise FileNotFoundError(f'{host} missing from benchmark PATH')
    path = Path(binary).absolute()
    if sys.platform.startswith('linux') and any(
        candidate.is_relative_to('/mnt/c') for candidate in (path, path.resolve())
    ):
        raise RuntimeError(f'{host} resolves to a Windows wrapper on Linux: {path}')
    if verify_version:
        subprocess.run([str(path), '--version'], env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, check=True, timeout=20)
    return str(path)


def _parse_top_level_toml_strings(text: str, keys: tuple[str, ...]) -> dict[str, str]:
    """Minimal Python 3.10 fallback for top-level string keys in Codex config.toml."""
    found: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('['):
            break
        key, sep, rest = line.partition('=')
        if not sep:
            continue
        name = key.strip()
        if name not in keys:
            continue
        val = rest.strip()
        if val.startswith('"'):
            match = re.match(r'^"((?:[^"\\]|\\.)*)"(?:\s*(?:#.*)?)?$', val)
            if match:
                try:
                    found[name] = json.loads('"' + match.group(1) + '"')
                except ValueError:
                    pass
        elif val.startswith("'"):
            match = re.match(r"^'([^']*)'(?:\s*(?:#.*)?)?$", val)
            if match:
                found[name] = match.group(1)
    return found


def codex_transport_overrides(env=None) -> list[str]:
    """Forward only configured Codex API transport endpoint URLs from host config.toml.

    Preserves full prompt/skill/MCP isolation under --ignore-user-config while avoiding
    remote-endpoint hangs on workstations configured with a local Codex API proxy.
    """
    source = env if env is not None else os.environ
    codex_home = Path(source.get('CODEX_HOME', Path.home() / '.codex'))
    config_path = codex_home / 'config.toml'
    if not config_path.is_file():
        return []
    keys = ('openai_base_url', 'chatgpt_base_url')
    try:
        text = config_path.read_text(encoding='utf-8')
    except OSError:
        return []
    try:
        import tomllib
        data = tomllib.loads(text)
    except ModuleNotFoundError:
        data = _parse_top_level_toml_strings(text, keys)
    except ValueError:
        return []
    flags: list[str] = []
    for key in keys:
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            flags.extend(['-c', f'{key}={json.dumps(val.strip())}'])
    return flags


def harness_hashes(base_dir=None) -> dict[str, str]:
    base = Path(base_dir) if base_dir is not None else Path(__file__).resolve().parent
    if (base / 'harness').is_dir():
        base = base / 'harness'
    paths = {}
    for name in HARNESS_FILES:
        path = base / name
        if not path.is_file():
            path = base / 'benchmark' / name if name != 'run-performance-trials.py' else base.parent / name
        paths[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    if (base / 'benchmark').is_dir():
        for path in base.iterdir():
            if path.is_file() and path.name not in paths:
                paths[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return paths


def freeze_harness(root, extra_files=()):
    """Keep the executable layout used by run.py's frozen entry point."""
    import shutil
    base = Path(__file__).resolve().parent
    target = Path(root) / 'harness'
    (target / 'benchmark').mkdir(parents=True, exist_ok=True)
    for name in HARNESS_FILES:
        source = base / name if name != 'run-performance-trials.py' else base.parent / name
        dest = target / 'benchmark' / name if name != 'run-performance-trials.py' else target / name
        shutil.copy2(source, dest)
    for source in extra_files:
        source = Path(source)
        shutil.copy2(source, target / source.name)
    return harness_hashes(root)


def dispatch_frozen(root, script, argv):
    """CLI runs consume their copied harness even while the checkout is edited."""
    import subprocess
    import sys
    frozen = Path(root).resolve() / 'harness/benchmark' / script
    current = Path(__file__).resolve().parent / script
    if frozen.is_file() and frozen != current:
        subprocess.run([sys.executable, str(frozen), *argv], check=True)
        return True
    return False


def is_identity_drift(summary):
    return bool(isinstance(summary, dict) and summary.get('native_identity_state')
                in ('model_mismatch', 'reasoning_mismatch'))


def verified(path, plan_digest):
    try:
        raw = (path / 'result.json').read_bytes()
        seal = json.loads((path / 'result.seal.json').read_text())
        result = json.loads(raw)
        return (seal == {'sha256': hashlib.sha256(raw).hexdigest(), 'plan_sha256': plan_digest}
                and result.get('state') in {'passed', 'failed_quality', 'delivery_failure'}
                and result.get('writer_completed') is True
                and result.get('writer_observation_complete') is True
                and result.get('writer_identity_ok') is True and isinstance(result.get('writer_costs'), dict)
                and (not result.get('reader_required') or (result.get('reader_completed') is True
                     and result.get('reader_observation_complete') is True and result.get('reader_identity_ok') is True
                     and isinstance(result.get('reader_costs'), dict))))
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def latest_verified_attempt(parent, plan_digest):
    paths = sorted((p for p in Path(parent).glob('attempt-*') if p.is_dir() and p.name[8:].isdigit()),
                   key=lambda p: int(p.name[8:]))
    records = []
    for path in paths:
        try:
            result = json.loads((path / 'result.json').read_text())
            if not isinstance(result, dict):
                raise ValueError('result must be an object')
        except (OSError, ValueError) as exc:
            result = {'state': 'observer_failure', 'error': str(exc)}
        records.append((path, result, verified(path, plan_digest)))
    if not records:
        return None, None, []
    chosen = next((r for r in reversed(records) if r[2]), records[-1])
    return chosen[0], chosen[1], [dict(attempt=p.name, state=r.get('state'), verified=v) for p, r, v in records]


def _simple_shell_commands(command: str) -> list[list[str]]:
    """Unwrap a single bash/sh -c/-lc wrapper and split simple &&/; chains."""
    try:
        tokens = shlex.split(command)
    except ValueError:
        return []
    if not tokens:
        return []
    if (Path(tokens[0]).name in ('bash', 'sh', 'zsh')
            and len(tokens) == 3 and tokens[1] in ('-c', '-lc', '-cl')):
        inner = tokens[2]
        if any(bad in inner for bad in ('|', '>', '<', '`', '$(')):
            return []
        parts = re.split(r'\s*(?:&&|;)\s*', inner)
        result = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            try:
                sub = shlex.split(part)
            except ValueError:
                return []
            if sub:
                result.append(sub)
        return result
    if any(t in tokens for t in ('|', ';', '&&', '||', '>', '>>')):
        return []
    return [tokens]


def count_cold_reads(events):
    """Count unique cold paths witnessed by successful structured read results."""
    cold = re.compile(r'(?:^|/)(?:(?:decisions|archive)/[^\s\"\'`;,]+|[^/\s\"\'`;,]*-history\.md|retired\.md|'
                      r'references/(?:bootstrap|migration|context-spaces|source-integration|structural-review|'
                      r'conversation-catchup|area-mining|mining)\.md)$')
    reads, calls = set(), {}

    def collect(args, name):
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {'command': args}
        if not isinstance(args, dict):
            return
        if name in ('read', 'read_file', 'file_read'):
            paths = [str(args.get('path') or args.get('file_path') or '')]
        elif name in ('shell', 'bash', 'exec', 'execute', 'command', 'command_execution'):
            paths = []
            for tokens in _simple_shell_commands(str(args.get('command', ''))):
                if tokens and Path(tokens[0]).name in ('cat', 'sed', 'head', 'tail', 'nl', 'awk'):
                    paths.extend(tokens[1:])
        else:
            return
        for path in paths:
            if cold.search(path):
                reads.add(str(Path(path)))

    for event in events:
        if not isinstance(event, dict):
            continue
        item = event.get('item') or {}
        if event.get('type') == 'item.completed' and isinstance(item, dict):
            if item.get('type') == 'command_execution' and item.get('exit_code') == 0 and item.get('aggregated_output'):
                collect(item, 'command_execution')
            elif item.get('type') in ('file_read', 'mcp_tool_call') and item.get('result') and not item.get('error') and item.get('status') in ('completed', 'success'):
                collect(item.get('arguments', item), str(item.get('tool', item.get('name', item.get('type', '')))).lower())
        data = event.get('data') or {}
        if not isinstance(data, dict):
            continue
        key = data.get('id') or data.get('call_id') or data.get('toolCallId') or data.get('tool_call_id')
        if event.get('type') == 'tool/call' and key:
            calls[key] = data
        if event.get('type') == 'tool/result' and key in calls:
            msg = data.get('message', {})
            if data.get('isError') or data.get('error') or (isinstance(msg, dict) and (msg.get('isError') or msg.get('error'))):
                continue
            if not (msg.get('content') if isinstance(msg, dict) else msg):
                continue
            call = calls[key]
            name = str(call.get('name', '')).lower()
            if name in ('read', 'read_file', 'file_read') or data.get('exit_code') == 0 or (isinstance(msg, dict) and msg.get('exit_code') == 0):
                collect(call.get('arguments', {}), name)
    return len(reads)


def command_reads(command: str, target: str) -> bool:
    """Recognize direct read commands (incl. bash -lc wrappers); ambiguous shell programs are not evidence."""
    for tokens in _simple_shell_commands(command):
        executable = Path(tokens[0]).name
        if executable in ('python', 'python3') and len(tokens) >= 3 and tokens[1] == '-c':
            source = tokens[2]
            if not re.search(r'\b(?:open|read_text|read_bytes)\s*\(', source):
                continue
            if (re.search(r'(?:^|/)' + re.escape(target) + r'/SKILL\.md(?:[\"\']|$)', source)
                    or any(re.search(r'(?:^|/)' + re.escape(target) + r'/SKILL\.md$', t) for t in tokens[3:])):
                return True
            continue
        if executable not in ('cat', 'sed', 'head', 'tail', 'nl', 'awk'):
            continue
        if any(re.search(r'(?:^|/)' + re.escape(target) + r'/SKILL\.md$', t) for t in tokens[1:]):
            return True
    return False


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
    parser.add_argument('--allow-same-case-concurrency', action='store_true')
    parser.add_argument('--max-attempts', type=int, default=1)
    parser.add_argument('--backoff-base', type=float, default=2.0)
    parser.add_argument('--backoff-max', type=float, default=60.0)
    parser.add_argument('--rate-limit-threshold', type=int, default=None)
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
              max_attempts=1, backoff_base=2.0, backoff_max=60.0,
              rate_limit_threshold=None, rate_limit_window=60.0, budget_tokens=None,
              sleep=None, random_value=None, allow_same_case_concurrency=False):
    """Run independent units concurrently; preserve every attempt and drain on breaker.

    ``run_arm(unit, arm, attempt_dir)`` returns a result with state, phase costs,
    and optional rate_limited/retry_after/identity_drift/sandbox_contamination.
    """
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
    from datetime import datetime, timezone
    import random
    import threading
    import time
    if rate_limit_threshold is None:
        rate_limit_threshold = max(8, workers)
    if workers < 1 or max_attempts < 1 or backoff_base < 0 or backoff_max < 0 or type(rate_limit_threshold) is not int or rate_limit_threshold < 1 or rate_limit_window <= 0 or (budget_tokens is not None and budget_tokens < 0):
        raise ValueError('invalid scheduler limits')
    sleep = sleep or time.sleep
    random_value = random_value or random.random
    lock = threading.Lock()
    state = {'breaker': None, 'limit': workers, 'tokens': 0, 'rate_events': [], 'active': {}, 'records': [], 'clean_streak': 0}
    root = Path(root)
    terminal = {'passed', 'failed_quality', 'delivery_failure'}

    def stamp():
        return datetime.now(timezone.utc).isoformat()

    prior = json.loads((root / 'scheduler.json').read_text()) if resume and (root / 'scheduler.json').is_file() else {}
    state['records'] = list(prior.get('records', []))
    state['tokens'] = prior.get('tokens', 0)
    if budget_tokens is not None and state['tokens'] >= budget_tokens:
        state['breaker'] = 'token_budget_exhausted'
    run_started = stamp()

    def unit_worker(unit):
        for position, arm in enumerate(unit['arms'], 1):
            with lock:
                if state['breaker']:
                    break
            parent = root / 'runs' / unit['case'] / f"repeat-{unit['repeat']}" / arm
            parent.mkdir(parents=True, exist_ok=True)
            existing = sorted((p for p in parent.glob('attempt-*') if p.is_dir() and p.name[8:].isdigit()), key=lambda p: int(p.name[8:]))
            if resume and any(verified(p, plan_digest) for p in existing):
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
                    transient = (result.get('rate_limited') or result.get('transient_error')) and not result.get('timed_out')
                    if transient:
                        state['clean_streak'] = 0
                        state['limit'] = max(1, state['limit'] // 2)
                    elif result.get('state') in terminal and not result.get('rate_limited') and not result.get('transient_error'):
                        state['clean_streak'] += 1
                        if state['clean_streak'] >= 6 and state['limit'] < workers:
                            state['limit'] = min(workers, state['limit'] + 1)
                            state['clean_streak'] = 0
                    if result.get('rate_limited') and not result.get('timed_out'):
                        now = time.monotonic()
                        state['rate_events'] = [t for t in state['rate_events'] if now - t <= rate_limit_window] + [now]
                        if len(state['rate_events']) >= rate_limit_threshold:
                            state['breaker'] = state['breaker'] or 'sustained_rate_limit'
                    state['records'].append(result)
                    stop = state['breaker']
                raw = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
                (attempt_dir / 'result.json').write_bytes(raw)
                (attempt_dir / 'result.seal.json').write_text(json.dumps({'sha256': hashlib.sha256(raw).hexdigest(), 'plan_sha256': plan_digest}))
                if not transient or result.get('state') in terminal | {'timed_out'} or stop or retry + 1 == max_attempts:
                    break
                delay = max(retry_after(result.get('retry_after')), random_value() * min(backoff_max, backoff_base * (2 ** retry)))
                sleep(delay)
    pending = list(units)
    active = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while pending or active:
            while pending:
                with lock:
                    limit, broken = state['limit'], state['breaker']
                if broken or len(active) >= limit:
                    break
                active_cases = {unit['case'] for unit in active.values()}
                index = next((i for i, unit in enumerate(pending) if unit['case'] not in active_cases), None)
                if index is None and allow_same_case_concurrency:
                    index = 0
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
    output['runs'] = list(prior.get('runs', [])) + [{'started_at': run_started, 'finished_at': stamp(),
        'records_added': len(state['records']) - len(prior.get('records', [])), 'breaker_reason': state['breaker']}]
    (root / 'scheduler.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    return output


def transport_failure(summary):
    """Extract structured retry and isolation signals from a transport summary."""
    if not isinstance(summary, dict):
        summary = {}
    status = summary.get("http_status") or summary.get("status_code")
    reason = str(summary.get("error_kind", "")).lower()
    timed_out = summary.get('timed_out') is True
    rate_limited = not timed_out and (summary.get('rate_limited') is True or status in (429, '429') or reason in ('rate_limit', 'rate_limited', 'http_429'))
    transient = not timed_out and (rate_limited or status in (500, 502, 503, 529, '500', '502', '503', '529')
        or reason in ('rate_limit', 'transient_5xx', 'transient_eof', 'server_error', 'eof')
        or summary.get('transient_error') is True)
    return {'rate_limited': rate_limited, 'transient_error': transient,
            'retry_after': summary.get('retry_after'),
            'sandbox_contamination': summary.get('sandbox_contamination') is True}
