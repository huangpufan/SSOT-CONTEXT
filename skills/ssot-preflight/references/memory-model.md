# SSOT Memory Model

This is the development format-4 model, which remains supported for normal reading and writing. Declared general format-5 spaces use the conditional [space model](context-spaces.md); the shared decision-evidence and protective-rule definitions below retain their meaning.

This file owns what a repository's `SSOT/` contains, where each kind of knowledge lives, and how it is written. The other SSOT skills link here.

Sections 1, 3 and 5 come first for contiguous preflight head-reads; section numbers and anchors remain stable.

## 1. What SSOT is for

`SSOT/` is long-term repository memory: goals, system understanding, methods, preferences and decisions that guide newcomers. Task owners keep execution progress; topic owners explain current rules, reasons and failed attempts. Human-protected architecture/product outcomes bind scoped changes. All work follows authorization and ownership, including human-approved canon/domain facts outside registers and decision records.

Domain evidence (§3) establishes facts. Single-task proof belongs in commits, pull requests or test runs, not SSOT.

Each fact has one maintained **owner**, routed from `SSOT/README.md`. Preserve canonical repository documents in place (`DESIGN.md`, `MEMORY.md`, canon, control documents, decision history); link rather than copy. Use existing owners before creating new ones. Routes grant no writes: link external repositories, reference material and runtime stores without editing them through this workflow.

Upkeep requires loaded instructions and visible input; unseen conversations and zero loss are not guaranteed.

## 3. Current, planned, and unknown

Readers act on what you write, so never present something planned as if it exists. Use plain labels near the claim:

- Describe observed behavior in its actual scope. During a partial rollout, say which parts have changed when that affects the task.
- Mark anything decided but not built, for example: "Planned, not built yet:… (see decision 0012)". Remove the label when it ships, or rewrite the text if the plan changes.
- Mark an agent's inferred follow-up, revisit or removal condition "Proposed, not decided", separate from the accepted choice. A reason for a decision does not establish a later action.
- Say what is unknown. "We have not verified this on macOS" is useful. Silence is not.

When a choice takes effect or ends on a condition, put the condition and its agreed consequence where people choose the method or act on the preference. Record what governs in the meantime. At use, check the evidence for the affected scope. If the same receipt identifies incompatible subjects or outcomes, resolve its identity before relying on it. A review date opens a review; continuation follows the agreement. Deployment alone settles no policy. If the trigger or interim authority is uncertain, proceed with work valid in either case and leave the dependent choice open.

Use evidence appropriate to the claim: code, tests and runtime for software behavior; canonical material and the actual text for creative continuity; original sources, data and methods for research; human-decision evidence below for accepted choices. Code describes current implementation, not authorization to replace a person's rule. When a document and the code disagree, distinguish a stale description, a violation of an intended rule, and intent not yet implemented. Correct the stale description or report the implementation gap; preserve the rule unless human-decision evidence establishes its replacement, and then replace only the authorized part.

A claim about verification must say how far the verification went. "Unit tests pass" does not support "works end to end", and evidence from one platform does not cover another. A performance number says how and when it was measured. Keep four things apart: what was decided, what the code does, what one run showed, and what is guaranteed in general.

### Human-decision evidence

Use the person's own words and the question or proposal they answer. A self-contained statement can establish its own scope. A bare “yes” requires the question. An existing formal decision in a canonical owner can also establish that a choice was recorded as human-established or accepted under that owner's recording protocol. Preserve that recorded standing, including `confirmed` for a lasting rule. Cite it as “recorded as accepted in <owner/section>”; distinguish this from original words checked in this task. If the original exchange is unavailable or unchecked, say so without downgrading or reopening the decision solely for that reason.

Judge the record by its owner's role and the context of acceptance. Missing dates or signatures leave those details unknown. A filename, title, AI summary, observed behavior or proposal alone cannot establish acceptance. An agent can record a decision someone made. On handover, verify who can revise this choice, within which scope and from when. Execution duties alone confer no decision right. Credit each decision to its maker. If acceptance or replacement is disputed, preserve the protection and report the conflict. Current code cannot settle it.

Credit decisions to a short non-PII handle (e.g., `alice, 2026-05-02`), never emails/PII. When `SSOT/team.md` (`team/`) is linked, a named `confirmed` rule conflicts, or writing `Source`/`team.md`, resolve identity: explicit wording > `git config user.name` only (never `user.email`/`--list`/PII) > silent `user` fallback (never ask); otherwise skip identity checks. Match exact name or inline `team.md` alias (`Alice Chen (alice)`) case-insensitively; never guess across ambiguity.

On a `confirmed` invariant or accepted decision crediting a named maker (not generic `user`), fail closed when the requester differs or identity is unavailable/ambiguous: even on explicit acceptance, leave code/SSOT untouched, name that maker, and ask if they approved or the requester is taking over.

When needed for that source record, you may separately label its actual capture or verification date, leaving an unknown acceptance date unknown. This date establishes source handling, not approval, authorization or supersession order; it is not a per-task timestamp requirement.

## 5. Invariants

An invariant protects a human-established architecture boundary or relied-on product behavior. Departure needs human acceptance; preserving work needs no invariant approval. The README register lists them:

```markdown
| ID | Kind | Rule | Explained in | Status | Source |
|---|---|---|---|---|---|
| INV-01 | product promise | A retry never charges twice | [Payments](architecture.md#retries) | confirmed | alice, 2026-05-02 |
| INV-02 | process rule | The CLI keeps backward-compatible flags | [Process](process.md#compatibility) | candidate | inferred from the release notes |
```

**Kind** identifies protection: *product promise* (user reliance), *architecture invariant* (system property), or *process rule* (repository work).

A rule belongs here when it is a lasting constraint on future work, set by a person ("never add pop-up notifications", "a retry never charges twice", "no public release without approval", "every UI change gets a native screenshot") or recovered from evidence that people protect it (below). A one-time choice, such as a retention period or which library to use, is a decision: record it in `decisions/` or its owner, where it still binds and still needs the person to change it.

Keep each row to one concise line: `Rule` states one governing constraint plus its primary scope (full alias tables, flag matrices, rollout history, and rationale live in `Explained in`); `Explained in` holds one canonical owner section link; `Source` holds compact attribution, latest date, and optional short ref (e.g., `alice, 2026-05-02; ADR-0014`)—never verbatim quotes or readback diaries, which belong in `Explained in` or cold history. Group a growing register by topic under searchable headings, and keep rules that span topics visible near the start of the register.

**Optional topic shards.** When an inline register makes the entry heavy to read (roughly 50+ rows), keep cross-cutting rules in `## Invariants` and move topic groups into `SSOT/invariants/<topic>.md` (or files with `ssot_register: shard` in front matter). Link each shard directly from a bullet list placed above cross-cutting rows under `## Invariants` with its topic scope (never a Markdown shard-index table—tables under `## Invariants` are parsed as the 6-column register and trigger orphan-shard errors); every `.md` file under `SSOT/invariants/` is treated as a shard, so do not place a folder `README.md` there.

If a shard includes helper tables, place its register under an explicit `## Invariants` heading. Keep IDs unique across entry and shards, update relative `Explained in` links, and follow [preserving content](memory-layout.md#preserving-content-when-reorganizing). When an active shard itself grows past roughly 50 rows or 16,000 characters, split it by sub-topic or trim bloated `Source` cells to prevent tool truncation. Sharding is optional and keeps the same format.

- **confirmed.** A person established it, either by a direct instruction or by accepting a decision. Agents may change code, tests, and docs within the rule, but never its meaning, scope, or status. If a task conflicts with it, stop and ask the user (applying §3 maker checks when named). If reality already violates it, report the violation instead of rewriting the rule to match the code.
- **candidate.** An agent inferred the rule from evidence that people protect it. Follow it by default. When a task needs to depart from it, or its meaning is unclear in a way that matters, ask the user to confirm or drop it and record the answer; silence confirms nothing. That the code already behaves this way does not make it confirmed, and candidates are not put to the user one by one: each is settled when a task needs to depart from it.
- **retired.** It no longer applies. Keep the row with a link to the retiring decision (never delete it); retired rows may move to a linked cold shard (such as `invariants/retired.md` or a shard marked `ssot_tier: cold`) skipped on routine reads so active tables stay concise (follow [compaction boundaries](context-tiering.md#compaction-boundaries) before creating a cold shard for the first time).

When a user sets a lasting requirement ("never X", "always Y"), record it as a confirmed invariant with the maker and date as its source (§3). The explanation lives in the owner the row links to, inside the repository, including existing owners outside `SSOT/`.

**Recovering a rule from the code.** Many protected rules were never written down. Admit one as a candidate only when you can name the outcome it protects, the conditions under which it holds, and evidence that people protect it on purpose: a test that asserts the outcome for its own sake, a fix or revert commit that restored it, a guard whose comment or history says why, a promise in the user documentation, or a compatibility shim or migration that exists to keep it. A test's existence alone is not enough; it may pin an incidental detail, which a change may update. State the supported exceptions, if any.

Exceptions and exclusions mark where this rule does not apply; their behavior is protected only with independent evidence meeting this section's admission rules. Give one concrete change that would violate the rule and one nearby change it permits. Search for evidence that contradicts its scope, and tell a legitimate exception from an existing violation. "No known exception" is acceptable, but it does not prove the rule holds everywhere. A rule people stated stays protected even where the code violates it; report the violation instead of rewriting the rule.

**When to ask.** Before changing protected behavior, read [departure review](protection-departure.md), including for newly admitted rules.

## 2. What to store, and what to leave out

Store a fact when all three hold:

1. The domain’s primary evidence and history cannot cheaply tell a reader this.
2. It would change a future decision or prevent a mistake.
3. It changes more slowly than people will maintain it.

Typical durable knowledge:

- **Intent.** Who the product serves, the problem it solves, its promises and non-goals.
- **System understanding.** Parts, responsibilities, state ownership, request flow, failure containment/recovery and protected boundaries that otherwise require studying many files.
- **Rules and decisions.** Human invariants, choices with reasons, and rejected alternatives with rejection reasons, preventing accidental revival.
- **Traps.** Problems that cost real time, with their cause and the right approach.
- **How to work here.** Reusable methods/commands/checks, applicability, success evidence, reasons and reconsideration limits.

Leave out:

- **Restated code.** Link the owner of fields, schema versions, signatures, configuration and file inventories; stale copies mislead.
- **Proof of one task.** Outputs, exit codes, hashes, screenshots and verification diaries. Retain only a one-line pointer when a durable conclusion depends on it (e.g., rejected polling due to load-test CPU burn, linked to its PR).
- **History of edits.** Git already records who changed what and when.
- **Documentation status.** Omit coverage labels, review ledgers and "last checked" stamps; factual provenance ("seen on production, 2026-09") may stay.

### Goals and preferences

Keep an enduring goal with the outcome it serves, its scope and any agreed success or stopping condition. A task-specific goal belongs with the task. Distinguish proposed goals and methods from accepted ones. For an authorized trial, keep its bounds and what would justify revisiting it.

A preference is an attributed default within a stated scope, including exceptions. A specific authorized choice for this task takes precedence without rewriting the default. Save an established preference in the authorized owner for that audience and scope. The invariant register is for binding rules. A one-off request or account of usual behaviour establishes no enduring preference by itself. Look for whose future choice the person actually settled. When defaults overlap, follow the agreed priority or exercise delegated judgment within scope. Preserve each holder's preference. A choice reserved to the holders remains open until they settle it.

Route preferences by impact, not `roles/`: shared domain norms/taste belong in shared topic owners (`@handle`), and per-person context in optional lazy `SSOT/team.md` ([team context](memory-layout.md#team-context)). Each person entry separates three optional facets (in the declared language; omit empty ones): **Focus** (owned areas/owner links; yields to explicit task scope on hat-switching), **For teammates** (third-person handoff/review expectations), and **Personal** (`Personal (<Name> only)` or `Working with <Name>`—speaker-only per §3, never inherited or overriding invariants/tasks). Never silently edit teammates' entries.

When preferences change, update only the applicable scope. Existing confirmed rules keep their standing until an authorized correction. Past experiences still describe what happened.

## 4. Layout

See [layout rules](memory-layout.md).

## 6. Writing for a cold reader

Read [writing rules](writing-memory.md) before writing.

## 7. The format marker and older layouts

`ssot_format: 4` in the README's front matter marks this model. The bundle's own version number can change without changing the format, and a new bundle release never obliges a repository to "catch up".

An entry with `ssot_format: 5` follows the [general space model](context-spaces.md). A known older v2 or v3 `SSOT/README.md` still binds through its decisions, constraints, limits and open questions; keep it read-only until the user explicitly agrees to migration through `$ssot-bootstrap` (v3 needs owner-preserving marker and wiring updates, not v2 ledger removal). Unknown or future formats stay read-only pending a compatible writer; do not offer a downgrade migration.
