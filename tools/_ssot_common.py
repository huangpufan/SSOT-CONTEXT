"""Shared pure-Python parsing, confinement, and CommonMark helpers for SSOT-CONTEXT CLI tools.

Zero third-party dependencies and zero model-context bytes (+0 B resident).
Loaded by sibling scripts via source execution so read-only runs write no
__pycache__ bytecode and remain compatible with `python3 -IS`.

Note: `skills/ssot-doctor/assets/scripts/ssot-check.py` stays standalone for
`--no-tools` installations; `tests/test-cross-tool-parity.py` verifies parity
between this module and `ssot-check.py`.
"""
from contextlib import contextmanager
from fnmatch import fnmatchcase
from functools import lru_cache
import os
from pathlib import Path
import posixpath
import re
import stat
from types import ModuleType
from unicodedata import category
from urllib.parse import unquote

ID_PAT = r"[A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+"
ID_RE = re.compile(rf"^{ID_PAT}$")
INV_ROW_RE = re.compile(rf"^\s*\|\s*`?{ID_PAT}(?:`|\s|\|)")
WARM_TIERS = frozenset({"warm", "hot", "active"})
COLD_HEAD_RE = re.compile(
    r"^(?:(?:history|archive)\s*[(（]\s*cold\s*[)）]|"
    r"(?:历史记录|历史归档)\s*[(（]\s*冷读\s*[)）])(?:\s*[:：—-].*)?$",
    re.I,
)
FM_LINE_RE = re.compile(r"^([A-Za-z_][\w-]*):[ \t]*(.*?)[ \t]*$")
FENCE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
BQ_FENCE_RE = re.compile(r"^[ ]{0,3}>[ \t]*(`{3,}|~{3,})(.*)$")
ATX_RE = re.compile(r"^[ ]{0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
SETEXT_RE = re.compile(r"^[ ]{0,3}(=+|-+)[ \t]*$")
REFDEF_RE = re.compile(r"^[ ]{0,3}\[(?!\^)([^\]]+)\]:[ \t]*(<[^>\n]+>|[^\s]+)")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")
_ATX_PREFIX_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+")
_ATX_SUFFIX_RE = re.compile(r"[ \t]+#+[ \t]*$")
_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_LABEL_RE = re.compile(r"!?\[(?:[^\[\]\\]|\\.|\[[^\]]*\])*\]\(")
_LINK_END_RE = re.compile(r"""[ \t]*(?:(?:"[^"]*"|'[^']*'|\([^)]*\))[ \t]*)?\)""")

COLD_DIRS = frozenset({"decisions", "archive", "archives", "history", "历史记录"})
COLD_ZH_TOKENS = ("决策历史", "历史记录", "历史归档")
COLD_ZH_EXACT = frozenset({"历史", "归档"})
TREE_LIMIT = 4 * 1024 * 1024
TREE_EXCLUDE = frozenset({".git", "node_modules", ".venv", "dist", "build", ".ssot-work", "__pycache__"})
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)


def load_sibling(tools_dir, filename, mod_name=None):
    """Execute a sibling Python file into a fresh ModuleType without writing bytecode."""
    path = Path(tools_dir).resolve() / filename
    mod = ModuleType(mod_name or path.stem.replace("-", "_"))
    mod.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), mod.__dict__)
    return mod


def safe(text):
    """Escape control characters and lone surrogates for safe terminal output."""
    return CONTROLS.sub(lambda m: ascii(m[0])[1:-1], str(text))


def front_matter(text):
    """Parse top-level YAML front matter key/value pairs, stripping inline # comments."""
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = 0
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if not end:
        return {}
    data = {}
    for line in lines[1:end]:
        m = FM_LINE_RE.match(line)
        if m:
            val = re.sub(r"(^|[ \t]+)#.*$", "", m.group(2)).strip()
            data[m.group(1)] = val.strip("'\"")
    return data


def meta(text, key):
    """Return a non-empty front matter value for key, or None."""
    val = front_matter(text).get(key)
    return val if val else None


def is_cold_dir(part):
    """Return True if a single directory component names a cold archive folder."""
    low = part.lower()
    return (
        low in COLD_DIRS
        or re.sub(r"^\d+[-_.\s]+", "", low) in COLD_ZH_EXACT
        or low.endswith("归档")
        or any(tok in low for tok in COLD_ZH_TOKENS)
    )


@lru_cache(maxsize=1024)
def cold_dir_path(path):
    """Prune cold archive directories before opening them."""
    parts = path.lower().split("/")
    dirs = parts[:-1] if parts and parts[-1].endswith(".md") else parts
    return any(is_cold_dir(p) for p in dirs)


@lru_cache(maxsize=1024)
def is_cold_path(path):
    """Classify a Markdown path as cold by directory or filename heuristics."""
    parts = path.lower().split("/")
    name = parts[-1].removesuffix(".md")
    return (
        any(is_cold_dir(p) for p in parts)
        or name in {"history", "archive"}
        or name.endswith(("-history", "_history", "-archive", "_archive", "归档"))
        or parts[-2:] == ["invariants", "retired.md"]
    )


def is_cold_shard(stem, tier=""):
    """Classify an invariant shard as cold, honoring explicit warm/hot/active override."""
    t = (tier or "").strip().lower()
    if t in WARM_TIERS:
        return False
    if t == "cold":
        return True
    s = stem.lower()
    return s in ("retired", "archive", "history") or s.startswith("retired") or s.endswith(("-retired", "_retired"))


def relative_path(value, allow_backslash=False):
    """Validate and normalize a clean relative POSIX path without '..' escapes."""
    if not value or os.path.isabs(value) or CONTROLS.search(value):
        raise ValueError(f"expected a relative path without '..': {value!r}")
    raw = value.replace("\\", "/") if allow_backslash else value
    if not allow_backslash and ".." in raw.split("/"):
        raise ValueError(f"expected a relative path without '..': {value!r}")
    norm = posixpath.normpath(raw)
    if norm == ".." or norm.startswith("../"):
        raise ValueError(f"path escapes root: {value!r}")
    return norm


def match_glob(path, pattern):
    """A bare pattern matches a basename. In path patterns ** spans zero or more directories."""
    if "/" not in pattern:
        return fnmatchcase(posixpath.basename(path), pattern)
    parts = path.split("/")
    positions = {0}
    for comp in pattern.split("/"):
        if comp == "**":
            positions = set(range(min(positions), len(parts) + 1))
        else:
            positions = {i + 1 for i in positions if i < len(parts) and fnmatchcase(parts[i], comp)}
        if not positions:
            return False
    return len(parts) in positions


# --- Confined POSIX directory/file primitives (O_NOFOLLOW + pinned dir_fd) ---

@contextmanager
def open_dir(base_fd, rel_path):
    """Pin each directory component with O_NOFOLLOW | O_DIRECTORY before opening its child."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | _NONBLOCK
    fd = os.dup(base_fd)
    try:
        for part in rel_path.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                raise ValueError("parent traversal is invalid")
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield fd
    finally:
        os.close(fd)


@contextmanager
def open_regular(parent_fd, name, limit):
    """Open a regular file relative to parent_fd with O_NOFOLLOW within byte limit."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | _NONBLOCK
    fd = os.open(name, flags, dir_fd=parent_fd)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError("expected a regular file within the size limit")
        yield fd, info.st_size
    finally:
        os.close(fd)


def read_regular(parent_fd, name, limit):
    """Read an exact-size regular file confined to parent_fd."""
    with open_regular(parent_fd, name, limit) as (fd, size):
        data = os.read(fd, size + 1)
        if len(data) != size:
            raise ValueError("file size changed during read")
        return data


def read_confined(root_fd, rel_path, limit=TREE_LIMIT, *, strict_limit=None):
    """Read UTF-8 text from rel_path confined under root_fd (optionally capped prefix read)."""
    parent, name = posixpath.split(rel_path)
    enforce = limit if strict_limit is None else strict_limit
    with open_dir(root_fd, parent) as fd:
        flags = os.O_RDONLY | os.O_NOFOLLOW | _NONBLOCK
        f = os.open(name, flags, dir_fd=fd)
        try:
            st = os.fstat(f)
            if not stat.S_ISREG(st.st_mode):
                raise ValueError("not a regular file")
            if enforce and st.st_size > enforce:
                raise ValueError("file exceeds size limit")
            cap = min(st.st_size, limit)
            with os.fdopen(os.dup(f), "rb") as stream:
                data = stream.read(cap + (1 if enforce else 0))
            if enforce and len(data) > enforce:
                raise ValueError("file exceeds size limit")
            return data.decode("utf-8", errors="replace").removeprefix("\ufeff")
        finally:
            os.close(f)


def stat_confined(root_fd, rel_path):
    """Stat rel_path relative to root_fd without following symlinks."""
    parent, name = posixpath.split(rel_path)
    with open_dir(root_fd, parent) as fd:
        return os.stat(name, dir_fd=fd, follow_symlinks=False)


class Tree:
    """Every component is opened relative to a pinned directory, never a symlink."""

    def __init__(self, root):
        absolute = os.path.abspath(root)
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | _NONBLOCK
        self.fd = os.open("/", flags)
        try:
            for part in absolute.split("/")[1:]:
                if not part:
                    continue
                nxt = os.open(part, flags, dir_fd=self.fd)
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
        parts = path.split("/")
        if not path or any(p in ("", ".", "..") for p in parts) or path.startswith("/"):
            raise ValueError("path must be relative and contain no dot components")
        return parts

    def parent(self, path, create=False):
        parts = self.parts(path)
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | _NONBLOCK
        fd = os.dup(self.fd)
        try:
            for part in parts[:-1]:
                if create:
                    try:
                        os.mkdir(part, dir_fd=fd)
                    except FileExistsError:
                        pass
                nxt = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = nxt
            return fd, parts[-1]
        except BaseException:
            os.close(fd)
            raise

    def read(self, path):
        fd, name = self.parent(path)
        try:
            return read_regular(fd, name, TREE_LIMIT).decode("utf-8")
        finally:
            os.close(fd)

    def files(self):
        found = {}

        def visit(fd, prefix):
            try:
                names = sorted(os.listdir(fd))
            except OSError:
                self.gaps.append({"path": prefix or ".", "reason": "unreadable directory"})
                return
            for name in names:
                if name in TREE_EXCLUDE:
                    continue
                path = prefix + name
                try:
                    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    if stat.S_ISLNK(info.st_mode):
                        self.gaps.append({"path": path, "reason": "symlink skipped"})
                    elif stat.S_ISDIR(info.st_mode):
                        sub = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | _NONBLOCK, dir_fd=fd)
                        try:
                            visit(sub, path + "/")
                        finally:
                            os.close(sub)
                    elif not stat.S_ISREG(info.st_mode):
                        self.gaps.append({"path": path, "reason": "special file skipped"})
                    elif info.st_size > TREE_LIMIT:
                        self.gaps.append({"path": path, "reason": "oversized (>4 MiB)"})
                    else:
                        found[path] = info.st_size
                except OSError:
                    self.gaps.append({"path": path, "reason": "unreadable entry"})

        visit(self.fd, "")
        return dict(sorted(found.items()))

    def write_scratch(self, path, data):
        if self.parts(path)[0] != ".ssot-work" or len(self.parts(path)) < 2:
            raise ValueError("--out must be inside .ssot-work/")
        fd, name = self.parent(path, create=True)
        temp = None
        try:
            f = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | _NONBLOCK, 0o600, dir_fd=fd)
            temp = name
            with os.fdopen(f, "wb") as stream:
                stream.write(data.encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            temp = None
        finally:
            if temp is not None:
                os.unlink(temp, dir_fd=fd)
            os.close(fd)


# --- CommonMark visibility & explicit link grammar ---

def _find_matching_ticks_in_line(line: str, pos: int, run_len: int) -> int:
    n = len(line)
    k = pos
    while k < n:
        if line[k] == "`":
            m = k
            while m < n and line[m] == "`":
                m += 1
            if (m - k) == run_len:
                return k
            k = m
        else:
            k += 1
    return -1


def strip_html_comments_line(line: str, in_comment: bool):
    """Strip HTML comments outside inline backtick spans, replacing with a space."""
    out = []
    i = 0
    n = len(line)
    while i < n:
        if in_comment:
            end = line.find("-->", i)
            if end == -1:
                return "".join(out), True
            out.append(" ")
            i = end + 3
            in_comment = False
            continue
        if line[i] == "\\":
            out.append(line[i:i + 2])
            i += 2
            continue
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            run_len = j - i
            close = _find_matching_ticks_in_line(line, j, run_len)
            if close != -1:
                out.append(line[i:close + run_len])
                i = close + run_len
                continue
            out.append(line[i:j])
            i = j
            continue
        if line.startswith("<!--", i):
            out.append(" ")
            i += 4
            in_comment = True
            continue
        out.append(line[i])
        i += 1
    return "".join(out), in_comment


def iter_visible_lines(text: str):
    """Yield (1-based line_number, line, interrupted_by_block) skipping YAML frontmatter,
    HTML comments, fenced code blocks, blockquoted fences, and indented code blocks."""
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    start_idx = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start_idx = i + 1
                break

    fence_char = None
    fence_len = 0
    bq_fence_char = None
    bq_fence_len = 0
    in_comment = False
    prev_was_blank_or_block = True
    in_indented_code = False

    for idx in range(start_idx, len(lines)):
        raw_line = lines[idx]
        number = idx + 1

        if fence_char is not None:
            m = FENCE_RE.match(raw_line)
            if m and m.group(1)[0] == fence_char and len(m.group(1)) >= fence_len and not m.group(2).strip():
                fence_char, fence_len = None, 0
            prev_was_blank_or_block = True
            in_indented_code = False
            continue

        if bq_fence_char is not None:
            m = BQ_FENCE_RE.match(raw_line)
            if m and m.group(1)[0] == bq_fence_char and len(m.group(1)) >= bq_fence_len and not m.group(2).strip():
                bq_fence_char, bq_fence_len = None, 0
                prev_was_blank_or_block = True
                continue
            if not raw_line.lstrip().startswith(">"):
                bq_fence_char, bq_fence_len = None, 0
                prev_was_blank_or_block = True
            else:
                prev_was_blank_or_block = True
                continue

        was_in_comment = in_comment
        line, in_comment = strip_html_comments_line(raw_line, in_comment)
        if was_in_comment and not line.strip():
            prev_was_blank_or_block = True
            in_indented_code = False
            continue

        m = FENCE_RE.match(line)
        if m:
            ch = m.group(1)[0]
            if ch == "~" or "`" not in m.group(2):
                fence_char, fence_len = ch, len(m.group(1))
                prev_was_blank_or_block = True
                in_indented_code = False
                continue

        bm = BQ_FENCE_RE.match(line)
        if bm:
            ch = bm.group(1)[0]
            if ch == "~" or "`" not in bm.group(2):
                bq_fence_char, bq_fence_len = ch, len(bm.group(1))
                prev_was_blank_or_block = True
                in_indented_code = False
                continue

        stripped = line.strip()
        if not stripped:
            prev_was_blank_or_block = True
            in_indented_code = False
            yield number, "", True
            continue

        is_indented = line.startswith("    ") or line.startswith("\t")
        if is_indented and (prev_was_blank_or_block or in_indented_code):
            in_indented_code = True
            prev_was_blank_or_block = False
            yield number, "", True
            continue

        in_indented_code = False
        yield number, line, prev_was_blank_or_block
        prev_was_blank_or_block = False


def visible_prose(text):
    """Line-number preserving filter skipping frontmatter, comments, fences, indented code, and blockquotes."""
    lines = text.splitlines(keepends=True)
    front = bool(lines and lines[0].lstrip("\ufeff").strip() == "---")
    fence = None
    comment = False
    for i, raw in enumerate(lines):
        if front:
            if i and raw.strip() == "---":
                front = False
            continue
        line = raw
        if comment:
            if "-->" not in line:
                continue
            line = line.split("-->", 1)[1]
            comment = False
        if "<!--" in line:
            if "-->" in line.split("<!--", 1)[1]:
                line = re.sub(r"<!--.*?-->", "", line)
            else:
                line = line.split("<!--", 1)[0]
                comment = True
        m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if m:
            ticks = m[1]
            if fence is None:
                fence = ticks
            elif ticks[0] == fence[0] and len(ticks) >= len(fence):
                fence = None
            continue
        if fence or line.startswith(("    ", "\t", ">")):
            continue
        yield i + 1, line.rstrip("\r\n")


def parse_destination(line: str, start: int):
    """Parse an inline Markdown link destination + optional title starting right after ']('."""
    pos, n = start, len(line)
    while pos < n and line[pos] in " \t":
        pos += 1
    if pos >= n:
        return None, start
    if line[pos] == "<":
        pos += 1
        begin = pos
        while pos < n:
            if line[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if line[pos] == ">":
                break
            pos += 1
        if pos >= n or line[pos] != ">":
            return None, start
        dest = line[begin:pos]
        pos += 1
    else:
        depth, begin = 0, pos
        while pos < n:
            ch = line[pos]
            if ch == "\\" and pos + 1 < n:
                pos += 2
                continue
            if ch in " \t":
                break
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            pos += 1
        dest = line[begin:pos]

    while pos < n and line[pos] in " \t":
        pos += 1

    if pos < n and line[pos] in "\"'(":
        close_ch = ")" if line[pos] == "(" else line[pos]
        pos += 1
        while pos < n:
            if line[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if line[pos] == close_ch:
                pos += 1
                break
            pos += 1
        else:
            return None, start
        while pos < n and line[pos] in " \t":
            pos += 1

    if pos < n and line[pos] == ")":
        return dest, pos + 1
    return None, start


def _has_matching_ticks_in_block(vis_lines: list, vis_idx: int, char_pos: int, run_len: int) -> bool:
    if _find_matching_ticks_in_line(vis_lines[vis_idx][1], char_pos, run_len) != -1:
        return True
    for k in range(vis_idx + 1, len(vis_lines)):
        _, nxt_line, nxt_interrupted = vis_lines[k]
        if nxt_interrupted or not nxt_line.strip():
            break
        if _find_matching_ticks_in_line(nxt_line, 0, run_len) != -1:
            return True
    return False


def scan_inline_links(line: str, open_code_ticks: int, vis_lines: list = None, vis_idx: int = 0):
    """Single-pass Markdown link scanner tracking multiline inline code spans and link titles."""
    dests = []
    bracket_stack = []
    i = 0
    n = len(line)
    while i < n:
        if open_code_ticks > 0:
            if line[i] == "`":
                j = i
                while j < n and line[j] == "`":
                    j += 1
                if (j - i) == open_code_ticks:
                    open_code_ticks = 0
                i = j
            else:
                i += 1
            continue

        ch = line[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            run_len = j - i
            if vis_lines is not None:
                has_closer = _has_matching_ticks_in_block(vis_lines, vis_idx, j, run_len)
            else:
                has_closer = _find_matching_ticks_in_line(line, j, run_len) != -1
            if has_closer:
                open_code_ticks = run_len
            i = j
            continue
        if ch == "[":
            bracket_stack.append(i)
            i += 1
            continue
        if ch == "]" and bracket_stack:
            bracket_stack.pop()
            if i + 1 < n and line[i + 1] == "(":
                dest, end_pos = parse_destination(line, i + 2)
                if dest is not None:
                    dests.append(dest)
                    i = end_pos
                    continue
            i += 1
            continue
        i += 1
    return dests, open_code_ticks


def resolve_local_target(source_rel: str, raw_target: str):
    """Resolve a Markdown local link destination relative to source_rel (pure lexical, no I/O)."""
    target = raw_target.strip()
    if not target or SCHEME_RE.match(target):
        return None, None
    target_unescaped = re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", target)
    path_part, _, fragment = target_unescaped.partition("#")
    path_part = unquote(path_part.partition("?")[0])
    if path_part.startswith("/"):
        return None, None
    if not path_part:
        resolved = source_rel
    else:
        base_dir = posixpath.dirname(source_rel)
        joined = f"{base_dir}/{path_part}" if base_dir else path_part
        parts = []
        for seg in joined.split("/"):
            if seg in ("", "."):
                continue
            if seg == "..":
                if not parts:
                    return None, None
                parts.pop()
            else:
                parts.append(seg)
        if not parts:
            return None, None
        resolved = "/".join(parts)
    return resolved, fragment


def _strip_inline_links(text):
    parts, end = [], 0
    for label in _LABEL_RE.finditer(text):
        if label.start() < end:
            continue
        dest, stop = parse_destination(text, label.end())
        if dest is not None:
            parts.extend((text[end:label.start()], label[0].lstrip("!")[1:-2]))
            end = stop
    return "".join(parts) + text[end:]


def heading_text(raw):
    """Extract plain visible heading text matching ssot-check.py's heading_text()."""
    cleaned = _ATX_SUFFIX_RE.sub("", _ATX_PREFIX_RE.sub("", raw.strip())).strip()
    code = []

    def protect(match):
        value = match[2]
        if value.startswith(" ") and value.endswith(" ") and value.strip(" "):
            value = value[1:-1]
        code.append(value)
        return f"\0{len(code) - 1}\0"

    text = _CODE_RE.sub(protect, cleaned.replace("\0", "\ufffd"))
    text = _strip_inline_links(text)
    text = re.sub(r"(\*\*|\*|~~)(\S(?:.*?\S)?)\1", r"\2", text)
    text = re.sub(r"(?<!\w)(__|_)(\S(?:.*?\S)?)\1(?!\w)", r"\2", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\0(\d+)\0", lambda m: code[int(m[1])], text).strip()


def gfm_slug(raw_heading):
    """Generate a GFM/CJK anchor slug matching ssot-check.py's slug(heading_text(...))."""
    plain = heading_text(raw_heading)
    return "".join(
        c for c in plain.lower()
        if c in " -" or category(c)[0] in "LM" or category(c) in ("Nd", "Nl", "Pc")
    ).replace(" ", "-")


def find_checker(tools_dir):
    """Locate ssot-check.py via SSOT_SKILLS_DIR or beside tools_dir."""
    rel = Path("ssot-doctor/assets/scripts/ssot-check.py")
    candidates = []
    skills_env = os.environ.get("SSOT_SKILLS_DIR")
    if skills_env:
        candidates.append(Path(skills_env) / rel)
    base = Path(tools_dir).resolve().parent
    candidates.extend([base / "skills" / rel, base / rel])
    for cand in candidates:
        if cand.is_file():
            return cand
    return None
