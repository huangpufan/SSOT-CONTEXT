#!/usr/bin/env -S python3 -IS
"""Discover nested SSOT spaces, active layer chains, and cross-layer checks.

Confined, read-only topology inspection with no model calls or third-party deps.
Respects --exclude and restricted/skill/cold directories before opening them.
Within one Git repository, running without --root from a subdirectory also
inspects governing ancestor entries along the path to the Git root without
scanning unrelated sibling directories. Explicit --root never reads above --root.
Exit 0 for complete scan (and all --check passes), 1 if --check fails,
2 for usage errors, 3 for coverage gaps or incomplete checks.
"""
import argparse
from contextlib import contextmanager
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import sys
from urllib.parse import unquote

SKIP = {
    ".git", "node_modules", ".venv", "venv", "dist", "build",
    "__pycache__", ".ssot-work", "restricted", ".ssh", ".aws", ".gnupg",
}
SKILL_HOSTS = {".agents", ".claude", ".codex", ".dsh", ".cursor", ".windsurf", ".gemini"}
COLD_DIRS = {"decisions", "archive", "archives", "history", "历史记录"}
COLD_ZH_TOKENS = ("决策历史", "历史记录", "历史归档")
COLD_ZH_EXACT = {"历史", "归档"}
INSTRUCTION_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".cursor/rules/ssot.mdc",
    ".cursorrules",
    ".windsurf/rules/ssot.md",
    ".windsurfrules",
    ".github/copilot-instructions.md",
)
V2_LEDGERS = ("STATUS.md", "HISTORY.md")
FILE_LIMIT = 4 * 1024 * 1024
PROBE_LIMIT = 4096

CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")
FM_LINE_RE = re.compile(r"^([A-Za-z_][\w-]*):[ \t]*(.*?)[ \t]*$")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
LABEL_RE = re.compile(r"!?\[(?:[^\[\]\\]|\\.|\[[^\]]*\])*\]\(")
LINK_END_RE = re.compile(r"""[ \t]*(?:(?:"[^"]*"|'[^']*'|\([^)]*\))[ \t]*)?\)""")
REFDEF_RE = re.compile(r"^ {0,3}\[(?!\^)([^\]]+)\]:[ \t]*(<[^>]*>|\S+)")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
RULE_HEADINGS = ("invariants", "不变量", "保护规则")
ID_PAT = r"[A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-\d+"
RULE_ID_RE = re.compile(f"^{ID_PAT}$")
SEPARATOR_RE = re.compile(r"^:?-{3,}:?$")
BLOCK_BEGIN_RE = re.compile(r"^<!-- SSOT-(?:CONTEXT|SKILL):BEGIN -->$", re.M)
GIT_ROUTING_ENV = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_SHALLOW_FILE", "GIT_PREFIX", "GIT_IMPLICIT_WORK_TREE",
}


def safe(text):
    return CONTROLS.sub(lambda m: ascii(m[0])[1:-1], str(text))


def is_cold_dir(part):
    low = part.lower()
    return (
        low in COLD_DIRS
        or re.sub(r"^\d+[-_.\s]+", "", low) in COLD_ZH_EXACT
        or low.endswith("归档")
        or any(tok in low for tok in COLD_ZH_TOKENS)
    )


def relative(value):
    if not value or os.path.isabs(value) or CONTROLS.search(value):
        raise ValueError(f"expected a clean relative path: {value!r}")
    norm = posixpath.normpath(value.replace("\\", "/"))
    if norm == ".." or norm.startswith("../"):
        raise ValueError(f"path escapes root: {value!r}")
    return norm


def match_glob(path, pattern):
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


def is_excluded(path, excludes):
    parts = [p for p in path.split("/") if p not in ("", ".")]
    if not parts:
        return False
    name = parts[-1]
    if name in SKIP or is_cold_dir(name):
        return True
    if len(parts) >= 2 and parts[-2] in SKILL_HOSTS and name in {"skills", "ssot-tools"}:
        return True
    return bool(excludes) and any(match_glob(path, pat) for pat in excludes)


@contextmanager
def open_dir(base_fd, rel_path):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | getattr(os, "O_NONBLOCK", 0)
    fd = os.dup(base_fd)
    try:
        for part in rel_path.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                raise ValueError("parent traversal denied")
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        yield fd
    finally:
        os.close(fd)


def read_confined(root_fd, rel_path, limit=FILE_LIMIT):
    parent, name = posixpath.split(rel_path)
    with open_dir(root_fd, parent) as fd:
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
        f = os.open(name, flags, dir_fd=fd)
        try:
            st = os.fstat(f)
            if not stat.S_ISREG(st.st_mode):
                raise ValueError("not a regular file")
            cap = min(st.st_size, limit)
            if st.st_size > limit and limit == FILE_LIMIT:
                raise ValueError("file exceeds size limit")
            with os.fdopen(os.dup(f), "rb") as stream:
                data = stream.read(cap + (1 if limit == FILE_LIMIT else 0))
            if limit == FILE_LIMIT and len(data) > limit:
                raise ValueError("file exceeds size limit")
            return data.decode("utf-8", errors="replace").removeprefix("\ufeff")
        finally:
            os.close(f)


def stat_confined(root_fd, rel_path):
    parent, name = posixpath.split(rel_path)
    with open_dir(root_fd, parent) as fd:
        return os.stat(name, dir_fd=fd, follow_symlinks=False)


def front_matter(text):
    lines = text.splitlines()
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


def _strip_comments(line, in_comment):
    prose = CODE_RE.sub(lambda m: " " * len(m.group(0)), line) if "<!--" in line else line
    out, pos = [], 0
    while pos <= len(line):
        if in_comment:
            end = line.find("-->", pos)
            if end == -1:
                return "".join(out), True
            pos, in_comment = end + 3, False
        else:
            begin = prose.find("<!--", pos)
            if begin == -1:
                out.append(line[pos:])
                break
            out.append(line[pos:begin])
            pos, in_comment = begin + 4, True
    return "".join(out), in_comment


def visible_lines(text):
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    fence, in_comment = None, False
    for idx in range(start, len(lines)):
        line = lines[idx]
        if fence is None and not in_comment:
            m = FENCE_RE.match(line)
            if m and (m.group(1)[0] != "`" or "`" not in line[m.end():]):
                fence = m.group(1)
                continue
        elif fence is not None:
            m = FENCE_RE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip()[len(m.group(1)):].strip():
                fence = None
            continue
        vis, in_comment = _strip_comments(line, in_comment)
        yield idx + 1, vis


def _parse_dest(line, start):
    pos, n = start, len(line)
    while pos < n and line[pos] in " \t":
        pos += 1
    if pos < n and line[pos] == "<":
        end = line.find(">", pos)
        if end == -1:
            return None
        dest, pos = line[pos + 1:end], end + 1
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
    end = LINK_END_RE.match(line, pos)
    return (dest, end.end()) if end else None


def extract_links(text):
    targets = []
    for _, line in visible_lines(text):
        clean = CODE_RE.sub(lambda m: " " * len(m.group(0)), line)
        end = 0
        for m in LABEL_RE.finditer(clean):
            if m.start() < end:
                continue
            parsed = _parse_dest(clean, m.end())
            if parsed:
                dest, end = parsed
                targets.append(dest.strip())
        ref = REFDEF_RE.match(clean)
        if ref:
            targets.append(ref.group(2).strip("<>").strip())
    return targets


def resolve_rel_link(source_rel, raw_target):
    tgt = raw_target.strip()
    if not tgt or SCHEME_RE.match(tgt):
        return None
    tgt = re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", tgt)
    path_part = unquote(tgt.partition("#")[0].partition("?")[0])
    if not path_part:
        return source_rel
    if path_part.startswith("/"):
        return None
    base = posixpath.dirname(source_rel)
    joined = posixpath.join(base, path_part) if base else path_part
    return posixpath.normpath(joined)


def parse_invariants(text):
    """Return (active_ids, retired_ids, inv_section_links) from Markdown text."""
    lines = list(visible_lines(text))
    in_inv = False
    inv_level = 0
    active_ids, retired_ids, inv_links = [], [], []
    refdefs = {}
    for _, line in lines:
        m = REFDEF_RE.match(line)
        if m:
            refdefs[m.group(1).lower()] = m.group(2).strip("<>")
    for _, line in lines:
        hm = HEADING_RE.match(line)
        if hm:
            lvl = len(hm.group(1))
            title = re.sub(r"^[\d.)\s]+", "", (hm.group(2) or "").strip()).lower()
            if title.startswith(RULE_HEADINGS):
                in_inv, inv_level = True, lvl
            elif in_inv and lvl <= inv_level:
                in_inv = False
            continue
        if not in_inv:
            continue
        stripped = line.strip()
        if stripped.startswith("|") or re.search(r"(?<!\\)\|", CODE_RE.sub("", stripped)):
            raw = stripped.strip("|")
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", raw)]
            if len(cells) == 6:
                ident = cells[0].strip("`* ")
                status = cells[4].strip("`* ").lower()
                if RULE_ID_RE.match(ident):
                    if status == "retired":
                        retired_ids.append(ident)
                    elif status in ("confirmed", "candidate"):
                        active_ids.append(ident)
            continue
        clean = CODE_RE.sub(lambda m: " " * len(m.group(0)), line)
        end = 0
        for m in LABEL_RE.finditer(clean):
            if m.start() < end:
                continue
            parsed = _parse_dest(clean, m.end())
            if parsed:
                dest, end = parsed
                inv_links.append(dest.strip())
        for label, alt in re.findall(r"\[([^\]]+)\]\[([^\]]*)\]", clean):
            dest = refdefs.get((alt or label).lower())
            if dest:
                inv_links.append(dest.strip())
    return active_ids, retired_ids, inv_links


def parse_shard_ids(text):
    active_ids, retired_ids = [], []
    for _, line in visible_lines(text):
        stripped = line.strip()
        if "|" not in stripped:
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", stripped.strip("|"))]
        if len(cells) == 6:
            ident = cells[0].strip("`* ")
            status = cells[4].strip("`* ").lower()
            if RULE_ID_RE.match(ident):
                if status == "retired":
                    retired_ids.append(ident)
                elif status in ("confirmed", "candidate"):
                    active_ids.append(ident)
    return active_ids, retired_ids


def scope_dir_for_entry(entry_rel):
    parts = entry_rel.split("/")
    if len(parts) >= 2 and parts[-1].lower() == "readme.md" and parts[-2] == "SSOT":
        return "/".join(parts[:-2]) or "."
    return posixpath.dirname(entry_rel) or "."


def is_descendant_dir(child_dir, ancestor_dir):
    if ancestor_dir == child_dir:
        return True
    if ancestor_dir == ".":
        return True
    return child_dir.startswith(ancestor_dir + "/")


def path_in_scope(target_rel, scope_dir):
    if scope_dir == ".":
        return True
    return target_rel == scope_dir or target_rel.startswith(scope_dir + "/")


def detect_enclosing_git_root(cwd_path):
    """Return realpath of enclosing Git repo root if cwd is inside a Git worktree."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ROUTING_ENV}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    try:
        res = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-C", str(cwd_path), "rev-parse", "--show-toplevel"],
            env=env, capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if res.returncode != 0:
        return None
    top = res.stdout.strip()
    return os.path.realpath(top) if top and os.path.isdir(top) else None


def discover_spaces(root_fd, excludes, errors, *, walk_subtree=".", ancestor_only_dirs=()):
    """Discover all SSOT space entries, nested .git boundaries, and skill roots under root_fd.

    If ancestor_only_dirs is given, only checks standard entry candidates in those
    ancestor directories (never scanning their unrelated sibling subdirectories),
    plus full confined traversal inside walk_subtree.
    """
    entries = {}
    git_roots = set()
    skill_roots = set()

    def probe_candidate_md(rel_path):
        if rel_path in entries or is_excluded(rel_path, excludes):
            return
        try:
            head = read_confined(root_fd, rel_path, limit=PROBE_LIMIT)
        except (OSError, ValueError) as exc:
            errors.append(f"{rel_path}: {exc}")
            return
        fm = front_matter(head)
        fmt = fm.get("ssot_format")
        if fm.get("ssot_tier", "").lower() == "cold" or fm.get("ssot_register") == "shard":
            return
        parts = rel_path.split("/")
        if "invariants" in [p.lower() for p in parts[:-1]]:
            return
        if fmt in ("4", "5", "2", "3"):
            entries[rel_path] = {"entry": rel_path, "format": fmt, "front_matter": fm}
            return
        # Legacy markerless v2 SSOT/README.md with sibling STATUS.md or HISTORY.md
        if len(parts) >= 2 and parts[-1] == "README.md" and parts[-2] == "SSOT":
            parent_dir = posixpath.dirname(rel_path)
            for ledger in V2_LEDGERS:
                lpath = posixpath.join(parent_dir, ledger)
                try:
                    st = stat_confined(root_fd, lpath)
                    if stat.S_ISREG(st.st_mode):
                        entries[rel_path] = {"entry": rel_path, "format": "2", "front_matter": fm}
                        return
                except (OSError, ValueError):
                    pass

    def check_dir_markers(dir_rel, names):
        if ".git" in names:
            git_roots.add(dir_rel)
        for host in SKILL_HOSTS:
            if host in names:
                sdir = posixpath.join(dir_rel, host, "skills") if dir_rel != "." else f"{host}/skills"
                try:
                    with open_dir(root_fd, sdir) as sfd:
                        if any(n.startswith("ssot-") for n in os.listdir(sfd)):
                            skill_roots.add(dir_rel)
                            break
                except (OSError, ValueError):
                    pass

    # Ancestor-only checks (strictly no sibling scanning!)
    for anc in ancestor_only_dirs:
        if anc != "." and is_excluded(anc, excludes):
            continue
        try:
            with open_dir(root_fd, anc) as afd:
                names = set(os.listdir(afd))
        except (OSError, ValueError) as exc:
            errors.append(f"{anc}: {exc}")
            continue
        check_dir_markers(anc, names)
        for cand in ("SSOT/README.md", "CONTEXT.md", "README.md"):
            rel = posixpath.join(anc, cand) if anc != "." else cand
            if cand == "SSOT/README.md":
                if "SSOT" not in names:
                    continue
                try:
                    st = stat_confined(root_fd, rel)
                    if stat.S_ISREG(st.st_mode):
                        probe_candidate_md(rel)
                except (OSError, ValueError):
                    pass
            elif cand in names:
                try:
                    st = stat_confined(root_fd, rel)
                    if stat.S_ISREG(st.st_mode):
                        probe_candidate_md(rel)
                except (OSError, ValueError):
                    pass

    # Confined iterative walk inside walk_subtree
    start = relative(walk_subtree) if walk_subtree != "." else "."
    visited = set()
    stack = [start]
    while stack:
        cur = stack.pop()
        if cur in visited:
            continue
        visited.add(cur)
        if cur != "." and is_excluded(cur, excludes):
            continue
        try:
            with open_dir(root_fd, cur) as dfd:
                raw_entries = list(os.scandir(dfd))
        except (OSError, ValueError) as exc:
            errors.append(f"{cur}: {exc}")
            continue
        names = {e.name for e in raw_entries}
        check_dir_markers(cur, names)
        for de in sorted(raw_entries, key=lambda e: e.name):
            rel = de.name if cur == "." else f"{cur}/{de.name}"
            if is_excluded(rel, excludes):
                continue
            try:
                if de.is_symlink():
                    continue
                if de.is_dir(follow_symlinks=False):
                    stack.append(rel)
                elif de.is_file(follow_symlinks=False) and de.name.lower().endswith(".md"):
                    probe_candidate_md(rel)
            except (OSError, ValueError) as exc:
                errors.append(f"{rel}: {exc}")

    return entries, git_roots, skill_roots


def nearest_git_root(scope_dir, git_roots):
    best = None
    for gr in git_roots:
        if is_descendant_dir(scope_dir, gr):
            if best is None or (best == "." and gr != ".") or len(gr) > len(best):
                best = gr
    return best


def enrich_space(root_fd, space, all_entries, git_roots, excludes, errors):
    entry = space["entry"]
    scope_dir = scope_dir_for_entry(entry)
    space["scope_dir"] = scope_dir
    space["git_root"] = nearest_git_root(scope_dir, git_roots)
    space["nested_git_repo"] = bool(space["git_root"] and space["git_root"] != "." and space["git_root"] == scope_dir)
    fm = space["front_matter"]
    space["language"] = fm.get("language", "")
    space["declared_parent_raw"] = fm.get("parent", "")

    try:
        full_text = read_confined(root_fd, entry)
    except (OSError, ValueError) as exc:
        errors.append(f"{entry}: {exc}")
        full_text = ""

    raw_links = extract_links(full_text)
    resolved_links = []
    for raw in raw_links:
        res = resolve_rel_link(entry, raw)
        if res:
            resolved_links.append(res)
    space["links"] = resolved_links

    active_ids, retired_ids, inv_links = parse_invariants(full_text)
    shards = []
    seen_shards = set()
    for raw in inv_links:
        res = resolve_rel_link(entry, raw)
        if not res or res == entry or res.startswith("..") or not res.lower().endswith(".md"):
            continue
        if res in seen_shards or is_excluded(res, excludes):
            continue
        try:
            st = stat_confined(root_fd, res)
            if not stat.S_ISREG(st.st_mode):
                continue
            stext = read_confined(root_fd, res)
        except (OSError, ValueError):
            continue
        sfm = front_matter(stext)
        is_inv_dir = "invariants" in [p.lower() for p in res.split("/")[:-1]]
        if is_inv_dir or sfm.get("ssot_register") == "shard":
            seen_shards.add(res)
            shards.append(res)
            stem = posixpath.splitext(posixpath.basename(res))[0].lower()
            is_cold_shard = sfm.get("ssot_tier", "").lower() == "cold" or stem in ("retired", "archive", "history")
            if not is_cold_shard:
                sa, sr = parse_shard_ids(stext)
                active_ids.extend(sa)
                retired_ids.extend(sr)
    space["shards"] = sorted(shards)
    space["active_invariants"] = sorted(set(active_ids))
    space["retired_invariants"] = sorted(set(retired_ids))

    # Inspect instruction files at scope_dir
    inst_files = []
    inst_links = set()
    for name in INSTRUCTION_FILES:
        irel = name if scope_dir == "." else f"{scope_dir}/{name}"
        if is_excluded(irel, excludes):
            continue
        try:
            st = stat_confined(root_fd, irel)
            if not stat.S_ISREG(st.st_mode):
                continue
            itext = read_confined(root_fd, irel)
        except (OSError, ValueError):
            continue
        has_block = bool(BLOCK_BEGIN_RE.search(itext))
        ilinks = []
        for raw in extract_links(itext):
            res = resolve_rel_link(irel, raw)
            if res:
                ilinks.append(res)
                inst_links.add(res)
        inst_files.append({"path": irel, "has_managed_block": has_block, "links": ilinks})
    space["instruction_files"] = inst_files
    space["_inst_links"] = inst_links
    space["parent"] = None
    space["parent_binding"] = None
    space["external_parent"] = None
    space["children"] = []


def build_topology(root_fd, excludes, errors, *, walk_subtree=".", ancestor_only_dirs=()):
    raw_entries, git_roots, skill_roots = discover_spaces(
        root_fd, excludes, errors, walk_subtree=walk_subtree, ancestor_only_dirs=ancestor_only_dirs
    )
    spaces = {k: dict(v) for k, v in sorted(raw_entries.items())}
    for sp in spaces.values():
        enrich_space(root_fd, sp, spaces, git_roots, excludes, errors)

    diagnostics = []

    # 1. Resolve parent pointers (explicit frontmatter `parent:` first, then directory containment)
    for entry, sp in spaces.items():
        raw_parent = sp["declared_parent_raw"]
        if raw_parent:
            if SCHEME_RE.match(raw_parent) or raw_parent.startswith("/"):
                diagnostics.append({
                    "kind": "invalid_parent",
                    "severity": "warn",
                    "space": entry,
                    "message": f"parent '{raw_parent}' should be a relative path to a governing SSOT entry",
                })
            else:
                res = resolve_rel_link(entry, raw_parent)
                if res and (res == ".." or res.startswith("../")):
                    sp["external_parent"] = raw_parent
                    sp["parent_binding"] = "external_parent"
                    diagnostics.append({
                        "kind": "external_parent",
                        "severity": "info",
                        "space": entry,
                        "target": raw_parent,
                        "message": f"declared parent '{raw_parent}' sits outside --root; re-run from the governing parent root or inspect within authorization",
                    })
                elif res in spaces and res != entry:
                    sp["parent"] = res
                    sp["parent_binding"] = "explicit_parent"
                elif res == entry:
                    diagnostics.append({
                        "kind": "parent_cycle",
                        "severity": "error",
                        "space": entry,
                        "message": f"parent '{raw_parent}' points to itself",
                    })
                else:
                    diagnostics.append({
                        "kind": "invalid_parent",
                        "severity": "error",
                        "space": entry,
                        "target": raw_parent,
                        "message": f"declared parent '{raw_parent}' does not resolve to an SSOT entry in scope",
                    })

        if sp["parent"] is None and sp["external_parent"] is None:
            # Find nearest strict ancestor space by scope_dir
            candidates = []
            for other_entry, other in spaces.items():
                if other_entry == entry:
                    continue
                if other["scope_dir"] != sp["scope_dir"] and is_descendant_dir(sp["scope_dir"], other["scope_dir"]):
                    depth = 0 if other["scope_dir"] == "." else len(other["scope_dir"].split("/"))
                    candidates.append((depth, other_entry))
            if candidates:
                candidates.sort(key=lambda item: (-item[0], item[1]))
                p_entry = candidates[0][1]
                p_space = spaces[p_entry]
                same_git = (sp["git_root"] == p_space["git_root"])
                parent_links_child = (entry in p_space["links"] or sp["scope_dir"] in p_space["links"])
                child_links_parent = (p_entry in sp["links"] or p_entry in sp["_inst_links"])
                sp["parent"] = p_entry
                if same_git:
                    sp["parent_binding"] = "directory_ancestor"
                elif parent_links_child or child_links_parent:
                    sp["parent_binding"] = "linked_cross_repo"
                else:
                    sp["parent_binding"] = "enclosing_unlinked"

    # 2. Cycle detection on resolved parent pointers
    for entry in spaces:
        seen = [entry]
        cur = spaces[entry]["parent"]
        while cur:
            if cur in seen:
                diagnostics.append({
                    "kind": "parent_cycle",
                    "severity": "error",
                    "space": entry,
                    "message": "parent cycle detected: " + " -> ".join(seen + [cur]),
                })
                spaces[entry]["parent"] = None
                break
            seen.append(cur)
            cur = spaces[cur]["parent"] if cur in spaces else None

    # 3. Populate children lists & compute depths
    for entry, sp in spaces.items():
        p = sp["parent"]
        if p and p in spaces:
            spaces[p]["children"].append(entry)
    for sp in spaces.values():
        sp["children"].sort()
        depth = 0
        cur = sp["parent"]
        while cur and cur in spaces:
            depth += 1
            cur = spaces[cur]["parent"]
        sp["depth"] = depth

    # 4. Cross-layer diagnostics (symmetry, duplicate IDs, nested Git skill boundaries)
    for entry, sp in spaces.items():
        p_entry = sp["parent"]
        if p_entry and p_entry in spaces:
            p_sp = spaces[p_entry]
            child_links_parent = (
                sp["parent_binding"] == "explicit_parent"
                or p_entry in sp["links"]
                or p_entry in sp["_inst_links"]
            )
            parent_links_child = (entry in p_sp["links"] or sp["scope_dir"] in p_sp["links"])
            if not child_links_parent:
                diagnostics.append({
                    "kind": "missing_parent_backlink",
                    "severity": "info",
                    "space": entry,
                    "parent": p_entry,
                    "message": f"{entry} has no parent: frontmatter or link to governing parent {p_entry} (a session launched in {sp['scope_dir']} may miss upper constraints)",
                })
            if not parent_links_child:
                diagnostics.append({
                    "kind": "unrouted_child",
                    "severity": "info",
                    "space": p_entry,
                    "child": entry,
                    "message": f"{p_entry} does not route to nested child space {entry} (a session launched in {p_sp['scope_dir']} may miss child constraints)",
                })
            # Check duplicate invariant IDs across the ancestor chain
            child_ids = set(sp["active_invariants"])
            anc = p_entry
            while anc and anc in spaces:
                overlap = sorted(child_ids & set(spaces[anc]["active_invariants"]))
                if overlap:
                    diagnostics.append({
                        "kind": "duplicate_chain_id",
                        "severity": "info",
                        "space": entry,
                        "ancestor": anc,
                        "ids": overlap,
                        "message": f"invariant ID(s) {', '.join(overlap)} appear in both {anc} and child {entry}; use distinct prefixes (e.g. TOP-01 vs subproject prefix) to avoid cross-layer ambiguity",
                    })
                anc = spaces[anc]["parent"]

        if sp["nested_git_repo"] and "." in skill_roots and sp["scope_dir"] not in skill_roots:
            diagnostics.append({
                "kind": "nested_git_skill_boundary",
                "severity": "info",
                "space": entry,
                "message": f"{sp['scope_dir']} is a nested Git repository while project skills exist only at workspace root; child-root sessions need --scope global or a child installation",
            })

    # Strip private helper fields
    clean_spaces = {}
    for entry, sp in spaces.items():
        clean = {k: v for k, v in sp.items() if not k.startswith("_") and k != "front_matter"}
        clean_spaces[entry] = clean

    return {
        "schema": 1,
        "spaces": clean_spaces,
        "roots": sorted(e for e, s in clean_spaces.items() if s["parent"] is None),
        "git_roots": sorted(git_roots),
        "skill_roots": sorted(skill_roots),
        "diagnostics": diagnostics,
    }


def resolve_active_chain(topology, targets):
    """Resolve the active layer chain (ancestors + nearest enclosing + touched children) for target paths."""
    spaces = topology["spaces"]
    if not targets:
        return {
            "targets": [],
            "active_chain": sorted(spaces.keys(), key=lambda e: (spaces[e]["depth"], e)),
            "skipped_siblings": [],
        }

    selected = set()
    for raw_t in targets:
        t = relative(raw_t)
        # Find deepest space(s) whose scope_dir contains t
        enclosing = []
        for entry, sp in spaces.items():
            if path_in_scope(t, sp["scope_dir"]):
                depth = 0 if sp["scope_dir"] == "." else len(sp["scope_dir"].split("/"))
                enclosing.append((depth, entry))
        if enclosing:
            max_depth = max(d for d, _ in enclosing)
            deepest = [e for d, e in enclosing if d == max_depth]
            for e in deepest:
                cur = e
                while cur and cur in spaces:
                    selected.add(cur)
                    cur = spaces[cur]["parent"]
        # Also include any child spaces whose scope_dir is inside t (e.g. target is a parent dir)
        for entry, sp in spaces.items():
            if t != "." and path_in_scope(sp["scope_dir"], t):
                cur = entry
                while cur and cur in spaces:
                    selected.add(cur)
                    cur = spaces[cur]["parent"]

    ordered = sorted(selected, key=lambda e: (spaces[e]["depth"], e))
    skipped = sorted(set(spaces.keys()) - selected)
    return {
        "targets": [relative(t) for t in targets],
        "active_chain": ordered,
        "skipped_siblings": skipped,
    }


def is_entry_file(root_fd, rel, excludes=()):
    """Return True if rel is a confined regular Markdown file declaring ssot_format 2-5."""
    rel = relative(rel)
    if not rel or rel == "." or rel.startswith("..") or not rel.lower().endswith(".md"):
        return False
    if is_excluded(rel, excludes):
        return False
    try:
        st = stat_confined(root_fd, rel)
        if not stat.S_ISREG(st.st_mode):
            return False
        head = read_confined(root_fd, rel, limit=8192)
    except (OSError, ValueError):
        return False
    fm = front_matter(head)
    return fm.get("ssot_format", "") in {"2", "3", "4", "5"}


def focused_chain(root_fd, targets, excludes, errors):
    """Resolve active layer chain for targets in O(depth) without opening unrelated sibling directories."""
    norm_targets = [relative(t) for t in targets]
    ancestors_set = {"."}
    walk_dirs = []
    for t in norm_targets:
        # Probe deepest existing directory along target (never add a regular file as a directory!)
        cur = t
        found_dir = None
        while cur and cur != ".":
            try:
                st = stat_confined(root_fd, cur)
                if stat.S_ISDIR(st.st_mode):
                    found_dir = cur
                    break
            except (OSError, ValueError):
                pass
            cur = posixpath.dirname(cur) or "."
        if found_dir:
            walk_dirs.append(found_dir)
            parts = found_dir.split("/")
            for i in range(1, len(parts) + 1):
                ancestors_set.add("/".join(parts[:i]))
        else:
            # Target may be a non-existent path; walk up its parent directories that do exist
            cur = posixpath.dirname(t) or "."
            while cur and cur != ".":
                try:
                    st = stat_confined(root_fd, cur)
                    if stat.S_ISDIR(st.st_mode):
                        parts = cur.split("/")
                        for i in range(1, len(parts) + 1):
                            ancestors_set.add("/".join(parts[:i]))
                        break
                except (OSError, ValueError):
                    pass
                cur = posixpath.dirname(cur) or "."
    # Check ancestor entries along target path(s), then follow explicit `parent:` links if inside root
    anc_list = sorted(ancestors_set, key=lambda d: (0 if d == "." else len(d.split("/")), d))
    raw_entries, git_roots, skill_roots = discover_spaces(
        root_fd, excludes, errors, walk_subtree=walk_dirs[0] if len(walk_dirs) == 1 else ".",
        ancestor_only_dirs=tuple(anc_list) if len(walk_dirs) == 1 else (),
    )
    if len(walk_dirs) > 1:
        # Multiple focus targets: scan only each target's ancestor chain + subtree
        raw_entries, git_roots, skill_roots = {}, set(), set()
        for wd in sorted(set(walk_dirs)):
            re_i, gr_i, sr_i = discover_spaces(root_fd, excludes, errors, walk_subtree=wd, ancestor_only_dirs=tuple(anc_list))
            raw_entries.update(re_i)
            git_roots.update(gr_i)
            skill_roots.update(sr_i)
    elif not walk_dirs:
        raw_entries, git_roots, skill_roots = discover_spaces(
            root_fd, excludes, errors, walk_subtree=".", ancestor_only_dirs=()
        )
    spaces = {k: dict(v) for k, v in sorted(raw_entries.items())}
    for sp in spaces.values():
        enrich_space(root_fd, sp, spaces, git_roots, excludes, errors)
    # Build minimal parent links inside discovered spaces
    for entry, sp in spaces.items():
        raw_p = sp["declared_parent_raw"]
        if raw_p and not SCHEME_RE.match(raw_p) and not raw_p.startswith("/"):
            res = resolve_rel_link(entry, raw_p)
            if res in spaces and res != entry:
                sp["parent"] = res
                sp["parent_binding"] = "explicit_parent"
        if sp["parent"] is None:
            cands = [
                (0 if o["scope_dir"] == "." else len(o["scope_dir"].split("/")), oe)
                for oe, o in spaces.items()
                if oe != entry and o["scope_dir"] != sp["scope_dir"] and is_descendant_dir(sp["scope_dir"], o["scope_dir"])
            ]
            if cands:
                cands.sort(key=lambda item: (-item[0], item[1]))
                sp["parent"] = cands[0][1]
                sp["parent_binding"] = "directory_ancestor"
    for sp in spaces.values():
        depth, cur, seen = 0, sp["parent"], {sp["entry"]}
        while cur and cur in spaces and cur not in seen:
            seen.add(cur)
            depth += 1
            cur = spaces[cur]["parent"]
        sp["depth"] = depth
    topo = {"spaces": spaces}
    focus = resolve_active_chain(topo, norm_targets)
    return topo, focus


def find_checker():
    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / "skills/ssot-doctor/assets/scripts/ssot-check.py",
        here.parent / "ssot-doctor/assets/scripts/ssot-check.py",
    ]
    if os.environ.get("SSOT_SKILLS_DIR"):
        candidates.insert(0, Path(os.environ["SSOT_SKILLS_DIR"]) / "ssot-doctor/assets/scripts/ssot-check.py")
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def run_layer_checks(root_abs, topology, active_entries, since):
    checker = find_checker()
    if checker is None:
        return {"available": False, "exit_code": 3, "results": [], "error": "ssot-check.py not found"}
    results = []
    worst = 0
    for entry in active_entries:
        sp = topology["spaces"][entry]
        target = os.path.join(root_abs, entry)
        if sp["format"] == "4" and posixpath.basename(entry) == "README.md" and posixpath.basename(posixpath.dirname(entry)) == "SSOT":
            arg_target = os.path.dirname(target)
        else:
            arg_target = target
        cmd = [sys.executable, "-B", str(checker), arg_target, "--json"]
        if since and sp["format"] == "4" and sp["git_root"] == ".":
            cmd.extend(["--since", since])
        proc = subprocess.run(cmd, cwd=root_abs, capture_output=True, text=True, timeout=60, check=False)
        try:
            payload = json.loads(proc.stdout)
        except ValueError:
            payload = {"status": "UNCHECKED", "errors": 0, "warnings": 0, "unchecked": [proc.stderr.strip() or f"exit {proc.returncode}"], "findings": []}
        results.append({
            "entry": entry,
            "format": sp["format"],
            "exit_code": proc.returncode,
            "status": payload.get("status", "UNCHECKED"),
            "errors": payload.get("errors", 0),
            "warnings": payload.get("warnings", 0),
            "unchecked": payload.get("unchecked", []),
            "findings": payload.get("findings", []),
        })
        if proc.returncode == 3 or worst == 3:
            worst = 3 if (proc.returncode == 3 or worst == 3) else worst
        if proc.returncode == 1 and worst == 0:
            worst = 1
        elif proc.returncode not in (0, 1, 3):
            worst = 3
    return {"available": True, "exit_code": worst, "results": results}


def format_text(root_label, topology, focus, checks, errors):
    lines = []
    spaces = topology["spaces"]
    if not spaces:
        lines.append(f"No SSOT spaces discovered under {safe(root_label)}.")
    else:
        header = f"SSOT layers ({len(spaces)} space(s) under {safe(root_label)}):"
        if focus["targets"]:
            header += f" focus={', '.join(safe(t) for t in focus['targets'])}"
        lines.append(header)
        active_set = set(focus["active_chain"])
        for entry in focus["active_chain"]:
            sp = spaces[entry]
            indent = "  " * sp["depth"]
            tag = f"format {sp['format']}"
            if sp["nested_git_repo"]:
                tag += ", nested-git"
            inv_n = len(sp["active_invariants"])
            sh_n = len(sp["shards"])
            inv_desc = f"{inv_n} active invariant(s)" + (f" across {sh_n} shard(s)" if sh_n else "")
            via = f" <- {sp['parent']} ({sp['parent_binding']})" if sp["parent"] else (f" <- {sp['external_parent']} (external)" if sp["external_parent"] else " (root)")
            lines.append(f"{indent}- {safe(entry)} [{tag}; scope={safe(sp['scope_dir'])}; {inv_desc}]{safe(via)}")
            if sp["active_invariants"]:
                preview = ", ".join(sp["active_invariants"][:8])
                if len(sp["active_invariants"]) > 8:
                    preview += f", +{len(sp['active_invariants']) - 8} more"
                lines.append(f"{indent}  invariants: {safe(preview)}")
            if sp["instruction_files"]:
                inst_desc = ", ".join(
                    f"{safe(i['path'])}{'[managed]' if i['has_managed_block'] else ''}"
                    for i in sp["instruction_files"]
                )
                lines.append(f"{indent}  instructions: {inst_desc}")
        if focus["skipped_siblings"]:
            skipped = ", ".join(safe(s) for s in focus["skipped_siblings"][:6])
            if len(focus["skipped_siblings"]) > 6:
                skipped += f", +{len(focus['skipped_siblings']) - 6} more"
            lines.append(f"Skipped unrelated sibling space(s) ({len(focus['skipped_siblings'])}): {skipped}")

    if topology["diagnostics"]:
        lines.append("Diagnostics:")
        for d in topology["diagnostics"]:
            if focus["targets"]:
                related = {d.get("space"), d.get("parent"), d.get("child"), d.get("ancestor")}
                if not (related & set(focus["active_chain"])):
                    continue
            lines.append(f"  {d['severity'].upper():<5} [{d['kind']}] {safe(d['message'])}")

    if checks is not None:
        lines.append("Checks:")
        if not checks["available"]:
            lines.append(f"  UNCHECKED {safe(checks['error'])}")
        else:
            for res in checks["results"]:
                lines.append(
                    f"  {res['status']:<10} {safe(res['entry'])} "
                    f"({res['errors']} error(s), {res['warnings']} warning(s))"
                )
                for f in res["findings"]:
                    if f.startswith(("ERROR ", "WARN ")):
                        lines.append(f"    {safe(f)}")
                for u in res["unchecked"]:
                    lines.append(f"    UNCHECKED {safe(u)}")
    for err in sorted(set(errors)):
        lines.append(f"GAP: {safe(err)}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=lambda prog: argparse.HelpFormatter(prog, width=88))
    ap.add_argument("targets", nargs="*", help="optional target path(s) to compute the active layer chain")
    ap.add_argument("--root", default=None, help="authorized root (default: cwd; inside a Git repo without --root, checks governing ancestor entries up to Git root)")
    ap.add_argument("--exclude", action="append", default=[], help="prune a root-relative glob or basename (repeatable)")
    ap.add_argument("--check", action="store_true", help="run ssot-check.py across every active space in scope")
    ap.add_argument("--since", help="forward --since COMMIT to ssot-check.py (requires --check)")
    ap.add_argument("--json", action="store_true", help="emit structured JSON")
    args = ap.parse_args(argv)
    if args.since and not args.check:
        ap.error("--since requires --check")
    if not all(hasattr(os, flag) for flag in ("O_NOFOLLOW", "O_DIRECTORY")):
        ap.error("POSIX descriptor confinement is required")

    try:
        excludes = [relative(p.removesuffix("/**") or ".") for p in args.exclude]
        targets = [relative(t) for t in args.targets]
    except ValueError as exc:
        ap.error(safe(str(exc)))

    cwd_real = os.path.realpath(".")
    ancestor_only = ()
    walk_subtree = "."
    effective_targets = list(targets)
    if args.root is not None:
        if not args.root or ".." in args.root.split("/"):
            ap.error("invalid --root")
        root_abs = os.path.realpath(args.root)
        root_label = args.root
    else:
        git_top = detect_enclosing_git_root(cwd_real)
        if git_top and git_top != cwd_real and cwd_real.startswith(git_top + os.sep):
            rel_cwd = os.path.relpath(cwd_real, git_top).replace(os.sep, "/")
            root_abs = git_top
            root_label = os.path.relpath(git_top, cwd_real).replace(os.sep, "/")
            walk_subtree = rel_cwd
            parts = rel_cwd.split("/")
            ancestor_only = tuple(["."] + ["/".join(parts[:i]) for i in range(1, len(parts))])
            excludes = [
                pat if "/" not in pat else posixpath.normpath(posixpath.join(rel_cwd, pat))
                for pat in excludes
            ]
            if effective_targets:
                effective_targets = [posixpath.normpath(posixpath.join(rel_cwd, t)) for t in effective_targets]
            else:
                effective_targets = [rel_cwd]
        else:
            root_abs = cwd_real
            root_label = "."

    errors = []
    try:
        root_fd = os.open(root_abs, os.O_RDONLY | os.O_DIRECTORY)
    except OSError as exc:
        ap.error(safe(f"invalid root: {exc}"))
    try:
        topology = build_topology(
            root_fd, excludes, errors, walk_subtree=walk_subtree, ancestor_only_dirs=ancestor_only
        )
    finally:
        os.close(root_fd)

    focus = resolve_active_chain(topology, effective_targets)
    checks = run_layer_checks(root_abs, topology, focus["active_chain"], args.since) if args.check else None

    out = {
        "schema": 1,
        "root": root_label,
        "spaces": topology["spaces"],
        "roots": topology["roots"],
        "git_roots": topology["git_roots"],
        "skill_roots": topology["skill_roots"],
        "targets": focus["targets"],
        "active_chain": focus["active_chain"],
        "skipped_siblings": focus["skipped_siblings"],
        "diagnostics": topology["diagnostics"],
        "errors": sorted(set(errors)),
    }
    if checks is not None:
        out["checks"] = checks

    if args.json:
        print(json.dumps(out, sort_keys=True, ensure_ascii=True))
    else:
        print(format_text(root_label, topology, focus, checks, errors))

    has_cycle = any(d["kind"] == "parent_cycle" for d in topology["diagnostics"])
    if checks is not None:
        if checks["exit_code"] == 3 or errors:
            return 3
        if checks["exit_code"] == 1 or has_cycle:
            return 1
        return 0
    if errors:
        return 3
    if has_cycle:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
