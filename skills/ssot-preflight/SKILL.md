---
name: ssot-preflight
description: Read SSOT before substantive work in a repository or declared space. Follow its bounded lookup and edit routes. Skip pure commands and cosmetic edits.
metadata:
  protocol_version: "5.32"
  bundle: "SSOT-CONTEXT"
---

# SSOT Preflight

Use the explicit entry or default `SSOT/README.md`. Before opening linked owners, check its current header, ownership, permissions and protections. Batch only reads whose authority is already established. Keep restricted sources closed, including during searches. For withdrawal or uncertain permitted use, consult [source retention](references/source-retention.md#permitted-use) before dependent reads.

## Routine Core

- Distinguish observed behavior, unbuilt plans and unknowns. Never invent reasons or status. Keep proposals open and temporary windows active within their terms.
- Preserve confirmed and candidate invariants. Before weakening either, stop dependent work and ask the authorized owner about the specific loss.
- On a confirmed-invariant conflict (unless that loss is already accepted), stop and ask immediately without opening `protection-departure.md` or delegating subagents.
- Format 5 uses named owners without requiring Git. Distinguish standing decisions from drafts and operators from approvers. Never open restricted sources.
- Check `ENTRY` before broad listings (`ls`, `find`, `glob`), and never list, glob, search, or inspect restricted/untracked paths named there.
- On large or multi-module workspaces when `ENTRY` is large or does not directly name the file answering the task (never on small entries or named-file typos), run the companion CLI (`ssot-tools/ssot` beside your agent's `skills/`, e.g. `.agents/ssot-tools/ssot` or `.dsh/ssot-tools/ssot`) via `ssot search "<query>" --exclude <restricted>` before reading long entries or running manual scans; fall back to bounded manual search if absent.
- On routine reads, lookups, and scoped edits covered by this Routine Core, batch the entry and named owners in one step—do NOT open `memory-model.md` or `context-spaces.md` unless handling format migration, conflicting multi-space structure, or unfamiliar register/tiering edge cases.
- If a scoped bugfix, refactor, or typo changes no durable rule, invariant, decision, or reusable pitfall, finish directly without loading `ssot-closeout`.
- When the user's request clearly records, reverses, or updates a durable rule/decision, read `ssot-closeout/SKILL.md` in the same initial batch as the entry and owners.

Answer from the authorized owner when it settles the question. Follow its requirements. Before writing or moving content to a destination that triggers delivery, publication or execution, verify authority for that effect. Delegated choice alone permits a draft or handoff. Delegated release uses the designated destination.

Explicit SSOT checks, reviews and catch-up use `$ssot-doctor` even alongside implementation. Ordinary code reviews use preflight. For agreed general-space setup or conflicting space structure, consult [general context spaces](references/context-spaces.md). Unknown/future formats stay read-only pending a compatible writer. Undeclared non-repository chat, research or creation skips this skill.

## 1. Find the entry point

- **Development repository without `SSOT/`.** Offer `$ssot-bootstrap`, explaining that setup writes a documentation tree and may span sessions; await agreement. If declined/deferred, proceed without SSOT and do not offer again this session.
- **`SSOT/BOOTSTRAP.md` exists.** Setup is unfinished. Offer to continue it, and meanwhile use what is already written.
- **Known v2/v3 layout.** Keep it read-only pending agreed migration: coverage labels and review records are historical, while relevant adjudications, user constraints, limits and open questions still bind. Offer preservation-aware migration via `$ssot-bootstrap`.

## 2. Read what this task needs

Read orientation, routes and questions. Read compact entries together; bound large excerpts and search registers in place. Recover truncated text before relying on it. For unfamiliar register structure or admission, consult the [memory model](references/memory-model.md#5-invariants).

1. **Invariants.** Search the register for affected outcomes, including general rules and related topics. When `## Invariants` links [topic shards](references/memory-model.md#5-invariants), read the cross-cutting rows in the entry and open only matching shards, skipping cold retired shards (`invariants/retired.md` or `ssot_tier: cold`) on routine tasks. Use route terms, user-facing behavior and dependencies to find matches. If headings or terms are unclear, widen to related shards and product or architecture owners. Read each matching row and its linked explanation with conditions and exceptions intact. Section 3 says what to do when the change could break one.
2. **Open questions.** Report blockers; pause only dependent work.
3. **Known traps and limits.** Read relevant gotchas/gaps; fix each, deliberately work around it, or explain why inapplicable.
4. **Routes.** Follow matching task routes to owner sections and their stated expansion conditions. If no route fits or a link is stale, use the product and architecture entries, then search for the current owner. Read related constraints across owners before changing shared behavior; a route is a starting point, not the task boundary.

   Skip cold targets on routine tasks—cold archives (`decisions/`, `archive/`, `history/`, `*-history.md`, `*-archive.md`, `ssot_tier: cold`), concluded `research/`, and trailing intra-file cold sections (`## History (cold)`, `## Archive (cold)`, `## 历史记录（冷读）`, `## 历史归档（冷读）`, or `<!-- ssot:cold -->`)—and open them only when tracing reasons, rejected options, research evidence, or conflicts. Avoid whole-tree reads.
5. **What you rely on.** When an SSOT statement decides how you will implement something, check the evidence appropriate to its domain first. Code shows implementation, not whether a human decision was accepted. Note the mismatch so closeout fixes the document, or so you can report the violation.

Reuse retained instructions and model sections until updates or context loss. Refresh relevant entry sections/owners for each task, including dirty/untracked content; unchanged `HEAD` is insufficient. Within a task, reuse unchanged passages; reread after edits, scope changes or uncertain freshness. Batch independent reads and bound excerpts.

For oversized entries, repeated reconstruction from history, or requested tiering/compression, use [context tiers](references/context-tiering.md#when-reading-has-become-costly). Ordinary reading keeps the routes above.

## 3. Find what the change must preserve

Skip this section for read-only review or investigation (still note observed violations). Before you settle on an implementation, identify the behaviors and boundaries the change could affect: their canonical owners and the domain evidence that establishes them. For software, inspect tests, boundary checks, guards and fix/revert history; trace cross-file callers/shared state. For creative, research or human-decision work, use the relevant canon, original materials or accepted source exchange rather than requiring code evidence. Admit an inferred rule only with evidence that people deliberately protect that outcome under those conditions.

Before implementation, state each affected registered or newly admitted rule: "Must preserve: [outcome and conditions] — [evidence]." Compare the request with these rules. For a concrete conflict, propose a preserving design, stop and ask directly (confirmed invariant), or follow [protected departure review](references/protection-departure.md) for contested departures. Continue independent work. Record missing rules through closeout with evidence of who accepted what. Preserve recorded acceptance. Only inferred rules are candidates.

## 4. Before your first change, and while you work

When resuming paused or interrupted work, follow [task continuation](references/task-continuation.md) before planning from its saved state.

Invoke `$ssot-closeout` immediately when the user settles or revises a durable choice (even in discussion), before dependent work. Use closeout for requested handoffs, lasting findings, stale or missing guidance, and SSOT, owner or linked-path changes. Compare the batch with the relevant owners already read before taking the routine fast exit. Read-only work without these triggers finishes directly. Severe entry truncation or a bloated startup log may warrant a one-line `$ssot-doctor` compaction note without extra reads.
