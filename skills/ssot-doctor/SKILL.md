---
name: ssot-doctor
description: Check, review or catch up maintained context when requested or routed by an SSOT skill.
---

# SSOT Doctor

Reviews propose corrections; authorized repair/catch-up follows requested scope. Fixing one finding authorizes that finding only; report other issues even in the same file.

For a withdrawal or restricted source, establish [permitted use](../ssot-preflight/references/source-retention.md#permitted-use) before reading related content. Inspect the explicit entry or default `SSOT/README.md`: 5 uses [general context spaces](../ssot-preflight/references/context-spaces.md), especially Doctor/catch-up; 4 uses the route below; known v2/v3 is reviewed read-only with an agreed `$ssot-bootstrap` migration offer; unknown/future formats stay read-only (identify their writer rather than proposing downgrade). Explicit source processing uses the conditional [source contract](references/source-integration.md). Ordinary undeclared chat/research/creation skips this skill.

Find where `SSOT/` is wrong, missing, contradictory, or hard to use, and say exactly how far your check went. Consult [`memory-model.md`](../ssot-preflight/references/memory-model.md) only when an invariant, evidence, or authority rule is unclear.

## 1. Agree on the scope


The scope includes named supplied decision sources (conversation excerpts, accepted proposals or decision history), not only git. Identify the available source set and gaps; without those sources, never claim complete decision coverage. Reconcile provided decisions through closeout’s [capture route](../ssot-closeout/references/decision-capture.md). Declare whole-memory, area/file, commit catch-up or protected-rule mining scope (mining follows `../ssot-bootstrap/references/mining.md`, with separate agents). Findings and health claims cover only that scope.

## 2. Run the mechanical check

Use [selected checks](../ssot-preflight/references/source-retention.md#selected-mechanical-checks) before any restricted/uncertain read, including the first invocation. Otherwise run `python3 <this skill's directory>/assets/scripts/ssot-check.py SSOT` from the repository root; for nested monorepos or multi-space workspaces, run `ssot layers --check` (or `ssot check --recursive`) via `ssot-tools/ssot` to inspect parent links, unrouted children, duplicate chain IDs, and every active layer.

- Report errors, warnings and non-blocking `INFO`, including `compaction candidates`, managed-block drift (`--check-block` / `--sync-block`) and [sharding](../ssot-preflight/references/memory-model.md#5-invariants). Do not edit instruction files unasked.
- Exit 3 means incomplete coverage or crash; retain findings. Report out-of-scope errors separately while continuing scoped review. The checker proves neither truth nor readability.

## 3. Review the scope

**Bounded review (stop rule).** For a standard scoped review (no catch-up, restricted source, or Format 5): run `ssot-check.py`, read only the scoped entry, linked owners, hidden repo-local `.*/skills/`, and domain evidence to check truth, contradictions, invariants, unwanted content, and any checker `compaction candidates`. Once those scoped reads and the checker finish, write `## 6. Report` immediately and **stop**—do not run `--help`/AST/checksum probes, grep installed skill bundles, or open templates, `ssot-check.py` source, or untriggered references (`memory-model.md`, `structural-review.md`, `context-tiering.md`, `memory-layout.md`, `nested-spaces.md`, `writing-memory.md`, `source-*`, `mining.md`).

For lifecycle/ownership/evidence gaps, use relevant [structural review](references/structural-review.md) methods and existing review roles.

For costly reading, accumulated history, `compaction candidates` or requested compression, use scoped [context tiers](../ssot-preflight/references/context-tiering.md); measure use, preservation and affected guidance. Prioritize **Compaction Candidates** by routine-read impact (Hot Entry -> Active Shards -> Warm Owners -> Cold Indexes -> Semi-durable), combining checker signals with truth and topology review.

Follow [compaction boundaries](../ssot-preflight/references/context-tiering.md#compaction-boundaries): execute permitted compactions within an authorized repair scope, and report proposals in review mode (or for external, Format-5 layout, or `confirmed`-rule wording changes).

- **Truth.** Check actionable statements (contracts, state ownership, commands, defaults, "planned" labels) against domain evidence (memory-model §3); a fresh helper checks best. Challenge absolutes and design-doc/ADR/comment intent claims. Separate unsupported/unbuilt intent from current behavior; repair scoped text, starting with recent `git log`.
- **Consistency.** Find contradictory facts, superseded decisions presented as current, and repo-local project skills contradicting owners/instructions (check hidden `.*/skills/` directly; exclude managed bundles).
- **Invariants.** Every row links to its canonical owner inside the repository. No rule changed meaning or status without a recorded user decision. Each candidate meets the admission rule in memory-model §5; candidates are not a backlog for the user to confirm.
- **What does not belong.** Flag restated code, proof of a single task, edit history, status about the documents themselves, resolved ephemera (answered `Open questions` / `Known gaps`, shipped `"Planned"` labels, fixed `gotchas.md` traps, met-condition workarounds, closed Entry task links), hot→cold startup leaks, and cold-index summary replays.
- **Usefulness to a newcomer.** Give an available fresh helper 3–5 real tasks (normal, failure/recovery, boundary) from `SSOT/README.md` through owners. Score against domain evidence and confirmed decisions; matching wrong docs is a finding. Report tasks or lack of independence.

## 4. Catch up on past commits

For commit catch-up, follow [commit catch-up](references/commit-catchup.md).

## 5. Catch up from conversations

For first or comprehensive decision recovery across AI products, or supplied conversation histories, follow [conversation catch-up](references/conversation-catchup.md). Git catch-up does not cover this source set.

## 6. Report

Report the scope, the checker result, findings ordered by impact (including prioritized Compaction Candidates when present), each with its file and evidence. Separate what you fixed from what remains or needs confirmation, and list what you did not check.
