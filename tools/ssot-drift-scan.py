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
import stat
import subprocess
from types import ModuleType


# Load repository-owned source without creating __pycache__ on a read-only run.
TOOLS = Path(__file__).resolve().parent


def load_source(path):
    module = ModuleType(path.stem)
    module.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


# The shard planner already loads the survey tool for its confined Tree.
shard = load_source(TOOLS / 'ssot-shard.py')
survey = shard._SURVEY
links = load_source(TOOLS / 'ssot-backlinks.py')
doctor = load_source(TOOLS.parent / 'skills/ssot-doctor/assets/scripts/ssot-check.py')

SKIP = survey.EXCLUDE | {'.ssh', '.aws', '.gnupg'}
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


class Scope:
    def __init__(self, tree, excluded):
        self.tree = tree
        self.excluded = set(excluded)
        self.gaps = set()

    def permits(self, path):
        parts = path.split('/')
        if set(parts) & SKIP or any(p in ('', '.', '..') for p in parts):
            return False
        if (len(parts) >= 3 and parts[0].startswith('.') and parts[1] == 'skills'
                and parts[2].startswith('ssot-')):
            return False
        return not any(path == p or path.startswith(p + '/') for p in self.excluded)

    def read(self, path):
        if self.permits(path):
            try:
                return self.tree.read(path).lstrip('\ufeff')
            except (ValueError, OSError):
                self.gaps.add(f'{path}: unavailable or unsafe')
        return None

    def children(self, path='', optional=False):
        """List names relative to a pinned FD, filtering before any child stat."""
        if path and not self.permits(path):
            return []
        try:
            fd, _ = self.tree.parent(path + '/_' if path else '_')
            try:
                return sorted(name for name in os.listdir(fd)
                              if self.permits(f'{path}/{name}' if path else name))
            finally:
                os.close(fd)
        except FileNotFoundError:
            if not optional:
                self.gaps.add(f'{path}: missing directory')
        except OSError:
            self.gaps.add(f'{path}: unavailable or unsafe directory')
        return []

    def mode(self, path):
        if self.permits(path):
            try:
                fd, name = self.tree.parent(path)
                try:
                    return os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
                finally:
                    os.close(fd)
            except OSError:
                self.gaps.add(f'{path}: unavailable or unsafe')
        return 0

    def markdown(self, directory):
        for name in self.children(directory):
            path = f'{directory}/{name}' if directory else name
            mode = self.mode(path)
            if stat.S_ISDIR(mode):
                yield from self.markdown(path)
            elif name.lower().endswith('.md'):
                yield path
            elif stat.S_ISLNK(mode):
                self.gaps.add(f'{path}: symlink skipped')

    def skills(self, root_names):
        for folder in root_names:
            if not folder.startswith('.') or not stat.S_ISDIR(self.mode(folder)):
                continue
            directory = folder + '/skills'
            for name in self.children(directory, optional=True):
                path = f'{directory}/{name}'
                if 'SKILL.md' in self.children(path):
                    yield path + '/SKILL.md'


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
        with closing(survey.Tree(directory)) as metadata:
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


def scan(scope, entry, since, limit):
    names = scope.children()
    if not entry:
        entry = 'SSOT/README.md'
        if 'CONTEXT.md' in names and 'README.md' not in scope.children('SSOT', optional=True):
            entry = 'CONTEXT.md'
    if not scope.permits(entry):
        scope.gaps.add('entry excluded')
    entry_text = scope.read(entry)
    meta = doctor.front_matter(entry_text or '')
    doctor.REPO_ROOT[0] = os.getcwd()
    doctor.GENERAL[0] = meta.get('ssot_format') == '5'
    coverage = dict(entry=entry, format=meta.get('ssot_format'), git='unknown')
    changes, commits = history(scope, meta.get('reviewed_through'), since, coverage)
    owners = {entry}
    if entry.startswith('SSOT/') and 'SSOT' in names and meta.get('ssot_format') != '5':
        owners.update(scope.markdown(os.path.dirname(entry) or ''))
    for _, dest in doctor.link_targets(entry_text or ''):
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
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if args.root and args.directory:
        parser.error('select the root once')
    try:
        excluded = ['/'.join(survey.Tree.parts(p.rstrip('/'))) for p in args.exclude]
        if args.entry:
            survey.Tree.parts(args.entry)
        with closing(survey.Tree(args.root or args.directory or '.')) as tree:
            os.fchdir(tree.fd)
            scope = Scope(tree, excluded)
            if args.entry and not scope.permits(args.entry):
                parser.error('selected entry excluded')
            result = scan(scope, args.entry, args.since, args.top_k)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True) if args.json else digest(result))


if __name__ == '__main__':
    main()
