# AGENTS.md

> AGENTS.md should fit in the reader's working memory; if a section grows past comfortable reading, consolidate or demote before adding.

## What This Repo Is

SSOT-CONTEXT maintains small routed context for development repositories and explicitly declared general spaces. Development consumers retain format 4; general spaces use format 5 with named content owners and no Git prerequisite. [DESIGN.md](./DESIGN.md) explains the boundaries and what version 3 removed. The bundle contains six skills (fresh installs copy the four core lifecycle skills; the two compatibility shims are opt-in via `--with-legacy-shims` and preserved on upgrade):

| Skill | Role |
|-------|------|
| `ssot-preflight` | Read the relevant memory before substantive work |
| `ssot-bootstrap` | Create, continue, or migrate a repository's SSOT (with the user's agreement) |
| `ssot-closeout` | Capture accepted decisions immediately; reconcile durable changes at batch end |
| `ssot-doctor` | Check, review, or catch up SSOT |
| `ssot-audit` | Compatibility name; routes to Doctor's catch-up |
| `ssot-skill` | Compatibility name; routes to the four above |

## Install

When a user asks you to install or reinstall this bundle, follow [`INSTALL.md`](./INSTALL.md). The short form:

```bash
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --quickstart
```

Quickstart installs the zero-resident `ssot-tools/` CLI beside the skills. For upgrade or uninstall, see `bash install.sh --help`.

## Usage

In consuming repositories, complete the instruction wiring in [`INSTALL.md`](./INSTALL.md), then restart the agent session. Users describe tasks normally; the agent selects the matching skills automatically.

The consumer instruction blocks live in the bootstrap adapter templates—format 4 ([English](./skills/ssot-bootstrap/assets/templates/en/adapter-thin.md), [中文](./skills/ssot-bootstrap/assets/templates/zh/adapter-thin.md)) and format 5 ([English](./skills/ssot-bootstrap/assets/templates/en/context-adapter.md), [中文](./skills/ssot-bootstrap/assets/templates/zh/context-adapter.md))—between the `SSOT-CONTEXT:BEGIN` / `SSOT-CONTEXT:END` markers. The installer prints the format-4 block and `--check-block` / `--sync-block` validate both formats; maintain their wording there. Each skill's `SKILL.md` owns the detailed protocol.

## Language

- Skill protocol text (`SKILL.md`, `references/`) is in English for routing accuracy.
- Bootstrap templates ship in both `en/` and `zh/`; the installer copies one language based on `--lang`.
- Consumer-facing `SSOT/` documentation follows the `language` in the consumer's `SSOT/README.md` front matter.

## Repo Boundaries

- For this repository's public documentation, start with the named document and the evidence that can change the answer. When handing off a bounded edit, provide the authorized files and name the writable owners. Read an accepted rule back after updating it and retain its unique reason when replacing it. For changes across owners, check each affected decision and its scope. Ask for a missing source when it matters.
- When evaluating improvements, follow [needs-driven evolution](./DESIGN.md#accepted-direction-evolve-from-context-needs): begin with a long-term context need, then assess current support and the responsible owner.
- `install.sh` is the installer entrypoint; change it only for the skill list (including opt-in legacy shims), the companion CLI payload, the agent registry, source fetching (`--ref`), managed-block checks/sync (`--check-block` / `--sync-block`), or atomic replacement and recovery of skills and tools.
- `skills/*/SKILL.md` is the protocol authority; `memory-model.md` owns development format 4, and conditional `context-spaces.md` owns general format 5, under `skills/ssot-preflight/references/`.
- Protocol changes follow [CONTRIBUTING.md](./CONTRIBUTING.md#changing-the-protocol), including the budgets CI enforces.
- `skills/ssot-bootstrap/assets/templates/{en,zh}/` contains template files; keep `en/` and `zh/` in file-name parity.
- `skills/*/agents/openai.yaml` must stay in sync with each skill.
- `VERSION` and `skills/ssot-preflight/SKILL.md` `metadata.protocol_version` must match (CI enforces).
- `CHANGELOG.md` follows Keep a Changelog format.
- Follow the [filename convention](./CONTRIBUTING.md#naming-files-in-docs) when adding or renaming files in `docs/`. Before completing a repository change or committing, follow [README reconciliation](./CONTRIBUTING.md#readme-reconciliation).
- [paper/LIVING-PAPER.md](./paper/LIVING-PAPER.md) is the cross-batch narrative authority (opted into `living-paper`): when framing a study that tests a paper claim or after frozen evidence strengthens, narrows, or refutes one, follow its maintenance contract in place without duplicating other owners.

## Commit Discipline (Global)

This section applies to **maintainers operating against `origin/main` directly**. External contributors follow [`CONTRIBUTING.md`](./CONTRIBUTING.md) — that is the single entry point for community PRs.

Every modification to this repository — code, templates, docs, installer, tests — MUST end with `git commit && git push` to `origin/main` as the final step of the task. Do not leave changes in the working tree at the end of a turn.

- Direct commits to `main` are the established pattern for maintainers on this repo; external contributors go through `CONTRIBUTING.md` (branch + PR).
- Group related edits into a single commit per task; do not split into per-file commits.
- Commit message follows the `<type>: <subject>` form used in `git log` (e.g. `docs:`, `feat(protocol):`, `fix:`, `vX.YY (low|medium|high):` for protocol bumps).
- Run any relevant local check before committing (`bash tests/test-bundle-shape.sh` for shape, links/anchors, hygiene, and budgets; `python3 tests/test-ssot-check.py` for checker changes; `bash tests/test-installer-e2e.sh` and `python3 tests/test-installer-recovery.py` for installer changes; the applicable tool tests listed in [CONTRIBUTING.md](./CONTRIBUTING.md#local-verification) for `tools/` changes; full list in [CONTRIBUTING.md](./CONTRIBUTING.md#local-verification)); a failing check is a blocker, not a footnote.
- If the user explicitly says "don't push" or "stage only", that overrides this rule for that turn only — it does not change the default.

## Models for Development and Trials

Every model run that develops or tests SSOT-CONTEXT uses a cheap model: setup and migration runs, trial subjects, judges, reviewers, and helper agents. Claude models (the `claude` CLI, Claude subagents) and other expensive model tiers are not allowed for this work. The user named two that are allowed: `deepseek-v4.1-flash` through dsh, and `gpt-6.1-terra` through codex. Ask the user before using any other model whose cost is unclear. The maintainer session that coordinates the runs and judges their results is not covered by this rule (user directive, 2026-10-27).

## Writing Style (Global)

KISS is the permanent SSOT design principle: choose the shortest **reliable path to understanding**, not the fewest words. Keep one fact in one owner and make tables serve prose rather than replace it; never compress away the context, causal story, boundary, current path, failure behavior, or current-versus-planned distinction a cold reader needs. Every SSOT document the bundle generates is first written for the stranger who lands tonight knowing nothing. That reader may be the next agent, or a person who delegates implementation without reading code: lead with the situation, the decision, the result they should see and the evidence that shows it, then when to stop and ask; explain unavoidable terms before exact tokens, commands, paths, or codes. Tables, codes and tags the reader cannot interpret are not paragraphs. The same rules apply to this repository's own docs. [`writing-memory.md`](./skills/ssot-preflight/references/writing-memory.md) is the unique owner of the writing rules the bundle ships; templates and skills link to it rather than restating it.

## Key Files

| File | Purpose |
|------|---------|
| `DESIGN.md` | Why the bundle is shaped this way; what v3 removed and why |
| `paper/LIVING-PAPER.md` | Cross-batch living technical essay, empirical wins/withdrawals, and maintenance contract |
| `install.sh` | Bundle installer (70+ agents; `--ref` selects a branch or tag) |
| `VERSION` | Bundle protocol version |
| `CHANGELOG.md` | Version history |
| `skills/*/SKILL.md` | Skill protocol and instructions |
| `skills/ssot-preflight/references/memory-model.md` | What consumer memory holds, its owners, and how it is written |
| `skills/ssot-preflight/references/context-spaces.md` | General-space format 5, ownership, authorized records and lifecycle |
| `skills/ssot-doctor/references/source-integration.md` | Conditional source contract and reference CLI |
| `skills/ssot-bootstrap/references/bootstrap.md` | Repository setup and routes to the v2/v3 migration guide |
| `skills/*/agents/openai.yaml` | Agent metadata for each skill |
| `skills/ssot-bootstrap/assets/templates/{en,zh}/` | Bootstrap templates |
| `tests/benchmark/README.md` | Reproducible reading benchmark and its limits |
| `skills/ssot-doctor/assets/scripts/ssot-check.py` | Read-only mechanical checker |
| `tools/` | Opt-in unified `tools/ssot` CLI hub, zero-token layers/impact/search/drift/shard/survey/merge/backlinks/audit tools, hooks, and release notes validation outside `skills/` |
| `tests/` | Bundle shape and budgets, checker, installer, tools, and diagram tests |
| `.github/workflows/ci.yml` | CI pipeline |
