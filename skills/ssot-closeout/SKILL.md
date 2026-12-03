---
name: ssot-closeout
description: Capture decisions, corrections, rejections, or verified pitfalls/better practices immediately (even mid-session or in linked spaces), record handoffs and reconcile batch changes.
---

# SSOT Closeout

Use the explicit entry or default `SSOT/README.md`. Check its header, setup, permissions, protections and owner rules before opening linked owners. Batch already-authorized reads. Keep restricted sources closed during searches, comparisons and checks. Source tasks stay with their executor. Report discrepancies in the requested output. State changes need separate authority.

## Closeout Core

- Preserve exact wording, unique prior reasons, live temporary windows and pending proposals. Partial replacements preserve residual exceptions and their standing.
- Reconcile affected sibling playbooks, guides and hidden `.*/skills/` project skills. Never edit external `ssot-*` or unrelated skills.
- **Edit and compact in place**. For superseded guidance or chronological dated entries (`>=5` dated headings or dated bullets), keep live terms at the top. Drop single-task verification receipts. Offload superseded history to a cold archive or fixed-layout cold tail.
- When this inline Closeout Core covers the change, apply the edit, read back, and verify below—do NOT open `decision-capture.md`, `batch-closeout.md`, `writing-memory.md`, or `source-retention.md` unless handling complex multi-file cold migrations, unrecorded history recovery, or formal source withdrawal/retention policy.

## Choose the route

- **Settled choice, including discussion only.** Capture it before dependent work. Check who approved what, when it takes effect, their words and the question they answered. Record the decision maker, source, scope and stated reason in the authorized owner. Preserve recorded acceptance if the original is unavailable. Leave unstated reasons unknown. Mark accepted-but-unbuilt changes planned. A request to change protected behavior requires [departure review](../ssot-preflight/references/protection-departure.md).
- **One settled prose edit (read back and stop).** If this batch only edits prose in one existing owner (no register, route, sibling-playbook, hidden-skill, or restricted-source scope), check authority, terms and dependencies, update and compact in place, skip hidden skill scans, reopen the saved passage from disk, and **stop** without opening `ssot-preflight`, `decision-capture.md`, or running `ssot-check.py`. For downstream uses, check relevant hidden `.*/skills/` (excluding managed bundles) and update affected child instructions and superseded drafts within write authority.
- **Batch end.** Compare this task's diff, conversation, observations and preflight findings with the relevant owners. Correct stale guidance, changed contracts, commands, workarounds, removal conditions and reusable pitfalls. Prior updates count. Register lasting human rules as confirmed with source and scope. Preserve authorized commemorative records in format 5. Use the [memory model](../ssot-preflight/references/memory-model.md#5-invariants) for unfamiliar register changes. Keep temporary expiry conditions and unresolved proposals visible. Remove resolved questions, gaps and receipts from touched owners. Keep the only permitted account of who chose an earlier rule and why. Offload history only within retention and layout authority. Use a separate cold file where allowed. For a fixed layout use a trailing `## History (cold)` / `## 历史记录（冷读）` and offer a split in one line.
- **Complex cases.** For unrecorded decision history, use [decision capture](references/decision-capture.md). For complex cold migrations, use [batch reconciliation](references/batch-closeout.md). For withdrawal or unresolved retention authority, establish [permitted use](../ssot-preflight/references/source-retention.md#permitted-use) before related reads or writes.
- **Pause, checkpoint or handoff.** Follow [task continuation](../ssot-preflight/references/task-continuation.md). Name writable owners and authorized evidence. Use host access restrictions where needed.

## Verify before finishing

Save, then in the same step reopen the saved passages from disk and run `ssot-check.py`. Compare exact terms, scope, standing, sources and unique reasons with permitted evidence. Limit behavior claims to the inspected domain and conditions. Skip the checker only for the clean single-owner prose fast-exit above or purely new external files touching no SSOT owner or linked path.

- **Restricted or uncertain reads.** Run `python3 <checker> <ENTRY> --owners <authorized-edited-files>` directly. Use the installed `ssot-doctor/assets/scripts/ssot-check.py` and the entry file. Name permitted edited Markdown owners and necessary permitted indexes relative to its directory. Omit restricted paths. For format-5 sibling owners add `--space-root DIR` for the agreed containing directory. Empty `--owners` checks the entry alone. Report coverage and exclusions. If unavailable, inspect permitted files manually and report the gap.
- **Unrestricted reads.** Run the same checker on `SSOT --since <commit>` for format 4 (batch start, or `HEAD` if uncommitted), or the entry alone for format 5 without Git. Fix or report scoped errors. For touched safe compaction candidates, compact, reread and recheck. Relay untouched, external-owner or layout-split candidates as a one-line target/action proposal without opening untouched files.
- **Report.** Name owners changed and why, or owners compared and why no update was needed. Leave unverified concurrent changes for `$ssot-doctor` catch-up and disclose them. Committing and pushing follow project rules.

## Setup and compatibility

Without `SSOT/` in a development repository, creation needs agreement (`$ssot-bootstrap`). While `SSOT/BOOTSTRAP.md` exists, update existing documents and leave remaining setup there. V2/v3 stays read-only: list uncaptured durable facts and offer agreed migration. Unknown/future formats stay read-only without downgrade. Independent workflows retain explicit authority within user limits. Ordinary undeclared non-repository work skips closeout unless a record is requested.
