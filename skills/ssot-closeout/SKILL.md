---
name: ssot-closeout
description: Capture decisions, corrections, rejections, or verified pitfalls/better practices immediately (even mid-session or in linked spaces), record handoffs and reconcile batch changes.
---

# SSOT Closeout

Source tasks remain with their executor; report discrepancies in the requested output. State changes need separate authority.

Establish [permitted use](../ssot-preflight/references/source-retention.md#permitted-use) before restricted/withdrawn evidence reads. Check the explicit entry or default `SSOT/README.md`: format, setup, protections and owner rules. Read its header/headings alongside this skill before linked owners. Once permissions/protections are verified, batch authorized reads and reuse current text.

## One settled edit (formats 4 and 5 fast path)

After setup, when one accepted decision changes only one authorized prose owner (not protections, invariant tables, routes, sibling playbooks/child instructions, same-session superseded drafts, or matching repo-local skills already known in scope (do not proactively scan hidden .*/skills/ folders on a clean single-owner prose edit)):

- **Verify authority first:** check approvers, effective scope, and dependencies. A proposal or missing approval leaves the current rule in force. Changes to protections, registers, routes, or multiple owners skip this fast path and follow **Choose the route** below.
- **Edit and compact in place:** update the passage with the accepted terms, source, scope, stated reason, and effective point, removing resolved `"Planned"` labels and single-task receipts while preserving unaffected terms and the only retained account of who chose the prior rule and why (within retention permissions). If the owner already stacks superseded guidance or chronological dated entries (`>=5` dated headings or dated bullets), consolidate active rules, live temporary windows, and unresolved proposals at the top (keeping their dates and uncertainty), drop single-task verification receipts while keeping unique reasons, and offload only superseded history to a separate cold file when allowed—or below a trailing `## History (cold)` / `## 历史记录（冷读）` heading if file layout is fixed (adding a 1-line split offer).
- **Read back and stop:** reopen the saved passage from disk (may batch right after saving) and verify the new terms, source, scope, and history. **Stop here**—readback completes a clean single-owner prose edit; do not open `decision-capture.md`, `ssot-preflight`, `memory-layout.md`, `context-tiering.md`, or run `ssot-check.py` unless the project requires extra checks.

Handoffs name writable owners and authorized evidence; use host access restrictions where needed. Otherwise format 5 follows [general context spaces](../ssot-preflight/references/context-spaces.md#use-and-maintain-a-space), including lifecycle and handoff.

## Development repositories

- Without `SSOT/`, creation needs agreement (`$ssot-bootstrap`). While `SSOT/BOOTSTRAP.md` exists, update existing documents and leave remaining setup there.
- V2/v3 stays read-only: list uncaptured durable facts and offer agreed migration. Unknown/future formats stay read-only without downgrade. Independent workflows retain explicit authority within user limits; they cannot rewrite older SSOT or widen permission.
- Ordinary undeclared non-repository work skips closeout unless a record is requested. For format 4, reconcile this batch's verified changes in their single owner. Leave unverified concurrent changes for `$ssot-doctor` catch-up and tell the user. Read only needed [model](../ssot-preflight/references/memory-model.md) sections.

## Choose the route

- **Broader durable choice just settled** (register, route, protection, or multi-owner change outside the fast path above): follow [immediate decision capture](references/decision-capture.md) now. Batch reconciliation waits until the batch ends.
- **Pause, checkpoint or handoff requested:** follow [task continuation](../ssot-preflight/references/task-continuation.md) in the authorized task owner.
- **Batch end:** compare this task's diff, conversation and observations with the relevant owners. Include decisions and rejected alternatives, changed contracts or behavior, traps and causes, commands, workarounds and removal conditions, lasting directives, lasting findings, wrong SSOT statements and missing protected rules. Use [what to store](../ssot-preflight/references/memory-model.md#2-what-to-store-and-what-to-leave-out) if durability is unclear.

Before deciding nothing changed, compare touched-area owners and problems preflight surfaced, reusing unchanged passages under [preflight's reuse rule](../ssot-preflight/SKILL.md#2-read-what-this-task-needs). Correct stale guidance in scope even when code explains it; prior updates count.

- **Nothing durable missing:** write no logs, timestamps or checked markers. Report owners compared and why no update was needed. Stop only if edits stayed outside `SSOT/` and routed owners, without moved, renamed or deleted files or linked headings.
- **No further SSOT edits:** verify new/broader claims with [claim check](../ssot-preflight/references/writing-memory.md#checking-behavior-claims). Run `ssot-check.py` unless a check covered this unchanged result: [selected checks](../ssot-preflight/references/source-retention.md#selected-mechanical-checks) when restricted, otherwise `python3 <ssot-doctor skill directory>/assets/scripts/ssot-check.py SSOT --since <commit>` (`HEAD` if uncommitted). Resolve or report scoped findings.
- **Checker compaction candidates:** auto-compact touched safe items and re-verify. For untouched, external-owner or layout-split candidates, NEVER open untouched files, `memory-layout.md`, or `context-tiering.md`: relay target and action from the checker summary as one 1-line proposal and stop.

For durable changes, follow [batch reconciliation](references/batch-closeout.md), starting at step 2. Committing and pushing follow the project's rules.
