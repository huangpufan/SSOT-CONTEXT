# Installation Maintenance, Symlinks, Recovery, and Legacy Upgrades

This reference holds the operational procedures moved out of [INSTALL.md](../INSTALL.md) so fresh installations stay short and cheap. Keep using [INSTALL.md](../INSTALL.md) for a new installation and initial instruction wiring.

## Antigravity surface locations

Antigravity surfaces share the project path (`.agents/skills/`). The App key (`antigravity-app`, alias `agy`) uses `~/.gemini/config/skills`, the current shared App/CLI/IDE global location. Existing `antigravity` and `antigravity-cli` keys retain the legacy global locations supported by the standalone IDE and CLI respectively; the App does not consume those legacy locations. This preserves scoped upgrades and uninstalls of existing installations. Choose the key for the actual surface and inspect existing copies before a global change; installing to a new location does not migrate or remove an old one. Compare discovered versions in a fresh session when multiple locations exist. See [Google's skill locations](https://antigravity.google/docs/skills). A project-only request does not authorize changing machine-wide installations.

## When a skill appears unavailable

Check the actual workspace and agent surface, the installed path (including symlink resolution), then a fresh session's skill catalog and an actual read of the selected `SKILL.md` and protocol version. A file check alone proves neither discovery nor execution; a model's claim to have used a skill needs a matching read or load receipt. If the catalog contains the skill but it was not selected, inspect the instruction route and request trigger before adding another copy. If new files are absent from an old session, start a new conversation in the intended workspace. Antigravity CLI also documents `/skills reload`; in the App, `/ssot-doctor` explicitly selects a focused review. Ordinary requests should still select the appropriate skill automatically.

For an authorized workspace with independently launched child repositories, check discovery from each intended launch root. A parent installation and a link to parent context are separate: in Codex, project skills installed only above a child's Git root were absent from child-start sessions. Use an existing visible global installation or install at the authorized child root, and retain the child's instruction routes to its own and relevant parent context. Do not assume directory nesting makes either skills or parent instructions visible, or install into unrelated children. See the child-start evidence.

## Link local installations to one checkout

Use this only when the user wants local installations to follow a persistent source checkout. Changes and new files in that checkout become visible through the links immediately; already loaded sessions still need refresh or restart. It does not fetch remote changes in the background. Keep the source checkout in place and keep frozen trial bundles as independent copies.

`tools/link-local.py` replaces only the installed SSOT skill directories in explicitly selected existing installations (the four core lifecycle skills, plus `ssot-audit` and `ssot-skill` when already present or requested via `--with-legacy-shims`). It preserves surrounding skill-directory symlinks and unrelated skills, deduplicates shared locations, locks each target base with `.ssot-skill-lock` while applying, and moves originals into a required external backup directory with a recovery manifest. It refuses source replacement, unknown skill owners, changes since planning, Git-tracked skill directories (unless `--allow-tracked` is passed explicitly), and cross-filesystem backup moves. Pass `--absolute` to write absolute symlinks when worktrees or varying checkout depths would break relative paths. A normal failure restores all touched originals; after a process kill, inspect the saved manifest and originals before resuming. Backups can contain local modifications and should stay private.

Run from the persistent SSOT-CONTEXT checkout. Repeat `--base` for additional **actual** agent skills directories; inventory and distinguish source checkouts, active installations and historical/generated trial snapshots before selecting them:

```bash
python3 tools/link-local.py --base /path/to/project/.agents/skills
python3 tools/link-local.py --base /path/to/project/.agents/skills \
  --apply --backup-root /path/to/private/ssot-installation-backups
```

The first command only prints a plan. Links point directly to the checkout's skill directories, including both `assets/templates/en/` and `assets/templates/zh/`; choose the consumer's declared documentation language when using those templates. This avoids a second generated copy that can become stale. Verify link targets, tools, template reads and a fresh agent session after conversion. A local source edit through any linked installation changes the shared source; maintain skill changes in that owner.

A linked installation applies to the paths you selected. A separate Git worktree can still get older tracked copies of the same skills from its checked-out commit. Verify the installation from the worktree where the agent will actually start, including the version it opens. Because linked skills advance automatically while copied `SSOT-CONTEXT:BEGIN/END` blocks in `AGENTS.md` or `CLAUDE.md` do not, run `bash install.sh --check-block <file>` and `--sync-block <file>` after pulling new releases.

If installed copies are tracked by Git, conversion appears as deleted tracked files and new directory links, and other Git worktrees will still read the old tracked copies from their commits. `tools/link-local.py` refuses Git-tracked skill directories unless `--allow-tracked` is passed explicitly; for repositories using Git worktrees, prefer `--scope global` (or gitignoring project skill directories) rather than tracking copied bundles. Agree whether links are local-only or part of repository distribution before committing them. Do not hide changes with index flags or push machine-dependent paths without authorization. To restore a local-only conversion, use its exact saved paths and originals; do not reset unrelated work.

## Update or remove an existing installation

For an installation already linked to a persistent local checkout, update that checkout instead of running the copy installer. Repoint it with the local-link command above if its source moved. The normal installer still produces independent copies and can replace links when explicitly used to reinstall; do not silently change an agreed live installation back to copies.

In a fresh shell, run the following setup before the update, removal, or [frozen v2 upgrade](#upgrading-from-2x-or-3x-to-40) commands below. Choose the actual agent key and `project` or `global` scope as described in [INSTALL.md](../INSTALL.md#1-resolve-the-installation-choices); for project scope, run from the target repository. Replace the two example values before running:

```bash
ssot_agent='<agent-key>'
ssot_scope='<project-or-global>'
ssot_install_dir="$(mktemp -d)"
if ! curl -fsSL --connect-timeout 10 --max-time 60 --retry 2 \
  https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh \
  -o "$ssot_install_dir/install.sh"; then
  rm -rf "$ssot_install_dir"
  echo 'Installer download failed; retry setup before continuing.' >&2
fi
```

To update, use the downloaded installer:

```bash
# Update only the selected agent and scope.
# Omit --lang to preserve its installed template language.
bash "$ssot_install_dir/install.sh" --upgrade --agent "$ssot_agent" --scope "$ssot_scope"

# Check and refresh only the managed SSOT-CONTEXT:BEGIN/END block in place (supports formats 4 and 5):
bash "$ssot_install_dir/install.sh" --check-block AGENTS.md
bash "$ssot_install_dir/install.sh" --sync-block AGENTS.md
```

To remove the installation instead:

```bash
bash "$ssot_install_dir/install.sh" --uninstall --agent "$ssot_agent" --scope "$ssot_scope" --yes
```

A scoped upgrade honors both `--agent` and `--scope`. Bare `--upgrade` scans every supported location in the current project and globally; use it only when that broader update was requested. Shared directories are updated once, and agents sharing a directory share the same installation.

Fresh installs stage the lean protocol-wired core toolkit (`ssot`, `_ssot_common.py`, `ssot-layers.py`, `ssot-search.py`) beside the physical skills directory, so `ssot --help` exposes the live `check`, `layers`, and `search` commands at zero always-loaded bytes. Pass `--with-extra-tools` (or `SSOT_EXTRA_TOOLS=1`) to also install optional extra tools and hooks (`impact`, `drift`, `shard`, `survey`, `backlinks`, `merge-driver`, `audit`, and hook scripts); `--upgrade` preserves extra tools automatically whenever they are already installed. Run the printed CLI path from the consumer root, for example `python3 ~/.codex/ssot-tools/ssot layers <path>` or `python3 ~/.codex/ssot-tools/ssot search "release policy"` after a global Codex install. The checkout also supports `tools/ssot sync-blocks [--recursive]`; with the installed toolkit, use the downloaded installer for `--sync-all` or `--check-all` (which scan nested monorepo instruction files and stop at nested `.git` repository boundaries unless `--recursive` is explicitly passed).

The installer recognizes a real `ssot-tools/` directory by its regular `.ssot-tools-owner` file, which records SSOT-CONTEXT and the bundle version. An unowned path blocks toolkit installation or upgrade. Pass `--no-tools` to update the skills alone and preserve the current toolkit. Uninstall preserves foreign tools and removes an owned toolkit only once all SSOT skill directories at that location are gone.

After removal, verify the bundle files are absent. Preserve generated `SSOT/` documentation and unrelated skills. Reconcile obsolete trigger instructions with any remaining SSOT installation; `--upgrade` and `--uninstall` never edit instruction files on their own. Remove the temporary installer directory afterward.

After an update, check the worktree where the agent will start. Read back the resolved preflight file and its protocol version, the entry named by the project's instructions, and the marked block in the actual instruction owner. A linked skill can advance while that block still uses older wording. Project-scope `install.sh --upgrade` prints a read-only drift warning if any of the eight supported instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/ssot.mdc`, `.cursorrules`, `.windsurf/rules/ssot.md`, `.windsurfrules`, or `.github/copilot-instructions.md`) carries an outdated managed block (never editing it), and `ssot-check.py` surfaces the same drift across all eight files as a non-blocking `INFO` note outside `--owners` mode. Use `--check-block <file>` to verify whether the managed block matches the installed release (reusing matching local installed templates offline unless `--ref` is set), and `--sync-block <file>` (adding `--entry <path>` only if a custom format-5 block cannot be auto-parsed) to replace only the marked section while preserving all other text and symlinks. Preserve custom instructions with equivalent behavior. [Reconcile an outdated block](../INSTALL.md#4-wire-the-skills-into-the-repos-agent-instructions-file) within the requested installation scope.

Restart and verify discovery. When checking reading behavior, use an ordinary task in that worktree and inspect its first entry read and its answer. For substantive work outside the bounded route, preflight starts from the entry's header and headings (which may be read in the same step as the selected `SKILL.md` before opening linked sources). A bounded lookup checks the current entry's ownership and permissions before reading its owner. A single approved prose change goes directly to closeout after those checks. A catalog listing alone cannot show that order.

## Failed or interrupted replacement

Replacement is recoverable per installation location. Toolkit replacement requires the skills directory and its parent to share a filesystem for atomic renames. Use `--no-tools` for a skills-only install on a separately mounted skills directory. The installer prepares the new bundle first, then keeps the previous skill directories and owned companions as backups until every replacement succeeds. An error before commit, or an INT/TERM cancellation, restores that location's previous installation. Locations already completed by a multi-location command remain updated. The lock prevents another install, upgrade or uninstall from modifying the same location while it is active; it does not make the separate directory moves invisible to concurrent readers.

If the error says **installation changes completed**, replacement already committed and only temporary-file or lock cleanup failed. Verify the complete installed bundle before cleaning the reported owned artifacts; a nonzero exit alone does not mean the old version is still installed.

If rollback cannot finish, or an installer is killed with SIGKILL, keep the reported recovery directory. Further operations refuse to overwrite pending recovery state. A regular `.ssot-skill-lock` file records the installer PID followed by its staging directory; that directory's `.ssot-transaction` records the installation location, PID and intended slots. The PID is a clue, not proof that the same process is still running. Establish that the owning installer has stopped before clearing its lock or recovering its files.

For an active recovery marker, work within the existing installation write authorization and preserve evidence:

1. Create an owned recovery directory on the same filesystem, for example with `mktemp -d "$ssot_skills_dir/.ssot-skill-recovered.XXXXXX"`. Read the transaction first and limit recovery to its SSOT skill/companion names. Leave unrelated skills, shared-root files and project memory alone.
2. Each entry in `.backup/` is a previous entry: move any current entry of the same name into the recovery directory, then rename the backup back into place. The `ssot-tools` slot belongs at the sibling path recorded in the journal. Restore all other slots inside the skills directory. Preserve symlinks as links. If a slot has a `.touched/` marker but no `.had-old/` marker, it was absent before this attempt; move its current entry aside too. Untouched slots, and prior entries already restored without a remaining backup, stay in place. Stop if the saved state cannot account for a slot or a move fails; preserve the remaining files.
3. Verify the recovered previous bundle, language, companion ownership and shared instruction identity. Move the resolved transaction directory into the owned recovery directory, outside the scanned `.ssot-skill-install.*` names. Clear only a lock whose directory field still names that stopped transaction; another installer's lock stays. Retry the original command and verify the new installed files and integrations before removing the retained owned recovery artifacts.

Without an active transaction marker, staging may be from preparation or from a completed replacement whose cleanup failed. Inspect and verify the current installation; do not infer that it needs rollback merely because backup files exist. The installer never guesses that a lock is stale or discards another attempt's backups automatically. These steps recover filesystem replacement, not a consumer's SSOT migration or an intentionally cancelled uninstall.

## Check the transition, not only the new installation

Before replacing an older bundle, note its installed version and any repository instructions, hooks or scripts that call its tools. Afterward, verify those integrations against the files actually installed. A successful copy does not prove the old workflow still runs. Preserve the existing blocking/nonblocking behavior and run each changed command; do not substitute a health check for a migration operation or a Markdown reader.

| Transition | Required reconciliation |
| --- | --- |
| v2 memory → format 4 | With migration agreement, follow bootstrap section 7: extract unique ledger content, retain decisions and rule status, reconcile all instruction entries and inbound links, and replace retired tool calls before finishing. |
| v3 memory → format 4 | Follow bootstrap section 8, including instruction/tooling reconciliation. Keep existing owners and the review watermark; do not perform v2 ledger deletion merely because the bundle was old. |
| Protocol upgrade within format 4 | Verify installed tools and refresh the managed instruction block (`--check-block` / `--sync-block`). Do not rewrite memory, advance a watermark or initiate history catch-up solely because the bundle version changed. |
| Bundle 5.0+ with existing development format 4 | Keep format 4, its owners and normal authorized writing. No format-5 conversion is required. |
| Explicit new general space or agreed generalization to format 5 | Preserve owners/content, use the general adapter with the actual entry, require known writers to upgrade or remain discoverably read-only, and validate source/record semantics. Do not downgrade to satisfy an older checker. |
| 4.3 reader → 4.4 or later | If local integration calls `ssot-preflight/assets/scripts/read-context.py`, replace that call with ordinary Markdown reads under preflight's current reading rules. `ssot-check.py` is a checker, not a reader replacement. No data-format migration is needed. |

For unfinished general spaces sharing a directory, use 5.8+ for participating writers. Older 5.x writers may attribute a neighboring `BOOTSTRAP.md` to the wrong entry. An existing, clearly identified single-space checkpoint can be resumed in place.

[Selected-file checks](../skills/ssot-preflight/references/source-retention.md#selected-mechanical-checks) require the 5.9+ checker for format-5 spaces or 5.10+ for format-4 repositories. With an older installation, check the permitted files manually or upgrade before running Doctor over restricted routes.

Optional topic-sharded invariant registers (`SSOT/invariants/<topic>.md` or files with `ssot_register: shard` front matter) require the 5.17+ checker for cross-shard ID uniqueness, orphan-shard detection, and confirmed-rule Git history checks; inline registers remain unchanged in both format 4 and format 5 without any consumer format upgrade.

Normal install and upgrade commands print the current block without editing project instructions or callers; use `--sync-block <file>` when you explicitly want to replace a marked block in place, and inspect unmarked legacy directives and shared instruction owners too. Preserve unrelated project rules and show proposed edits outside the block before applying them, within existing authorization. If the user requested only a bundle update, leave old-format memory unchanged and report migration as a separate step. An interrupted agreed migration resumes from `SSOT/BOOTSTRAP.md`, checking that record against the actual tree before continuing.

## Upgrading from 2.x or 3.x to 4.0

Version 4.0 uses `ssot_format: 4`: `SSOT/README.md` routes to maintained repository-local owners, including documents outside `SSOT/`. Explain the boundary before upgrading:

- Agents read v2 and v3 memory but do not write to it until the user agrees to migrate with `$ssot-bootstrap`. Installing skills never migrates consumer documents.
- A v3 migration preserves knowledge, invariant IDs and statuses, and existing owner paths. A v2 migration additionally extracts durable content before removing certification ledgers and repoints scripts using retired v2 tools. Preserve unique uncommitted material before removing anything; migration is one commit with no unrelated changes.
- Every installation that writes the repository must use v4 before migration; old v3 agents otherwise misread external-owner routes. To retain v3, select a verified v3 commit or available ref with `--ref`; check that it remains available before installing.
- Reconcile the instruction block and restart the session. Decision capture saves accepted durable confirmations, corrections, rejections, and scope limits immediately; batch closeout reconciles final behavior. Setup and catch-up inspect accessible project-related AI conversations, including later additions to existing threads, without putting private raw transcripts in the repository. Report inaccessible sources and examined ranges; commit watermarks do not certify conversation coverage. No automatic background collection or zero-omission guarantee is provided.
- To stay on v2 instead, run the [fresh-shell setup](#update-or-remove-an-existing-installation) above, then upgrade with `--ref v2-final`, which installs the frozen last v2 release (2.86):

```bash
bash "$ssot_install_dir/install.sh" --upgrade --agent "$ssot_agent" --scope "$ssot_scope" --ref v2-final
```

## Optional zero-token Git pre-commit guard

To run `ssot-check.py` deterministically at commit time across every agent and human contributor without spending model turns, wire the opt-in [`tools/ssot-precommit.sh`](../tools/ssot-precommit.sh) hook in a development repository (using `git rev-parse --git-common-dir` so the command works in standard repositories, linked Git worktrees, and Git submodules where `.git` is a file):

```bash
ln -sf /path/to/SSOT-CONTEXT/tools/ssot-precommit.sh "$(git rev-parse --git-common-dir)/hooks/pre-commit"
```

When staged changes stay outside `SSOT/`, `.md`/`.mdc` files, `.cursorrules`, `.windsurfrules`, and file deletions/renames/typechanges, the hook exits in a few milliseconds without starting Python. When any of those paths or transitions are staged, it locates the installed `ssot-check.py` (or `SSOT_CHECKER`) and runs `ssot-check.py SSOT --since HEAD` against a targeted staged-index snapshot whenever the working tree diverges from the index or untracked non-ignored files exist, blocking unauthorized confirmed-invariant edits and broken links without being fooled by unstaged edits. Set `SSOT_PRECOMMIT_STRICT=1` to fail when no checker or `python3` is found, `SSOT_PRECOMMIT_ALWAYS=1` to run on every commit regardless of staged paths, or `SSOT_DIR=<path>` for a custom entry.

## Optional zero-token Claude Code Stop and PreCompact hook

For Claude Code repositories that want deterministic mechanical checks before a turn ends (without waiting for `git commit` and without adding model-read protocol text), wire the opt-in [`tools/ssot-claude-hook.sh`](../tools/ssot-claude-hook.sh) script in `.claude/settings.json` (`Stop` and optional `PreCompact` hooks). In `stop` mode, it checks `stop_hook_active` from Claude Code's stdin JSON first to prevent retry loops, blocks deterministically if a tracked `SSOT/` or Format-5 entry is deleted, skips immediately when edits stay outside `SSOT/`, Markdown files, and deletions/renames (never imposing a code-doc co-change gate), and otherwise runs `ssot-check.py` (discovering project-local and global `CODEX_HOME`/`CLAUDE_CONFIG_DIR`/`DSH_HOME` checkers)—exiting with code `2` and stderr feedback only on mechanical errors. Set `SSOT_HOOK_STRICT=1` to fail closed if `ssot-check.py`, `python3`, or Git status is unavailable. In `pre-compact` mode, it stays strictly read-only (always exit `0`) and prints a short reminder of the active entry and dirty context files before compaction.

```json
{
  "hooks": {
    "Stop": [{ "hooks": [{ "type": "command", "command": "bash /path/to/SSOT-CONTEXT/tools/ssot-claude-hook.sh stop" }] }],
    "PreCompact": [{ "hooks": [{ "type": "command", "command": "bash /path/to/SSOT-CONTEXT/tools/ssot-claude-hook.sh pre-compact" }] }]
  }
}
```

## Optional zero-token Codex CLI Stop hook

For Codex CLI (`0.172.0+` / `0.173.0+` with the stable `hooks` feature enabled and host hook trust granted), wire the opt-in [`tools/ssot-codex-hook.sh`](../tools/ssot-codex-hook.sh) adapter (sharing zero-duplication check logic with the Claude hook via `tools/ssot-hook-common.sh`) in `$CODEX_HOME/hooks.json` or a trusted project `.codex/hooks.json`. In default `stop` mode it honors `stop_hook_active: true` by emitting `{}` and exiting `0` to prevent loops, honors payload `cwd`, skips unrelated edits cleanly with `{}` and zero plain-text noise, and emits `{"decision":"block","reason":"..."}` (exit `0`) when `ssot-check.py` reports mechanical errors or a tracked SSOT/Format-5 entry is deleted. In `pre-compact` mode it emits an advisory `systemMessage` reminder naming the active entry without running the checker or blocking compaction. In opt-in `pre-tool` mode (`SSOT_HOOK_RESTRICTED_PATHS='["restricted"]'` and optional `SSOT_HOOK_ROOT`), it evaluates `PreToolUse` payloads fail-closed for audited `Bash`, `apply_patch`, and `mcp__filesystem__*` inputs (`9/9` offline protocol tests); note that Codex `0.173.0` requires persisted per-hook `trusted_hash` entries in `config.toml` and live `PreToolUse` execution under headless `codex exec` was not triggered in our ephemeral probe, so verify live hook firing in your interactive Codex setup before relying on it for hard isolation.

```json
{
  "hooks": {
    "Stop": [{ "hooks": [{ "type": "command", "command": "/path/to/SSOT-CONTEXT/tools/ssot-codex-hook.sh stop" }] }],
    "PreCompact": [{ "hooks": [{ "type": "command", "command": "/path/to/SSOT-CONTEXT/tools/ssot-codex-hook.sh pre-compact" }] }]
  }
}
```

## Optional offline redacted session audit CLI

To evaluate post-upgrade skill activation, entry truncation, managed-block drift, and mechanical checker execution across explicitly authorized local session logs without touching `skills/` (`+0 B` model tax), network, or ambient home directories, run [`tools/ssot-session-audit.py`](../tools/ssot-session-audit.py):

```bash
python3 -B tools/ssot-session-audit.py --host codex --format json /path/to/session1.jsonl /path/to/session2.jsonl
python3 -B tools/ssot-session-audit.py --host dsh --format text /path/to/session.v4.jsonl.zstd
```

The tool deduplicates resumed turns, separates consumer sessions from subagent workers and unknown roles, never overstates a single checker invocation as blocked tampering, strips all paths/IDs/prompts/outputs from its fixed-key aggregate report, and keeps `counterfactual`, `billed_usd`, and `human_review_minutes` explicitly `unknown`.

## Agent Plugins 1.0.0 manifest

The repository root ships [`plugin.json`](../plugin.json) following the vendor-neutral Agent Plugins 1.0.0 closed schema (`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`) so compatible hosts can recognize the package metadata alongside `skills/`. Keep `plugin.json` `version` synchronized with `VERSION` (`tests/test-bundle-shape.sh` enforces this in CI). Standard installations continue to use `install.sh`, which also verifies target skill-directory ownership (`SKILL.md` `name:` match) before replacing existing non-empty slots and emits a read-only warning if another agent or scope already holds a separate SSOT-CONTEXT copy.

## Project rename compatibility

SSOT-CONTEXT was previously named SSOT-SKILL. The default skill catalog contains the four core lifecycle skills (`ssot-preflight`, `ssot-bootstrap`, `ssot-closeout`, `ssot-doctor`) to keep the always-loaded skill catalog small; pass `--with-legacy-shims` if legacy prompts invoke `$ssot-audit` or `$ssot-skill`, and `--upgrade` (as well as `tools/link-local.py` and `--ref v2-final`) preserves existing compatibility shims automatically while `--uninstall` cleans all six slots. `SSOT_CONTEXT_REPO_URL` overrides the installer source; the legacy `SSOT_SKILL_REPO_URL` remains a fallback, and the new variable takes precedence when both are set. Installer lock, staging and companion ownership names retain their legacy spelling so upgrades still detect interrupted transactions and remove only companions they own. Development memory keeps `SSOT/`; a general space can retain its explicitly wired entry and current owners.
