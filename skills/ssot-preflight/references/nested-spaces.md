# Nested spaces and monorepos

Read this when maintaining nested `SSOT/` spaces inside a monorepo or a parent workspace governing child repositories (Format 4 or Format 5). Single-space repositories never need this file.

## Active layer chain and sibling pruning

For any target path `P`, only its **active layer chain** applies: governing ancestor entries along `P` (top-down), the nearest enclosing space for `P`, and any child space inside `P`. Unrelated sibling spaces stay closed. Inside one Git repository, directory ancestry binds nested `SSOT/` spaces automatically; across independent `.git` repositories or Format-5 workspaces, bind layers explicitly with `parent:` frontmatter or authorized entry/instruction links.

Prefer zero-token `ssot-tools/ssot` beside your agent's `skills/` directory when installed: run `ssot layers <path>` to resolve the active chain without opening unrelated siblings, or `ssot search "<query>" --focus <path>` to search only active layers. Fall back to reading enclosing ancestor and target-subtree `SSOT/README.md` directly if the toolkit is absent.

## Binding parents with `parent:` frontmatter

Any Format-4 or Format-5 entry may declare an optional relative `parent:` key in YAML frontmatter (for example, `parent: ../../../SSOT/README.md`) pointing to its governing parent entry. Older checkers ignore unknown frontmatter keys, so `parent:` is backward-compatible without migrating formats. Never edit a third-party repository to force a backlink; when a parent lies outside the current checkout root, follow it only within workspace authorization and disclose any unreadable parent as a coverage gap.

## Cross-layer protections and exemptions

Every active layer's `confirmed` and evidence-backed `candidate` invariants bind within their stated scope. A parent route never silently waives a child protection, and a child never silently weakens a governing parent invariant. Narrower exemptions apply only to the exact scope explicitly documented and accepted by the authorized owner; if layers conflict without recorded approval, leave code and SSOT untouched and ask the authorized owner.

## Placement, frozen children, and verification

Place each durable rule or operational pitfall once in its **lowest common governing owner**: shared cross-service contracts live in the governing ancestor, and service-local rules stay in that child. Link across layers instead of shadow-copying parent invariant rows into child registers.

When a cross-layer decision affects a child that is frozen or outside write authority, leave every file in that child untouched and record the pending deferral plus its exact reopening condition in the nearest authorized parent or route. At closeout or Doctor review, verify every touched layer via `ssot layers --check --since <commit> <paths>` (or `ssot check --recursive`) or by running `ssot-check.py` on each touched layer individually.
