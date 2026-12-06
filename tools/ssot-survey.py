#!/usr/bin/env python3
"""Read-only, bounded repository inventory. No model calls or third-party imports.

Exit 3 means the report discloses incomplete coverage. Output files are restricted
 to .ssot-work/ (scratch, never an SSOT owner); no ignore/config files are edited.
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

LIMIT = 4 * 1024 * 1024
EXCLUDE = {'.git', 'node_modules', '.venv', 'dist', 'build', '.ssot-work', '__pycache__'}
MANAGED = {'ssot-preflight', 'ssot-bootstrap', 'ssot-closeout', 'ssot-doctor', 'ssot-audit', 'ssot-skill'}


class Tree:
    """Every component is opened relative to a pinned directory, never a symlink."""
    def __init__(self, root):
        absolute = os.path.abspath(root)
        self.fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            for part in absolute.split('/')[1:]:
                if not part:
                    continue
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.fd)
                os.close(self.fd)
                self.fd = nxt
        except BaseException:
            os.close(self.fd)
            raise
        self.gaps = []

    @classmethod
    def from_scan_root(cls, root):
        """Allow aliases above an explicit scan root. Pin the root and its contents no-follow."""
        parent, name = os.path.split(os.path.abspath(root))
        return cls(os.path.join(os.path.realpath(parent, strict=True), name))

    def close(self):
        os.close(self.fd)

    @staticmethod
    def parts(path):
        parts = path.split('/')
        if not path or any(p in ('', '.', '..') for p in parts) or path.startswith('/'):
            raise ValueError('path must be relative and contain no dot components')
        return parts

    def parent(self, path, create=False):
        parts = self.parts(path)
        fd = os.dup(self.fd)
        try:
            for part in parts[:-1]:
                if create:
                    try:
                        os.mkdir(part, dir_fd=fd)
                    except FileExistsError:
                        pass
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                os.close(fd)
                fd = nxt
            return fd, parts[-1]
        except BaseException:
            os.close(fd)
            raise

    def read(self, path):
        fd, name = self.parent(path)
        try:
            f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            try:
                info = os.fstat(f)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('not a regular file')
                if info.st_size > LIMIT:
                    raise ValueError('oversized (>4 MiB)')
                with os.fdopen(os.dup(f), 'rb') as stream:
                    data = stream.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise ValueError('oversized (>4 MiB)')
                return data.decode('utf-8')
            finally:
                os.close(f)
        finally:
            os.close(fd)

    def files(self):
        found = {}

        def visit(fd, prefix):
            try:
                names = sorted(os.listdir(fd))
            except OSError:
                self.gaps.append({'path': prefix or '.', 'reason': 'unreadable directory'})
                return
            for name in names:
                if name in EXCLUDE:
                    continue
                path = prefix + name
                try:
                    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    if stat.S_ISLNK(info.st_mode):
                        self.gaps.append({'path': path, 'reason': 'symlink skipped'})
                    elif stat.S_ISDIR(info.st_mode):
                        sub = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                        try:
                            visit(sub, path + '/')
                        finally:
                            os.close(sub)
                    elif not stat.S_ISREG(info.st_mode):
                        self.gaps.append({'path': path, 'reason': 'special file skipped'})
                    elif info.st_size > LIMIT:
                        self.gaps.append({'path': path, 'reason': 'oversized (>4 MiB)'})
                    else:
                        found[path] = info.st_size
                except OSError:
                    self.gaps.append({'path': path, 'reason': 'unreadable entry'})
        visit(self.fd, '')
        return dict(sorted(found.items()))

    def write_scratch(self, path, data):
        if self.parts(path)[0] != '.ssot-work' or len(self.parts(path)) < 2:
            raise ValueError('--out must be inside .ssot-work/')
        fd, name = self.parent(path, create=True)
        temp = None
        try:
            # Never replace an existing report (or a symlink) without explicit authority.
            f = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=fd)
            temp = name
            with os.fdopen(f, 'wb') as stream:
                stream.write(data.encode('utf-8'))
                stream.flush()
                os.fsync(stream.fileno())
            temp = None
        finally:
            if temp is not None:
                os.unlink(temp, dir_fd=fd)
            os.close(fd)


def visible(text):
    """Line-number preserving fence/frontmatter/comment filter."""
    lines = text.splitlines(keepends=True)
    front = bool(lines and lines[0].lstrip('\ufeff').strip() == '---')
    fence = None
    comment = False
    for i, raw in enumerate(lines):
        if front:
            if i and raw.strip() == '---':
                front = False
            continue
        line = raw
        if comment:
            if '-->' not in line:
                continue
            line = line.split('-->', 1)[1]
            comment = False
        if '<!--' in line:
            if '-->' in line.split('<!--', 1)[1]:
                line = re.sub(r'<!--.*?-->', '', line)
            else:
                line = line.split('<!--', 1)[0]
                comment = True
        m = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if m:
            ticks = m[1]
            if fence is None:
                fence = ticks
            elif ticks[0] == fence[0] and len(ticks) >= len(fence):
                fence = None
            continue
        if fence or line.startswith(('    ', '\t', '>')):
            continue
        yield i + 1, line.rstrip('\r\n')


def headings(text):
    lines = text.splitlines(keepends=True)
    found = []
    previous = None
    for number, line in visible(text):
        m = re.match(r'^ {0,3}(#{1,6})\s+(.+?)(?:\s+#+)?\s*$', line)
        level, title, start = (len(m[1]), m[2], number) if m else (0, '', number)
        if not m and previous and previous[0] == number - 1 and re.fullmatch(r' {0,3}(=+|-+)\s*', line):
            level, title, start = (1 if line.strip()[0] == '=' else 2), previous[1], previous[0]
        if level:
            found.append({'level': level, 'line': start, 'title': title})
        previous = (number, line) if line.strip() else None
    result = []
    for i, h in enumerate(found):
        end = next((x['line'] - 1 for x in found[i+1:] if x['level'] <= h['level']), len(lines))
        if h['level'] <= 3:
            result.append(dict(h, end_line=end, chars=len(''.join(lines[h['line']-1:end]))))
    return result


def meta(text, key):
    if not text.lstrip('\ufeff').startswith('---\n') and not text.lstrip('\ufeff').startswith('---\r\n'):
        return None
    front = re.split(r'^---\s*$', text.lstrip('\ufeff'), flags=re.M)
    m = re.search(r'^' + re.escape(key) + r':\s*([^\r\n]+)', front[1] if len(front) > 2 else '', re.M)
    return m[1].strip().strip('\'"') if m else None


def commands(path, text):
    out = []
    def add(name, command):
        if command.strip():
            out.append({'source_file': path, 'name': name, 'command': command.strip()})
    name = path.rsplit('/', 1)[-1]
    if name == 'package.json':
        for key, val in sorted(json.loads(text).get('scripts', {}).items()):
            if isinstance(val, str):
                add(key, val)
    elif path.startswith('.github/workflows/') and name.endswith(('.yml', '.yaml')):
        lines = text.splitlines()
        step = 'run'
        for i, line in enumerate(lines):
            nm = re.match(r'\s*-?\s*name:\s*(.+)', line)
            if nm:
                step = nm[1].strip('\'"')
            m = re.match(r'^(\s*)(?:-\s*)?run:\s*(.*)', line)
            if not m:
                continue
            val = m[2]
            if val in ('|', '>', '|-', '>-', '|+', '>+'):
                block = []
                for following in lines[i+1:]:
                    if following.strip() and len(following) - len(following.lstrip()) <= len(m[1]):
                        break
                    block.append(following)
                val = '\n'.join(x.strip() for x in block).strip()
            add(step, val.strip('\'"'))
    elif name in ('Makefile', 'justfile'):
        target, block = None, []
        for line in text.splitlines() + ['END:']:
            m = re.match(r'^([\w.-]+)(?:\s+[^:]*)?:(?![=])', line)
            if m:
                if target and block:
                    add(target, '\n'.join(block))
                target, block = m[1], []
            elif target and line.startswith(('\t', '    ')):
                block.append(line.strip().lstrip('@'))
    else:
        # No TOML/YAML dependency: preserve explicit command assignments and
        # report standard build-system entry points instead of executing config.
        section = ''
        pending_command = None
        for line in text.splitlines():
            if line.startswith('['):
                section = line.strip()
                pending_command = None
            if pending_command is not None and line.startswith((' ', '\t')) and line.strip() and not line.lstrip().startswith(('#', ';')):
                out[pending_command]['command'] += ('\n' if out[pending_command]['command'] else '') + line.strip()
                continue
            if line.strip() and not line.lstrip().startswith(('#', ';')):
                pending_command = None
            m = re.match(r'\s*(commands?|test|build|lint|check|script)\s*=\s*(.*)', line)
            if m:
                command = m[2].strip('\'"')
                if name == 'tox.ini' and m[1] == 'commands':
                    out.append({'source_file': path, 'name': section + '.commands', 'command': command})
                    pending_command = len(out) - 1
                else:
                    add(section + '.' + m[1], command)
            elif name == 'pyproject.toml' and section in ('[project.scripts]', '[tool.poetry.scripts]', '[tool.poe.tasks]'):
                assignment = re.match(r'\s*([\w.-]+)\s*=\s*[\'"](.+?)[\'"]\s*$', line)
                if assignment:
                    add(section + '.' + assignment[1], assignment[2])
        defaults = {'Cargo.toml': ('cargo test', 'cargo build', 'cargo clippy'), 'go.mod': ('go test ./...', 'go build ./...', 'go vet ./...')}
        for cmd in defaults.get(name, ()):
            add(cmd.split()[1], cmd)
        if name == 'pyproject.toml':
            for marker, cmd in (('[tool.pytest', 'pytest'), ('[tool.ruff', 'ruff check .'), ('[tool.mypy', 'mypy .'), ('[build-system]', 'python -m build')):
                if marker in text:
                    add(cmd, cmd)
    return [item for item in out if item['command']]


def git(root, *args):
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0', GIT_PAGER='cat')
    # Ignore caller-injected config overrides as well as the host's global config.
    for key in list(env):
        if key.startswith(('GIT_CONFIG_KEY_', 'GIT_CONFIG_VALUE_')) or key in ('GIT_CONFIG_COUNT', 'GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR'):
            env.pop(key, None)
    return subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null', '-c', 'log.showSignature=false', '-C', str(root), *args], env=env, capture_output=True, timeout=10, check=False)


def survey(root, max_commits):
    tree = Tree(root)
    try:
        files = tree.files()
        cache = {}
        def read(path):
            if path not in cache:
                try:
                    cache[path] = tree.read(path)
                except (OSError, ValueError, UnicodeError):
                    tree.gaps.append({'path': path, 'reason': 'unreadable UTF-8 file'})
                    cache[path] = ''
            return cache[path]
        docs, skills, instructions, cmds, guards = [], [], [], [], []
        config_names = {'Makefile', 'package.json', 'pyproject.toml', 'justfile', 'Cargo.toml', 'go.mod', 'tox.ini'}
        for path, size in files.items():
            base = path.rsplit('/', 1)[-1]
            if base.lower().endswith('.md'):
                text = read(path)
                docs.append({'path': path, 'bytes': size, 'chars': len(text), 'lines': len(text.splitlines()), 'headings': headings(text), 'is_cold': bool(re.search(r'(?:^|/)(?:decisions|archive|history)/|-(?:history|archive)\.md$', path, re.I) or meta(text, 'ssot_tier') == 'cold'), 'has_managed_block': 'SSOT-CONTEXT:BEGIN' in text})
                if re.fullmatch(r'(?:.+/)?\.[^/]+/skills/[^/]+/SKILL\.md', path):
                    nm = path.split('/')[-2]
                    skills.append({'path': path, 'name': meta(text, 'name') or nm, 'description': meta(text, 'description') or '', 'bytes': size, 'classification': 'managed_ssot' if nm in MANAGED else 'repo_local_project_skill'})
            if base in ('AGENTS.md', 'AGENTS.override.md', 'CLAUDE.md'):
                instructions.append({'path': path, 'bytes': len(read(path).encode('utf-8'))})
            if base in config_names or path.startswith('.github/workflows/') and base.endswith(('.yml', '.yaml')):
                try:
                    cmds.extend(commands(path, read(path)))
                except (ValueError, TypeError, AttributeError):
                    tree.gaps.append({'path': path, 'reason': 'invalid command configuration'})
            if (path.startswith(('tests/', 'test/')) or base.startswith('test_') or '.test.' in base) and ('.' not in base or base.rsplit('.', 1)[-1] in {'py', 'sh', 'js', 'mjs', 'cjs', 'ts', 'tsx', 'jsx', 'go', 'rs', 'c', 'h', 'cpp', 'java', 'rb'}):
                for n, line in enumerate(read(path).splitlines(), 1):
                    if re.search(r'guard|invariant|regression|must.not|never|prevent', line, re.I):
                        guards.append({'path': path, 'line': n})
        chains = []
        dirs = {'.'} | {p.rsplit('/', 1)[0] for p in files if '/' in p}
        for directory in sorted(dirs):
            def applies(item):
                parent = item['path'].rsplit('/', 1)[0] if '/' in item['path'] else '.'
                return parent == '.' or directory == parent or directory.startswith(parent + '/')
            selected = [i for i in instructions if applies(i)]
            total = sum(i['bytes'] for i in selected)
            chains.append({'directory': directory, 'files': [i['path'] for i in selected], 'total_bytes': total, 'exceeds_limit': total > 32768})
        is_git, head, candidates = False, None, {}
        try:
            # Do not let Git follow a symlinked metadata entry.
            git_stat = os.stat('.git', dir_fd=tree.fd, follow_symlinks=False)
            if stat.S_ISLNK(git_stat.st_mode):
                tree.gaps.append({'path': '.git', 'reason': 'symlink skipped'})
            else:
                result = git(root, 'rev-parse', '--show-prefix')
                is_git = result.returncode == 0 and not result.stdout.strip()
                if is_git:
                    h = git(root, 'rev-parse', '--verify', 'HEAD')
                    head = h.stdout.decode().strip() if h.returncode == 0 else None
                    if head and max_commits:
                        log = git(root, 'log', '--no-merges', '-n', str(max_commits), '--format=%x00%H%x00%ad%x00%s%x00%b%x00', '--date=short', '--name-only')
                        if log.returncode:
                            tree.gaps.append({'path': '.git', 'reason': 'history unavailable'})
                        else:
                            parts = log.stdout.decode('utf-8', 'replace').split('\x00')
                            for i in range(1, len(parts) - 4, 5):
                                sha, date, subject, body, names = parts[i:i+5]
                                if not re.search(r'fix|revert|prevent|guard|never|must not|compat|regression|security|invariant', subject + '\n' + body, re.I):
                                    continue
                                touched = sorted(x for x in names.strip().splitlines() if x)
                                record = {'sha': sha[:10], 'date': date, 'subject': subject, 'kind': 'revert' if re.search('revert', subject, re.I) else 'fix' if re.search('fix', subject, re.I) else 'guard', 'files': touched[:10]}
                                for group in sorted({p.split('/')[0] if '/' in p else '(root)' for p in touched}):
                                    candidates.setdefault(group, []).append(record)
        except FileNotFoundError:
            pass
        except (OSError, subprocess.TimeoutExpired):
            tree.gaps.append({'path': '.git', 'reason': 'git unavailable'})
        existing = [p for p in ('SSOT/README.md', 'CONTEXT.md') if p in files]
        spaces = []
        for doc in docs:
            p = doc['path']
            if doc['is_cold'] or '/invariants/' in f'/{p}':
                continue
            txt = read(p)
            fmt = meta(txt, 'ssot_format')
            if fmt in ('2', '3', '4', '5') and meta(txt, 'ssot_register') != 'shard':
                parts = p.split('/')
                scope_dir = ('/'.join(parts[:-2]) or '.') if len(parts) >= 2 and parts[-1].lower() == 'readme.md' and parts[-2] == 'SSOT' else (p.rsplit('/', 1)[0] if '/' in p else '.')
                spaces.append({'entry': p, 'scope_dir': scope_dir, 'ssot_format': fmt, 'parent': meta(txt, 'parent')})
        data = {'schema_version': 1, 'repo_root_name': Path(os.path.abspath(root)).name, 'is_git_repo': is_git, 'head_sha': head, 'existing_ssot': {'exists': bool(existing or spaces), 'paths': existing, 'ssot_format': next((meta(read(p), 'ssot_format') for p in existing if meta(read(p), 'ssot_format')), spaces[0]['ssot_format'] if spaces else None), 'spaces': spaces}, 'documents': docs, 'ci_and_commands': sorted(cmds, key=lambda c: (c['source_file'], c['name'], c['command'])), 'hidden_skills': skills, 'codex_instruction_chain': {'project_doc_max_bytes': 32768, 'instructions': instructions, 'chains': chains, 'any_exceeds_limit': any(c['exceeds_limit'] for c in chains), 'note': 'Conservative combined AGENTS/override/CLAUDE inventory; agent-specific precedence may select fewer files.'}, 'protection_candidates': {'by_module': dict(sorted(candidates.items())), 'test_guards': guards}, 'skipped_or_unreadable': sorted(tree.gaps, key=lambda g: (g['path'], g['reason']))}
        return data
    finally:
        tree.close()


def digest(data):
    return '# Repository survey\n\n' + f"Repository: {data['repo_root_name']}\n\n" + '\n'.join(f"- {d['path']}: {d['bytes']} bytes, {len(d['headings'])} headings" for d in data['documents']) + f"\n\nCoverage gaps: {len(data['skipped_or_unreadable'])}\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', default='.')
    parser.add_argument('--out')
    parser.add_argument('--markdown', action='store_true')
    parser.add_argument('--max-commits', type=int, default=200)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    if args.max_commits < 0:
        parser.error('--max-commits must be nonnegative')
    try:
        if args.out:
            parts = Tree.parts(args.out)
            if parts[0] != '.ssot-work' or len(parts) < 2:
                raise ValueError('--out must be inside .ssot-work/')
        try:
            root_check = Tree(args.root)
        except OSError:
            print(json.dumps({'error': 'invalid root: requires an accessible directory without symlink components'}))
            return 2
        else:
            root_check.close()
        data = survey(args.root, args.max_commits)
        output = json.dumps(data, sort_keys=True, ensure_ascii=True, indent=2) + '\n'
        if args.out:
            tree = Tree(args.root)
            try:
                tree.write_scratch(args.out, output)
            finally:
                tree.close()
        print(digest(data) if args.markdown and not args.json else output, end='')
        return 3 if data['skipped_or_unreadable'] else 0
    except ValueError as exc:
        print(json.dumps({'error': str(exc)}))
        return 2
    except OSError:
        print(json.dumps({'error': 'cannot safely open root or output (existing outputs are protected)'}))
        return 3


if __name__ == '__main__':
    sys.exit(main())
