# AGENTS.md

> Keep this file short and practical. Maintainer development happens upstream; external contributors should open a Pull Request rather than committing directly to `main`. For contributor workflow and protocol review criteria, see [CONTRIBUTING.md](./CONTRIBUTING.md).

## What This Repository Is

SSOT-CONTEXT maintains small routed context in plain Markdown for development repositories (`ssot_format: 4`) and explicitly declared general context spaces (`ssot_format: 5`). See [DESIGN.md](./DESIGN.md) for architecture boundaries.

The bundle ships four core lifecycle skills (`ssot-preflight`, `ssot-bootstrap`, `ssot-closeout`, `ssot-doctor`), two opt-in compatibility shims (`ssot-audit`, `ssot-skill`), a read-only checker (`ssot-check.py`), and zero-resident helper tools under `tools/`.

## Local Verification

Before opening a pull request, run the relevant checks locally:

```bash
bash tests/test-bundle-shape.sh
python3 tests/test-ssot-check.py
bash tests/test-installer-e2e.sh
python3 tests/test-installer-recovery.py
```

For `tools/` changes, run the corresponding `tests/test-*.py` suite (see [CONTRIBUTING.md](./CONTRIBUTING.md)).

## Key Invariants

- `VERSION`, `plugin.json`, and `skills/ssot-preflight/SKILL.md` `metadata.protocol_version` must match (enforced by CI).
- `skills/*/SKILL.md` and `references/*.md` stay in English for routing accuracy; `skills/ssot-bootstrap/assets/templates/{en,zh}/` maintain filename parity.
- `README.md` and `README.zh.md` maintain matching heading outlines and shared external links.
- Cross-system benchmarks live in [SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench).
