"""Shared pure-Python parsing and lookup helpers for SSOT-CONTEXT CLI tools.

Zero third-party dependencies and zero model-context bytes (+0 B resident).
Loaded by sibling scripts via source execution so read-only runs write no
__pycache__ bytecode and remain compatible with `python3 -IS`.

Note: `skills/ssot-doctor/assets/scripts/ssot-check.py` stays standalone for
`--no-tools` installations; `tests/test-cross-tool-parity.py` verifies parity
between this module and `ssot-check.py`.
"""
import os
from pathlib import Path
import re
from unicodedata import category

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
_ATX_PREFIX_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+")
_ATX_SUFFIX_RE = re.compile(r"[ \t]+#+[ \t]*$")
_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_LABEL_RE = re.compile(r"!?\[(?:[^\[\]\\]|\\.|\[[^\]]*\])*\]\(")
_LINK_END_RE = re.compile(r"""[ \t]*(?:(?:"[^"]*"|'[^']*'|\([^)]*\))[ \t]*)?\)""")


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


def is_cold_shard(stem, tier=""):
    """Classify an invariant shard as cold, honoring explicit warm/hot/active override."""
    t = (tier or "").strip().lower()
    if t in WARM_TIERS:
        return False
    if t == "cold":
        return True
    s = stem.lower()
    return s in ("retired", "archive", "history") or s.startswith("retired") or s.endswith(("-retired", "_retired"))


def _parse_destination(line, start):
    pos, n = start, len(line)
    while pos < n and line[pos] in " \t":
        pos += 1
    if pos < n and line[pos] == "<":
        end = line.find(">", pos)
        if end == -1:
            return None
        pos = end + 1
    else:
        depth = 0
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
    end = _LINK_END_RE.match(line, pos)
    return end.end() if end else None


def _strip_inline_links(text):
    parts, end = [], 0
    for label in _LABEL_RE.finditer(text):
        if label.start() < end:
            continue
        stop = _parse_destination(text, label.end())
        if stop is not None:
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
