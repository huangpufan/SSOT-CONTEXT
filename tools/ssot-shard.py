#!/usr/bin/env python3
"""Lossless SSOT register sharding and conservative compaction verification.

Uses the sibling survey tool's confined, bounded I/O. No dependencies or models.
Apply is a rollback-capable batch of atomic per-file replacements; interruption
between renames is not a multi-file transaction. Run with exclusive write access.
Unsupported/ambiguous tables and unresolved reference links fail closed.
"""
import argparse
from collections import Counter, defaultdict
import importlib.util
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit
import uuid

_SPEC = importlib.util.spec_from_file_location('ssot_survey', Path(__file__).with_name('ssot-survey.py'))
_SURVEY = importlib.util.module_from_spec(_SPEC)
# Source execution avoids importlib's bytecode writes during a dry run.
exec(compile(_SPEC.loader.get_source('ssot_survey'), str(Path(__file__).with_name('ssot-survey.py')), 'exec'), _SURVEY.__dict__)
Tree, visible, meta = _SURVEY.Tree, _SURVEY.visible, _SURVEY.meta
HEADER = '| ID | Kind | Rule | Explained in | Status | Source |\n|---|---|---|---|---|---|\n'
ID = re.compile(r'^[A-Za-z][A-Za-z0-9_]*-\d[\w.-]*$')
SCHEME = re.compile(r'^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//|/)')
MARKER = re.compile(r'\b(?:temporary|through|until|exception|except|PENDING|PROPOSED)\b|临时|截至|例外|保留|待定|未批准', re.I)


def cells(line):
    """Split table cells outside escaped pipes and exact-run code spans."""
    line = line.strip()
    if not line.startswith('|'):
        return None
    out, current, ticks, i = [], [], 0, 1
    while i < len(line):
        c = line[i]
        if c == '\\' and i + 1 < len(line):
            current.append(line[i:i+2])
            i += 2
            continue
        if c == '`':
            j = i
            while j < len(line) and line[j] == '`':
                j += 1
            n = j - i
            ticks = 0 if ticks == n else n if not ticks else ticks
            current.append(line[i:j])
            i = j
            continue
        if c == '|' and not ticks:
            out.append(''.join(current).strip())
            current = []
        else:
            current.append(c)
        i += 1
    if current or not line.endswith('|'):
        out.append(''.join(current).strip())
    return out


def inline_links(text):
    """Yield destination spans; balanced parens, angle destinations, code excluded."""
    i = 0
    while i < len(text):
        if text[i] == '\\':
            i += 2
            continue
        if text[i] == '`':
            j = i
            while j < len(text) and text[j] == '`':
                j += 1
            close = re.search(r'(?<!`)`{' + str(j-i) + r'}(?!`)', text[j:])
            i = j + close.end() if close else j
            continue
        if text.startswith('](', i):
            start = i + 2
            while start < len(text) and text[start].isspace():
                start += 1
            if start < len(text) and text[start] == '<':
                end = text.find('>', start + 1)
                if end >= 0:
                    yield start + 1, end, text[start+1:end]
                    i = end + 1
                    continue
            depth, end = 0, start
            while end < len(text):
                c = text[end]
                if c == '\\':
                    end += 2
                    continue
                if c == '(':
                    depth += 1
                elif c == ')':
                    if not depth:
                        break
                    depth -= 1
                elif c.isspace() and not depth:
                    break
                end += 1
            if end > start:
                yield start, end, text[start:end]
            i = end + 1
        else:
            i += 1


def document_links(text):
    """Actual inline links and reference definitions, excluding code/examples.

    A comment-bearing line is conservatively left untouched rather than risking
    an offset into its hidden content. Multi-line destinations are unsupported.
    """
    raw = text.splitlines(keepends=True)
    offsets, offset = [], 0
    for line in raw:
        offsets.append(offset)
        offset += len(line)
    for number, line in visible(text):
        original = raw[number-1].rstrip('\r\n')
        if original != line:
            continue
        base = offsets[number-1]
        for start, end, dest in inline_links(line):
            yield base + start, base + end, dest
        definition = re.match(r'^ {0,3}\[(?!\^)[^\]]+\]:\s*(?:<([^>]+)>|(\S+))', line)
        if definition:
            group = 1 if definition[1] is not None else 2
            yield base + definition.start(group), base + definition.end(group), definition[group]


def local_target(source, dest, allow_escape=False):
    if SCHEME.match(dest):
        return None
    parsed = urlsplit(dest)
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), unquote(parsed.path))) if parsed.path else source
    if not allow_escape and (path == '..' or path.startswith('../')):
        raise ValueError('relative link escapes the selected repository/space')
    return path, parsed.query, unquote(parsed.fragment)


def transform_links(text, source, target=None, canonical=False):
    result = text
    for start, end, dest in reversed(list(inline_links(text))):
        resolved = local_target(source, dest, allow_escape=canonical)
        if resolved is None:
            continue
        path, query, fragment = resolved
        if canonical:
            replacement = path
        else:
            replacement = quote(posixpath.relpath(path, posixpath.dirname(target) or '.'), safe="/!$&'()*+,;=:@-._~")
        if query:
            replacement += '?' + query
        if fragment:
            replacement += '#' + (fragment if canonical else quote(fragment, safe="/!$&'()*+,;=:@-._~"))
        result = result[:start] + replacement + result[end:]
    return result


def references(text):
    return {m[1].casefold(): m[2].strip('<>') for _, line in visible(text) for m in [re.match(r'^\s*\[([^\]]+)\]:\s*(<[^>]+>|\S+)', line)] if m}


def expand_refs(text, refs):
    # Inline code must stay literal, including text resembling a reference link.
    chunks = re.split(r'(`+[^`]*`+)', text)
    for i in range(0, len(chunks), 2):
        def replace(m):
            label = (m[2] or m[1]).casefold()
            if label not in refs:
                raise ValueError('unresolved register reference link')
            return '[' + m[1] + '](' + refs[label] + ')'
        chunks[i] = re.sub(r'\[([^\]]+)\]\[([^\]]*)\]', replace, chunks[i])
        chunks[i] = re.sub(r'\[([^\]]+)\](?![\[(])', lambda m: '[' + m[1] + '](' + refs[m[1].casefold()] + ')' if m[1].casefold() in refs else m[0], chunks[i])
    return ''.join(chunks)


def parse(text, path):
    lines = text.splitlines(keepends=True)
    vis = list(visible(text))
    start, end, topic = None, len(lines), ''
    rows, table_lines, tables = [], set(), []
    refs = references(text)
    for n, line in vis:
        if re.match(r'^##\s+(?:Invariants|不变量)\s*#*\s*$', line, re.I):
            if start is not None:
                raise ValueError('multiple invariant sections are ambiguous')
            start = n
            continue
        if start is None:
            continue
        if re.match(r'^#{1,2}\s+', line):
            end = n - 1
            break
    if start is None:
        return {'rows': [], 'start': None, 'end': end, 'tables': [], 'lines': lines}
    section = [(n, s) for n, s in vis if start < n <= end]
    i = 0
    while i < len(section):
        n, line = section[i]
        if re.match(r'^###\s+', line):
            topic = re.sub(r'^###\s+', '', line).strip().rstrip('#').strip()
        c = cells(line)
        if c is None:
            i += 1
            continue
        if len(c) != 6 or c[0].strip('`* ').lower() != 'id':
            raise ValueError('expected a six-column invariant table')
        expected = ({'id'}, {'kind', '类型'}, {'rule', '规则'}, {'explained in', '解释位置'}, {'status', '状态'}, {'source', '来源'})
        if any(val.strip('`* ').lower() not in names for val, names in zip(c, expected)):
            raise ValueError('invalid invariant column order')
        if i + 1 >= len(section):
            raise ValueError('missing invariant separator')
        sn, separator = section[i+1]
        sep = cells(separator)
        if sn != n + 1 or not sep or len(sep) != 6 or not all(re.fullmatch(r':?-{3,}:?', x) for x in sep):
            raise ValueError('invalid invariant separator')
        indexes = [n-1, sn-1]
        i += 2
        while i < len(section):
            rn, raw = section[i]
            rc = cells(raw)
            if rc is None:
                break
            if len(rc) != 6 or not ID.fullmatch(rc[0].strip('`* ')):
                raise ValueError('invalid invariant row; expected six columns and a stable ID')
            status = rc[4].strip('`* ').lower()
            if status not in ('confirmed', 'candidate', 'retired'):
                raise ValueError('invalid invariant status')
            rc[0], rc[4] = rc[0].strip('`* '), status
            rows.append({'id': rc[0], 'cells': rc, 'path': path, 'line': rn-1, 'topic': topic, 'refs': refs})
            indexes.append(rn-1)
            i += 1
        table_lines.update(indexes)
        tables.append(indexes)
    return {'rows': rows, 'start': start, 'end': end, 'tables': tables, 'lines': lines}


def code_pipes(text, escape=False):
    """GFM table pipes in code render identically with/without the table escape."""
    result, i = [], 0
    while i < len(text):
        if text[i] == '\\':
            result.append(text[i:i+2])
            i += 2
            continue
        if text[i] != '`':
            result.append(text[i])
            i += 1
            continue
        j = i
        while j < len(text) and text[j] == '`':
            j += 1
        close = re.search(r'(?<!`)`{' + str(j-i) + r'}(?!`)', text[j:])
        if close is None:
            result.append(text[i:j])
            i = j
            continue
        end = j + close.end()
        part = text[i:end]
        part = part.replace('\\|', '|')
        if escape:
            part = part.replace('|', '\\|')
        result.append(part)
        i = end
    return ''.join(result)


def fingerprint(row, include_status=True):
    rc = [code_pipes(cell) for cell in row['cells']]
    for i in (3, 5):
        rc[i] = transform_links(expand_refs(rc[i], row['refs']), row['path'], canonical=True)
    return tuple(rc if include_status else rc[:4] + rc[5:])


def snapshot(texts):
    rows = {}
    warm, warm_bytes = [], 0
    for path, text in sorted(texts.items()):
        parsed = parse(text, path)
        for row in parsed['rows']:
            if row['id'] in rows:
                raise ValueError('duplicate invariant ID: ' + row['id'])
            rows[row['id']] = row
        if meta(text, 'ssot_tier') == 'cold' or re.search(r'(?:^|/)(?:archive|history|decisions)/|-(?:archive|history)\.md$', path, re.I):
            continue
        cutoff = re.search(r'(?m)^## (?:History \(cold\)|历史记录（冷读）).*|<!-- ssot:cold -->', text)
        active = text[:cutoff.start()] if cutoff else text
        warm_bytes += len(active.encode('utf-8'))
        # Retired register rows do not constitute active warm text.
        register_lines = {r['line']: r for r in parsed['rows']}
        retired_lines = {n for n, r in register_lines.items() if r['cells'][4] == 'retired'}
        for n, line in visible(active):
            protected = register_lines[n-1]['cells'][2] if n-1 in register_lines else line
            if n - 1 in retired_lines or not (MARKER.search(protected) or re.search(r'\b\d{4}-\d{2}-\d{2}\b', protected)):
                continue
            # Compare the complete protected clause, not just a marker's count.
            # Normalize link relocation and table borders, never its dates/prose.
            clause = re.sub(r'\s+', ' ', code_pipes(transform_links(expand_refs(line, references(text)), path, canonical=True))).strip()
            warm.append(clause)
    return rows, Counter(warm), warm_bytes


def compare(before, after, exact=False):
    old, markers, old_bytes = snapshot(before)
    new, new_markers, new_bytes = snapshot(after)
    missing, changed, retire_errors = [], [], []
    for ident, row in old.items():
        other = new.get(ident)
        if other is None:
            missing.append(ident)
            continue
        a, b = fingerprint(row), fingerprint(other)
        if a == b:
            continue
        retirement = row['cells'][4] != 'retired' and other['cells'][4] == 'retired'
        if retirement and not exact:
            cold = meta(after[other['path']], 'ssot_tier') == 'cold'
            dated = bool(re.search(r'\b\d{4}-\d{2}-\d{2}\b', other['cells'][5]))
            if cold and dated and a[0:3] == b[0:3] and a[3] == b[3] and list(inline_links(other['cells'][5])):
                continue
            retire_errors.append(ident)
        changed.append(ident)
    lost = sorted((markers - new_markers).elements())
    return {'warm_bytes_before': old_bytes, 'warm_bytes_after': new_bytes, 'reduction_pct': round((1 - new_bytes / old_bytes) * 100, 2) if old_bytes else 0.0, 'invariants_before': len(old), 'invariants_after': len(new), 'missing_ids': sorted(missing), 'mutated_confirmed_ids': sorted(changed), 'invalid_retirements': sorted(retire_errors), 'lost_active_markers': lost, 'passed': not (missing or changed or retire_errors or lost or exact and set(old) != set(new))}


def load_selection(tree, entry, files):
    """Load entry, all SSOT Markdown and directly routed Markdown owners."""
    texts = {entry: tree.read(entry)}
    prefix = posixpath.dirname(entry)
    for path in files:
        if path.endswith('.md') and (not prefix or path.startswith(prefix + '/')):
            texts[path] = tree.read(path)
    # Only one hop into explicitly routed owners; never crawl unrelated host data.
    for path, text in list(texts.items()):
        for _, _, dest in document_links(text):
            resolved = local_target(path, dest)
            if resolved and resolved[0].endswith('.md') and resolved[0] not in texts:
                if resolved[0] not in files:
                    raise ValueError('missing or unsafe routed Markdown owner')
                texts[resolved[0]] = tree.read(resolved[0])
    return texts


def slug(value):
    value = re.sub(r'[^\w-]+', '-', value.lower(), flags=re.U).strip('-_')
    return value or 'other'


def owner(row):
    links = list(inline_links(expand_refs(row['cells'][3], row['refs'])))
    if not links:
        raise ValueError('invariant requires an Explained in link')
    path = urlsplit(links[0][2]).path
    return slug(posixpath.splitext(posixpath.basename(path))[0])


def row_text(row, target, newline):
    rc = list(row['cells'])
    for i in (3, 5):
        rc[i] = transform_links(expand_refs(rc[i], row['refs']), row['path'], target)
    return '| ' + ' | '.join(code_pipes(cell, escape=True) for cell in rc) + ' |' + newline


def plan_shards(texts, entry, mode, minimum, cross):
    text = texts[entry]
    parsed = parse(text, entry)
    if parsed['start'] is None:
        raise ValueError('entry needs an explicit ## Invariants section')
    if meta(text, 'ssot_format') not in ('4', '5'):
        raise ValueError('entry must declare ssot_format: 4 or 5')
    language = meta(text, 'language')
    if not language or not re.fullmatch(r'[\w-]+', language):
        raise ValueError('entry needs a valid language')
    all_rows, _, _ = snapshot(texts)
    unknown = set(cross) - set(all_rows)
    if unknown:
        raise ValueError('unknown cross-cutting invariant ID')
    rows = parsed['rows']
    generic = bool(rows) and all(r['id'].split('-')[0].upper() == 'INV' for r in rows if r['cells'][4] != 'retired')
    groups = defaultdict(list)
    for row in rows:
        if row['cells'][4] == 'retired':
            key = 'retired'
        elif row['id'] in cross:
            continue
        elif mode == 'owner' or mode == 'prefix' and generic:
            key = owner(row)
        elif mode == 'topic' and row['topic']:
            key = slug(row['topic'])
        else:
            key = owner(row) if generic else slug(row['id'].split('-')[0])
        if key == 'retired' and row['cells'][4] != 'retired':
            key = 'active-retired'
        groups[key].append(row)
    groups = {k: v for k, v in sorted(groups.items()) if k == 'retired' or len(v) >= minimum}
    moved = {r['line'] for rs in groups.values() for r in rs}
    newline = '\r\n' if '\r\n' in text else '\n'
    updates, bullets, destinations = {}, [], {}
    base = posixpath.dirname(entry)
    for group, rs in groups.items():
        # Large groups are split without altering or truncating long rules.
        # This respects the checker read-size guidance without assuming short rows.
        chunks, chunk, size = [], [], 0
        for row in rs:
            cost = len(row_text(row, posixpath.join(base, 'invariants/x.md'), newline))
            if chunk and group != 'retired' and (len(chunk) >= 40 or size + cost > 14000):
                chunks.append(chunk)
                chunk, size = [], 0
            chunk.append(row)
            size += cost
        if chunk:
            chunks.append(chunk)
        for number, chunk in enumerate(chunks, 1):
            suffix = '-' + str(number) if len(chunks) > 1 else ''
            path = posixpath.join(base, 'invariants', group + suffix + '.md')
            body = ''.join(row_text(r, path, newline) for r in chunk)
            if path in texts:
                existing = parse(texts[path], path)
                if meta(texts[path], 'ssot_register') != 'shard' or existing['start'] is None:
                    raise ValueError('destination exists and is not a register shard')
                if (meta(texts[path], 'ssot_tier') == 'cold') != (group == 'retired'):
                    raise ValueError('destination tier conflicts with active/retired rows')
                insert = max((r['line'] + 1 for r in existing['rows']), default=existing['start'])
                if not existing['rows']:
                    raise ValueError('cannot append to an ambiguous empty existing shard')
                old_lines = existing['lines']
                updates[path] = ''.join(old_lines[:insert]) + body + ''.join(old_lines[insert:])
            else:
                front = '---' + newline + 'ssot_register: shard' + newline + 'language: ' + language + newline
                if group == 'retired':
                    front += 'ssot_tier: cold' + newline
                updates[path] = front + '---' + newline + newline + '# ' + group.replace('-', ' ').title() + ' invariants' + newline + newline + '## Invariants' + newline + newline + HEADER.replace('\n', newline) + body
            for row in chunk:
                destinations[row['id'].lower()] = path
            # Existing shard links remain verbatim; add only newly needed routes.
            linked = any(local_target(entry, d) and local_target(entry, d)[0] == path for _, _, d in document_links(text))
            if not linked:
                count = len(chunk) + len(parse(texts[path], path)['rows']) if path in texts else len(chunk)
                bullets.append('- [' + group.replace('-', ' ').title() + suffix + ' invariants](' + posixpath.relpath(path, base) + ') — ' + str(count) + (' retired rows (cold)' if group == 'retired' else ' active rows (' + group + ')') + newline)
    remove = set(moved)
    for indexes in parsed['tables']:
        if all(i in moved for i in indexes[2:]):
            remove.update(indexes[:2])
    lines = parsed['lines']
    updated = ''.join(line for i, line in enumerate(lines) if i not in remove)
    if bullets:
        updated_lines = updated.splitlines(keepends=True)
        at = parsed['start']
        updated_lines[at:at] = [newline, *bullets, newline]
        updated = ''.join(updated_lines)
    if updated != text:
        updates[entry] = updated
    reverse = []
    # Generic #invariants links remain valid on the entry. Only references to
    # moved, explicit ID anchors are redirected; preserve their anchor identity.
    for path, old in texts.items():
        current = updates.get(path, old)
        replacements = []
        for start, end, dest in document_links(current):
            resolved = local_target(path, dest)
            if resolved and resolved[0] == entry and resolved[2].lower() in destinations:
                target = destinations[resolved[2].lower()]
                replacement = posixpath.relpath(target, posixpath.dirname(path) or '.') + '#' + resolved[2]
                replacements.append((start, end, replacement))
                reverse.append({'source': path, 'target': target, 'anchor': resolved[2]})
        for start, end, replacement in reversed(replacements):
            current = current[:start] + replacement + current[end:]
        if current != old:
            updates[path] = current
    # Explicit IDs in tables are not portable Markdown anchors; retain any
    # preexisting explicit ID anchor at the new owner rather than inventing a
    # false claim that a table cell alone produces one.
    for ident, target in destinations.items():
        anchor = re.search(r'<a\s+(?:id|name)=[\'"]' + re.escape(ident) + r'[\'"]\s*>\s*</a>', text, re.I)
        if anchor and target in updates:
            updates[target] += newline + anchor[0] + newline
    after = dict(texts, **updates)
    proof = compare(texts, after, exact=True)
    # Explained in and Source destinations are included in fingerprints, so a
    # relocation is permitted but a changed attribution/owner is not.
    return updates, {'entry': entry, 'shards': sorted(p for p in updates if p.startswith('invariants/') or '/invariants/' in p), 'files_to_write': sorted(updates), 'entry_bytes_before': len(text.encode()), 'entry_bytes_after': len(after[entry].encode()), 'entry_reduction_pct': round((1-len(after[entry].encode())/len(text.encode()))*100, 2), 'reverse_links_updated': reverse, 'proof': proof}


def atomic_write(tree, path, text):
    fd, name = tree.parent(path, create=True)
    temp = '.ssot-shard-' + uuid.uuid4().hex
    try:
        mode = 0o644
        try:
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError('unsafe output target')
            mode = stat.S_IMODE(info.st_mode)
        except FileNotFoundError:
            pass
        f = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_NONBLOCK, mode, dir_fd=fd)
        with os.fdopen(f, 'wb') as stream:
            stream.write(text.encode('utf-8'))
            stream.flush()
            os.fsync(stream.fileno())
        os.rename(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(temp, dir_fd=fd)
        except FileNotFoundError:
            pass
        os.close(fd)


def checker(root, entry, fmt):
    # The checker is trusted bundle code, not executable content from the input.
    script = Path(__file__).parent.parent / 'skills/ssot-doctor/assets/scripts/ssot-check.py'
    if not script.is_file():
        return {'status': 'unavailable', 'reason': 'bundle checker not installed'}
    selected = str(root / entry) if fmt == '5' else str((root / entry).parent)
    try:
        run = subprocess.run([sys.executable, '-B', str(script), selected, '--json'], cwd=root, capture_output=True, text=True, timeout=30, env=dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS='0'))
        data = json.loads(run.stdout)
        # Do not echo checker's host paths or untrusted prose.
        return {'status': 'pass' if not data.get('errors') and run.returncode == 0 else 'fail', 'errors': data.get('errors', 0), 'warnings': data.get('warnings', 0), 'exit_code': run.returncode}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {'status': 'fail', 'reason': 'checker could not complete'}


def apply(tree, root, texts, updates, entry):
    written = []
    try:
        # Optimistic concurrency check; exclusive access is still required for
        # the write/verify window (no standard cross-process repo write lock).
        for path in updates:
            if path in texts:
                if tree.read(path) != texts[path]:
                    raise ValueError('input changed after planning')
            else:
                fd, name = tree.parent(path, create=True)
                try:
                    try:
                        os.stat(name, dir_fd=fd, follow_symlinks=False)
                    except FileNotFoundError:
                        pass
                    else:
                        raise ValueError('unexpected existing output')
                finally:
                    os.close(fd)
        for path, text in sorted(updates.items()):
            written.append(path)
            atomic_write(tree, path, text)
        after = dict(texts)
        for path in updates:
            after[path] = tree.read(path)
        proof = compare(texts, after, exact=True)
        if not proof['passed']:
            raise ValueError('post-write lossless verification failed')
        checked = checker(root, entry, meta(after[entry], 'ssot_format'))
        if checked['status'] == 'fail':
            raise ValueError('checker failed: errors=' + str(checked.get('errors', 'unknown')))
        return proof, checked
    except BaseException:
        for path in reversed(written):
            if path in texts:
                atomic_write(tree, path, texts[path])
            else:
                fd, name = tree.parent(path)
                try:
                    try:
                        os.unlink(name, dir_fd=fd)
                    except FileNotFoundError:
                        pass
                finally:
                    os.close(fd)
        # Remove only the scratch directory created for this batch, if empty.
        directory = posixpath.join(posixpath.dirname(entry), 'invariants')
        if not any(p.startswith(directory + '/') for p in texts):
            fd, name = tree.parent(directory)
            try:
                try:
                    os.rmdir(name, dir_fd=fd)
                except OSError:
                    pass
            finally:
                os.close(fd)
        raise


def read_comparison(path):
    absolute = Path(os.path.abspath(path))
    # Open the parent via component-wise confinement before inspecting a leaf.
    tree = Tree(str(absolute.parent))
    try:
        info = os.stat(absolute.name, dir_fd=tree.fd, follow_symlinks=False)
        if stat.S_ISREG(info.st_mode):
            return {absolute.name: tree.read(absolute.name)}
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('comparison input must be a regular file or directory')
    finally:
        tree.close()
    tree = Tree(str(absolute))
    try:
        files = tree.files()
        if tree.gaps:
            raise ValueError('comparison coverage incomplete: unsafe/unreadable entries')
        return {p: tree.read(p) for p in files if p.endswith('.md')}
    finally:
        tree.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='action', required=True)
    shard = subs.add_parser('shard')
    shard.add_argument('entry', nargs='?', default='SSOT')
    mode = shard.add_mutually_exclusive_group()
    for name in ('prefix', 'topic', 'owner'):
        mode.add_argument('--by-' + name, dest='mode', action='store_const', const=name)
    shard.set_defaults(mode='prefix')
    shard.add_argument('--min-group', type=int, default=3)
    shard.add_argument('--cross-cutting', nargs='+', default=[])
    write = shard.add_mutually_exclusive_group()
    write.add_argument('--dry-run', action='store_true')
    write.add_argument('--apply', action='store_true')
    shard.add_argument('--json', action='store_true')
    verify = subs.add_parser('verify-compaction')
    verify.add_argument('--before', required=True)
    verify.add_argument('--after', required=True)
    verify.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    if args.action == 'shard' and args.min_group < 1:
        parser.error('--min-group must be positive')
    try:
        if args.action == 'verify-compaction':
            before, after = read_comparison(args.before), read_comparison(args.after)
            # File-to-file input names are not semantic link roots.
            if len(before) == len(after) == 1 and Path(args.before).is_file() and Path(args.after).is_file():
                before, after = {'ENTRY.md': next(iter(before.values()))}, {'ENTRY.md': next(iter(after.values()))}
            result = compare(before, after)
            print(json.dumps(result, sort_keys=True, indent=2))
            return 0 if result['passed'] else 3
        given = Path(os.path.abspath(args.entry))
        # A directory selects README.md. A named entry selects format 5.
        parent = Tree(str(given.parent))
        try:
            info = os.stat(given.name, dir_fd=parent.fd, follow_symlinks=False)
        finally:
            parent.close()
        if stat.S_ISDIR(info.st_mode):
            entry_path = given / 'README.md'
        elif stat.S_ISREG(info.st_mode):
            entry_path = given
        else:
            raise ValueError('unsafe entry')
        # Format 4 owners may live alongside SSOT/. General spaces are bounded
        # by the named entry's directory and never gain parent-space authority.
        probe = Tree(str(entry_path.parent))
        try:
            fmt = meta(probe.read(entry_path.name), 'ssot_format')
        finally:
            probe.close()
        root = entry_path.parent.parent if fmt == '4' else entry_path.parent
        entry = entry_path.relative_to(root).as_posix()
        tree = Tree(str(root))
        try:
            files = tree.files()
            if tree.gaps:
                raise ValueError('coverage incomplete: unsafe/unreadable entries')
            texts = load_selection(tree, entry, files)
            updates, result = plan_shards(texts, entry, args.mode, args.min_group, args.cross_cutting)
            result['applied'] = False
            if not result['proof']['passed']:
                print(json.dumps(result, sort_keys=True, indent=2))
                return 3
            if args.apply and updates:
                result['proof'], result['checker'] = apply(tree, root, texts, updates, entry)
                result['applied'] = True
            else:
                result['checker'] = {'status': 'not_run', 'reason': 'dry run or no changes'}
            print(json.dumps(result, sort_keys=True, indent=2))
            return 0
        finally:
            tree.close()
    except (OSError, ValueError, UnicodeError) as exc:
        # OSError strings may contain absolute host paths, so never print them.
        message = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError) else 'cannot safely read or write selected files'
        print(json.dumps({'passed': False, 'error': message}, sort_keys=True))
        return 3


if __name__ == '__main__':
    sys.exit(main())
