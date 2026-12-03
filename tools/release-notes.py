#!/usr/bin/env python3
"""Validate release metadata and extract the current changelog section."""
import json
import re
import sys
from pathlib import Path


def extract(root: Path) -> tuple[str, str]:
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+", version):
        raise ValueError("VERSION must be MAJOR.MINOR")
    skill = (root / "skills/ssot-preflight/SKILL.md").read_text(encoding="utf-8")
    frontmatter = skill.split("---", 2)
    matches = re.findall(r'^  protocol_version:\s*["\']?([^"\'\s]+)["\']?\s*$', frontmatter[1], re.M) if len(frontmatter) == 3 else []
    if matches != [version]:
        raise ValueError("preflight protocol_version does not match VERSION")
    plugin = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
    if plugin.get("version") != f"{version}.0":
        raise ValueError("plugin version does not match VERSION")
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    sections = list(re.finditer(r"^## \[([^\]]+)\][^\n]*\n", changelog, re.M))
    matching = [i for i, section in enumerate(sections) if section.group(1) == version]
    if len(matching) != 1:
        raise ValueError("expected exactly one matching changelog section")
    i = matching[0]
    notes = changelog[sections[i].end():sections[i + 1].start() if i + 1 < len(sections) else len(changelog)].strip()
    if not re.search(r"(?m)^\s*[-*]\s+\S", notes):
        raise ValueError("changelog section must contain a non-empty entry")
    return version, notes + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: release-notes.py OUTPUT", file=sys.stderr)
        sys.exit(2)
    try:
        version, notes = extract(Path.cwd())
        Path(sys.argv[1]).write_text(notes, encoding="utf-8")
        print(f"version={version}")
    except (ValueError, OSError, IndexError) as exc:
        sys.exit(f"Release validation failed: {exc}")
