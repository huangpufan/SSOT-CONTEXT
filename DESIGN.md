# Design: why SSOT-CONTEXT is shaped this way

This file records the design inherited from version 3 and the ownership changes in version 4, so that later changes do not quietly rebuild what it removed. How to change the protocol is in [CONTRIBUTING.md](./CONTRIBUTING.md#changing-the-protocol). What a consumer's `SSOT/` contains is in [memory-model.md](./skills/ssot-preflight/references/memory-model.md).

## The job

A new agent often lacks the history of the work. SSOT-CONTEXT maintains small routed context: what a subject is for, how its parts relate, which choices people established, why they matter and where the traps are. It began with development repositories and now adds explicitly declared research, creative, personal and organizational spaces. Existing development format 4 remains supported. General format 5 is defined in [context-spaces.md](./skills/ssot-preflight/references/context-spaces.md); its [accepted direction](./docs/2026-11-10-context-generalization.md) preserves development protections and distinguishes planned work from observed results. Reading and upkeep should justify their cost on whole tasks.

## Accepted direction: evolve from context needs

On 2026-11-16 the user set the continuing direction for this project: “我们会不断从任意的对于长期维护的 context 的需求出发，注意，是从需求出发，然后去完善和增强我们的这个 skill。我所开发的项目里面的任何东西都算，当然，不局限于我所开发的项目”. This governs how maintainers discover and evaluate improvements to the bundle. Any need to maintain context over time can inform that work: everything within a development project is eligible, as are needs outside software and outside the user's own projects. The domains above are examples, not an exhaustive list.

On 2026-11-20 the maintainer described the central need as “围绕目标，管理方法与进展，记录和更新用户的偏好以及决策”. A successor needs to connect the goal to a method, to the work actually completed and to the choices that still govern the next action. A decision can be accepted today and govern only a later edition or one part of a rollout. The [5.12 review](docs/2026-11-20-conditional-context-v5.12.md) follows those distinctions through capture, use, handoff and withdrawal.

Begin with whose context needs to survive, what they need to understand, do or preserve later, how the situation changes, and what is lost when context fails. Authorized experiences and exact expressions can be valuable in their own right. Examine how the current skills, content owners and host tools serve that need before proposing a feature or rule. An existing route may already suffice; an observed gap may belong to a consumer document, template, integration, evaluation method or shared protocol. Choose the responsible owner and the smallest reliable improvement, preserving the context needed to understand it.

Keep investigating as real use exposes new needs. For each proposed improvement, retain enough of its motivating scenario, current support, remaining uncertainty and observable success to test it; use an existing task or research owner rather than requiring a new ledger in every consumer. Distinguish demonstrated failures from untested needs and deliberate capability boundaries. [Protocol review](./CONTRIBUTING.md#changing-the-protocol) and the [evaluation method](./tests/benchmark/METHOD.md) determine whether a shared change earns its whole-task cost. A request for discussion yields recommendations until implementation is authorized. Broad relevance does not grant access to other projects, collect private material, or change consumer owners.

The maintainer clarified on 2026-11-20 that exploration continues beyond a successful experiment. Use the [current route review](./docs/2026-11-20-context-evolution-route.md) when choosing the next investigation. Update it when evidence changes which stage we have reached, which alternative deserves attention or what would justify deployment. Give any progress percentage a named destination and denominator. Routine edits do not need a route review.

The [2026-11-16 needs review](./docs/2026-11-16-context-needs-review.md) applies this direction to the current bundle; its proposed investigations are not shipped capabilities.

## Accepted direction: reduce the cost and friction of using and maintaining context

On 2026-11-20, after comparing ordinary project documents with the installed skills, the maintainer set a continuing goal for SSOT-CONTEXT: “不光是维护，还有使用过程中的消耗，也要尽量降低，降低一切摩擦”. A person who asks for a price, changes a settled rule or takes over a project should spend as little time and model input as the correct outcome allows. This applies from setup through everyday use, updates, handoff and recovery. Waiting, needless confirmations, repeated reading and making the user repair a poor handoff also count.

Use the same task with ordinary, well-kept documents as a reference. When that reader succeeds cheaply, investigate the extra work the skills caused. When extra work preserves a permission boundary or a decision the next person needs, verify that benefit and look for a cheaper way to keep it. Compare the cost to the person recording a change and to the people using it afterwards, including failed attempts and rework. Account for the cost of developing and testing the bundle separately. The [evaluation method](./tests/benchmark/METHOD.md) describes the measurements.

## What happened in v2

Version 2 grew from 0.8 MB of skills (2.50, June 2026) to 1.9 MB (2.86, October 2026), and its lint script grew from 50 KB to 400 KB of Bash. There were 36 protocol versions in four months. Most later commits reconciled clauses that earlier fixes had made inconsistent.

The repositories that used it showed the cost:

- None of the five repositories ever reached the protocol's own finish line (`converged`). One had 406 SSOT commits, and all 17 of its areas were still marked `gap` or `stale`.
- Status ledgers, histories, review records, and manifests made up 15–38% of the SSOT bytes. One `STATUS.md`, which agents had to read before every task, had grown to 213 KB.
- About a third of all commits in the heavy users changed only SSOT files.
- The governance did not keep the facts fresh. One product document still gave a schema version that the code had passed several migrations earlier.
- Documents meant for people filled up with the protocol's bookkeeping vocabulary, and readers said they could not follow them.

The cause was in how the protocol changed, not in any one rule. Each observed agent mistake became a new clause, a lint check, a template field, a version bump, and a catch-up task for every consumer. Each fix was tested on its own case. Nothing asked whether the duty belonged in a general protocol at all, or whether the whole still paid for itself.

## Principles retained in v4

1. **Memory, not verification.** SSOT keeps what helps the next task. Proof that one task works stays in its commit, pull request, or test run.
2. **Store only what the code cannot tell you.** Don't restate fields, versions, or configuration values. Explain intent, system relationships, decisions, rejected options, and traps.
3. **One required file.** `SSOT/README.md` is the entry point; every other file exists only when it has real content.
4. **People's rules are the one strongly governed thing.** Confirmed invariants cannot be changed by an agent, and every invariant links to its single explanation, inside `SSOT/` or another maintained repository-local owner. Since 3.5 this also covers rules an agent recovers from evidence that people protect them (a guarding test, a restoring fix): they bind until a person settles them, and a request that merely names the new behavior is not that person's approval, because the requester may not know the protection exists.
5. **Releases never create work for consumers.** The data format (`ssot_format`) changes only when old SSOTs would be misread. A new bundle version alone never asks a repository to catch up.
6. **Machines check only what machines can decide.** Links, anchors, the register's shape, sizes, and file paths that git says were deleted or moved. Truth and readability are reviewed by an agent, and the review says how far it went.

## Accepted direction: preserve uncertainty

On 2026-11-06 the user confirmed this project's design direction: “承认模糊，承认不确定，模糊的正确比坚决的错误要好得多。” Keep what is known, inferred, undecided, and unverified distinct, and state how far the evidence reaches. Do not invent confirmation or rationale to make a record look complete. Uncertainty blocks only the work that depends on resolving it; independent work continues. This accepted direction preserves honest limits and does not lower verification requirements.

## Long-term work and recovery

A successor needs the current outcome and its success conditions, the methods still applicable, and enough evidence to choose the next safe action. Enduring goals and methods belong to their topic owners. Active progress, including uncertain external effects, belongs to the task. A changed goal can warrant checking a pending action and the evidence it relies on. Earlier observations retain their original conditions, and protected rules change through their own approval path.

An established preference guides choices within its stated scope and can yield to an authorized instruction for one task. Binding rules and consequential accepted decisions keep their standing. The [5.10 design and trials](./docs/2026-11-20-context-lifecycle-v5.10.md) trace these boundaries through both formats, including a pause and fresh-session handoff, and explain the shared route for restricted sources.

A saved next action can outlive the goal that justified it. On resumption the executor needs the governing decision and the latest relevant receipt. A new decision can end future work while an earlier request is still in flight. Keeping the decision with its owner lets the original executor reconcile that request. A person preparing a report from the same record has a different responsibility and may have no authority to close the underlying task. The [5.11 review and trials](./docs/2026-11-20-goal-changes-v5.11.md) follow these cases to the next actual deliverable.

A project can hand execution to a new editor while its board retains the right to revise a shared booking. It can also explicitly transfer that decision right. Record who made each choice and use the grant that applied to its subject and time. The [5.13 study](docs/2026-11-20-context-stewardship-v5.13.md) traces this distinction across cold sessions and tests how a successor can inspect the current owner of a past decision.

## Why v4 changes the format

Repositories already have maintained design documents, machine-checked contracts, research, and follow-up systems. Moving all their durable facts into `SSOT/` can create duplicate authorities or discard the context that explains a decision. Format 4 makes `SSOT/README.md` the entry point and records the owner routes; a maintained document elsewhere in the same repository can remain the authority. Raw conversations, task artifacts, and runtime state keep their appropriate owners rather than becoming a second SSOT archive.

A user's confirmation, correction, rejection, or scope limitation can matter before implementation finishes. Closeout therefore also captures accepted durable decisions immediately and reads the saved passage back; batch closeout still reconciles the final behavior. The capture keeps the question answered, the source and words, the accepted scope, implementation state, and any unknown rationale. A later decision replaces only the part it actually changes.

Code history cannot recover all of that intent. Bootstrap and catch-up inventory accessible project-related AI conversation sources, recover the relevant question and answer with later corrections, and revisit appended portions of existing threads. Private raw transcripts stay out of the repository. A commit watermark covers commits, not chats; inaccessible sources and unexamined ranges remain explicit gaps. This is an agent workflow, not an autonomous background collector or a guarantee of zero omissions.

The format change makes old v3 installations unsafe writers of external-owner routes. Old v2 and v3 memory stays readable but read-only until an agreed, preservation-aware bootstrap migration. Reorganization must account for meaningful content before replacing its source with a pointer; structural success alone cannot prove that nothing was lost.

## Routine reading and branch costs

General-space and source processing are conditional branches, not extra reading for every developer task. Format 5 distinguishes evidence, normative acceptance and scope without requiring a universal item schema; explicit/standing authorization can preserve experience records independently of selective agent knowledge extraction. Top-level goals and cross-domain tradeoffs have real owners, while original materials, current task context and live state retain their own owners. A route neither grants permission nor automatically makes upper constraints discoverable from an unrelated child entry.

The [5.0 native report](./tests/context/trials-5.0.md) observes the specified protection, general-space and installed paths while retaining higher developer token cost in its small paired sample. The coordinator accepts that bounded tradeoff for the added responsibilities; neither general performance improvement nor user acceptance of a particular increase is inferred. Final source metadata/checker changes have separate mechanical evidence under their actual identities. [CONTRIBUTING](./CONTRIBUTING.md#protocol-budgets) owns the resulting size gates.

The distinct marker protects new semantics from old writers only when they discover it: old 4.5's non-4 branch is read-only, but its obsolete downgrade suggestion is not safe migration advice. General entry wiring states a 5.0+ writer requirement; known older writers upgrade or keep an explicit read-only route. Development consumers do not convert merely because the bundle becomes 5.0. Unknown/future formats stay read-only rather than being downgraded.

The [source adapter](./skills/ssot-doctor/references/source-integration.md) provides item/version identity, duplicate/conflict reporting and verifiable owner-readback progress for an explicitly scoped connector task. The agent still interprets evidence and writes the authorized owners. It is not a provider collector, scheduler, second document store, permission service or completeness certificate. Its POSIX state carries metadata/digests/locators and registered references, not source prose; host tool logs remain a separate possible copy. Stop-use, historical supersession, withdrawal and physical deletion are different operations. These boundaries preserve the v3 decision against permanent context governance ledgers.

A routine task should pay only for the knowledge it uses. Preflight locates the entry format and headings before loading the shared model, opens only the relevant sections or matching invariant rows, and recovers cut-off ranges in place when a tool response truncates a large entry. The shared model keeps daily using-memory rules while routing layout, writing rules, and protected-departure review to separate references read at point of use.

Agents read Markdown with ordinary file tools rather than a dedicated reader script. Task routes identify owner sections, the questions they answer, and when related constraints need reading; missing or stale links trigger owner discovery, and routes never define the full impact boundary. A dedicated reader added in 4.3 was removed in 4.4 because its section selection did not establish a whole-task improvement and added another interface to maintain.

Closeout keeps write gates and route selection in its entrypoint and discloses batch reconciliation separately so immediate decision capture does not load the full batch guide. Retained skill instructions are reused until an observed update or context loss, while each new task refreshes the project entry and relevant owners, including dirty content, without introducing a persistent cache or review ledger. The [reading benchmark](./tests/benchmark/README.md) separates protocol comparisons from index-only comparisons and checks executable outcomes before comparing costs; [4.3](./tests/trials-4.3.md) and [4.2](./tests/trials-4.2.md) preserve historical mixed and rejected measurements in their original scope.

Later 5.14–5.34 refinements kept format 4 and format 5 unchanged while lowering routine friction and extending governance across real repositories and nested multi-layer hierarchies: bounded single-owner lookup and in-place prose capture with same-step post-write readback, optional topic-sharded invariants registers (`SSOT/invariants/<topic>.md`) checked across files by `ssot-check.py`, core-4 default installs omitting zero-use legacy compatibility shims, fast-close batch reconciliation with conditional `memory-layout.md` loading, direct read-only preflight exits without unnecessary closeout, shared cross-format task continuation (`task-continuation.md`), opt-in zero-token Git/Claude/Codex hooks outside `skills/`, and in 5.34 path-scoped multi-layer governance ([nested spaces](./skills/ssot-preflight/references/nested-spaces.md), zero-token `tools/ssot-layers.py`, `ssot search --focus`, backward-compatible optional `parent:` frontmatter, lowest-common-owner placement without shadow-copying parent invariants, frozen-child deferral pointers, and multi-layer verification). Paired studies and withdrawn candidates live in the [recorded release studies index](./tests/benchmark/README.md#recorded-studies-and-additional-lanes).

A shorter entry can save a skill activation and still make the whole task more expensive. Evaluate discovery, actual owner reads, decisions, edits and the next cold reader together. The [cross-domain study](docs/2026-11-20-context-paths-study.md) includes a replayable alternative for direct decision capture and concurrent edits, together with the conditions for adoption.

## Context tiers without another store

On 2026-11-16 the user proposed adapting database hot/warm/cold placement and compression to long-lived context, then authorised discussion with agy, implementation and installation into Calliope. The need is to keep daily orientation affordable while preserving current boundaries and recoverable reasons after repeated changes. [The design and discussion account](./docs/2026-11-16-context-tiering-design.md) records the motivating failures and the choices made.

[Context tiering](./skills/ssot-preflight/references/context-tiering.md) treats tiers as access strategies over existing owners, independently of acceptance, freshness and write permission. A maintained topic explanation avoids reconstructing the entire history; targeted historical lookup remains available when that explanation is insufficient. Consolidation is conditional. Shared reconciliation replaces the development-only supersession recipe and is reached by both format 4 and format 5, with immediate correction of misleading entry statements and pending boundaries. In 5.22, write-time reconciliation and capture began consolidating warm topic owners to current governing behavior when superseding earlier guidance or prior inline revisions—offloading superseded clauses, rejected-trial narratives and lengthy verbatim quotes to cold history while keeping older active rules hot/warm and letting routine preflight skip cold history and optional cold retired shards (`invariants/retired.md`); see the [5.22 semantic tiering study](./docs/2026-11-26-semantic-tiering-v5.22.md). Building on that foundation, 5.23 adds proactive long-term bloat auto-discovery and compaction across both formats without creating v2 ledgers or prose linters: `ssot-check.py` surfaces structural `compaction candidates` while exempting cold archives, cold retired shards and intra-file cold tails from warm reading-budget warnings; closeout compacts touched SSOT-owned bloat in place (preferring separate cold files by default, dropping single-task verification receipts and resolved ephemera, using a trailing `## History (cold)` / `## 历史记录（冷读）` boundary only when a space's single-file layout is fixed, and relaying untouched/external/layout-split candidates as a crisp 1-line proposal without opening untouched files); and `writing-memory.md`, `memory-layout.md` and the bilingual templates enforce current-truth-first ordering (`Open questions` above `Invariants`), short-paragraph and atomic-bullet structure, concise invariant cells, and 1-line lookup-only cold indexes; see the [5.23 auto-compaction and layering study](./docs/2026-11-26-auto-compaction-layering-v5.23.md). The bundle does not implement a background temperature tracker, storage migration or host context eviction. Native evidence and limits belong to [the 5.4 trials](./tests/context/trials-5.4.md), [the 5.22 study](./docs/2026-11-26-semantic-tiering-v5.22.md) and [the 5.23 study](./docs/2026-11-26-auto-compaction-layering-v5.23.md).

## What was removed, and what it would take to bring it back

The following left the bundle in 3.0. The full v2 implementation is frozen at the `v2-final` tag and installable with `install.sh --ref v2-final`:

- per-area coverage states, completeness checklists, the Q01–Q21 matrix, and `converged` certification;
- the `STATUS.md` and `HISTORY.md` ledgers, review archives under `.bootstrap/`, and `_manifest.md` inventories;
- tracking baselines advanced after review, and the obligation to audit after every protocol release;
- the 400 KB lint script and its prose-pattern checks.

Bringing any of these back needs what v2 never had: a failure seen in real use that v3 cannot handle, a trial that shows the addition helps on whole tasks, and a place in the [budget](./CONTRIBUTING.md#protocol-budgets).
