#!/usr/bin/env python3
"""Print review proposals for a local SSOT. No writes, network or model calls.

Pass restricted file/directory prefixes with repeated --exclude before scanning.
Git compares the watermark to tracked working files and selects commits through
HEAD. Format 5 scans its entry and direct Markdown routes. Format 4 also scans
Markdown under SSOT/. Hidden skill discovery is limited to .*/skills/*/SKILL.md.
"""
import argparse
from bisect import bisect_left
from collections import defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
from types import ModuleType


# Load repository-owned source without creating __pycache__ on a read-only run.
TOOLS = Path(__file__).resolve().parent


def _load_common():
    path = TOOLS / '_ssot_common.py'
    mod = ModuleType('_ssot_common')
    mod.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), 'exec'), mod.__dict__)
    return mod


_COMMON = _load_common()


def load_source(path):
    return _COMMON.load_sibling(path.parent, path.name)


shard = load_source(TOOLS / 'ssot-shard.py')
links = load_source(TOOLS / 'ssot-backlinks.py')
impact = load_source(TOOLS / 'ssot-impact.py')
Scope, entry_path = impact.Scope, impact.entry_path
_doctor_path = _COMMON.find_checker(TOOLS)
if _doctor_path is None:
    raise FileNotFoundError('ssot-check.py not found')
doctor = load_source(_doctor_path)

SKIP = set(_COMMON.TREE_EXCLUDE) | {'.ssh', '.aws', '.gnupg'}
TOKEN = re.compile(r'(?<![\w-])[A-Z]{2,}-[0-9A-Z-]+(?![\w-])')
PATH_WORD = re.compile(r'[\w@.+/-]+')
SOURCE_EXT = set('c h cc hh cpp hpp cs fs go rs java kt kts scala groovy py pyw pyx '
                 'rb php swift m mm js jsx ts tsx mjs cjs mts cts vue svelte css '
                 'scss html sh bash zsh fish ps1 pl pm lua r jl ex exs erl hrl hs '
                 'dart sol zig sql asm s v vhd yaml yml toml cmake'.split())
SOURCE_NAMES = {'Makefile', 'Dockerfile', 'CMakeLists.txt', 'Rakefile'}
PROTECTION = (r'(^|[^[:alnum:]_])(fix(\([^)]*\))?:|'
              r'(revert(s|ed)?|regressions?|hotfix|guards?|invariants?)([^[:alnum:]_]|$))')
LABEL = 'candidate-only, requires review'
GROUPS = {
    'linked_drift': 'Linked file drift',
    'protections': 'Candidate protections',
    'skills': 'Local project skills',
    'structure': 'Compaction and sharding',
}


def git(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='',
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', LC_ALL='C')
    return subprocess.run(['git', '--git-dir=.git', '--work-tree=.',
                           '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null',
                           '-c', 'diff.orderFile=/dev/null', '-c', 'diff.autoRefreshIndex=false',
                           '-c', 'core.attributesFile=/dev/null', *args], check=True,
                          env=env, capture_output=True, timeout=2).stdout


DIFF_OPTIONS = ('--no-ext-diff', '--no-textconv', '--ignore-submodules=all')


def git_range(scope, watermark, since):
    # Git reads attributes and its own metadata independently of diff pathspecs.
    if any(p.split('/')[0] == '.git' or Path(p).name in {'.gitattributes', '.gitmodules'}
           for p in scope.excluded):
        raise ValueError('Git metadata or attributes excluded')
    try:
        meta = os.stat('.git', dir_fd=scope.tree.fd, follow_symlinks=False)
    except FileNotFoundError:
        raise ValueError('not a Git repository root') from None
    if stat.S_ISREG(meta.st_mode):
        # Allow the standard linked-worktree layout, reject arbitrary redirects.
        pointer = scope.tree.read('.git').strip()
        if not re.fullmatch(r'gitdir: /[^\n]+/\.git/worktrees/[^/\n]+', pointer):
            raise ValueError('unsupported Git metadata pointer')
        directory = pointer.removeprefix('gitdir: ')
        with closing(_COMMON.Tree(directory)) as metadata:
            if metadata.read('gitdir').strip() != os.path.join(os.getcwd(), '.git'):
                raise ValueError('unverified linked worktree')
    elif not stat.S_ISDIR(meta.st_mode):
        raise ValueError('unsafe Git metadata')
    if not since and not watermark:
        raise ValueError('reviewed_through missing')
    if not since and not re.fullmatch(r'[a-fA-F0-9]{7,64}', watermark):
        raise ValueError('reviewed_through must be a commit SHA')
    try:
        base = git('rev-parse', '--verify', '--end-of-options',
                   (since or watermark) + '^{commit}').decode().strip()
        head = git('rev-parse', '--verify', 'HEAD^{commit}').decode().strip()
    except subprocess.CalledProcessError:
        raise ValueError('unknown revision or unborn HEAD') from None
    try:
        git('merge-base', '--is-ancestor', base, head)
    except subprocess.CalledProcessError:
        raise ValueError('base is not a known ancestor of HEAD') from None

    return base, head


def changed_files(base, head, specs, scope, coverage):
    changes = {}
    # Configured clean/process filters can launch programs while diffing the
    # worktree. Use committed trees in that case and disclose the narrower scope.
    try:
        git('config', '--name-only', '--get-regexp', r'^filter\..*\.(clean|process)$')
        endpoints = [base, head]
        scope.gaps.add('configured Git filters: working changes omitted')
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:
            raise
        endpoints = [base]
    raw = git('diff', *DIFF_OPTIONS, '--name-status', '-z', '-M', *endpoints, '--', *specs)
    fields = iter(os.fsdecode(raw).split('\0')[:-1])
    for status in fields:
        old = next(fields)
        new = next(fields) if status.startswith('R') else old
        if scope.permits(old) and scope.permits(new):
            change = {'status': status, 'path': old}
            if new != old:
                change['to'] = new
            changes[old] = changes[new] = change
    coverage.update(base=base, head=head, diff='tracked worktree' if len(endpoints) == 1
                    else 'committed HEAD')
    return changes


def protection_candidates(base, head, specs, scope, coverage):
    commits = []
    code = [':(top,glob,icase)**/*.' + ext for ext in sorted(SOURCE_EXT)]
    code.extend(':(top,glob)**/' + name for name in sorted(SOURCE_NAMES))
    raw = git('log', *DIFF_OPTIONS, '--no-show-signature', '--no-notes', '--max-count=11', '--no-renames', '--diff-merges=first-parent',
              '--extended-regexp', '--regexp-ignore-case', '--grep=' + PROTECTION,
              '--format=%x00%H%x00%s', '--name-only', '-z', base + '..' + head, '--', *code, *specs)
    # NUL separates fields. An extra NUL starts each record, even if a
    # filename itself contains a newline or resembles a commit SHA.
    for record in os.fsdecode(raw).split('\0\0'):
        fields = record.lstrip('\0').rstrip('\0').split('\0')
        if len(fields) < 3:
            continue
        sha, subject, *paths = fields
        paths[0] = paths[0].removeprefix('\n')
        files = sorted(p for p in paths if scope.permits(p))
        if files:
            if len(commits) == 10:
                coverage['more_protections'] = True
                break
            commits.append(dict(commit=sha, subject=subject, files=files[:10],
                                file_count=len(files), standing=LABEL))
    return commits


def history(scope, watermark, since, coverage):
    changes, commits = {}, []
    try:
        base, head = git_range(scope, watermark, since)
        specs = [':(top,exclude,literal)' + p for p in sorted(scope.excluded)]
        specs.extend(':(top,exclude,glob)**/' + p + '/**' for p in sorted(SKIP))
        specs.append(':(top,exclude,glob).*/skills/ssot-*/**')
        changes = changed_files(base, head, specs, scope, coverage)
        commits = protection_candidates(base, head, specs, scope, coverage)
        coverage['git'] = 'available'
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else 'Git metadata or command unavailable'
        coverage['git_gap'] = reason
        scope.gaps.add(reason)
    return changes, commits


def structural(path, text, entry):
    md = list(doctor.markdown_lines(text))
    if doctor.cold_archive(path, os.path.dirname(entry) or '.', entry, text, md):
        return []
    visible, opens, closes = doctor.scan_document_lines(text)
    headings = list(doctor.headings(text, md))
    cold, spans, _ = doctor.find_cold_boundary(visible, headings, opens, closes)
    warm = [(n, s) for n, s in visible if not doctor.in_cold(n, cold, spans)]
    numbers = [n for n, _ in warm]
    dated = {n for n, _, title in headings if doctor.DATE_RE.search(title)}
    dated.update(n for n, line in md if doctor.DATED_BULLET_RE.match(line))
    raw = text.splitlines(keepends=True)
    rows = []
    for start, end, title in doctor.section_spans(headings, lambda level, _: level == 2):
        if doctor.in_cold(start, cold, spans):
            continue
        section = warm[bisect_left(numbers, start):bisect_left(numbers, end or len(raw) + 1)]
        size = sum(len(s.encode()) + len(raw[n-1]) - len(raw[n-1].rstrip('\r\n'))
                   for n, s in section)
        dates = sum(n in dated for n, _ in section)
        if size > 6144 or dates >= 5:
            rows.append(dict(owner=path, line=start, heading=title, kind='warm H2',
                             bytes=size, dated=dates))
    # Use the actual shard planner's input grammar, including escaped cell pipes,
    # statuses and bilingual headers. Preserve source line numbers across cold spans.
    if len(md) >= 52 and text.count('|') >= 52 and doctor.invariant_spans(text, md):
        warm_text = ''.join(line if not doctor.in_cold(n, cold, spans) else '\n'
                            for n, line in enumerate(raw, 1))
        try:
            register = shard.parse(warm_text, path)
        except ValueError:
            return rows
        for table in register['tables']:
            count = len(table) - 2
            if count >= 50:
                rows.append(dict(owner=path, line=table[0] + 1, kind='invariant table',
                                 rows=count, proposal='review with tools/ssot-shard.py'))
    return rows


def active_text(path, text, entry):
    """Keep line offsets when dropping a cold file or trailing cold section."""
    if doctor.cold_archive(path, os.path.dirname(entry) or '.', entry, text):
        return ''
    _, markers, _ = doctor.scan_document_lines(text) if 'ssot:cold' in text.lower() else ((), (), ())
    headings = (n for n, level, title in doctor.headings(text)
                if level >= 2 and doctor.is_cold_heading(title))
    ends = [*markers[:1], *list(headings)[:1]]
    return '\n'.join(text.splitlines()[:min(ends)-1]) if ends else text


def commands_in(text):
    lines = text.splitlines()
    fence, shell, comment, cwd = None, False, False, '.'
    for index in range(doctor._fm_end(lines), len(lines)):
        raw = lines[index]
        old = fence
        fence, fenced = doctor._fence_step(raw, fence, comment)
        if fenced:
            if old is None:
                shell = raw.strip()[len(fence):].strip().lower() in {'sh', 'bash', 'shell', 'zsh'}
                cwd = '.'
            elif fence and shell:
                command = raw.strip().removeprefix('$ ').strip()
                if command.startswith(('cd ', 'pushd ', 'popd')) and ' && ' not in command:
                    cwd = None
                elif command and not command.startswith(('#', '>')):
                    yield index + 1, command, cwd, False, True
            continue
        line, comment = doctor.strip_comments(raw, comment)
        if line.lstrip().startswith('>') or line.startswith(('    ', '\t')):
            continue
        for match in re.finditer(r'(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)', line):
            explicit = re.search(r'(?:project[- ](?:command|cli)|项目命令)\s*[:：]?\s*$', line[:match.start()], re.I)
            yield index + 1, match[2].strip(), '.', bool(explicit), False


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate key')
    return result


def project_keys(text):
    import tomllib
    project = tomllib.loads(text).get('project', {})
    if 'scripts' in project.get('dynamic', []):
        raise ValueError('dynamic script metadata')
    return script_keys(project.get('scripts', {}))


def script_keys(scripts):
    if not isinstance(scripts, dict) or not all(isinstance(v, str) for v in scripts.values()):
        raise ValueError('invalid scripts')
    return set(scripts)


def make_rules(text):
    targets = set()
    for line in text.splitlines():
        if line.startswith('\t'):
            continue
        lhs, sep, rhs = line.partition('#')[0].partition(':')
        if not sep or rhs.startswith('=') or '=' in lhs:
            continue
        names = rhs.split(';')[0].split() if lhs.strip() == '.PHONY' else lhs.split()
        targets.update(name for name in names if re.fullmatch(r'[\w./-]+', name))
    return targets


class CommandTargets:
    def __init__(self, scope, base=None):
        self.scope, self.base = scope, base
        self.cache = {}

    def file(self, path, content=False):
        """Only a missing leaf under a pinned parent proves absence."""
        if not path or not self.scope.permits(path):
            return 'unknown', None
        try:
            parent, leaf = self.scope.tree.parent(path)
            try:
                try:
                    fd = os.open(leaf, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
                except FileNotFoundError:
                    return 'missing', None
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    os.close(fd)
                    return 'unknown', None
                with os.fdopen(fd, 'rb') as stream:
                    info = os.fstat(fd)
                    if content:
                        if info.st_size > _COMMON.TREE_LIMIT:
                            return 'unknown', None
                        data = stream.read(_COMMON.TREE_LIMIT + 1)
                        if len(data) > _COMMON.TREE_LIMIT:
                            return 'unknown', None
                        return 'present', data.decode()
                    return 'present', None
            finally:
                os.close(parent)
        except (OSError, ValueError):
            return 'unknown', None

    def manifest(self, path, parser):
        if path not in self.cache:
            status, text = self.file(path, True)
            try:
                parsed = parser(text) if status == 'present' else None
            except (ValueError, AttributeError, TypeError, ImportError, RecursionError):
                status, parsed = 'unknown', None
            self.cache[path] = status, parsed
        return self.cache[path]

    def former_commands(self, path):
        key = ('base', path)
        if key not in self.cache:
            names = set()
            if self.base and self.scope.permits(path):
                try:
                    record = git('ls-tree', '-l', self.base, '--', ':(literal)' + path)
                    mode, kind, oid, size = record.partition(b'\t')[0].split()
                    if mode in (b'100644', b'100755') and kind == b'blob' and int(size) <= _COMMON.TREE_LIMIT:
                        names = project_keys(git('cat-file', 'blob', oid.decode()).decode())
                except (ValueError, AttributeError, TypeError, ImportError, OSError, subprocess.SubprocessError):
                    pass
            self.cache[key] = names
        return self.cache[key]

    def resolve(self, owner, line, command, cwd, explicit, fenced=False):
        try:
            words = shlex.split(command, comments=True)
        except ValueError:
            return
        if not words:
            return
        if words[0] == 'cd' and '&&' in words:
            cut = words.index('&&')
            directory = words[1].removeprefix('./') if cut == 2 else ''
            cwd = directory if cwd and (directory == '.' or literal_path(directory)) else None
            words = words[cut+1:]
        if not words:
            return
        tool, *args = words
        target, manifest, status, reason = '', None, 'unknown', 'unresolved invocation'
        def local(name):
            return name if cwd == '.' else cwd + '/' + name

        if tool in {'npm', 'pnpm', 'yarn'} and 'run' in args:
            kind = 'package_script'
            i = args.index('run')
            target = args[i+1] if i+1 < len(args) else ''
            if cwd and i == 0 and re.fullmatch(r'[\w:@./-]+', target) and not target.startswith('-') and not any(
                    a.startswith(('--workspace', '--filter', '--prefix', '--dir', '-w', '-C')) for a in args):
                manifest = local('package.json')
                _, keys = self.manifest(manifest, lambda t: script_keys(json.loads(t, object_pairs_hook=unique_keys).get('scripts', {})))
                status, reason = declared(target, keys)
        elif tool == 'make':
            kind, target = 'make_target', ' '.join(args)
            if cwd and len(args) == 1 and literal_path(target):
                for name in ('GNUmakefile', 'makefile', 'Makefile'):
                    manifest = local(name)
                    state, keys = self.manifest(manifest, make_rules)
                    if state != 'missing':
                        break
                if keys is not None:
                    if target in keys:
                        status, reason = 'present', 'explicit or phony target'
                    else:
                        reason = 'implicit, included or file target possible'
        elif tool in {'python3', 'bash', 'sh'}:
            kind, target = 'script', args[0] if args else ''
            if cwd and literal_path(target):
                status, _ = self.file(local(target.removeprefix('./')))
                reason = {'present': 'regular file', 'missing': 'absent in verified directory',
                          'unknown': 'unsafe or inaccessible path'}[status]
                if status == 'missing' and tool in {'bash', 'sh'} and '/' not in target:
                    status, reason = 'unknown', 'shell search path'
        else:
            if not re.fullmatch(r'[\w][\w.-]*', tool):
                return
            kind, target = 'project_script', tool
            if cwd:
                manifest = local('pyproject.toml')
                _, keys = self.manifest(manifest, project_keys)
                if explicit or (keys is not None and target in keys) or target in self.former_commands(manifest):
                    status, reason = declared(target, keys)
                elif not fenced and not args:
                    return
                else:
                    reason = 'project ownership unverified'
            elif not fenced and not args:
                return
        return dict(owner=owner, line=line, kind=kind, cwd=cwd, target=target,
                    manifest=manifest, status=status, reason=reason)

    def rows(self, path, text, entry):
        for args in commands_in(active_text(path, text, entry)):
            row = self.resolve(path, *args)
            if row:
                yield row


def literal_path(path):
    return (bool(re.fullmatch(r'[\w./ -]+', path)) and not path.startswith(('/', '-'))
            and all(part not in {'', '.', '..'} for part in path.removeprefix('./').split('/')))


def declared(target, keys):
    if keys is None:
        return 'unknown', 'manifest unavailable or ambiguous'
    if target in keys:
        return 'present', 'declared script'
    return 'missing', 'script absent from manifest'


def scan(scope, entry, since, limit, commands=False, commands_only=False):
    names = scope.children()
    entry = entry_path(scope, entry, names)
    if not scope.permits(entry):
        scope.gaps.add('entry excluded')
    entry_text = scope.read(entry)
    meta = doctor.front_matter(entry_text or '')
    doctor.REPO_ROOT[0] = os.getcwd()
    doctor.GENERAL[0] = meta.get('ssot_format') == '5'
    coverage = dict(entry=entry, format=meta.get('ssot_format'), git='unknown')
    if commands_only:
        changes, commits = {}, []
        coverage['git'] = 'skipped'
    else:
        changes, commits = history(scope, meta.get('reviewed_through'), since, coverage)
    detector = CommandTargets(scope, coverage.get('base')) if commands or commands_only else None
    command_rows = []
    owners = {entry}
    if entry.startswith('SSOT/') and 'SSOT' in names and meta.get('ssot_format') != '5':
        owners.update(scope.markdown(os.path.dirname(entry) or ''))
    route_text = entry_text or ''
    if commands_only:
        route_text = active_text(entry, route_text, entry)
    for _, dest in doctor.link_targets(route_text):
        path, _ = links.resolve_local_target(entry, dest)
        if path and path.lower().endswith('.md') and scope.permits(path):
            owners.add(path)

    linked, structure, skills = [], [], []
    tokens = defaultdict(list)
    read_count = 0
    for path in sorted(owners):
        text = entry_text if path == entry else scope.read(path)
        if text is None:
            continue
        read_count += 1
        if detector:
            command_rows.extend(detector.rows(path, text, entry))
        if commands_only:
            continue
        structure.extend(structural(path, text, entry))
        if not changes:
            continue
        for hit in links.scan_source_text(path, text, changes):
            if changes[hit['resolved']]['status'][0] not in 'MDRT':
                continue
            linked.append(dict(changes[hit['resolved']], owner=path, line=hit['line'],
                               heading=hit['heading'], linked_path=hit['resolved']))
        if path in changes:
            for token in set(TOKEN.findall(text)):
                tokens[token].append(path)

    for path in scope.skills(names):
        text = scope.read(path)
        if text is None:
            continue
        if detector:
            command_rows.extend(detector.rows(path, text, entry))
        if commands_only:
            continue
        paths = {hit['resolved'] for hit in links.scan_source_text(path, text, changes)} if changes else set()
        for word in PATH_WORD.findall(text) if changes else ():
            word = word.rstrip('.')
            if word.removeprefix('./') in changes:
                paths.add(word.removeprefix('./'))
            resolved, _ = links.resolve_local_target(path, word)
            if resolved in changes:
                paths.add(resolved)
        shared = {t: tokens[t] for t in sorted(set(TOKEN.findall(text))) if t in tokens}
        skills.append(dict(path=path, changed_paths=sorted(paths), shared_ids=shared,
                           flagged=bool(paths or shared)))
    skills.sort(key=lambda r: (not r['flagged'], r['path']))
    groups = dict(linked_drift=linked, protections=commits, skills=skills, structure=structure)
    if detector:
        order = {'missing': 0, 'present': 1, 'unknown': 2}
        groups['commands'] = sorted(command_rows, key=lambda r: (order[r['status']], r['owner'], r['line']))
        coverage['command_counts'] = {s: sum(r['status'] == s for r in command_rows) for s in ('missing', 'unknown', 'present')}
    coverage.update(owners_read=read_count, excluded=sorted(scope.excluded),
                    unknowns=sorted(scope.gaps), counts={k: len(v) for k, v in groups.items()})
    return {**{k: v[:limit] for k, v in groups.items()}, 'coverage': coverage}


def clip(value, budget):
    data = links.sanitize_terminal(str(value)).encode('utf-8', 'backslashreplace')
    if len(data) <= budget:
        return data.decode()
    return data[:budget-3].decode('utf-8', 'ignore') + '...'


def describe(key, row):
    if key == 'linked_drift':
        target = row['path'] + (' -> ' + row['to'] if 'to' in row else '')
        return f"{target} ({row['status']}) <- {row['owner']}:{row['line']} [{row['heading']}]"
    if key == 'protections':
        return f"{row['commit'][:10]} {row['subject']} — {', '.join(row['files'])}"
    if key == 'skills':
        evidence = row['changed_paths'] + [f"{t} ({', '.join(p)})" for t, p in row['shared_ids'].items()]
        return row['path'] + (' — ' + ', '.join(evidence) if evidence else '')
    detail = (f"{row['rows']} invariant rows; review with tools/ssot-shard.py" if 'rows' in row
              else f"{row['heading']} ({row['bytes']} B, {row['dated']} dated items)")
    return f"{row['owner']}:{row['line']} — {detail}"


def digest(result):
    coverage = result['coverage']
    lines = ['# SSOT drift proposals']
    for key, title in GROUPS.items():
        rows = result[key]
        label = f' ({LABEL})' if key == 'protections' else ''
        more = '+' if key == 'protections' and coverage.get('more_protections') else ''
        lines.append(f"\n## {title}{label} [{len(rows)}/{coverage['counts'][key]}{more}]")
        for row in rows:
            lines.append('- ' + clip(describe(key, row), 570 // len(rows)))
    if 'commands' in result:
        counts = coverage['command_counts']
        lines.append(f"\n## Command targets [{counts['missing']} missing; {counts['unknown']} unknown]")
        missing = [row for row in result['commands'] if row['status'] == 'missing']
        for row in missing:
            lines.append('- ' + clip(f"{row['owner']}:{row['line']} — {row['target']}", 400 // len(missing)))
    lines.append(f"\nCoverage: {coverage['owners_read']} owners; Git {coverage['git']}; "
                 f"{coverage.get('diff', 'local documents only')}; "
                 f"{len(coverage['excluded'])} explicit exclusions.")
    gaps = sorted(coverage['unknowns'], key=lambda m: m != coverage.get('git_gap'))
    lines.append('Unknowns: ' + (clip(' | '.join(gaps), 225) if gaps else 'none observed') +
                 (f' ({len(gaps)}; see --json)' if gaps else ''))
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', help='repository or general space root')
    parser.add_argument('--root', help='repository or general space root')
    parser.add_argument('--entry', help='root-relative Markdown entry (default SSOT/README.md or CONTEXT.md)')
    parser.add_argument('--exclude', action='append', default=[], metavar='PATH',
                        help='skip a root-relative literal file or directory subtree (repeatable)')
    parser.add_argument('--since', metavar='REV', help='override reviewed_through')
    parser.add_argument('--top-k', type=int, choices=range(1, 11), default=5)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--commands', action='store_true', help='also check documented command targets')
    mode.add_argument('--commands-only', action='store_true', help='check command targets without Git')
    parser.add_argument('--all-layers', action='store_true', help='scan every discovered nested SSOT space under root')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if args.root and args.directory:
        parser.error('select the root once')
    if args.all_layers and args.entry:
        parser.error('--all-layers cannot be combined with --entry')
    try:
        excluded = ['/'.join(_COMMON.Tree.parts(p.rstrip('/'))) for p in args.exclude]
        if args.entry:
            _COMMON.Tree.parts(args.entry)
        with closing(_COMMON.Tree.from_scan_root(args.root or args.directory or '.')) as tree:
            os.fchdir(tree.fd)
            scope_cls = impact.Corpus if args.commands or args.commands_only else Scope
            if args.all_layers:
                layers = load_source(TOOLS / 'ssot-layers.py')
                topo_errors = []
                topo = layers.build_topology(tree.fd, excluded, topo_errors)
                layer_reports = []
                for sp_entry in sorted(topo['spaces']):
                    sc = scope_cls(tree, excluded)
                    rep = scan(sc, sp_entry, args.since, args.top_k, args.commands, args.commands_only)
                    sub_scope = topo['spaces'][sp_entry]['scope_dir']
                    if sub_scope != '.' and not args.commands_only:
                        sub_skills = list(sc.skills(sc.children(sub_scope, optional=True), base=sub_scope))
                        for spath in sub_skills:
                            stext = sc.read(spath)
                            if stext is not None and not any(r['path'] == spath for r in rep['skills']):
                                rep['skills'].append(dict(path=spath, changed_paths=[], shared_ids={}, flagged=False))
                    layer_reports.append({'entry': sp_entry, 'scope_dir': sub_scope, 'report': rep})
                result = {'schema': 1, 'layers': layer_reports, 'errors': sorted(set(topo_errors))}
            else:
                scope = scope_cls(tree, excluded)
                if args.entry and not scope.permits(args.entry):
                    parser.error('selected entry excluded')
                result = scan(scope, args.entry, args.since, args.top_k, args.commands, args.commands_only)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, sort_keys=True))
    elif args.all_layers:
        if not result['layers']:
            print('# SSOT drift proposals\n\nNo SSOT spaces discovered.')
        else:
            blocks = [f"=== Layer: {item['entry']} (scope={item['scope_dir']}) ===\n{digest(item['report'])}" for item in result['layers']]
            print('\n\n'.join(blocks))
    else:
        print(digest(result))


if __name__ == '__main__':
    main()
