#!/usr/bin/env python3
"""Trace source identifiers and governance links within an authorized root.

The default source scope covers top-level source files and conventional source
directories. --source replaces it. The entry, its named local routes, SSOT/
owners and local project skills form the default Markdown corpus. Additional
playbooks can be selected by --owner. Graph traversal never enlarges the corpus.
"""
import argparse
from collections import Counter, defaultdict, deque
from contextlib import closing
import json
import os
import re
import stat
import sys
from types import ModuleType


def sibling(name):
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), name)
    module = ModuleType(name)
    module.__file__ = path
    with open(path, 'rb') as stream:
        exec(compile(stream.read(), path, 'exec'), module.__dict__)
    return module


survey = sibling('ssot-survey.py')
links = sibling('ssot-backlinks.py')
SKIP = survey.EXCLUDE | {'.ssh', '.aws', '.gnupg'}
class Scope:
    def __init__(self, tree, excluded):
        self.tree = tree
        self.excluded = set(excluded)
        self.gaps = set()

    def permits(self, path):
        parts = path.split('/')
        if set(parts) & SKIP or any(p in ('', '.', '..') for p in parts):
            return False
        if any(a.startswith('.') and b == 'skills' and c.startswith('ssot-')
               for a, b, c in zip(parts, parts[1:], parts[2:])):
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

    def skills(self, root_names, base=''):
        for folder in root_names:
            if not folder.startswith('.'):
                continue
            full_folder = f'{base}/{folder}' if base else folder
            if not stat.S_ISDIR(self.mode(full_folder)):
                continue
            directory = full_folder + '/skills'
            for name in self.children(directory, optional=True):
                path = f'{directory}/{name}'
                if 'SKILL.md' in self.children(path):
                    yield path + '/SKILL.md'


def entry_path(scope, entry, names):
    if entry:
        return entry
    if 'CONTEXT.md' in names and 'README.md' not in scope.children('SSOT', optional=True):
        return 'CONTEXT.md'
    return 'SSOT/README.md'



LANG = {ext: lang for lang, extensions in {
    'python': 'py pyw', 'js': 'js jsx ts tsx mjs cjs mts cts',
    'go': 'go', 'rust': 'rs', 'shell': 'sh bash zsh',
}.items() for ext in extensions.split()}
SOURCE_DIRS = {'src', 'lib', 'app', 'pkg', 'cmd', 'internal', 'scripts', 'tools', 'tests', 'packages'}
MAX_FILES, MAX_BYTES, MAX_EDGES, MAX_ROWS = 2048, 16 << 20, 16384, 32768


def language(path):
    return LANG.get(path.rsplit('.', 1)[-1])


class Corpus(Scope):
    def permits(self, path):
        parts = path.split('/')
        return (not set(parts) & {'restricted', 'venv'}
                and not any(a == 'skills' and b.startswith('ssot-') for a, b in zip(parts, parts[1:]))
                and super().permits(path))

    def collect(self, selection, accept):
        files = set()
        pending = sorted(set(selection), reverse=True)
        visited = set()
        while pending:
            path = pending.pop()
            if path in visited or (path and not self.permits(path)):
                continue
            if len(visited) >= MAX_FILES * 4 or len(files) >= MAX_FILES:
                self.gaps.add('file budget exceeded')
                break
            visited.add(path)
            mode = self.mode(path) if path else stat.S_IFDIR
            if stat.S_ISDIR(mode):
                pending.extend((path + '/' if path else '') + name
                               for name in reversed(self.children(path)) if not name.startswith('.'))
            elif stat.S_ISLNK(mode):
                self.gaps.add(f'{path}: symlink skipped')
            elif accept(path):
                if stat.S_ISREG(mode):
                    files.add(path)
                else:
                    self.gaps.add(f'{path}: unavailable or special file')
        return files


COLD = re.compile(r'^ {0,3}#{2,6}\s+(?:(?:history|archive)\s*[(（]\s*cold\s*[)）]|'
                  r'(?:历史记录|历史归档)\s*[(（]\s*冷读\s*[)）])(?:\s*[:：—-].*)?\s*#*\s*$', re.I)
SETEXT_H2 = re.compile(r'^ {0,3}-+[ \t]*$')


def markdown_doc(path, text):
    """Return warm numbered lines and normalized local link evidence."""
    common = survey._COMMON
    fm = common.front_matter(text)
    tier = fm.get('ssot_tier', '').lower()
    if tier not in common.WARM_TIERS and (
            tier == 'cold'
            or set(path.lower().split('/')[:-1]) & {'archive', 'archives', 'history', 'decisions'}
            or re.search(r'(?:^|/|[-_])(?:archive|history|retired)\.md$', path, re.I)):
        return [], []
    visible = links.iter_visible_lines(text)
    sp = None
    if 'ssot:cold' in text.lower():
        # Reuse the search parser so literal examples never terminate a document.
        sp = search_parser()
        visible = sp.visible_with_markers(text, links)
    warm = []
    cold_by_heading = False
    cold_marker_depth = 0
    for n, line, br in visible:
        if sp is not None and line is sp.COLD_OPEN:
            if not cold_by_heading:
                cold_marker_depth += 1
            continue
        if sp is not None and line is sp.COLD_CLOSE:
            if not cold_by_heading and cold_marker_depth > 0:
                cold_marker_depth -= 1
            continue
        in_cold = cold_by_heading or cold_marker_depth > 0
        if not in_cold and COLD.match(line):
            cold_by_heading = True
            continue
        if (not in_cold and warm and SETEXT_H2.fullmatch(line)
                and warm[-1][0] == n - 1 and warm[-1][1].strip()
                and not warm[-1][1].lstrip().startswith(('|', '>', '-', '#', '*', '+'))):
            para = []
            while (warm and warm[-1][1].strip()
                   and not warm[-1][1].lstrip().startswith(('|', '>', '-', '#', '*', '+'))):
                if para and warm[-1][0] != para[-1][0] - 1:
                    break
                para.append(warm.pop())
            label = ' '.join(item[1].strip() for item in reversed(para))
            if common.COLD_HEAD_RE.fullmatch(label):
                cold_by_heading = True
                continue
            warm.extend(reversed(para))
        if not in_cold:
            warm.append((n, line, br))
    refs = {m[1].casefold(): m[2].strip('<>') for _, line, _ in warm
            if (m := links.REFDEF_RE.match(line))}
    edges = []
    ticks = 0
    for i, (n, line, br) in enumerate(warm):
        if '[' not in line and '`' not in line:
            if br:
                ticks = 0
            continue
        before = 0 if br else ticks
        dests, ticks = links.scan_inline_links(line, before, warm, i)
        if not before:
            bare = re.sub(r'(`+).*?\1', '', line)
            if not links.REFDEF_RE.match(bare):
                for label, alias in re.findall(r'(?<!!)\[([^\]]+)\](?:\[([^\]]*)\])?(?![\[(])', bare):
                    dest = refs.get((alias or label).casefold())
                    if dest:
                        dests.append(dest)
        for dest in dests:
            target, _ = links.resolve_local_target(path, dest)
            if target and target != path:
                edges.append((n, target))
    return warm, edges


def search_parser():
    global _search
    if _search is None:
        _search = sibling('ssot-search.py')
    return _search


_search = None


def python_rows(text, symbol):
    import ast
    tree = ast.parse(text)
    rows = []

    def visit(node, scope, aliases):
        nested = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        if nested:
            if node.name == symbol:
                rows.append((node.lineno, 'definition', '.'.join((*scope, symbol))))
            scope = (*scope, node.name)
            aliases = aliases.copy()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = node.args
                for arg in [*params.posonlyargs, *params.args, *params.kwonlyargs, params.vararg, params.kwarg]:
                    if arg is not None:
                        aliases.pop(arg.arg, None)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for name in node.names:
                bound = name.asname or name.name.split('.')[0]
                if symbol in name.name.split('.') or symbol == bound:
                    rows.append((name.lineno, 'import', f'{name.name} as {bound}'))
                    aliases[bound] = name.name
                else:
                    aliases.pop(bound, None)
            if isinstance(node, ast.ImportFrom) and symbol in (node.module or '').split('.'):
                rows.append((node.lineno, 'import', node.module))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id != symbol:
            aliases.pop(node.id, None)
        elif isinstance(node, ast.Name) and (node.id == symbol or node.id in aliases):
            desc = ('alias ' + node.id if node.id in aliases else
                    'scope ' + ('.'.join(scope) or '<module>'))
            rows.append((node.lineno, 'lexical_reference', desc))
        elif isinstance(node, ast.Attribute) and node.attr == symbol:
            rows.append((node.end_lineno, 'lexical_reference', 'attribute'))
        elif isinstance(node, ast.arg) and node.arg == symbol:
            rows.append((node.lineno, 'definition', '.'.join((*scope, symbol))))
        for child in ast.iter_child_nodes(node):
            visit(child, scope, aliases)

    visit(tree, (), {})
    return rows


# Strip whole multiline tokens before examining individual lines. Go raw strings,
# JS templates and Rust raw strings must not produce lexical references.
C_TOKENS = r'/\*[\s\S]*?(?:\*/|\Z)|//[^\n]*'
STRINGS = r'''"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*' '''.rstrip()
MASK = {
    'js': re.compile(C_TOKENS + r'|`(?:\\[\s\S]|[^`\\])*`|' + STRINGS),
    'go': re.compile(C_TOKENS + r'|`[^`]*`|' + STRINGS),
    'rust': re.compile(r'r(\#*)"[\s\S]*?"\1|' + C_TOKENS + '|' + STRINGS),
    'shell': re.compile(r'(?:^|(?<=\s))\#[^\n]*|' + STRINGS, re.M),
}
DEFS = {
    'js': r'\b(?:function\s*\*?|class|interface|type|enum|const|let|var)\s+',
    'go': r'\b(?:func\s*(?:\([^()]*\)\s*)?|type\s+|var\s+|const\s+)',
    'rust': r'\b(?:fn|struct|enum|trait|mod|type|const|static)\s+',
    'shell': r'(?:^\s*function\s+|^\s*(?=[\w]+\s*\(\)))',
}
IMPORT = {'go': r'^\s*import\b', 'js': r'^\s*(?:import|export\s*\{)',
          'rust': r'^\s*(?:pub\s+)?use\b', 'shell': r'^\s*(?:source|\.)\s+'}


def other_rows(text, symbol, lang):
    clean = MASK[lang].sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), text)
    word = r'(?<!\w)' + re.escape(symbol) + r'(?!\w)'
    definition = re.compile(DEFS[lang] + word)
    token = re.compile(word)
    for n, (line, raw) in enumerate(zip(clean.splitlines(), text.splitlines()), 1):
        if definition.search(line):
            yield n, 'definition', lang + ' declaration'
        elif re.match(IMPORT[lang], line):
            if token.search(line):
                yield n, 'import', lang + ' import'
            elif lang == 'go' and re.match(r'^\s*import\s+"(?:[^"\n]*/)?' + re.escape(symbol) + r'"', raw):
                yield n, 'import', 'Go package path'
        elif token.search(line):
            yield n, 'lexical_reference', lang + ' identifier'


def invariant_cells(line, query):
    cells = re.split(r'(?<!\\)\|', line.strip().strip('|'))
    if len(cells) == 6 and cells[0].strip(' `*') == query:
        return cells
    return None


def analyze(scope, args, kind, query):
    names = scope.children()
    entry = entry_path(scope, args.entry, names)
    docs = {entry, *args.owner}
    if entry.startswith('SSOT/') and 'SSOT' in names:
        docs.update(scope.collect(['SSOT'], lambda path: path.lower().endswith('.md')))
    skills = set(args.skill if args.skill else scope.skills(names))
    docs.update(skills)
    sources = args.source
    if not sources:
        sources = [p for p in names if not p.startswith('.') and (p in SOURCE_DIRS or language(p))]
    sources = scope.collect(sources, language)
    contents = {}
    byte_count = 0

    def read(path):
        nonlocal byte_count
        if path in contents:
            return contents[path]
        if not scope.permits(path):
            return None
        if len(contents) >= MAX_FILES or byte_count >= MAX_BYTES:
            scope.gaps.add('file or byte budget exceeded')
            return None
        text = scope.read(path)
        if text is not None:
            byte_count += len(text.encode())
            if byte_count > MAX_BYTES:
                scope.gaps.add('byte budget exceeded')
                text = None
        contents[path] = text
        return text

    entry_text = read(entry)
    parsed = {}
    layer_entries = []
    if entry_text is not None:
        layer_entries.append(entry)
    if getattr(args, 'all_layers', False):
        layers = sibling('ssot-layers.py')
        topo_errors = []
        topo = layers.build_topology(scope.tree.fd, list(scope.excluded), topo_errors)
        for err in topo_errors:
            scope.gaps.add(err)
        for sp_entry, sp in topo['spaces'].items():
            if sp_entry not in layer_entries and scope.permits(sp_entry):
                layer_entries.append(sp_entry)
                docs.add(sp_entry)
            if not args.skill and sp['scope_dir'] != '.':
                sub_names = scope.children(sp['scope_dir'], optional=True)
                sub_skills = set(scope.skills(sub_names, base=sp['scope_dir']))
                skills.update(sub_skills)
                docs.update(sub_skills)
    seen_entries = set()
    entry_queue = list(layer_entries)
    while entry_queue:
        cur_entry = entry_queue.pop(0)
        if cur_entry in seen_entries:
            continue
        seen_entries.add(cur_entry)
        cur_text = read(cur_entry)
        if cur_text is None:
            continue
        parsed[cur_entry] = markdown_doc(cur_entry, cur_text)
        cur_dir = os.path.dirname(cur_entry)
        if os.path.basename(cur_entry) == 'README.md' and os.path.basename(cur_dir) == 'SSOT':
            docs.update(scope.collect([cur_dir], lambda path: path.lower().endswith('.md')))
            sub_scope = os.path.dirname(cur_dir)
            if sub_scope and not args.skill:
                sub_skills = set(scope.skills(scope.children(sub_scope, optional=True), base=sub_scope))
                skills.update(sub_skills)
                docs.update(sub_skills)
        for _, target in parsed[cur_entry][1]:
            if target.lower().endswith('.md') and not any(p.startswith('.') for p in target.split('/')):
                docs.add(target)
                if target not in seen_entries and (target.endswith('/SSOT/README.md') or os.path.basename(target) == 'CONTEXT.md'):
                    t_text = read(target)
                    if t_text and survey.meta(t_text, 'ssot_format') in ('4', '5'):
                        entry_queue.append(target)

    rows = {}
    def add(path, line, typ, matched, via, resolution):
        key = (path, line, typ, matched, resolution)
        depth = len(via) - 1
        if key in rows and rows[key]['depth'] <= depth:
            return
        if len(rows) >= MAX_ROWS:
            scope.gaps.add('result budget exceeded')
            return
        rows[key] = dict(path=path, line=line, kind=typ, matched=matched,
                         depth=depth, via=via, resolution=resolution)

    seeds = set()
    if kind == 'path':
        if scope.permits(query):
            seeds.add(query)
    if kind == 'path' and query in sources:
        if read(query) is not None:
            add(query, 1, 'source', query, [query], 'selected source file')
    elif kind == 'symbol':
        for path in sorted(sources):
            text = read(path)
            if text is None:
                continue
            try:
                hits = (python_rows(text, query) if language(path) == 'python'
                        else other_rows(text, query, language(path)))
                for n, typ, res in hits:
                    add(path, n, typ, query, [path], res)
                    seeds.add(path)
            except (SyntaxError, RecursionError, ValueError) as exc:
                scope.gaps.add(f'{path}:{getattr(exc, "lineno", 0)}: source parse failed')

    graph = defaultdict(list)
    edges = set()
    pattern = re.compile((r'(?<![\w./-])' if kind == 'path' else r'(?<![\w-])')
                         + re.escape(query) + (r'(?![\w./-])' if kind == 'path' else r'(?![\w-])'))
    for path in sorted(docs):
        text = read(path)
        if text is None:
            continue
        warm, outgoing = parsed[path] if path in parsed else markdown_doc(path, text)
        for n, target in outgoing:
            if not scope.permits(target) or (target not in docs and target not in sources
                                             and (kind != 'path' or target != query)):
                continue
            if (path, target) in edges:
                continue
            if len(edges) >= MAX_EDGES:
                scope.gaps.add('edge budget exceeded')
                break
            edges.add((path, target))
            graph[path].append((target, n, 'owner_link', path))
            graph[target].append((path, n, 'backlink', path))
        if kind == 'invariant' and query in text:
            # Retired rows are discoverable only by their exact identifier.
            for n, line, _ in links.iter_visible_lines(text):
                cells = invariant_cells(line, query)
                if cells and cells[4].strip(' `*').lower() == 'retired':
                    add(path, n, 'invariant_row', query, [path], 'retired')
                    seeds.add(path)
        for n, line, _ in warm:
            if kind == 'path' and any(target == query and number == n for number, target in outgoing):
                continue
            if not pattern.search(line) or (kind == 'path' and not scope.permits(query)):
                continue
            typ = 'hidden_skill' if path in skills else 'mention'
            if kind == 'invariant':
                cells = invariant_cells(line, query)
                if cells:
                    if cells[4].strip(' `*').lower() == 'retired':
                        continue
                    typ = 'invariant_row'
            add(path, n, typ, query, [path], 'exact')
            seeds.add(path)

    queue = deque((path, [path]) for path in sorted(seeds))
    seen = set(seeds)
    while queue:
        path, via = queue.popleft()
        if len(via) > args.hops:
            continue
        for target, line, typ, evidence in sorted(graph[path]):
            if target in seen:
                continue
            seen.add(target)
            chain = [*via, target]
            add(target, line if evidence == target else 1, typ, path, chain, f'{evidence}:{line}')
            queue.append((target, chain))

    ordered = sorted(rows.values(), key=lambda r: (r['depth'], r['kind'], r['path'], r['line'],
                                                   r['resolution'], r['matched']))
    if len(ordered) > args.limit:
        scope.gaps.add('output limit exceeded')
    return dict(schema=1, query={kind: query}, counts=dict(Counter(r['kind'] for r in ordered),
                total=len(ordered)), truncated=len(ordered) > args.limit or any('budget' in g for g in scope.gaps),
                results=ordered[:args.limit], gaps=sorted(scope.gaps))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for key in ('path', 'symbol', 'invariant'):
        mode.add_argument('--' + key)
    parser.add_argument('--root', default='.')
    parser.add_argument('--entry')
    for name in ('source', 'owner', 'skill', 'exclude'):
        parser.add_argument('--' + name, action='append', default=[])
    parser.add_argument('--hops', type=int, choices=(0, 1, 2), default=2)
    parser.add_argument('--all-layers', action='store_true', help='include all discovered nested SSOT spaces and their local skills')
    parser.add_argument('--limit', type=int, default=100)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    kind, query = next((k, getattr(args, k)) for k in ('path', 'symbol', 'invariant') if getattr(args, k) is not None)
    try:
        if args.limit < 1 or not query or (kind == 'symbol' and not query.isidentifier()):
            raise ValueError('expected a positive limit and a valid query')
        for path in [*args.owner, *args.skill, *args.exclude, *(p for p in args.source if p != '.'),
                     *([args.entry] if args.entry else []), *([query] if kind == 'path' else [])]:
            survey.Tree.parts(path)
        args.source = ['' if p == '.' else p for p in args.source]
        with closing(survey.Tree.from_scan_root(args.root)) as tree:
            scope = Corpus(tree, args.exclude)
            result = analyze(scope, args, kind, query)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        for r in result['results']:
            print(links.sanitize_terminal(f"{r['path']}:{r['line']} {r['kind']} ({r['resolution']})"
                                          + ' via ' + ' -> '.join(r['via'])))
        for gap in result['gaps']:
            print(links.sanitize_terminal(gap), file=sys.stderr)
        if not result['results']:
            print('No matches in the scanned scope.')
    return 3 if result['gaps'] else 0


if __name__ == '__main__':
    sys.exit(main())
