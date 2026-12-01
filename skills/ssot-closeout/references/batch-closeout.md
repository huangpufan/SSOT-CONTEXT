# Batch reconciliation

After the entrypoint's comparison, read [writing rules](../../ssot-preflight/references/writing-memory.md), reusing current context. Read [layout](../../ssot-preflight/references/memory-layout.md) only for creating/splitting files or decision/research/workaround records; [context tiers](../../ssot-preflight/references/context-tiering.md) for active reorganization. Untouched/external/layout-split checker candidates alone trigger neither reference.

2. **Protect rules, then update each owner.** Protected rules, confirmed invariants and accepted decisions require explicit human acceptance within the [decider's authority](../../ssot-preflight/references/memory-model.md#human-decision-evidence) meeting [memory-model §5](../../ssot-preflight/references/memory-model.md#5-invariants). Without it, pause dependent work, report and ask; do not adopt conflicting behavior as truth.

   Update routed owners in present tense, preserving unaffected prose. Describe accepted exceptions within scope, retaining the remaining rule/status. Register lasting human rules and accepted departures as confirmed with dated Source/scope; undisclosed candidate clauses stay candidate, and confirmed clauses never become candidate.

   Follow §5 for concise rows/shards: offload touched `Source` bloat (`>500` chars), keeping confirmed `ID`/`Kind`/`Rule`/`Status` exact; move newly retired rows to an existing cold retired shard. Cold indexes contain one-line locators, without summary replays. Preserve every distinct constraint, exception, rejection reason, uncertainty and unique original reason.

   Delete verified resolved ephemera: `Open questions`, `Known gaps`, completed `- [x]` entry items, shipped `"Planned"` labels, fixed `gotchas.md` traps, met-condition workarounds and closed Entry task links. One-task choices belong in requested output; use decision records only for consequential choices without an owner. Label accepted-but-unbuilt behavior planned. Save, reopen from disk (same-step readback allowed), and verify accuracy and cold-reader clarity.

3. **Reconcile and compact.** Follow [changed guidance](../../ssot-preflight/references/context-tiering.md#reconcile-changed-guidance), including affected live uses and frozen dependencies. Consolidate touched warm logs into current governing state, retaining live temporary windows, unresolved proposals and residual exceptions. **Delete single-task verification/test-run receipts**; commits/CI own them. Offload superseded clauses, rejected trials and lengthy quotes to `decisions/` or `<topic>-history.md`; only fixed single-file layouts use trailing `## History (cold)`.

4. **Verify claims and structure.** Apply [claim check](../../ssot-preflight/references/writing-memory.md#checking-behavior-claims), including final summaries; reuse unchanged disk readbacks. Unless edits stayed outside `SSOT/` and routed owners without moved/renamed/deleted files or linked headings, run `ssot-check.py`: [selected checks](../../ssot-preflight/references/source-retention.md#selected-mechanical-checks) when restricted, otherwise `ssot-check.py SSOT --since <commit>` from batch start (`HEAD` if uncommitted). Reuse checks of unchanged results. Fix introduced errors, errors affecting your text and current mentions of moved/removed files.

   Compact touched safe `compaction candidates`, reread and recheck. For untouched bloat, first-time splits, Format-5 multi-file splits, external owners or confirmed-rule rewording, NEVER open untouched files, `memory-layout.md`, or `context-tiering.md`, or hijack the diff. Relay checker target/action in step 5's one-line proposal and stop. Report out-of-scope errors and coverage.

5. **Report.** Carry checked input conditions into the reply. Name changed owners and why, or compared owners and why nothing became wrong/missing. Relay remaining untouched/layout-gated candidates in one line naming target/action and inviting "yes" or `$ssot-doctor`.

When project rules allow, commit SSOT edits with the changes they describe. This route grants no commit/push authority.

Done: each candidate is captured or explicitly judged non-durable; claims match inspected evidence; any required checker reports no errors in this batch's text, touched safe compaction is verified, and remaining candidates/out-of-scope errors are reported.
