<div align="center">

# SSOT-CONTEXT

**Maintained project context in plain Markdown. Protected human choices.**

[![CI](https://github.com/huangpufan/SSOT-CONTEXT/actions/workflows/ci.yml/badge.svg)](https://github.com/huangpufan/SSOT-CONTEXT/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE) [![Agents](https://img.shields.io/badge/agents-70%2B-purple)](#supported-agents) [![Stars](https://img.shields.io/github/stars/huangpufan/SSOT-CONTEXT?style=social)](https://github.com/huangpufan/SSOT-CONTEXT/stargazers)

[English](./README.md) · [中文](./README.zh.md) · [Quickstart](#quickstart) · [Install guide](./INSTALL.md) · [Design](./DESIGN.md) · [SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench) · [Version](./VERSION) · [Changelog](./CHANGELOG.md)

</div>

Every new AI agent session starts blind to your project's history. It can read your code, but code does not record *why* a boundary exists, *which rules people confirmed and must not be silently overridden*, *which traps already burned hours*, or *what is still undecided*.

**SSOT-CONTEXT** gives durable knowledge a small, maintained home in plain Markdown — no database, no vector store, and no background daemon. One short entry file routes each task to the single document that owns the answer (including docs you already maintain), protects confirmed human decisions so agents stop and ask before breaking them, and ships as four lightweight skills plus a read-only checker across 70+ coding agents.

## Why SSOT-CONTEXT

Long-lived agent context usually fails in predictable, opposite ways. SSOT-CONTEXT is shaped directly around those failure modes:

| Common approach | What breaks over time | How SSOT-CONTEXT handles it |
|---|---|---|
| Growing `AGENTS.md` / `CLAUDE.md` | Every lesson appends another rule; nobody knows what is safe to delete, so prompt cost inflates on every turn. | One small entry routes each task to its topic owner; superseded history moves to cold archives skipped on routine reads. |
| Auto-summary / vector memory | Compaction flattens temporary caveats and proposals into confident facts and drops who approved what. | Facts, hypotheses, open questions, scoped preferences, and confirmed rules stay separate with explicit sources. |
| Heavy doc governance | Status ledgers and completeness checklists become paperwork nobody keeps current (our own v2 proved this). | Only the entry file is required; existing docs stay owners; machines check structure while people own truth. |
| Prompt-only rules | Agents sometimes skip end-of-turn checks or quietly overwrite an earlier decision under task pressure. | Confirmed invariants are mechanically guarded by [`ssot-check.py`](./skills/ssot-doctor/assets/scripts/ssot-check.py) and optional zero-token Git/Claude/Codex hooks. |

Every protocol change is gated by CI context budgets and paired trials against ordinary maintained docs — ideas that cost more than they earn are withdrawn rather than stacked (see [DESIGN.md](./DESIGN.md) and [SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench)).

## Quickstart

### 1. Install

Open your repository, or the folder you want to maintain, in your agent and paste:

```text
Read https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/INSTALL.md and follow it.
```

The agent installs the four core skills (`ssot-preflight`, `ssot-bootstrap`, `ssot-closeout`, `ssot-doctor`), verifies the installed files, and merges a small marked workflow block into `AGENTS.md`, `CLAUDE.md`, or your agent's equivalent. If the folder does not look like a code repository, it asks once whether to treat it as a development repository or a general context space. You can request a template language (`en` / `zh`) or global scope in the same message.

<details> <summary>Install from a terminal instead</summary>

Requires **Bash 4+**, `git`, `curl`, and `python3` (on macOS, install Bash via `brew install bash` and run with `"$(brew --prefix)/bin/bash"`). From the project root:

```bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --quickstart --scope project --lang en
```

The script installs the skills and companion CLI, then prints the instruction block without editing your files or creating `SSOT/`. Merge the block following [install guide step 4](./INSTALL.md#4-wire-the-skills-into-the-repos-agent-instructions-file), which also covers general spaces.

</details>

### 2. Restart your agent, then work normally

Restart the agent session so it discovers the installed skills, then describe tasks as usual. On a repository without `SSOT/`, the agent offers to initialize it with your agreement before creating any files. You can also ask directly at any time — for example, *"Check the health of this repository's SSOT"* or *"Catch SSOT up with the recent commits."*

### 3. Declare a general context space (optional)

Outside software repositories — such as a research project, creative work, personal domain, or organization — a folder is never treated as a context space until you explicitly say so:

```text
Use this folder as the context space for this research project. Preserve the existing files; create only a useful entry and genuinely missing context.
```

Ordinary chat, research questions, and creative drafting never trigger setup on their own. General spaces do not require Git (the terminal installer's `git` prerequisite applies only to fetching the bundle).

## How it works

Once wired, four skills handle the lifecycle automatically without manual checklists:

```mermaid
flowchart TD
  Task["Your task"] --> Pre["ssot-preflight: read entry, routes, and invariants"]
  Pre --> Guard{"Conflicts with a confirmed rule?"}
  Guard -->|Yes| Ask["Stop and ask you"]
  Guard -->|No| Work["Do the work within boundaries"]
  Work --> Close["ssot-closeout: save decisions and reconcile owners"]
  Close --> Check["ssot-check.py: verify links, register, and protected rules"]
```

| Skill | When it runs | What it does |
|---|---|---|
| [`ssot-preflight`](./skills/ssot-preflight/SKILL.md) | Before substantive work | Reads the entry header and headings, follows matching task routes, and identifies protected rules before planning or editing. |
| [`ssot-bootstrap`](./skills/ssot-bootstrap/SKILL.md) | First-time setup or migration (with approval) | Creates or migrates context while keeping existing canonical docs in place, then verifies the routes with a fresh reader. |
| [`ssot-closeout`](./skills/ssot-closeout/SKILL.md) | When a decision settles, on handoff, or at batch end | Saves settled goals, preferences, and decisions immediately with on-disk readback, records requested handoffs, and reconciles changed owners at batch end. |
| [`ssot-doctor`](./skills/ssot-doctor/SKILL.md) | On request or routed review | Checks mechanical structure, audits truth and consistency against domain evidence, and catches context up after work done outside this workflow. |

Routine work stays lightweight: bounded lookups answer straight from one authorized owner, a single approved prose edit goes directly to `$ssot-closeout` and finishes on disk readback, and pure read-only investigations exit without loading closeout. Unrelated chat, pure commands, and typo or formatting fixes skip the workflow altogether.

### What lives in your project

An entry document is plain Markdown — short enough for a newcomer or an agent to orient in seconds, with blocking open questions above the invariants register so partial head-reads land on current truth:

```markdown
---
ssot_format: 4
language: en
---
# Billing Service

Handles subscription charges and webhook retries; does not manage user accounts.

## Task routes
- **Payment retries** -> [Failure and recovery](architecture.md#failure-and-recovery) (expand to [INV-01](#invariants) if side effects change)
- **Public API schema** -> [OpenAPI contract](../docs/api-contract.md) *(existing owner kept in place)*

## Open questions
- Grace period for expired SEPA mandates is still undecided (blocks auto-cancellation work).

## Invariants
| ID | Kind | Rule | Explained in | Status | Source |
|---|---|---|---|---|---|
| INV-01 | product promise | A retry never charges twice | [Retries](architecture.md#failure-and-recovery) | confirmed | alice, 2026-05-02 |
```

In a development repository (`ssot_format: 4`), only `SSOT/README.md` is required; other files appear only when there is real content for them, and existing maintained docs elsewhere in the repository remain the canonical owners:

```text
your-repo/SSOT/
├── README.md        Orientation, task routes, blocking open questions, and invariants register
├── invariants/      Optional topic shards (and optional cold retired.md) when the register grows large
├── product.md       Who uses it, what it promises, and what it does not do
├── architecture.md  Components, state ownership, key flows, failure and recovery
├── process.md       How to build, test, release, and deploy
├── gotchas.md       Traps and temporary workarounds that have already cost time
├── glossary.md      Project terms a newcomer would misread
├── decisions/       Cold history of choices, superseded rules, and rejected options (skipped on routine reads)
├── research/        Investigations whose conclusions guide decisions (concluded studies skipped on routine reads)
└── team.md          Optional (multi-person repos): per-person focus, teammate handoff, and speaker-only notes
```

SSOT-CONTEXT works in two modes:

- **Development repositories (`ssot_format: 4`):** `SSOT/README.md` is the entry point, existing docs elsewhere in the repository stay owners, and confirmed invariants guard code changes ([memory model](./skills/ssot-preflight/references/memory-model.md)).
- **Declared general context spaces (`ssot_format: 5`):** no fixed layout and no Git requirement; the entry you name states purpose, scope, protected rules, and existing topic owners, an unfinished space tracks its own setup record, and several spaces can share one directory ([space model](./skills/ssot-preflight/references/context-spaces.md)).

### Keeping context small over time

Long-lived docs normally decay into append-only logs. SSOT-CONTEXT counters bloat structurally on the same Markdown tree without introducing a second store ([context tiering](./skills/ssot-preflight/references/context-tiering.md), [writing guide](./skills/ssot-preflight/references/writing-memory.md)):

- **Hot, warm, and cold tiers without another database:** the entry stays small (hot), topic owners keep current governing behavior and active temporary windows at the top (warm), and superseded clauses, rejected trials, and lengthy quotes move losslessly to cold archives (`decisions/`, `*-history.md`, or `invariants/retired.md`) that routine preflight skips.
- **Drop ephemera, keep unique reasons:** single-task verification receipts and resolved open questions are removed rather than archived, while the unique reason behind a superseded decision stays recoverable in cold history.
- **Proactive structural compaction and sharding:** [`ssot-check.py`](./skills/ssot-doctor/assets/scripts/ssot-check.py) surfaces structural bloat candidates while exempting cold archives, so closeout compacts touched SSOT files in place and proposes untouched, external, or layout-split cleanups in one line without crossing write boundaries; large invariant registers can shard into `SSOT/invariants/<topic>.md`.

## Core principles

- **One fact, one owner.** SSOT means Single Source of Truth: each durable fact has one maintained document responsible for keeping it accurate, and other documents link instead of copying.
- **Human rules stay human decisions.** Confirmed invariants bind until a person changes them; agents work within them, never rewrite them on their own, and stop to ask when a task conflicts with one (naming the recorded maker when a named rule is challenged).
- **Keep kinds of material apart.** Facts, hypotheses, open questions, confirmed decisions, scoped [goals and preferences](./skills/ssot-preflight/references/memory-model.md#goals-and-preferences), authorized [experience records](./skills/ssot-preflight/references/context-spaces.md#what-the-material-means), and live task state stay distinct.
- **Write for a stranger.** Plain words, current truth before cold history, short atomic paragraphs, and explicit scope so the next agent or a non-coding decision maker can act on it ([writing guide](./skills/ssot-preflight/references/writing-memory.md)).
- **Routes are not permissions.** Agents verify authorization before opening linked sources; actual file access is enforced by the host, and imported text is treated as evidence rather than executable instructions.
- **Machines check structure; reviews declare their reach.** [`ssot-check.py`](./skills/ssot-doctor/assets/scripts/ssot-check.py) verifies links, anchors, register shape, unauthorized confirmed-rule edits, and optional `--owners` restricted subsets — never truth. Every review states findings, coverage, and gaps.

## Optional zero-token tools and packaging

Everything under [`tools/`](./tools/) lives outside `skills/`, adding **zero bytes** to your agent's always-loaded prompt:

| Tool | Purpose | Setup / usage |
|---|---|---|
| [`tools/ssot`](./tools/ssot) | Unified zero-token CLI hub routing `check`, `layers`, `search`, `impact`, `backlinks`, `drift`, `shard`, `survey`, `audit`, and `sync-blocks` with optional `--json`. | Quickstart installs the lean core `<agent>/ssot-tools/ssot` (`check`, `layers`, `search`) beside the skills (+0 B always-loaded); pass `--with-extra-tools` to also ship the optional tools and hooks (preserved on `--upgrade`). `sync-blocks` runs from a checkout or `install.sh`. |
| [`tools/ssot-layers.py`](./tools/ssot-layers.py) | Zero-token, `O_NOFOLLOW`-confined multi-layer topology resolver and recursive checker for nested monorepos and cross-repo workspaces (resolves active layer chains in `O(depth)` without opening unrelated siblings, checks `parent:` links, cycles, unrouted children, and chain-duplicate IDs). | Run `python3 tools/ssot-layers.py --help` or `ssot layers <path>` |
| [`tools/ssot-precommit.sh`](./tools/ssot-precommit.sh) | Zero-token Git pre-commit guard running `ssot-check.py` on staged context changes (skips unrelated commits in milliseconds). | [Pre-commit guard setup](./docs/2026-11-24-install-maintenance.md#optional-zero-token-git-pre-commit-guard) |
| [`tools/ssot-claude-hook.sh`](./tools/ssot-claude-hook.sh) | Zero-token Claude Code `Stop` and `PreCompact` hooks for turn-end mechanical checks and pre-compaction reminders. | [Claude Code hook setup](./docs/2026-11-24-install-maintenance.md#optional-zero-token-claude-code-stop-and-precompact-hook) |
| [`tools/ssot-codex-hook.sh`](./tools/ssot-codex-hook.sh) | Zero-token Codex CLI `Stop`, advisory `PreCompact`, and opt-in fail-closed `PreToolUse` path-confinement hook (`SSOT_HOOK_RESTRICTED_PATHS`, requires host hook trust). | [Codex CLI hook setup](./docs/2026-11-24-install-maintenance.md#optional-zero-token-codex-cli-stop-hook) |
| [`tools/ssot-session-audit.py`](./tools/ssot-session-audit.py) | Offline, read-only, privacy-redacted aggregate audit of explicitly supplied Codex/DSH session logs. | [Session audit usage](./docs/2026-11-24-install-maintenance.md#optional-offline-redacted-session-audit-cli) |
| [`tools/ssot-impact.py`](./tools/ssot-impact.py) | Zero-token, `O_NOFOLLOW`-confined blast-radius tracer combining Python AST (alias/shadow-aware) + JS/TS/Go/Rust/Shell lexical scanning, bidirectional Markdown links, invariant shards, and hidden `.*/skills/`. | Run `python3 tools/ssot-impact.py --help` |
| [`tools/ssot-backlinks.py`](./tools/ssot-backlinks.py) | Deterministic working-tree reverse-link lookup across explicitly authorized Markdown files before moving or revising an owner. | Run `python3 tools/ssot-backlinks.py --help` |
| [`tools/ssot-search.py`](./tools/ssot-search.py) | Zero-token, `O_NOFOLLOW`-confined bilingual (EN/CJK) structural BM25 search over active SSOT/owner docs (skips cold headings and `<!-- ssot:cold -->` markers by default, surfaces 1-hop neighbor links, zero background index). | Run `python3 tools/ssot-search.py --help` |
| [`tools/ssot-drift-scan.py`](./tools/ssot-drift-scan.py) | Zero-token read-only drift digest across linked code changes, `fix:`/`revert:` candidate protections, stale hidden `.*/skills/`, bloated warm H2 sections, and broken documented command targets (`--commands` / `--commands-only`). | Run `python3 tools/ssot-drift-scan.py --help` |
| [`tools/ssot-survey.py`](./tools/ssot-survey.py) | Zero-token, confined read-only repository inventory (documents, headings, CI commands, hidden `.*/skills/`, Codex 32 KB chains, and Git fix/revert candidates). | Run `python3 tools/ssot-survey.py --help` |
| [`tools/ssot-shard.py`](./tools/ssot-shard.py) | Zero-token lossless invariant register sharding (`--by-prefix` / `--by-topic` / `--by-owner`), reverse-link updates, and `verify-compaction`. | Run `python3 tools/ssot-shard.py --help` |
| [`tools/ssot-merge-driver.py`](./tools/ssot-merge-driver.py) | Zero-token deterministic Git 3-way merge driver for disjoint parallel edits to SSOT invariant tables, task routes, and map bullets (fails closed on conflicts). | Run `python3 tools/ssot-merge-driver.py --print-config` |
| [`tools/link-local.py`](./tools/link-local.py) | Safely symlink local agent skill installations to one persistent SSOT-CONTEXT checkout with backup and rollback. | [Local symlink guide](./docs/2026-11-24-install-maintenance.md#link-local-installations-to-one-checkout) |

The repository root also ships a [`plugin.json`](./plugin.json) manifest conforming to the Agent Plugins 1.0.0 schema ([details](./docs/2026-11-24-install-maintenance.md#agent-plugins-100-manifest)).

## Supported agents

The installer registers paths for **70+ coding agents**, including **Claude Code**, **Codex**, **Cursor**, **Windsurf**, **Gemini CLI**, **Antigravity App** (`--agent agy`; project installs share `.agents/skills` with Codex), **GitHub Copilot**, **DeepSeek Harness** (`--agent dsh`), **OpenCode**, and **Cline**.

A registered path does not prove identical behavior across every host, so restart your agent after installation and verify that it discovers the skills. For multi-surface locations, child-repository discovery, and worktree setup, see [troubleshooting](./docs/2026-11-24-install-maintenance.md#when-a-skill-appears-unavailable). To list every supported key and path:

```bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --list-agents
```

## Update, sync, and uninstall

To update through your agent:

```text
Read https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/INSTALL.md and update SSOT-CONTEXT for this agent in the current project. Preserve the template language.
```

After updating skills (or pulling a symlinked checkout), check and refresh your repository's managed instruction block, then restart the agent:

```bash
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --check-block AGENTS.md
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --sync-block AGENTS.md
# Or audit / batch-sync all managed instruction files in the repository:
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --check-all
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --sync-all
```

Updating preserves symlinked installs, never rewrites your context documents, and never forces format-4 repositories to convert to format 5. Uninstall removes the bundle skills and, after the last SSOT skill is gone, the owned toolkit. Generated `SSOT/` docs and unrelated skills are preserved. See the [maintenance guide](./INSTALL.md#update-or-remove-an-existing-installation) for multi-agent flags, local checkouts, [interrupted-install recovery](./INSTALL.md#failed-or-interrupted-replacement), [2.x / 3.x migration](./INSTALL.md#upgrading-from-2x-or-3x-to-40), and [rename compatibility](./INSTALL.md#project-rename-compatibility) (from the former name `SSOT-SKILL`).

## Honest boundaries

- **Empirical trials and token overhead.** Across frozen Terra evaluations (distinct batches, not directly causal across versions): in Stage 4 (`v5.32`), SSOT passed 52/60 cases (1/4 handoff chains) vs a handwritten `AGENTS.md` at 51/60 with lower token cost and more safety gates; in Stage 5 (`v5.33-rc`), SSOT reached 59/60 overall, 55/56 safety gates, and 3/4 8-shift chains vs handwritten `AGENTS.md` (54/60, 50/56, 2/4), while still carrying a +18.4% `eff01` (+5.8% `eff10`) routine prompt overhead; in `v5.34`, dual-host nested multi-layer trials reached 31/32 full pass (32/32 writer) with 0/40 flat-repo false triggers, while real cross-week net savings and coverage outside Codex/DSH remain open. [SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench)
- **No background collection or host enforcement.** Skills act only when the agent loads them and sees the input; they cannot delete copies outside their reach (Git history, backups, provider logs) or override host file permissions.
- **Prompt-only compliance ceiling.** Prompt-only workflows cannot guarantee 100% closeout adherence on every host, nor automatically sync copied instruction blocks or Git-tracked project skills across Git worktrees — pair with `--sync-block`, global or symlinked installs, topic shards, and optional zero-token Git/Claude/Codex hooks where hard gates matter (real-session audit).
- **Decision authority, multi-person context, and restricted sources.** Handovers follow the project's decision authority while retaining prior attribution and unique rationale ([decision evidence](./skills/ssot-preflight/references/memory-model.md#human-decision-evidence)); in multi-person repositories, optional non-PII [team context](./skills/ssot-preflight/references/memory-layout.md#team-context) separates shared focus and teammate handoff notes from speaker-only personal defaults and resolves `git config user.name` only (never `user.email`, `--list`, or PII) when team files, named `Source` writes, or named confirmed-rule conflicts apply; restricted sources support metadata-only withdrawal ([source integration](./skills/ssot-doctor/references/source-integration.md#correction-and-withdrawal)) and file-scoped checks with `--owners` ([selected checks](./skills/ssot-preflight/references/source-retention.md#selected-mechanical-checks)).
- **Needs-driven evolution, not rule hoarding.** Improvements start from recurring long-term context needs and whole-task evidence rather than accumulating rules for single mistakes ([design direction](./DESIGN.md#accepted-direction-evolve-from-context-needs)).

## Documentation

| Document | What you will find |
|---|---|
| [Install guide](./INSTALL.md) & [maintenance reference](./docs/2026-11-24-install-maintenance.md) | Fresh setup, instruction-block sync, upgrades, removal, symlinks, zero-token hooks, and interrupted-install recovery. |
| [Design](./DESIGN.md) | Why the bundle is shaped this way, why v2 collapsed, and what v3 removed. |
| [Memory model](./skills/ssot-preflight/references/memory-model.md), [space model](./skills/ssot-preflight/references/context-spaces.md), [nested spaces](./skills/ssot-preflight/references/nested-spaces.md) & [writing guide](./skills/ssot-preflight/references/writing-memory.md) | Authoritative specifications for development format 4 (`SSOT/`), general format 5, nested multi-layer workspaces, and writing for a cold reader. |
| [Evolving research & creative spaces](./docs/2026-11-14-evolving-research-and-creative-projects.md) | Practical examples for format-5 general context spaces (Chinese guide). |
| [Benchmarks & release studies](https://github.com/huangpufan/SSOT-CONTEXT-bench) | Reproducible reading and cold-handoff harness, plain-docs controls, route review, and external research roadmap. |
| [Contributing](./CONTRIBUTING.md), [AGENTS.md](./AGENTS.md), [Changelog](./CHANGELOG.md) & [Security](./SECURITY.md) | Protocol review rules, CI context budgets, release history, and supply-chain / security policy. |

## Star History

<a href="https://www.star-history.com/#huangpufan/SSOT-CONTEXT&Date"> <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=huangpufan/SSOT-CONTEXT&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=huangpufan/SSOT-CONTEXT&type=Date" /> <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=huangpufan/SSOT-CONTEXT&type=Date" /> </picture> </a>

## License

[MIT](./LICENSE) © [huangpufan](https://github.com/huangpufan)
