#!/usr/bin/env python3
"""Offline, aggregate-only audit of explicitly supplied native session logs."""
import argparse
from collections import Counter
import json
import os
import re
import shlex
import stat
import subprocess
import sys

LIMIT = 16 * 1024 * 1024
LINE_LIMIT = 1024 * 1024
SKILLS = re.compile(r'(?:^|/)ssot-(?:preflight|closeout|doctor|bootstrap)/SKILL\.md(?:$|[\s\'"])')
TRUNCATED = re.compile(r'(?:truncated|truncation|byte.limit|tokens? limit)', re.I)
REASONS = ('unreadable_or_malformed', 'missing_session_id', 'conflicting_session_id',
           'missing_turn_id', 'missing_call_id', 'conflicting_call_id', 'unknown_role',
           'activation_unobservable', 'entry_output_unobservable', 'drift_comparison_absent',
           'checker_exit_unobservable', 'dsh_role_unavailable', 'dsh_truncation_unavailable',
           'dsh_drift_unavailable', 'dsh_checker_exit_unavailable', 'dsh_pairing_unavailable',
           'format5_entry_unidentified')


def open_regular(path):
    # The caller selects the log's directory, which may have an OS alias.
    # Pin its physical components and open the original leaf without following it.
    if not hasattr(os, 'O_NOFOLLOW'):
        raise OSError('unsupported')
    parent, name = os.path.split(os.path.abspath(path))
    parts = os.path.realpath(parent, strict=True).split(os.sep)
    fd = os.open(os.sep, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in filter(None, parts):
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        leaf = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        if not stat.S_ISREG(os.fstat(leaf).st_mode):
            os.close(leaf)
            raise OSError('not regular')
        return leaf
    finally:
        os.close(fd)


def records(path, host):
    fd = open_regular(path)
    proc = None
    try:
        identity = (os.fstat(fd).st_dev, os.fstat(fd).st_ino)
        if host == 'dsh' and path.endswith('.zstd'):
            proc = subprocess.Popen(['zstd', '-dc', '--'], stdin=fd, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL)
            stream = proc.stdout
        else:
            stream = os.fdopen(os.dup(fd), 'rb')
        result, total = [], 0
        try:
            while True:
                line = stream.readline(LINE_LIMIT + 1)
                if not line:
                    break
                total += len(line)
                if len(line) > LINE_LIMIT or total > LIMIT:
                    raise ValueError('limit')
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    raise ValueError('record')
                result.append(obj)
            if proc and proc.wait(timeout=10) != 0:
                raise ValueError('decompression')
        finally:
            stream.close()
        return identity, result, total
    finally:
        os.close(fd)
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()


def command(name, args):
    if isinstance(args, str):
        try:
            parsed = json.loads(args)
            if isinstance(parsed, dict):
                args = parsed
        except ValueError:
            pass
    if isinstance(args, dict):
        value = args.get('cmd', args.get('command', args.get('path', args.get('file_path', ''))))
    else:
        value = args
    if not isinstance(value, str):
        return '', False
    if name in ('read_file', 'readFile', 'read', 'file_read'):
        return value, True
    try:
        words = shlex.split(value)
    except ValueError:
        return value, False
    # Reject compound shell expressions instead of attributing an echo to a read.
    if not words or any(x in value for x in (';', '|', '`', '$(', '&&', '||', '\n', '>', '<')):
        return value, False
    reader = os.path.basename(words[0])
    return value, reader in ('cat', 'head', 'tail', 'sed', 'less', 'more', 'bat')


def text_output(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ''.join(item.get('text', '') for item in value if isinstance(item, dict)
                       and item.get('type') in ('text', 'output_text') and isinstance(item.get('text'), str))
    return ''


def outcome(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            # Native exec_command wraps its status in a structured, fixed label.
            match = re.search(r'^Process exited with code (\d+)\s*$', value, re.M)
            return (int(match.group(1)) if match else None), value
    if isinstance(value, dict):
        status = value.get('exit_code')
        if not isinstance(status, int) or isinstance(status, bool):
            status = None
        return status, text_output(value.get('output', value.get('content', '')))
    return None, text_output(value)


def blank_session(role):
    return {'role': role, 'discovery': False, 'activation': False, 'activation_known': False,
            'entry_known': False, 'truncated': False, 'drift_known': False, 'drift': False,
            'checker': 0, 'exit_known': 0, 'nonzero': 0, 'calls': {}, 'outputs': {}, 'turns': set()}


def render_text(result):
    """Allowlist the output vocabulary; never interpolate log-derived strings."""
    lines = ['host: ' + ('dsh' if result['host'] == 'dsh' else 'codex')]
    for label in ('files_supplied', 'files_unique', 'files_unreadable_or_malformed',
                  'eligible_sessions', 'observable_sessions', 'deduplicated_resumed_turns'):
        lines.append(f'{label}: {int(result[label])}')
    lines.append('sessions_by_role:')
    for role in ('consumer', 'worker', 'unknown_role'):
        lines.append(f'  {role}: {int(result["sessions_by_role"][role])}')
    lines.append('observations:')
    fields = {
        'activation': ('observed', 'applicable', 'unknown', 'discovery_observed'),
        'entry_truncation': ('observed', 'applicable', 'unknown'),
        'managed_block_drift': ('observed', 'applicable', 'unknown'),
        'checker_runs': ('observed', 'applicable', 'unknown', 'invocations_observed',
                         'exit_status_known', 'nonzero_exit_observed', 'tampering_inferred'),
    }
    for name, labels in fields.items():
        lines.append(f'  {name}:')
        for label in labels:
            lines.append(f'    {label}: {int(result["observations"][name][label])}')
    if result['host'] == 'dsh':
        lines.append('dsh_unclassified_observations:')
        for label in ('discovery_observed', 'activation_observed', 'checker_invocations_observed'):
            lines.append(f'  {label}: {int(result["dsh_unclassified_observations"][label])}')
    lines.append('unknown_by_reason:')
    for reason in REASONS:
        count = int(result['unknown_by_reason'].get(reason, 0))
        if count:
            lines.append(f'  {reason}: {count}')
    lines.extend(f'{label}: unknown' for label in
                 ('counterfactual', 'billed_usd', 'human_review_minutes'))
    return '\n'.join(lines)


def main():
    class Parser(argparse.ArgumentParser):
        def error(self, message):
            self.print_usage(sys.stderr)
            self.exit(2, 'error: invalid arguments\n')
    parser = Parser(description=__doc__)
    parser.add_argument('--host', choices=('codex', 'dsh'), required=True)
    parser.add_argument('--format', choices=('json', 'text'), required=True)
    parser.add_argument('logs', metavar='LOG', nargs='+')
    args = parser.parse_args()
    reasons = Counter({key: 0 for key in REASONS})
    sessions, seen_files, seen_turns, seen_paths = {}, set(), set(), set()
    unique_files = 0
    unreadable = resumed = total_bytes = 0
    dsh = Counter()
    for path in args.logs:
        normalized = os.path.abspath(path)
        if normalized in seen_paths:
            continue
        seen_paths.add(normalized)
        unique_files += 1
        try:
            ident, recs, size = records(path, args.host)
            total_bytes += size
            if total_bytes > LIMIT:
                raise ValueError('aggregate limit')
        except (OSError, ValueError, UnicodeError, subprocess.SubprocessError, json.JSONDecodeError):
            unreadable += 1
            reasons['unreadable_or_malformed'] += 1
            continue
        if ident in seen_files:
            unique_files -= 1
            continue
        seen_files.add(ident)
        meta = ([r.get('payload', {}) for r in recs if r.get('type') == 'session_meta']
                if args.host == 'codex' else [r for r in recs if r.get('type') == 'session'])
        ids = {m.get('id') for m in meta if isinstance(m, dict) and isinstance(m.get('id'), str) and m.get('id')}
        if len(ids) != 1:
            reasons['conflicting_session_id' if len(ids) > 1 else 'missing_session_id'] += 1
            continue
        sid = next(iter(ids))
        if args.host == 'dsh':
            role = 'unknown_role'
            reasons['dsh_role_unavailable'] += 1
        else:
            roles = set()
            for m in meta:
                if not isinstance(m, dict):
                    continue
                source = m.get('source')
                if isinstance(source, dict) and 'subagent' in source:
                    roles.add('worker')
                elif isinstance(source, str) and source in ('cli', 'vscode', 'exec', 'interactive'):
                    roles.add('consumer')
                else:
                    roles.add('unknown_role')
            role = next(iter(roles)) if len(roles) == 1 else 'unknown_role'
        s = sessions.setdefault(sid, blank_session(role))
        if s['role'] != role:
            s['role'] = 'unknown_role'
            reasons['conflicting_session_id'] += 1
        turn = None
        for r in recs:
            typ = r.get('type')
            p = r.get('payload', {}) if args.host == 'codex' else r.get('data', {})
            if not isinstance(p, dict):
                continue
            if args.host == 'codex' and typ == 'turn_context':
                turn = p.get('root_turn_id') or p.get('turn_id')
                if not isinstance(turn, str) or not turn:
                    turn = None
                    reasons['missing_turn_id'] += 1
                elif (sid, turn) in seen_turns:
                    resumed += 1
                else:
                    seen_turns.add((sid, turn))
                continue
            if args.host == 'dsh' and typ == 'user/message':
                src = p.get('source')
                if isinstance(src, dict) and src.get('kind') in ('skill-catalog', 'agent-instructions'):
                    s['discovery'] = True
                continue
            if args.host == 'codex' and typ == 'response_item':
                if p.get('type') == 'message' and p.get('role') == 'developer':
                    content = text_output(p.get('content'))
                    if 'SSOT-CONTEXT:BEGIN' in content or ('<available_skills>' in content and 'ssot-' in content):
                        s['discovery'] = True
                kind = p.get('type')
                if kind in ('function_call', 'custom_tool_call'):
                    call_id = p.get('call_id')
                    call = (p.get('name'), p.get('arguments', p.get('input', '')))
                elif kind in ('function_call_output', 'custom_tool_call_output'):
                    call_id, call = p.get('call_id'), None
                else:
                    continue
            elif args.host == 'dsh' and typ in ('tool/call', 'tool/result'):
                call_id = p.get('call_id') or p.get('id') or p.get('toolCallId') or p.get('tool_call_id')
                call = (p.get('name'), p.get('arguments', '')) if typ == 'tool/call' else None
            else:
                continue
            if not isinstance(call_id, str) or not call_id:
                if args.host == 'dsh' and call is not None:
                    cmd, _ = command(*call)
                    try:
                        words = shlex.split(cmd)
                    except ValueError:
                        words = []
                    if words and (os.path.basename(words[0]) == 'ssot-check.py' or
                                  os.path.basename(words[0]) in ('python', 'python3') and
                                  any(os.path.basename(w) == 'ssot-check.py' for w in words[1:])):
                        dsh['checker_invocations_observed'] += 1
                reasons['missing_call_id' if args.host == 'codex' else 'dsh_pairing_unavailable'] += 1
                continue
            if args.host == 'codex' and turn is None:
                reasons['missing_turn_id'] += 1
                continue
            key = (turn, call_id) if args.host == 'codex' else call_id
            if call is not None:
                if key in s['calls'] and s['calls'][key] != call:
                    s['calls'][key] = None
                    reasons['conflicting_call_id'] += 1
                elif key not in s['calls']:
                    s['calls'][key] = call
            else:
                output = p.get('output', p.get('message', {}))
                if key in s['outputs'] and s['outputs'][key] != output:
                    s['outputs'][key] = None
                    reasons['conflicting_call_id'] += 1
                else:
                    s['outputs'][key] = output
    for s in sessions.values():
        if s['role'] == 'unknown_role':
            reasons['unknown_role'] += 1
        for key, call in s['calls'].items():
            if not call:
                continue
            name, arguments = call
            cmd, reader = command(name, arguments)
            output = s['outputs'].get(key)
            status, body = outcome(output)
            if reader and SKILLS.search(cmd):
                if output is not None and body and (status == 0 or args.host == 'dsh' and isinstance(output, dict) and output.get('isError') is False):
                    s['activation'] = s['activation_known'] = True
                elif output is not None and status is not None:
                    s['activation_known'] = True
            if args.host == 'codex' and reader and re.search(r'(?:^|[/\s])SSOT/README\.md(?:\s|$)', cmd):
                if output is not None and body and status == 0:
                    s['entry_known'] = True
                    s['truncated'] |= bool(TRUNCATED.search(body))
            try:
                words = shlex.split(cmd)
            except ValueError:
                words = []
            executable = os.path.basename(words[0]) if words else ''
            direct = executable == 'ssot-check.py'
            python = executable in ('python', 'python3') and any(os.path.basename(w) == 'ssot-check.py' for w in words[1:] if not w.startswith('-'))
            checker = bool(direct or python)
            installer = executable == 'install.sh' or executable in ('bash', 'sh') and len(words) > 1 and os.path.basename(words[1]) == 'install.sh'
            comparison = checker or bool(installer and '--check-block' in words)
            if checker:
                s['checker'] += 1
                if args.host == 'codex' and status is not None:
                    s['exit_known'] += 1
                    s['nonzero'] += status != 0
            if args.host == 'codex' and comparison and status is not None and body:
                s['drift_known'] = True
                s['drift'] |= bool(re.search(r'\b(?:drift|mismatch|out.of.sync)\b', body, re.I))
        if args.host == 'dsh':
            dsh['discovery_observed'] += s['discovery']
            dsh['activation_observed'] += s['activation']
            dsh['checker_invocations_observed'] += s['checker']
    eligible = [s for s in sessions.values() if s['role'] == 'consumer']
    obs = {'activation': {'observed': 0, 'applicable': len(eligible), 'unknown': 0, 'discovery_observed': 0},
           'entry_truncation': {'observed': 0, 'applicable': len(eligible), 'unknown': 0},
           'managed_block_drift': {'observed': 0, 'applicable': len(eligible), 'unknown': 0},
           'checker_runs': {'observed': 0, 'applicable': len(eligible), 'unknown': 0,
                            'invocations_observed': 0, 'exit_status_known': 0, 'nonzero_exit_observed': 0,
                            'tampering_inferred': False}}
    observable = 0
    for s in eligible:
        reasons['format5_entry_unidentified'] += not s['entry_known']
        observable += bool(s['discovery'] or s['activation_known'] or s['entry_known'] or s['drift_known'] or s['checker'])
        for name, known, positive, reason in (
            ('activation', s['activation_known'], s['activation'], 'activation_unobservable'),
            ('entry_truncation', s['entry_known'], s['truncated'], 'entry_output_unobservable'),
            ('managed_block_drift', s['drift_known'], s['drift'], 'drift_comparison_absent'),
            ('checker_runs', bool(s['checker'] and s['exit_known'] == s['checker']), bool(s['checker']), 'checker_exit_unobservable')):
            obs[name]['observed'] += bool(positive)
            obs[name]['unknown'] += not known
            reasons[reason] += not known
        obs['activation']['discovery_observed'] += s['discovery']
        for dest, source in (('invocations_observed', 'checker'), ('exit_status_known', 'exit_known'), ('nonzero_exit_observed', 'nonzero')):
            obs['checker_runs'][dest] += s[source]
    if args.host == 'dsh':
        for key in ('dsh_truncation_unavailable', 'dsh_drift_unavailable', 'dsh_checker_exit_unavailable'):
            reasons[key] += len(sessions)
    result = {'schema_version': 1, 'host': args.host, 'files_supplied': len(args.logs),
              'files_unique': unique_files, 'files_unreadable_or_malformed': unreadable,
              'eligible_sessions': len(eligible), 'observable_sessions': observable,
              'sessions_by_role': {role: sum(s['role'] == role for s in sessions.values()) for role in ('consumer', 'worker', 'unknown_role')},
              'deduplicated_resumed_turns': resumed, 'observations': obs,
              'dsh_unclassified_observations': {key: dsh[key] for key in ('discovery_observed', 'activation_observed', 'checker_invocations_observed')},
              'unknown_by_reason': dict(reasons), 'counterfactual': 'unknown', 'billed_usd': 'unknown', 'human_review_minutes': 'unknown'}
    if args.format == 'json':
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result))
    return 3 if unreadable else 0


if __name__ == '__main__':
    raise SystemExit(main())
