#!/usr/bin/env -S python3 -IS
"""Search Markdown owner sections within an authorized working-tree root.

The default scope is the whole root. Use --paths for a narrower authorization.
Restricted directories, installed skills and excluded paths are pruned before
opening them. Cold history is opt-in. Neighbors refer to scoped Markdown files.
An explicit private cache stores source passages and counts, refreshed against
current readable contents. Exit 0 for a complete scan, 2 for usage, 3 for gaps.
"""
import argparse
from collections import Counter, defaultdict, namedtuple
from contextlib import contextmanager
from fnmatch import fnmatchcase
from functools import lru_cache
from itertools import islice
import math
import os
import re
import runpy
import stat
import sys
from types import SimpleNamespace


def _load_common():
    return SimpleNamespace(**runpy.run_path(os.path.join(os.path.dirname(os.path.realpath(__file__)), "_ssot_common.py")))


_COMMON = _load_common()

SKIP = {".git", "__pycache__", "node_modules", ".venv", "venv", "restricted"}
SKILL_HOSTS = {".agents", ".claude", ".codex", ".dsh"}
FILE_LIMIT = 16 * 1024 * 1024
CACHE_LIMIT = 64 * 1024 * 1024
CACHE_MAGIC = b"SSOT search index v1\n"

CJK = "\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af\u3040-\u30ff\uac00-\ud7a3"
WORDS = re.compile(rf"[a-zA-Z]+(?:-[a-zA-Z0-9]+)*|[0-9]+|[{CJK}]+")
CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+|[A-Z]+")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?)|$)(?:\s+#+)?\s*$")
COLD_HEAD = _COMMON.COLD_HEAD_RE
INV_ROW = _COMMON.INV_ROW_RE
TABLE_DIVIDER = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*")
CELL_BOUNDARY = re.compile(r"(?<!\\)\|")
CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")
HUB_FRONT = re.compile(r"""^(?:ssot_format|ssot_register):\s*\S+""", re.I | re.M)
ROOT_ENTRIES = {"readme.md", "context.md"}
Section = namedtuple("Section", "path start_line end_line heading is_cold text body title active links is_register is_hub anchor")


def safe(text):
    return CONTROLS.sub(lambda m: ascii(m[0])[1:-1], text)


@lru_cache(maxsize=8192)
def word_tokens(word):
    if not word.isascii():
        return (*word, *(word[i:i + 2] for i in range(len(word) - 1)))
    if "-" in word:
        if word.rsplit("-", 1)[1].isdigit():
            return (word.lower(),)
        return tuple(token for part in word.split("-") for token in tokens(part))
    if word.isdigit():
        return (word,)
    parts = []
    for part in CAMEL.findall(word):
        s = part.lower()
        if len(s) > 4 and s.endswith(("ies", "ied")):
            s = s[:-3] + "y"
        elif s.endswith(("ches", "shes", "xes", "zes", "sses")):
            s = s[:-2]
        elif len(s) > 3 and s.endswith("s") and not s.endswith(("ss", "us", "is")):
            s = s[:-1]
        for suffix in ("ing", "ed", "ion"):
            if len(s) >= len(suffix) + 3 and s.endswith(suffix):
                s = s[:-len(suffix)]
                if len(s) > 2 and s[-1] == s[-2] and s[-1] in "bdgmnprt":
                    s = s[:-1]
                elif s.endswith(("at", "iz", "clud", "rit", "mov")):
                    s += "e"
                break
        parts.append(s)
    return tuple(parts)


def tokens(text):
    for word in WORDS.findall(text):
        yield from word_tokens(word)


# Query-time alternatives for common engineering vocabulary. These are related
# search terms, not interchangeable policy claims. Indexes contain only source terms.
EXPANSION_WEIGHT = 0.35
AUTHORITY_EXPANSION_WEIGHT = 0.70
SYNONYMS = {}
for group in (
    "duplicate dedup deduplicate deduplication idempotent idempotency replay repeat repeated redeliver redelivery",
    "account tenant customer",
    "rate quota limit throttle throttling burst",
    "timeout deadline expiry expiration ttl",
    "auth authorization permission approval signoff",
    "retry backoff resubmit resubmission",
    "encrypt encryption cipher tls",
    "cache caching memoize memoization",
    "fee charge charging cost price pricing",
):
    stems = frozenset(tokens(group))
    for stem in stems:
        SYNONYMS[stem] = stems - {stem}


@lru_cache(maxsize=512)
def short_counts(text):
    # Template headings and short repeated clauses recur across owner files.
    return Counter(tokens(text))


def counts(text):
    return short_counts(text) if len(text) <= 256 else Counter(tokens(text))


def relative(value):
    if not value or os.path.isabs(value) or ".." in value.split("/") or CONTROLS.search(value):
        raise ValueError(f"expected a relative path without '..': {value!r}")
    return os.path.normpath(value)


@lru_cache(maxsize=1024)
def cold_dir_path(path):
    """Prune cold archive directories before opening them (opt-in via --include-cold)."""
    parts = path.lower().split("/")
    dirs = parts[:-1] if parts and parts[-1].endswith(".md") else parts
    return any(p in {"decisions", "archive", "archives", "history", "历史记录"} or p.endswith("归档") for p in dirs)


@lru_cache(maxsize=1024)
def cold_path(path):
    parts = path.lower().split("/")
    name = parts[-1].removesuffix(".md")
    return (any(p in {"decisions", "archive", "archives", "history", "历史记录"} or p.endswith("归档") for p in parts)
            or name in {"history", "archive"} or name.endswith(("-history", "_history", "-archive", "_archive", "归档"))
            or parts[-2:] == ["invariants", "retired.md"])


def match_glob(path, pattern):
    """A bare pattern matches a basename. In path patterns ** spans zero or more directories."""
    if "/" not in pattern:
        return fnmatchcase(os.path.basename(path), pattern)
    parts = path.split("/")
    positions = {0}
    for component in pattern.split("/"):
        if component == "**":
            positions = set(range(min(positions), len(parts) + 1))
        else:
            positions = {i + 1 for i in positions if i < len(parts) and fnmatchcase(parts[i], component)}
        if not positions:
            return False
    return len(parts) in positions


def excluded(path, args):
    name = os.path.basename(path)
    if name in SKIP or (name in {"skills", "ssot-tools"} and os.path.basename(os.path.dirname(path)) in SKILL_HOSTS):
        return True
    if not args.include_cold and cold_dir_path(path):
        return True
    if getattr(args, "_pruned_prefixes", None):
        if any(path == p or path.startswith(p + "/") for p in args._pruned_prefixes):
            return True
    return bool(args.exclude) and any(match_glob(path, pat) for pat in args.exclude)


@contextmanager
def directory(base_fd, path):
    """Pin each directory component before opening its child."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
    fd = os.dup(base_fd)
    try:
        for part in path.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                raise ValueError("parent traversal is invalid")
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


@contextmanager
def regular_file(parent, name, limit):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(name, flags, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("expected a regular file within the size limit")
        yield fd, info.st_size
    finally:
        os.close(fd)


def read_file(parent, name, limit):
    with regular_file(parent, name, limit) as (fd, size):
        data = os.read(fd, size + 1)
        if len(data) != size:
            raise ValueError("file size changed during read")
        return data


def sources(root, args, errors):
    """Explicit scope opens only ancestors. Directory enumeration prunes before stat/open."""
    visited = set()
    pending = list(args.paths)
    while pending:
        path = pending.pop()
        if path in visited:
            continue
        visited.add(path)
        try:
            parent, name = os.path.split(path)
            with directory(root, parent) as fd:
                mode = os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
                if stat.S_ISDIR(mode):
                    with directory(fd, name) as child, os.scandir(child) as entries:
                        for entry in entries:
                            rel = os.path.join(path, entry.name) if path != "." else entry.name
                            if excluded(rel, args) or rel == args.index_cache:
                                continue
                            try:
                                if entry.is_symlink():
                                    errors.append(f"{rel}: skipped symlink")
                                elif entry.is_dir(follow_symlinks=False):
                                    pending.append(rel)
                                elif entry.name.lower().endswith(".md") and rel not in visited:
                                    visited.add(rel)
                                    yield rel, read_file(child, entry.name, FILE_LIMIT)
                            except (OSError, ValueError) as exc:
                                errors.append(f"{rel}: {exc}")
                elif stat.S_ISREG(mode) and name.lower().endswith(".md"):
                    yield path, read_file(fd, name, FILE_LIMIT)
                else:
                    errors.append(f"{path}: expected a directory or regular Markdown file")
        except (ValueError, OSError) as exc:
            errors.append(f"{path}: {exc}")


@lru_cache(maxsize=1)
def layers_mod():
    import runpy
    from types import SimpleNamespace
    return SimpleNamespace(**runpy.run_path(os.path.join(os.path.dirname(__file__), "ssot-layers.py")))


@lru_cache(maxsize=1)
def markdown():
    # The sibling CLI owns the Markdown visibility and explicit-link grammar.
    # run_path executes its source without creating a tools/__pycache__.
    import runpy
    from types import SimpleNamespace
    return SimpleNamespace(**runpy.run_path(os.path.join(os.path.dirname(__file__), "ssot-backlinks.py")))


def active_row(line):
    if not INV_ROW.match(line):
        return False
    cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return len(cells) >= 5 and cells[4].strip().casefold() in {"confirmed", "active"}


SIMPLE_LINK = re.compile(r"\[[^\[\]\n\\`]*\]\(([^\s():?#%\\<>]+\.md)(#[\w-]+)?\)")


def section_links(path, heading, lines, text):
    if "[" not in text and "[" not in heading:
        return []
    source = heading + "\n" + text
    # The common plain relative-link subset has no escapes, titles, code or references.
    # Fall back as a whole section so one multiline code span can hide later links.
    if "`" not in source and "\\" not in source:
        remaining = SIMPLE_LINK.sub("", source)
        if "[" not in remaining and "]" not in remaining:
            links = []
            for match in SIMPLE_LINK.finditer(source):
                target = os.path.normpath(os.path.join(os.path.dirname(path), match[1]))
                if not os.path.isabs(target) and not target.startswith("../"):
                    links.append(target + (match[2] or ""))
            return list(dict.fromkeys(links))
    links = []
    md = markdown()
    visible = [(i, line, not line.strip()) for i, line in enumerate([heading, *lines])]
    ticks = 0
    for i, (_, line, blank) in enumerate(visible):
        if blank:
            ticks = 0
            continue
        definition = md.REFDEF_RE.match(line) if not ticks else None
        destinations, ticks = md.scan_inline_links(line, ticks, visible, i)
        if definition:
            destinations.append(definition[2].strip("<>"))
        for dest in destinations:
            target, fragment = md.resolve_local_target(path, dest)
            if target:
                links.append(target + ("#" + fragment if fragment else ""))
    return list(dict.fromkeys(links))


def build_section(path, start, end, heading, cold, lines, *, row=False, register=False, hub=False, anchor=""):
    text = "\n".join(lines).strip()
    active = {}
    if not cold and "|" in text:
        active = Counter()
        for line in lines:
            if active_row(line):
                active.update(tokens(line))
    # Show the parent heading on row results, but count its terms and links once.
    title = "" if row else heading
    return Section(path, start, end, heading, cold, text, counts(text),
                   counts(title), active, section_links(path, title, lines, text),
                   register or any(INV_ROW.match(line) for line in lines), hub, anchor)


def passages(path, start, end, heading, cold, numbered, *, hub=False, anchor=""):
    """Keep prose sections intact and give each table row its own location and links."""
    first = 0
    in_table = register = False
    for i, (number, line) in enumerate(numbered):
        if "|" not in line or not i or numbered[i - 1][0] != number - 1:
            in_table = False
            continue
        if in_table and CELL_BOUNDARY.search(line):
            yield build_section(path, number, number, heading, cold, [line], row=True, register=register, hub=hub, anchor=anchor)
            first = i + 1
            continue
        in_table = False
        header = numbered[i - 1][1]
        if "|" in header and TABLE_DIVIDER.fullmatch(line):
            columns = CELL_BOUNDARY.split(header.strip().strip("|"))
            if len(columns) == len(CELL_BOUNDARY.split(line.strip().strip("|"))):
                labels = {cell.strip().casefold() for cell in columns}
                register = {"id", "rule", "status"} <= labels or {"id", "规则", "状态"} <= labels
                in_table = True
                yield build_section(path, start if not first else numbered[first][0], number,
                                    heading, cold, [s for _, s in numbered[first:i + 1]], hub=hub, anchor=anchor)
                first = i + 1
    tail = [s for _, s in numbered[first:]]
    if not first or any(s.strip() for s in tail):
        yield build_section(path, start if not first else numbered[first][0], end, heading, cold, tail, hub=hub, anchor=anchor)


COLD_OPEN = object()
COLD_CLOSE = object()


def visible_with_markers(text, parser):
    """Expose standalone cold open/close markers only where Markdown treats them as comments."""
    marker = re.compile(r"^( {0,3})(<!--\s*(ssot:cold|/ssot:cold|ssot:cold:end)\s*-->)[ \t]*$", re.I | re.M)
    candidates = {n: m.group(3).lower() for n, line in enumerate(text.splitlines(), 1)
                  if (m := marker.fullmatch(line))}
    if not candidates:
        yield from parser.iter_visible_lines(text)
        return
    # Preserve the real comment terminator and line count, including inside a
    # surrounding comment. The prefix is visible only outside a skipped block.
    marked = marker.sub(r"\1SSOT_BOUNDARY\2", text)
    visible = list(parser.iter_visible_lines(marked))
    ticks = 0
    for index, (number, line, interrupted) in enumerate(visible):
        if interrupted:
            ticks = 0
        if number in candidates and line.strip() == "SSOT_BOUNDARY":
            if ticks:
                line = ""
            else:
                line = COLD_OPEN if candidates[number] == "ssot:cold" else COLD_CLOSE
        elif "`" in line:
            _, ticks = parser.scan_inline_links(line, ticks, visible, index)
        yield number, line, interrupted


def sections(path, data, include_cold):
    text = data.decode("utf-8").removeprefix("\ufeff")
    lines = text.splitlines()
    cold = cold_path(path)
    parts = path.lower().split("/")
    hub = ("ssot" in parts[:-1]) or (len(parts) == 1 and parts[0] in ROOT_ENTRIES)
    fm = _COMMON.front_matter(text)
    if fm:
        tier = fm.get("ssot_tier", "").lower()
        if tier in _COMMON.WARM_TIERS:
            cold = False
        elif tier == "cold":
            cold = True
        hub |= bool(fm.get("ssot_format") or fm.get("ssot_register"))
    file_cold = cold
    if cold and not include_cold:
        return
    # Plain prose needs no fence/comment parser. Both lanes retain original line numbers.
    if (text.startswith("---") or any(mark in text for mark in ("`", "~~~", "<!--", "    ", "\t"))):
        visible = (visible_with_markers(text, markdown()) if "ssot:cold" in text.lower()
                   else markdown().iter_visible_lines(text))
    else:
        visible = ((i, line, False) for i, line in enumerate(lines, 1))
    start, heading, anchor, body = 1, "", "", []
    seen_slugs, found_anchors = {}, set()
    cold_by_heading = False
    cold_marker_depth = 0
    end = len(lines)
    last_number = 0
    for number, line, _ in visible:
        if line is COLD_OPEN or line is COLD_CLOSE:
            if (heading or any(s for _, s in body)) and (not cold or include_cold):
                yield from passages(path, start, number - 1, heading, cold, body, hub=hub, anchor=anchor)
            if not cold_by_heading:
                if line is COLD_OPEN:
                    cold_marker_depth += 1
                elif cold_marker_depth > 0:
                    cold_marker_depth -= 1
            cold = file_cold or cold_by_heading or cold_marker_depth > 0
            heading, anchor, start, body = "", "", number + 1, []
            last_number = number
            continue
        match = HEADING.match(line)
        heading_line = number
        if match:
            level, label = match[1], match[2] or ""
            title = line.strip()
        elif (body and number == last_number + 1 and SETEXT.fullmatch(line)
              and body[-1][1].strip() and not body[-1][1].lstrip().startswith(("|", ">", "-", "#", "*", "+"))):
            # Setext underline promotes the preceding contiguous paragraph to H1 or H2.
            words = [body.pop()[1]]
            while body and body[-1][1].strip() and not body[-1][1].lstrip().startswith(("|", ">", "-", "#", "*", "+")):
                words.append(body.pop()[1])
            heading_line -= len(words)
            label = " ".join(w.strip() for w in reversed(words))
            level = "#" if line.strip().startswith("=") else "##"
            title = f"{level} {label}"
        else:
            if number > last_number + 1:
                body.append((number - 1, ""))  # skipped blocks interrupt inline code
            body.append((number, line))
            last_number = number
            continue
        if (heading or any(s for _, s in body)) and (not cold or include_cold):
            yield from passages(path, start, heading_line - 1, heading, cold, body, hub=hub, anchor=anchor)
        if len(level) >= 2 and COLD_HEAD.fullmatch(label):
            cold_by_heading = True
            cold = True
        base = heading_slug(title)
        next_anchor = ""
        if base:
            next_anchor, count = base, seen_slugs.get(base, 0)
            while next_anchor in found_anchors:
                count += 1
                next_anchor = f"{base}-{count}"
            seen_slugs[base] = count
            found_anchors.add(next_anchor)
        heading, anchor, start, body = title, next_anchor, heading_line, []
        last_number = number
    if (heading or any(s for _, s in body)) and (not cold or include_cold):
        yield from passages(path, start, end, heading, cold, body, hub=hub, anchor=anchor)


def parse_documents(documents, include_cold, errors):
    result = []
    for path, data in documents:
        try:
            result.extend(sections(path, data, include_cold))
        except UnicodeError as exc:
            errors.append(f"{path}: {exc}")
    return result


def build_index(root, args, errors):
    documents = sources(root, args, errors)
    if not args.index_cache:
        return parse_documents(documents, args.include_cold, errors)

    # Reauthorize and hash the complete selected input before reusing derived content.
    # Metadata-only validation could reuse deleted, replaced or unreadable owner text.
    import hashlib
    import json
    documents = sorted(documents)
    # Keep recognizing existing private index files, but rebuild older records.
    digest = hashlib.sha256(b"row-passages-v6" + bytes([args.include_cold]))
    for path, data in documents:
        digest.update(os.fsencode(path) + b"\0" + hashlib.sha256(data).digest())
    key = digest.hexdigest().encode() + b"\n"
    parent, name = os.path.split(args.index_cache)
    with directory(root, parent) as fd:
        try:
            with regular_file(fd, name, CACHE_LIMIT) as (cache_fd, size):
                info = os.fstat(cache_fd)
                if info.st_uid != os.geteuid() or info.st_mode & 0o077:
                    raise ValueError("existing cache must be private and owned by this user")
                if os.read(cache_fd, len(CACHE_MAGIC)) != CACHE_MAGIC:
                    raise ValueError("cache destination already contains another file")
                if not errors and os.read(cache_fd, len(key)) == key:
                    checksum = os.read(cache_fd, 32)
                    payload = os.read(cache_fd, size + 1)
                    if hashlib.sha256(payload).digest() == checksum:
                        records = json.loads(payload)
                        allowed = {path for path, _ in documents}
                        result = [Section(*record) for record in records]
                        if all(s.path in allowed for s in result):
                            return result
        except FileNotFoundError:
            pass
        result = parse_documents(documents, args.include_cold, errors)
        if not errors:
            encoded = json.dumps(result, ensure_ascii=True).encode()
            payload = CACHE_MAGIC + key + hashlib.sha256(encoded).digest() + encoded
            if len(payload) > CACHE_LIMIT:
                raise ValueError("index exceeds cache size limit")
            temp = f".ssot-search-{os.urandom(16).hex()}"
            with os.fdopen(os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                                   0o600, dir_fd=fd), "wb") as stream:
                try:
                    stream.write(payload)
                    stream.flush()
                    os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
                finally:
                    try:
                        os.unlink(temp, dir_fd=fd)
                    except FileNotFoundError:
                        pass
    return result


def excerpt(section, query, expanded, limit):
    lines = section.text.splitlines()
    if not lines:
        return section.heading[:limit]
    def relevance(line):
        terms = set(tokens(line))
        matched = len(query & terms) + EXPANSION_WEIGHT * len(expanded & terms)
        return matched, bool(matched and not section.is_cold and active_row(line))

    line = max(lines, key=relevance).strip()
    if len(line) > limit:
        matches = query.intersection(tokens(line)) or expanded
        hit = 0
        for match in WORDS.finditer(line):
            terms = matches.intersection(word_tokens(match[0]))
            if terms:
                hit = match.start()
                if not match[0].isascii():
                    # One CJK run can span the entire line. Center the window on its matching characters.
                    best = max(terms, key=lambda t: (len(t), -match[0].find(t)))
                    hit += match[0].find(best)
                break
        offset = min(max(0, hit - limit // 4), len(line) - limit)
        window = line[offset:offset + limit]
        if section.start_line == section.end_line and section.links and "|" in line:
            for cell in CELL_BOUNDARY.split(line):
                cell = cell.strip()
                links = section_links(section.path, "", [cell], cell)
                if not links:
                    continue
                owner = cell if len(cell) <= limit else links[0]
                if owner in window:
                    return window
                if len(owner) <= limit:
                    room = limit - len(owner) - 3
                    return window[:room].rstrip() + " … " + owner if room > 0 else owner
        return window
    return line


def heading_slug(heading):
    return _COMMON.gfm_slug(heading)


def neighbor_preview(section, limit=140):
    first = next((ln.strip() for ln in section.text.splitlines() if ln.strip()), "")
    head = section.heading.strip()
    combined = f"{head}: {first}" if head and first and head != first else (first or head)
    if len(combined) > limit:
        combined = combined[:limit - 1].rstrip() + "…"
    return combined


def build_previews(sections):
    by_path, fallback_path, by_anchor = {}, {}, {}
    for s in sections:
        if s.is_cold:
            continue
        if s.text and s.path not in by_path:
            by_path[s.path] = neighbor_preview(s)
        elif s.heading and s.path not in fallback_path:
            fallback_path[s.path] = neighbor_preview(s)
        if s.anchor and (s.path, s.anchor) not in by_anchor:
            by_anchor[(s.path, s.anchor)] = neighbor_preview(s)
    for path, preview in fallback_path.items():
        by_path.setdefault(path, preview)
    return by_path, by_anchor


def rank(sections, query, args):
    candidates, frequency, incoming = [], Counter(), defaultdict(set)
    authority_owners, register_owners = set(), set()
    alternatives = {} if args.no_expand else {t: SYNONYMS[t] - query for t in sorted(query) if t in SYNONYMS}
    expanded = set().union(*alternatives.values())
    searchable = query | expanded
    paths = {s.path for s in sections}
    lengths = [sum(s.body.values()) + sum(s.title.values()) for s in sections]
    average = (sum(lengths) / len(lengths) if lengths else 0) or 1
    for s, length in zip(sections, lengths):
        terms = sorted(t for t in searchable if t in s.body or t in s.title)
        if terms:
            frequency.update(terms)
            candidates.append((s, length, terms))
        for link in s.links:
            target = link.partition("#")[0]
            if target in paths and target != s.path:
                incoming[target].add(s.path)
                if not s.is_cold and s.is_hub:
                    authority_owners.add(target)
                if not s.is_cold and s.is_register:
                    register_owners.add(target)
    idf = {t: math.log1p((len(sections) - n + 0.5) / (n + 0.5)) for t, n in frequency.items()}
    scored = []
    weakest_exact = {}
    weakest_linked_exact = {}
    for s, length, terms in candidates:
        norm = 1.5 * (0.25 + 0.75 * length / average)
        count = len(incoming[s.path])
        is_reg_owner = not s.is_cold and not s.is_hub and s.path in register_owners
        is_auth_owner = not s.is_cold and not s.is_hub and s.path in authority_owners
        if args.no_backlinks:
            boost = 1
        else:
            boost = 1 + 0.15 * math.log1p(count)
            if is_reg_owner:
                boost *= 1.55
            elif is_auth_owner:
                boost *= 1.35
        scores = {}
        for t in terms:
            body, title = s.body.get(t, 0), s.title.get(t, 0)
            weighted = body + 2.5 * title + 0.8 * s.active.get(t, 0)
            scores[t] = boost * idf[t] * 2.5 * weighted / (norm + body + title)
            if t in alternatives:
                weakest_exact[t] = min(scores[t], weakest_exact.get(t, math.inf))
                if count > 0:
                    weakest_linked_exact[t] = min(scores[t], weakest_linked_exact.get(t, math.inf))
        scored.append((s, count, is_auth_owner or is_reg_owner, scores))
    ranked = []
    for s, count, is_owner, scores in scored:
        score = sum(value for t, value in scores.items() if t in query)
        matched_concepts = sum(1 for t in query if t in scores)
        for t, aliases in alternatives.items():
            if t in scores:
                continue
            # A rare alias in a heading must not outweigh an exact match on the
            # same footing. For explicitly routed authority owners when all exact
            # matches are unlinked (backlinks=0 distractors), relax the cap so
            # canonical owners using standard terminology can surface cleanly.
            best = max((scores.get(alias, 0) for alias in aliases), default=0)
            if best <= 0:
                continue
            matched_concepts += 1
            if is_owner and not args.no_backlinks and t not in weakest_linked_exact:
                score += AUTHORITY_EXPANSION_WEIGHT * best
            else:
                score += EXPANSION_WEIGHT * min(best, weakest_exact.get(t, math.inf))
        if len(query) > 1 and matched_concepts > 1:
            score *= 1 + 0.20 * (matched_concepts - 1)
        ranked.append((score, s, count))
    ranked.sort(key=lambda hit: (-hit[0], hit[1].path, hit[1].start_line))
    results = []
    for score, s, count in ranked[:args.top_k]:
        related = []
        if args.with_neighbors:
            related = list(islice((link for link in s.links if link.partition("#")[0] in paths), 3))
        results.append(dict(path=s.path, start_line=s.start_line, end_line=s.end_line,
                            heading=s.heading, is_invariant_table=s.is_register,
                            is_cold=s.is_cold,
                            score=round(score, 6), backlinks=count, related=related,
                            excerpt=excerpt(s, query, expanded, args.max_chars)))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=lambda prog: argparse.HelpFormatter(prog, width=88))
    ap.add_argument("query", nargs="+", help="search terms (place before --paths)")
    ap.add_argument("--root", default=".", help="authorized root (default: current directory)")
    ap.add_argument("--paths", nargs="+", action="extend", help="only search these root-relative files/directories")
    ap.add_argument("--focus", action="append", default=[], help="scope search to the active SSOT layer chain for PATH (prunes unrelated sibling spaces)")
    ap.add_argument("--exclude", action="append", default=[], help="prune a root-relative glob or basename (repeatable)")
    ap.add_argument("--include-cold", action="store_true", help="also search archives and trailing history")
    ap.add_argument("--no-backlinks", action="store_true", help="disable the inbound-link ranking multiplier")
    neighbors = ap.add_mutually_exclusive_group()
    neighbors.add_argument("--with-neighbors", "--expand-links", action="store_true", default=True,
                           help="show the first three scoped outgoing Markdown links per hit (default)")
    neighbors.add_argument("--no-neighbors", dest="with_neighbors", action="store_false", help="hide outgoing links")
    ap.add_argument("--no-expand", action="store_true", help="disable 0.35-weight engineering synonyms")
    ap.add_argument("--index-cache", help="reuse/save parsed sections in this private root-relative file")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--max-chars", type=int, default=320)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    query = set(tokens(" ".join(args.query)))
    if not query or args.top_k <= 0 or args.max_chars <= 0:
        ap.error("provide searchable terms and positive output limits")
    if not all(hasattr(os, flag) for flag in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK")):
        ap.error("POSIX descriptor confinement is required")
    try:
        args.exclude = [relative(p.removesuffix("/**") or ".") for p in args.exclude]
        args.focus = [relative(p) for p in args.focus]
        args._pruned_prefixes = ()
        args.paths = [relative(p) for p in args.paths or ["."]]
        if args.index_cache:
            args.index_cache = relative(args.index_cache)
            if args.index_cache == "." or args.index_cache.lower().endswith(".md"):
                raise ValueError("cache must name a non-Markdown file")
        # Check *every* prefix of an explicit source before opening even its first directory.
        def denied(path):
            while path:
                if excluded(path, args):
                    return True
                path = os.path.dirname(path)
            return excluded(".", args)
        args.paths = [p for p in args.paths if not denied(p)]
        if args.index_cache and denied(args.index_cache):
            raise ValueError("cache destination is excluded")
        if not args.root or ".." in args.root.split("/"):
            raise ValueError("invalid root")
        base = os.open("/" if os.path.isabs(args.root) else ".", os.O_RDONLY | os.O_DIRECTORY)
    except (ValueError, OSError) as exc:
        ap.error(safe(str(exc)))
    errors = []
    focus_info = None
    space_scopes = []
    try:
        with directory(base, args.root) as root:
            if args.focus:
                try:
                    lm = layers_mod()
                    topo, focus_info = lm.focused_chain(root, args.focus, args.exclude, errors)
                    active_entries = focus_info["active_chain"]
                    if active_entries:
                        deepest_depth = max(topo["spaces"][e]["depth"] for e in active_entries)
                        focused_paths = []
                        for e in active_entries:
                            sp = topo["spaces"][e]
                            sd = sp["scope_dir"]
                            if sp["depth"] == deepest_depth:
                                focused_paths.append(sd)
                            else:
                                # Strict ancestor: include its SSOT dir (or entry + direct local Markdown links) without sibling subtrees
                                ent_dir = os.path.dirname(e) or "."
                                is_ssot_dir = os.path.basename(e) == "README.md" and os.path.basename(ent_dir) == "SSOT"
                                if is_ssot_dir:
                                    focused_paths.append(ent_dir)
                                else:
                                    focused_paths.append(e)
                                active_set = set(active_entries)
                                skipped_set = set(focus_info.get("skipped_siblings", []))
                                for lk in sp.get("links", ()):
                                    if not lk.lower().endswith(".md") or lk.startswith(".."):
                                        continue
                                    if is_ssot_dir and (lk == ent_dir or lk.startswith(ent_dir + "/")):
                                        continue
                                    if lk in active_set:
                                        continue
                                    if lk in topo["spaces"] or lm.is_entry_file(root, lk, args.exclude):
                                        skipped_set.add(lk)
                                        continue
                                    focused_paths.append(lk)
                                focus_info["skipped_siblings"] = sorted(skipped_set)
                        # Respect explicit --paths intersection if caller also passed --paths
                        if args.paths == ["."]:
                            args.paths = list(dict.fromkeys(focused_paths))
                    space_scopes = sorted(
                        [(topo["spaces"][e]["scope_dir"], e) for e in active_entries],
                        key=lambda item: (0 if item[0] == "." else len(item[0].split("/")), item[0]),
                        reverse=True,
                    )
                except (OSError, ValueError) as exc:
                    errors.append(f"focus: {exc}")
            try:
                index = build_index(root, args, errors)
            except (ValueError, OSError) as exc:
                errors.append(f"index: {exc}")
                index = []
    except (ValueError, OSError) as exc:
        ap.error(safe(f"invalid root: {exc}"))
    finally:
        os.close(base)
    results = rank(index, query, args)
    if space_scopes:
        for hit in results:
            p = hit["path"]
            owner_space = next((ent for sd, ent in space_scopes if sd == "." or p == sd or p.startswith(sd + "/")), None)
            if owner_space:
                hit["space"] = owner_space
    message = ""
    if not results:
        message = "no matches in readable portion of scope" if errors else "no matches in searched scope"
    if args.json:
        import json
        payload = dict(results=results, errors=sorted(errors), message=message)
        if focus_info is not None:
            payload["active_chain"] = focus_info["active_chain"]
            payload["skipped_siblings"] = focus_info["skipped_siblings"]
        print(json.dumps(payload, ensure_ascii=True))
    else:
        by_path, by_anchor = build_previews(index) if (results and args.with_neighbors) else ({}, {})
        multi_space = len(space_scopes) > 1
        for i, hit in enumerate(results, 1):
            tag = " [COLD]" if hit["is_cold"] else ""
            sp_tag = f" [space: {hit['space']}]" if multi_space and hit.get("space") else ""
            print(safe("{i}. {path}:{start_line}-{end_line} [{heading}]{tag}{sp_tag} "
                       "(score={score:.2f}, links={backlinks})".format(i=i, tag=tag, sp_tag=sp_tag, **hit)))
            print("   " + safe(hit["excerpt"]))
            for link in hit["related"]:
                target, _, frag = link.partition("#")
                preview = by_anchor.get((target, frag.lower())) if frag else None
                preview = preview or by_path.get(target)
                suffix = f" — {preview}" if preview else ""
                print("   related -> " + safe(link + suffix))
        if message:
            print(message)
        for error in sorted(errors):
            print(safe(error), file=sys.stderr)
    return 3 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
