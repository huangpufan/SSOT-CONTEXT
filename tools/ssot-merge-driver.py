#!/usr/bin/env python3
"""Zero-token deterministic 3-way Git merge driver for SSOT Markdown tables and route lists.

Usage as a Git merge driver:
  git config merge.ssot-markdown.name "Deterministic SSOT Markdown merge driver"
  git config merge.ssot-markdown.driver "python3 tools/ssot-merge-driver.py %O %A %B"
  # In .gitattributes:
  # SSOT/README.md merge=ssot-markdown
  # SSOT/invariants/*.md merge=ssot-markdown

Resolves disjoint parallel additions/updates in 6-column Invariant register tables
(keyed by invariant ID) and 2-column Task route tables (keyed by task label), as well
as disjoint appended list bullets under ## Map / ## Open questions. Any conflicting
edit to the same ID/route/bullet, confirmed-row edit-vs-delete conflict, or overlapping
prose edit fails closed (exit 1) with standard conflict markers.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType


def _load_common():
    path = Path(__file__).resolve().with_name("_ssot_common.py")
    mod = ModuleType("_ssot_common")
    mod.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), mod.__dict__)
    return mod


_COMMON = _load_common()

SECTION_RE = re.compile(r"^(##\s+.+?)\s*$")
INV_HEADING_RE = re.compile(r"^##\s+(?:Invariants|不变量)\s*#*\s*$", re.I)
ROUTE_HEADING_RE = re.compile(r"^##\s+(?:Task routes|任务路由)\s*#*\s*$", re.I)
LIST_HEADING_RE = re.compile(r"^##\s+(?:Map|Open questions|文档地图|待决问题)\s*#*\s*$", re.I)
ID_RE = _COMMON.ID_RE
SEP_RE = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")


def split_cells(line: str):
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|")):
        return None
    out, cur, ticks, i = [], [], 0, 1
    while i < len(s) - 1:
        c = s[i]
        if c == "\\" and i + 1 < len(s) - 1:
            cur.append(s[i : i + 2])
            i += 2
            continue
        if c == "`":
            j = i
            while j < len(s) - 1 and s[j] == "`":
                j += 1
            n = j - i
            ticks = 0 if ticks == n else (n if not ticks else ticks)
            cur.append(s[i:j])
            i = j
            continue
        if c == "|" and not ticks:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur).strip())
    return out


def split_sections(text: str):
    """Split document into (preamble_lines, [(heading_line, body_lines), ...])."""
    lines = text.splitlines(keepends=True)
    preamble = []
    sections = []
    cur_h = None
    cur_body = []
    in_fence = False
    for ln in lines:
        stripped = ln.strip()
        if re.match(r"^(`{3,}|~{3,})", stripped):
            in_fence = not in_fence
        if not in_fence and SECTION_RE.match(stripped):
            if cur_h is not None:
                sections.append((cur_h, cur_body))
            cur_h = ln
            cur_body = []
        else:
            if cur_h is None:
                preamble.append(ln)
            else:
                cur_body.append(ln)
    if cur_h is not None:
        sections.append((cur_h, cur_body))
    return preamble, sections


def parse_single_table(lines, require_inv_id: bool = False):
    """Extract (prefix, header_lines, rows_dict, order, suffix, ncols) for a section with one GFM table."""
    i = 0
    while i < len(lines) and not lines[i].strip().startswith("|"):
        i += 1
    if i + 1 >= len(lines) or not SEP_RE.match(lines[i + 1].strip()):
        return None
    prefix = lines[:i]
    header = lines[i : i + 2]
    hdr_cells = split_cells(lines[i])
    if not hdr_cells:
        return None
    ncols = len(hdr_cells)
    j = i + 2
    rows = {}
    order = []
    while j < len(lines) and lines[j].strip().startswith("|"):
        cells = split_cells(lines[j])
        if not cells or len(cells) != ncols:
            return None
        raw_key = cells[0].strip("`* ")
        if require_inv_id and not ID_RE.fullmatch(raw_key):
            return None
        key = raw_key.lower()
        if key in rows:
            return None
        rows[key] = lines[j]
        order.append(key)
        j += 1
    suffix = lines[j:]
    # Ensure no second table lurks in suffix
    if any(ln.strip().startswith("|") for ln in suffix):
        return None
    return prefix, header, rows, order, suffix, ncols


def merge_keyed_table(base_lines, ours_lines, theirs_lines, require_inv_id: bool):
    pb = parse_single_table(base_lines, require_inv_id=require_inv_id)
    po = parse_single_table(ours_lines, require_inv_id=require_inv_id)
    pt = parse_single_table(theirs_lines, require_inv_id=require_inv_id)
    if not (pb and po and pt):
        return None
    b_pre, b_hdr, b_rows, b_ord, b_suf, b_nc = pb
    o_pre, o_hdr, o_rows, o_ord, o_suf, o_nc = po
    t_pre, t_hdr, t_rows, t_ord, t_suf, t_nc = pt
    if b_hdr != o_hdr or b_hdr != t_hdr or b_nc != o_nc or b_nc != t_nc:
        return None
    if require_inv_id and b_nc != 6:
        return None
    # Merge prefix and suffix trivially if at most one side changed them
    if o_pre == t_pre:
        m_pre = o_pre
    elif o_pre == b_pre:
        m_pre = t_pre
    elif t_pre == b_pre:
        m_pre = o_pre
    else:
        return None
    if o_suf == t_suf:
        m_suf = o_suf
    elif o_suf == b_suf:
        m_suf = t_suf
    elif t_suf == b_suf:
        m_suf = o_suf
    else:
        return None

    merged_rows = {}
    all_keys = []
    for k in b_ord + [x for x in o_ord if x not in b_rows] + [x for x in t_ord if x not in b_rows and x not in o_rows]:
        if k not in all_keys:
            all_keys.append(k)

    for k in all_keys:
        in_b, in_o, in_t = k in b_rows, k in o_rows, k in t_rows
        vb, vo, vt = b_rows.get(k), o_rows.get(k), t_rows.get(k)
        if in_b:
            if vo == vt:
                if vo is not None:
                    merged_rows[k] = vo
            elif vo == vb:
                if vt is not None:
                    merged_rows[k] = vt
            elif vt == vb:
                if vo is not None:
                    merged_rows[k] = vo
            else:
                # Both sides changed/deleted the same key differently -> fail closed!
                return None
        else:
            if in_o and in_t:
                if vo == vt:
                    merged_rows[k] = vo
                else:
                    # Same new ID added with different content -> fail closed!
                    return None
            elif in_o:
                merged_rows[k] = vo
            else:
                merged_rows[k] = vt

    out = list(m_pre) + list(b_hdr) + [merged_rows[k] for k in all_keys if k in merged_rows] + list(m_suf)
    return out


def merge_bullet_section(base_lines, ours_lines, theirs_lines):
    """Merge append-only / single-line bullet lists without conflict when additions are disjoint."""
    def split_bullets(lines):
        pre, items, suf = [], [], []
        i = 0
        while i < len(lines) and not re.match(r"^\s*[-*]\s+", lines[i]):
            pre.append(lines[i])
            i += 1
        while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
            items.append(lines[i])
            i += 1
        suf = lines[i:]
        if any(re.match(r"^\s*[-*]\s+", ln) for ln in suf):
            return None
        return pre, items, suf

    sb, so, st = split_bullets(base_lines), split_bullets(ours_lines), split_bullets(theirs_lines)
    if not (sb and so and st):
        return None
    if sb[0] != so[0] and sb[0] != st[0] and so[0] != st[0]:
        return None
    if sb[2] != so[2] and sb[2] != st[2] and so[2] != st[2]:
        return None
    m_pre = so[0] if so[0] != sb[0] else st[0]
    m_suf = so[2] if so[2] != sb[2] else st[2]

    b_items, o_items, t_items = sb[1], so[1], st[1]
    b_set, o_set, t_set = set(b_items), set(o_items), set(t_items)
    # Require pure set-like unique lines
    if len(b_set) != len(b_items) or len(o_set) != len(o_items) or len(t_set) != len(t_items):
        return None
    # Fail closed if both sides touch/delete overlapping base bullets while adding replacements
    # (prevents silently duplicating two concurrent edits to the same bullet).
    deleted_o = b_set - o_set
    deleted_t = b_set - t_set
    added_o = [x for x in o_items if x not in b_set]
    added_t = [x for x in t_items if x not in b_set]
    if (deleted_o & deleted_t) and (added_o or added_t):
        return None
    kept = [x for x in b_items if x not in deleted_o and x not in deleted_t]
    merged_items = kept + added_o + [x for x in added_t if x not in added_o]
    return list(m_pre) + merged_items + list(m_suf)


def merge_lines_git(base_text: str, ours_text: str, theirs_text: str):
    """Delegate arbitrary prose chunks to git merge-file -p."""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        fb, fo, ft = p / "base", p / "ours", p / "theirs"
        fb.write_text(base_text, encoding="utf-8")
        fo.write_text(ours_text, encoding="utf-8")
        ft.write_text(theirs_text, encoding="utf-8")
        r = subprocess.run(["git", "merge-file", "-p", str(fo), str(fb), str(ft)], capture_output=True, text=True)
        return r.returncode == 0, r.stdout


def merge_ssot_markdown(base_text: str, ours_text: str, theirs_text: str):
    """Return (clean: bool, merged_text: str)."""
    if ours_text == theirs_text:
        return True, ours_text
    if ours_text == base_text:
        return True, theirs_text
    if theirs_text == base_text:
        return True, ours_text

    b_pre, b_secs = split_sections(base_text)
    o_pre, o_secs = split_sections(ours_text)
    t_pre, t_secs = split_sections(theirs_text)

    b_heads = [h.strip() for h, _ in b_secs]
    o_heads = [h.strip() for h, _ in o_secs]
    t_heads = [h.strip() for h, _ in t_secs]
    # Only perform section-aware merge when section skeleton matches across all 3 versions
    if not (b_heads == o_heads == t_heads) or not b_heads:
        return merge_lines_git(base_text, ours_text, theirs_text)

    # Merge preamble
    ok_pre, m_pre_txt = merge_lines_git("".join(b_pre), "".join(o_pre), "".join(t_pre))
    if not ok_pre:
        return False, merge_lines_git(base_text, ours_text, theirs_text)[1]

    chunks = [m_pre_txt]
    all_clean = True
    for (bh, bb), (_, ob), (_, tb) in zip(b_secs, o_secs, t_secs):
        if ob == tb:
            chunks.append(bh + "".join(ob))
            continue
        if ob == bb:
            chunks.append(bh + "".join(tb))
            continue
        if tb == bb:
            chunks.append(bh + "".join(ob))
            continue
        h_str = bh.strip()
        merged_body = None
        if INV_HEADING_RE.match(h_str):
            merged_body = merge_keyed_table(bb, ob, tb, require_inv_id=True)
        elif ROUTE_HEADING_RE.match(h_str):
            merged_body = merge_keyed_table(bb, ob, tb, require_inv_id=False)
        elif LIST_HEADING_RE.match(h_str):
            merged_body = merge_bullet_section(bb, ob, tb)
        if merged_body is not None:
            chunks.append(bh + "".join(merged_body))
        else:
            ok_s, m_s = merge_lines_git("".join(bb), "".join(ob), "".join(tb))
            if not ok_s:
                all_clean = False
            chunks.append(bh + m_s)
    return all_clean, "".join(chunks)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base", nargs="?", help="Ancestor version (%%O)")
    parser.add_argument("ours", nargs="?", help="Current branch version (%%A, overwritten in place unless --output)")
    parser.add_argument("theirs", nargs="?", help="Other branch version (%%B)")
    parser.add_argument("--output", help="Write merged output to this path instead of replacing ours")
    parser.add_argument("--print-config", action="store_true", help="Print .gitattributes and git config setup commands")
    args = parser.parse_args(argv)

    if args.print_config:
        print(
            'git config merge.ssot-markdown.name "Deterministic SSOT Markdown merge driver"\n'
            'git config merge.ssot-markdown.driver "python3 tools/ssot-merge-driver.py %O %A %B"\n'
            '# Add to .gitattributes:\n'
            'SSOT/README.md merge=ssot-markdown\n'
            'SSOT/invariants/*.md merge=ssot-markdown\n',
            end="",
        )
        return 0
    if not (args.base and args.ours and args.theirs):
        parser.error("requires base, ours, and theirs paths (or --print-config)")

    base_text = Path(args.base).read_text(encoding="utf-8")
    ours_text = Path(args.ours).read_text(encoding="utf-8")
    theirs_text = Path(args.theirs).read_text(encoding="utf-8")
    clean, merged = merge_ssot_markdown(base_text, ours_text, theirs_text)
    target = Path(args.output) if args.output else Path(args.ours)
    tmp = target.with_name(f".{target.name}.merge-tmp-{os.getpid()}")
    tmp.write_text(merged, encoding="utf-8")
    os.replace(tmp, target)
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
