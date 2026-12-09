#!/usr/bin/env python3
"""Deterministic working-tree reverse-link lookup for explicitly selected Markdown sources.

Lives outside skills/ (zero protocol words, zero model tokens at idle).
Does not crawl directories, stat/read target files, invoke Git hooks, or call models.

Supported Markdown subset:
- YAML frontmatter delimited by `---` (UTF-8 BOM and CRLF supported)
- ATX and Setext headings (ignoring fenced blocks, indented code blocks, blockquoted fences, and HTML comments)
- Inline links `[text](dest "title")`, linked images `[![alt](img)](dest)`, nested brackets,
  angle-bracket destinations, balanced parentheses, backslash escapes, and single/multi-line code spans
- Reference link definitions `[id]: dest` (labeled `reference_definition`; footnotes `[^id]:` excluded)

Exit codes:
- 0: Complete scan of all selected sources (including zero matches)
- 2: Usage or invalid-argument error (invalid `--root` or escaping/invalid source/target arguments)
- 3: Incomplete coverage (one or more sources could not be safely opened/read/decoded or exceeded size cap)
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
from types import ModuleType


def _load_common():
    path = Path(__file__).resolve().with_name("_ssot_common.py")
    mod = ModuleType("_ssot_common")
    mod.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), mod.__dict__)
    return mod


_COMMON = _load_common()

FENCE_RE = _COMMON.FENCE_RE
BQ_FENCE_RE = _COMMON.BQ_FENCE_RE
ATX_RE = _COMMON.ATX_RE
SETEXT_RE = _COMMON.SETEXT_RE
REFDEF_RE = _COMMON.REFDEF_RE
SCHEME_RE = _COMMON.SCHEME_RE
CTRL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
MAX_SOURCE_BYTES = 16 * 1024 * 1024  # 16 MiB safety cap per caller-declared source

strip_html_comments_line = _COMMON.strip_html_comments_line
iter_visible_lines = _COMMON.iter_visible_lines
parse_destination = _COMMON.parse_destination
scan_inline_links = _COMMON.scan_inline_links
resolve_local_target = _COMMON.resolve_local_target


def sanitize_terminal(text: str) -> str:
    """Escape control characters for safe terminal rendering."""
    return CTRL_RE.sub(lambda m: f"\\x{ord(m.group(0)):02x}", text)


def clean_heading(raw: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"(\*\*|\*)(\S(?:.*?\S)?)\1", r"\2", text)
    text = re.sub(r"(?<!\w)(__|_)(\S(?:.*?\S)?)\1(?!\w)", r"\2", text)
    return re.sub(r"<[^>]+>", "", text).strip()


def has_surrogates(text: str) -> bool:
    """Return True if text contains lone UTF-16 surrogates (e.g. non-UTF-8 POSIX argv bytes)."""
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def normalize_lexical_path(root_given: Path, root_real: Path, raw_path: str) -> str:
    """Normalize a repo-relative (or root-prefixed absolute) path lexically without touching target files.
    Preserves literal POSIX backslashes and rejects escapes outside root, surrogates, or bare '.'."""
    if not raw_path or "\x00" in raw_path or has_surrogates(raw_path):
        raise ValueError(f"invalid path: {raw_path!r}")
    p = Path(raw_path)
    if p.is_absolute():
        rel = None
        for base in (root_given, root_real):
            try:
                rel = p.relative_to(base)
                break
            except ValueError:
                continue
        if rel is None:
            raise ValueError(f"path escapes root {root_given}: {raw_path}")
        raw_rel = rel.as_posix()
    else:
        raw_rel = raw_path

    parts = []
    for seg in raw_rel.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                raise ValueError(f"path escapes root: {raw_path}")
            parts.pop()
        else:
            parts.append(seg)
    if not parts:
        raise ValueError(f"path must name an entry inside root, not '.': {raw_path}")
    return "/".join(parts)


def validate_source_arg(root_given: Path, root_real: Path, raw_source: str) -> str:
    """Validate caller-supplied source path without erasing intermediate '..' before open."""
    if not raw_source or "\x00" in raw_source or has_surrogates(raw_source):
        raise ValueError(f"invalid source path: {raw_source!r}")
    p = Path(raw_source)
    if p.is_absolute():
        rel = None
        for base in (root_given, root_real):
            try:
                rel = p.relative_to(base)
                break
            except ValueError:
                continue
        if rel is None:
            raise ValueError(f"source path escapes root {root_given}: {raw_source}")
        raw_rel = rel.as_posix()
    else:
        raw_rel = raw_source

    segs = [s for s in raw_rel.split("/") if s not in ("", ".")]
    if not segs:
        raise ValueError(f"source path must name a file inside root: {raw_source}")
    if any(s == ".." for s in segs):
        raise ValueError(f"source path must not contain '..': {raw_source}")
    return "/".join(segs)


def open_source_confined(root_fd: int, source_rel: str) -> str:
    """Open source_rel component-by-component from root_fd using O_NOFOLLOW + O_NONBLOCK
    (TOCTOU-safe, no symlink traversal, no FIFO blocking stall)."""
    if not (hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")):
        raise OSError("platform lacks required O_NOFOLLOW/O_DIRECTORY confinement primitives")
    parent, leaf = os.path.split(source_rel)
    try:
        with _COMMON.open_dir(root_fd, parent) as fd:
            raw = _COMMON.read_regular(fd, leaf, MAX_SOURCE_BYTES)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnicodeDecodeError(
                exc.encoding, exc.object, exc.start, exc.end,
                f"UTF-8 decode error in {source_rel}: {exc.reason}"
            ) from exc
    except (OSError, ValueError) as exc:
        raise OSError(f"unreadable or confined-rejected source {source_rel}: {getattr(exc, 'strerror', None) or exc}") from exc


def scan_source_text(source_rel: str, text: str, target_set: set[str]):
    """Parse headings and explicit local links matching target_set."""
    vis = list(iter_visible_lines(text))

    # First pass: locate ATX and Setext headings without crossing blank/block interrupts.
    heading_at = {}
    para_lines = []
    para_start = None
    for number, line, interrupted in vis:
        if interrupted or not line.strip():
            para_lines, para_start = [], None
            if not line.strip():
                continue
        atx = ATX_RE.match(line)
        if atx:
            heading_at[number] = clean_heading(atx.group(2) or "")
            para_lines, para_start = [], None
            continue
        setext = SETEXT_RE.match(line)
        if setext and para_lines and para_start is not None:
            heading_at[para_start] = clean_heading(" ".join(p.strip() for p in para_lines))
            para_lines, para_start = [], None
            continue
        stripped = line.strip()
        is_para = (
            bool(stripped)
            and not stripped.startswith(("|", ">", "- ", "* ", "+ "))
            and not re.match(r"^\d+[.)] ", stripped)
            and not line.startswith(("    ", "\t"))
        )
        if is_para:
            if para_start is None:
                para_start = number
            para_lines.append(line)
        else:
            para_lines, para_start = [], None

    # Second pass: track active heading and multiline inline code spans, filtering immediately to target_set.
    current_heading = "(top)"
    open_code_ticks = 0
    hits = []
    for vis_idx, (number, line, interrupted) in enumerate(vis):
        if interrupted or not line.strip():
            open_code_ticks = 0
            if not line.strip():
                continue
        if number in heading_at:
            current_heading = heading_at[number] or "(top)"

        ticks_before = open_code_ticks
        inline_dests, open_code_ticks = scan_inline_links(line, open_code_ticks, vis, vis_idx)
        for raw_target in inline_dests:
            resolved, fragment = resolve_local_target(source_rel, raw_target)
            if resolved in target_set:
                hits.append({
                    "source": source_rel,
                    "line": number,
                    "heading": current_heading,
                    "kind": "inline_link",
                    "resolved": resolved,
                    "raw_target": raw_target.strip(),
                    "fragment": fragment or "",
                })

        if ticks_before == 0:
            ref = REFDEF_RE.match(line)
            if ref:
                raw_target = ref.group(2).strip("<>").strip()
                resolved, fragment = resolve_local_target(source_rel, raw_target)
                if resolved in target_set:
                    hits.append({
                        "source": source_rel,
                        "line": number,
                        "heading": current_heading,
                        "kind": "reference_definition",
                        "resolved": resolved,
                        "raw_target": raw_target,
                        "fragment": fragment or "",
                    })
    return hits


def find_backlinks(root: Path, sources: list[str], targets: list[str]):
    if has_surrogates(str(root)):
        return None, 2, [f"invalid --root (non-UTF-8 bytes): {root!r}"]
    root_given = Path(os.path.abspath(str(root)))
    try:
        root_real = root.resolve(strict=True)
    except OSError as exc:
        return None, 2, [f"invalid --root {root}: {exc}"]
    if has_surrogates(str(root_real)):
        return None, 2, [f"invalid --root (non-UTF-8 realpath): {root_real!r}"]
    if not root_real.is_dir():
        return None, 2, [f"--root is not a directory: {root}"]

    invalid_targets = []
    norm_targets = []
    seen_targets = set()
    for t in targets:
        try:
            nt = normalize_lexical_path(root_given, root_real, t)
            if nt not in seen_targets:
                seen_targets.add(nt)
                norm_targets.append(nt)
        except ValueError as exc:
            invalid_targets.append({"input": t.encode("utf-8", "backslashreplace").decode("utf-8"), "error": str(exc).encode("utf-8", "backslashreplace").decode("utf-8")})

    invalid_sources = []
    norm_sources = []
    seen_sources = set()
    for s in sources:
        try:
            ns = validate_source_arg(root_given, root_real, s)
            if ns not in seen_sources:
                seen_sources.add(ns)
                norm_sources.append(ns)
        except ValueError as exc:
            invalid_sources.append({"input": s.encode("utf-8", "backslashreplace").decode("utf-8"), "error": str(exc).encode("utf-8", "backslashreplace").decode("utf-8")})

    by_target = {t: [] for t in norm_targets}
    scanned_sources = []
    failed_sources = []

    if norm_targets and norm_sources:
        if not (hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")):
            return None, 2, ["platform lacks required O_NOFOLLOW/O_DIRECTORY confinement primitives"]
        try:
            root_fd = os.open(str(root_real), os.O_RDONLY | os.O_DIRECTORY)
        except OSError as exc:
            return None, 2, [f"cannot open --root {root}: {exc}"]
        try:
            for ns in norm_sources:
                try:
                    text = open_source_confined(root_fd, ns)
                    scanned_sources.append(ns)
                except (OSError, UnicodeDecodeError) as exc:
                    failed_sources.append({"source": ns, "error": str(exc)})
                    continue
                for hit in scan_source_text(ns, text, seen_targets):
                    by_target[hit["resolved"]].append({
                        "source": hit["source"],
                        "line": hit["line"],
                        "heading": hit["heading"],
                        "kind": hit["kind"],
                        "raw_target": hit["raw_target"],
                        "fragment": hit["fragment"],
                    })
        finally:
            os.close(root_fd)

    has_arg_error = bool(invalid_targets or invalid_sources)
    incomplete = bool(failed_sources or invalid_sources)
    if has_arg_error and not failed_sources:
        exit_code = 2
    elif incomplete:
        exit_code = 3
    else:
        exit_code = 0

    data = {
        "scope": "working-tree explicit-link lookup (selected sources only)",
        "root": str(root_real),
        "sources_scanned": scanned_sources,
        "incomplete_coverage": incomplete,
        "invalid_targets": invalid_targets,
        "invalid_sources": invalid_sources,
        "failed_sources": failed_sources,
        "results": by_target,
    }
    return data, exit_code, []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Deterministic working-tree reverse-link lookup across explicitly authorized Markdown sources."
    )
    ap.add_argument("--root", type=Path, default=Path.cwd(), help="Repository/space root directory (default: cwd)")
    ap.add_argument("--source", action="append", required=True, help="Authorized Markdown file relative to root (repeatable)")
    ap.add_argument("--json", action="store_true", help="Emit structured JSON output")
    ap.add_argument("targets", nargs="+", help="Repo-relative target path(s) to look up")
    args = ap.parse_args(argv)

    data, exit_code, fatal_errors = find_backlinks(args.root, args.source, args.targets)
    if data is None:
        if args.json:
            print(json.dumps({"fatal_errors": fatal_errors}, indent=2, ensure_ascii=False))
        else:
            for err in fatal_errors:
                print(f"ERROR: {sanitize_terminal(err)}", file=sys.stderr)
        return exit_code

    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(f"Scope: {data['scope']}")
        for item in data["invalid_targets"]:
            print(f"ERROR (invalid target): {sanitize_terminal(item['error'])}", file=sys.stderr)
        for item in data["invalid_sources"]:
            print(f"ERROR (invalid source): {sanitize_terminal(item['error'])}", file=sys.stderr)
        for item in data["failed_sources"]:
            print(f"ERROR (incomplete coverage): {sanitize_terminal(item['error'])}", file=sys.stderr)

        empty_msg = (
            "no match in successfully scanned sources (incomplete coverage; see stderr)"
            if data["incomplete_coverage"]
            else "no explicit link in the selected sources"
        )
        for target, hits in data["results"].items():
            print(f"\nTarget: {sanitize_terminal(target)}")
            if not hits:
                print(f"  {empty_msg}")
            else:
                for h in hits:
                    kind_tag = " (reference definition)" if h["kind"] == "reference_definition" else ""
                    src = sanitize_terminal(h["source"])
                    hdg = sanitize_terminal(h["heading"])
                    raw = sanitize_terminal(h["raw_target"])
                    print(f"  {src}:{h['line']} [{hdg}]{kind_tag} -> {raw}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
