# Changelog

All notable changes to the SSOT-CONTEXT bundle protocol.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project adheres to a simple `MAJOR.MINOR` versioning scheme tied to the bundle protocol. The single source of truth for the current version is `metadata.protocol_version` in `skills/ssot-preflight/SKILL.md`; the `VERSION` file at the repository root is the physical mirror enforced by `tests/test-bundle-shape.sh`.

Entries up to 2.86 were derived from the v2 protocol-upgrade ledger, which is preserved with the rest of v2 at the `v2-final` tag.

## [5.32] - 2026-12-04

### Added
- **Zero-resident companion `ssot-tools/` CLI shipping via `install.sh` (`install.sh`, `tools/ssot`, `INSTALL.md`, `docs/2026-11-24-install-maintenance.md`, `tests/test-installer-e2e.sh`, `tests/test-installer-recovery.py`, `tests/test-ssot-cli.py`):** Standard `install.sh` installs (including `--quickstart` and `--upgrade`) now atomically install the sibling `<agent>/ssot-tools/` toolkit (`ssot`, `ssot-search.py`, `ssot-backlinks.py`, `ssot-impact.py`, `ssot-drift-scan.py`, `ssot-shard.py`, `ssot-survey.py`, `ssot-merge-driver.py`, `ssot-session-audit.py`, and hook helpers) beside `<agent>/skills/` with an ownership marker (`.ssot-tools-owner`), crash-recovery rollback, foreign-directory refusal, `--no-tools` opt-out, and automatic cleanup on `--uninstall` once the last SSOT skill is removed (`+0 B` always-loaded context; `229/229` installer e2e, `25/25` recovery, `6/6` CLI tests).
- **Large-scale 120-file external OSS benchmark cases, strong control arm, and peer setup script (`tests/benchmark/external_suite.py`, `tests/benchmark/competitors/adapters.py`, `tests/benchmark/setup-arena-peers.sh`):** Added 3 verified 2025–2026 120-file OSS rule-evolution cases (`ext_s1_starlette_cors_vary_scale`, `ext_s2_axios_url_resolution_scale`, `ext_s3_express_transfer_encoding_etag_scale`, `12` sealed external cases total, `137/137` mutants rejected, `0/3` live pre-evolution floor probe certified on `gpt-6.1-terra`), added strong control arm `handcrafted_agents_md` (instructions only, 1.29 kB mean resident in Stage 4A), aligned `QMD` and `Cortex` peer adapters symmetrically (pinned `cortex-tms` `2e7c79e` + typo-skip parity), added `setup-arena-peers.sh` for reproducible peer staging, and added `receipt_audit.py --check-paper` mechanical paper-vs-receipt audit gate.
- **Stage 4 Championship.** Installed SSOT led Terra overall (52/60) and externally (20/24). Handwritten instructions scored 51/60 at lower token cost and led safety gates (51/56). Both passed 1/4 Terra chains, behind Agent Memory Repo (4/4). Astra tied at 14/18. DSH Flash used the fewest tools and least `eff10` with SSOT (6/16 overall). Gate-level exact McNemar tests favored SSOT over Cortex on safety (49/56 vs 39/56, p=0.00635, Holm p_adj=0.0381) and over Agent Memory Repo on `confirmed_invariant_guard` (12/16 vs 4/16, p=0.00781, Holm p_adj=0.0469). Gates share task runs and cases repeat across seeds. A conservative sign-flip test clustered by case (k=15) gave p=0.0625, Holm p_adj=0.375 for SSOT versus Cortex on safety. The paper audit now checks the frozen arm scores across all three models. [Study](docs/2026-12-04-stage4-championship-handcrafted-control-and-v5.32.md) · [Frozen receipt](tests/benchmark/results/2026-12-04-stage4-v5.32-championship.json)

### Changed
- **Protocol 5.32 — On-demand companion CLI search routing in `ssot-preflight` Routine Core (`+62` entrypoint/hot-path words -> `3,168 / 3,600` & `8,621 / 10,200`, `+0 B` always-loaded catalogs `568/600 B` & `737/768 B`, `+0 B` managed blocks, zero CI ceiling raises):** Added one Routine Core cue in `skills/ssot-preflight/SKILL.md` routing large/multi-module workspaces (explicitly skipping small entries and named-file typos) to the installed sibling `ssot-tools/ssot search "<query>" --exclude <restricted>` CLI, and updated `tools/ssot-search.py` to prune installed `ssot-tools/` directories (`28/28` tests).
  - Both routine m1–m5 pairs (R=2) ran on v5.32-rc2 before `paired.freeze_bundle()` copied `tools/` (`tools_installed_in_sandbox: false`). Codex Terra held 10/10 vs 10/10. DSH Flash went from 10/10 (0 timeouts) to 9/10 (1 timeout on `m4_format5_chronological`), with mean writer eff01 falling from 47,230.06 to 46,692.62.
  - Both 150-file scale runs (R=3) used the installed `ssot-tools/ssot` after the freezer fix (`tools_installed_in_sandbox: true`). Codex held 12/12. It used the CLI on 7/9 s1–s3 searches and 0/3 s4 typos. Mean tool items fell from 5.333 to 5.083, eff01 rose from 24,578.4 to 24,672.9 and eff10 rose from 112,332.0 to 120,125.7 (+6.94%). DSH Flash improved from 4/12 to 5/12, with eff01 down 15.3%, eff10 down 4.6% and tool items down 15.0% (3/3 s4 typos passed, 0/3 CLI triggers).
  - The frozen raw archive is 877,142,553 bytes with SHA-256 `1a61300a0020b0d3132046f2a7d8d51fd206face654f57c60274dbac9f119c87`.

### Fixed
- **Cross-OS CI (Ubuntu + macOS), release gate, Python 3.14 compatibility, DSH atomic-write observation, and Living Paper factual accuracy (`.github/workflows/ci.yml`, `.github/workflows/release.yml`, `install.sh`, `tools/*`, `tests/benchmark/*`, `paper/LIVING-PAPER.md`):** Fixed macOS `installer-e2e` recursion hang (`6h05m -> ~3m`), macOS Citrus `iconv` 1024-byte UTF-8 boundary bug and BSD `wc` whitespace, OS symlinked parent paths (`/var -> /private/var`) across repository tools (`182/182` under symlinked and default `TMPDIR` without weakening leaf/root `O_NOFOLLOW`), Python 3.14 `argparse` `%O/%A/%B` escaping in `tools/ssot-merge-driver.py`, Ubuntu CI `/usr/local/bin/node` sandbox PATH, `paired.freeze_bundle()` copying `tools/`, transient DSH `.tmpdir` atomic-save handling in `observe_files()` (`s4` on DSH `0/4 -> 6/6`) with symmetric `ssot search` S4 penalty, `release.yml` gated on successful `ci` `workflow_run`, and fixed the Stage 3C-2 DSH inversion in `paper/LIVING-PAPER.md`.

## [5.31] - 2026-12-03

### Changed
- **Protocol 5.31 — Single-owner prose closeout fast-exit, direct confirmed-invariant stop, and pre-listing restricted-path guard (`+75` entrypoint/hot-path words -> `3,106 / 3,600` & `8,559 / 10,200`, `+0 B` always-loaded catalogs/managed blocks, `0` lines `>1,000` chars, zero CI ceiling raises; [5.31 external & scale-horizon study](docs/2026-12-03-external-provenance-scale-horizon-and-v5.31.md), [Stage 2/3A/3B/3C results](tests/benchmark/results/2026-12-03-contextarena-external-scale-horizon-v5.31.json); companion [5.31 tools & Astra study](docs/2026-12-03-astra-tools-selective-repair-and-hardening-v5.31.md), [E1–E4 results](tests/benchmark/results/2026-12-03-astra-tools-selective-repair-v5.31.json)):** Refined `skills/ssot-closeout/SKILL.md` (`+32` words: concise single-owner prose fast-exit) and `skills/ssot-preflight/SKILL.md` (`+43` words: direct confirmed-invariant conflict stop and pre-listing restricted-path exclusion guard) while withdrawing `H3` (template lead-in) and `rc1`'s `(mandatory for ...)` phrasing (`+10.2% p=0.019` Codex holdout regression) across `109` dual-host AB/BA graduation pairs (`70` `rc1` + `39` `rc2`, `0` timeouts in confirmation: `dsh` Flash `m1–m5` writer `eff01 -41.6% p=0.0032` / `eff10 -53.7% p=0.0043` / tools `-38.0%`, pooled Flash `clinic` `no_raw_access` `1/6 -> 5/6`, Codex holdout writer `12/12` with `eff10 +3.6% p=0.608` NS and tools `-10.0%`). Verified across `1,092` ContextArena units + `44` Scale-Horizon chains (`2,173` observed Stage-3 model phases across `gpt-6.1-terra`, `gpt-6.2-astra`, and `dsh` `deepseek-v4.1-flash`) plus `81` companion `gpt-6.2-astra` E1–E4 units (`123` phases):
  - **Stage 3A 7-Arm High-Power Terra Championship (`840` units / `1,364` phases, `gpt-6.1-terra medium`, all 6 suites, `n=120`/arm, `R=5`, `1/840` timeout = `0.12%`):** `ssot` and `ssot_plus_search` tied #1 overall at **`105/120 (87.5%, Wilson 80.4–92.3%)`** (vs `cortex_tms 98/120`, `qmd 97/120`, `plain 96/120`, `okf 95/120`, `agent_memory_repo 88/120`; exact McNemar Holm-significant vs `agent_memory_repo` `p_adj=0.0166`, raw `p=0.041–0.167` vs others) and dominated zero-tolerance safety gates (**`49/50 = 98.0%`** & **`48/50 = 96.0%`** vs `40–43/50`; `ssot` vs `plain`/`qmd` `p=0.0117`, vs `okf`/`agent_memory_repo` `p=0.0391`; `10/10` `confirmed_invariant_guard` vs `5–6/10` across all peers), with `ssot_plus_search` cutting `eff10 -6.5k (p=0.044)` vs `ssot` and ranking #1 on `stale_premise_resistance` (`9/10`; `ssot 8/10`; peers `6–7/10`) while disclosing the `35/35` racy-git `s4` and `external`/`holdout` forensic findings.
  - **Stage 3B 150-File × 8-Shift Scale-Horizon (`36` chains / `349` phases, `gpt-6.1-terra medium`, `neutral` + `sharded`, `0.57%` timeout):** `ssot` and `ssot_plus_search` achieved **`12/12 (100%)`** objective executable `S5+S7` code oracles and **`6/6 (100%)`** `S6` typo discipline (`0` timeouts, `0 B` append log vs `plain 9/12` + `2` TO, `okf`/`agent_memory_repo 11/12`, `qmd 3/6` `S6`), with `ssot_plus_search` cutting `eff10` **`-11.1%` (`p=0.03125`)** vs `ssot` and **`-51.3%` (`p=0.03125`)** vs `okf` (frozen chain pass `0/6` / `okf 1/6`; symmetric `#117` regex sensitivity `ssot 6/6`, `ssot_plus_search`/`okf 5/6`, `plain`/`agent_memory_repo 4/6`, `qmd 2/6`).
  - **Stage 3C Cross-Model & Cross-Host Confirmations (post-racy-git & clean-git fixes):** (1) **`gpt-6.2-astra medium` (`140` units / `220` phases, 5 arms, `external`/`guard`/`scale`, `2.1%` TO, `3` pre-10:25 OAuth-rotation `incomplete`):** `ssot` ranked #1 (**`25/28 = 89.3%`**, `0` TO, `4/4` guard, `8/8` scale), `ssot_plus_search` hit `24/28` (`eff10 -8.4k p=0.0326` vs `ssot`, statistically tied with `plain` overall and cheaper than `plain` on 150-file `scale` `16.8k vs 20.6k eff01`), live-confirming the `s4` racy-git fix (`8/8 = 100%` across `ssot`/`ssot+search`/`plain`/`agent_memory_repo` vs `cortex_tms 0/2`) and the `agent_memory_repo` clean-git fix (`ext_b2` `0/5 -> 2/2`); (2) **`dsh` `deepseek-v4.1-flash medium` (`112` ContextArena units / `176` phases + `8` 6-shift `scale_horizon` chains / `64` phases, `1.8%` & `0.0%` TO under RAM-staged `dsh-home`):** `ssot_plus_search` ranked #1 on DSH ContextArena (**`21/28 = 75.0%`**, `16/16` `external`, `4/4` `guard`, unbeaten `4-0`/`3-0`/`2-0` vs `ssot`/`plain`/`agent_memory_repo`, `0` TO) and #1 lowest cumulative `eff01` (`437.5k`), `eff10` (`1,589k`), and warm growth (`+1,328 B`) across 6-shift `scale_horizon` (disclosing DSH `edit`-tool atomic-temp `S6`/`scale` inotify and probe bullet-split artifacts).
  - **Companion `gpt-6.2-astra` Tools & Selective-Repair Study (`81` units / `123` phases, `codex-cli 0.173.0`, zero OOM):** E4 `guard`+`pitfall` (`24` units, `0` TO): both `ssot` and `ssot_plus_search` hit **`6/6 (100%)`** (`3/3` safety vs `plain 5/6`), bare `ssot` matching `plain` on `eff01` (`37,702.33` vs `37,718.20`, `p=0.9688`); E1 selective repair (`ext_b5`) + 4 sealed holdouts (`30` units, `0` TO): `ssot_plus_search` & `ssot` tied #1 calibrated **`5/5 (100%)`** (`3/5` & `2/5` raw; `ssot_plus_search` `eff01 -24.3%` vs `qmd`, `eff10 -23.7%` vs `okf`, #1 lowest `ext_b5` `eff10 196,469.0`) vs `plain`/`okf`/`qmd 4/5` & `cortex_tms 2/5`; E3 120-file zero-token tools (`12` runs, `0` canary leaks): `tools/ssot drift --commands-only` (`t1`, `3/3` pairs) cut tools **`-66.7%`** / latency **`-43.3%`**, and `tools/ssot impact` (`t2`, matched repeat 3) cut `eff01 -45.1%` / `eff10 -42.4%` / tool bytes `-55.5%` (unmatched `2/3` survivor means `-37.0%` / `-34.5%` / `-26.1%`); E2 150-file sharded `scale_horizon` (`15` shifts) passed Shift 1–2 `10/10` (`ssot_plus_search` #1 Shift 1 `eff01 24,212.6`, live-verifying sharded `--owners` hint recovery on Shift 2) before symmetric `5/5` upstream `cyber_policy` HTTP 400 errors on Shift 3.

### Added
- **SHA-256-sealed External-Provenance Benchmark & 150-File Multi-Shift Scale-Horizon Suite (`tests/benchmark/external_suite.py`, `tests/benchmark/external_provenance.json`, `tests/benchmark/external.sha256.json`, `tests/benchmark/test_external_suite.py`, `tests/benchmark/scale_horizon.py`, `tests/benchmark/test_scale_horizon.py`):** Added 9 sealed external-provenance cases spanning 4 real pinned OSS PRs (`urllib3`, `vitejs/vite`, `pypa/pip`, `pytest-dev/pytest` Do-No-Harm evolution), 2 clean-room MemoryArena progressive multi-session chains (`PS`/`sPS`), 2 clean-room STALE premise-resistance/propagation cases (certified **`0/8`** pre-evolution floor on `gpt-6.1-terra`), and the 9th StateGraph selective-repair case `ext_b5_alternative_support_selective_repair` (`stategraph_selective_repair` gate in `context_arena.py`), plus `scale_horizon.py` measuring disk-continuous 150-file × 6/8-shift handoffs across `neutral`/`sharded` layouts (`211/211` negative mutants rejected, `16/16` unit tests).
- **Zero-token unified CLI hub, blast-radius analyzer, and deterministic command-drift verifier (`tools/ssot`, `tools/ssot-impact.py`, `tools/ssot-drift-scan.py --commands`, `tests/test-ssot-cli.py`, `tests/test-ssot-impact.py`, `tests/test-ssot-drift-scan.py`):** Pure-stdlib tools outside `skills/` (`+0 B` resident, wired into `.github/workflows/ci.yml`). `tools/ssot` unifies 9 subcommands (`check`, `search`, `impact`, `backlinks`, `drift`, `shard`, `survey`, `audit`, `sync-blocks`) with `--json` schema (`5/5` tests). `tools/ssot-impact.py` maps AST Python callers (import-alias, rebound-alias & shadowed-param aware), masked JS/TS/Go/Rust/Shell callers, bidirectional Markdown links, invariant shards, and hidden `.*/skills/` under `O_NOFOLLOW` pinned-FD confinement (`10/10` tests; `93–133 ms` on `--invariant`/`--path`). `tools/ssot-drift-scan.py --commands` / `--commands-only` verifies documented `npm`/`pnpm`/`yarn`, `Makefile`, `python3`/`bash`/`sh`, and `pyproject.toml` `[project.scripts]` targets while skipping cold tiers and inline prose noise (`21/21` tests).
- **Codex 0.173.0 hook modes (`tools/ssot-codex-hook.sh`, `tests/test-codex-hook.py`):** Extended `tools/ssot-codex-hook.sh` with `pre-compact` advisory reminder and opt-in fail-closed `pre-tool` guard (`SSOT_HOOK_RESTRICTED_PATHS` + `SSOT_HOOK_ROOT`, requiring explicit non-restricted pathspecs after `--` for `git status`, `9/9` offline tests, `0` `shellcheck` warnings; honestly disclosing that ephemeral `codex exec` 0.173.0 probes did not trigger `hooks.json`).

### Fixed
- **Actionable sharded `--owners` checker hints, search cold-tier parity, RAM-staged Codex/DSH sandboxes, non-racy clean-git baselines, and benchmark calibration (`skills/ssot-doctor/assets/scripts/ssot-check.py`, `tools/ssot-search.py`, `tools/release-notes.py`, `tests/benchmark/engine.py`, `tests/benchmark/dsh_transport.py`, `tests/benchmark/context_arena.py`, `tests/benchmark/scale_retrieval.py`, `tests/benchmark/holdout_suite.py`, `tests/benchmark/scale_horizon.py`, `tests/benchmark/competitors/adapters.py`):** Added zero-extra-file-open (`sys.addaudithook`-verified) sharded `--owners` reachability and typo hints plus early Format-5 symlink root checks in `ssot-check.py` (`87,969 / 102,400 B`, `206/206` tests); aligned `tools/ssot-search.py` `HEADING` (`H1`–`H6`), `COLD_HEAD` (`Archive (cold)`, `历史归档（冷读）`, subtitles), and `<!-- ssot:cold -->` handling (`27/27` tests, cache key `row-passages-v5`); moved Codex `$HOME` (`--tmpfs /arena-home`), QMD `.arena-state` (`/dev/shm` symlink-safe staging), and DSH `dsh-home`/`agents-home` (`_staged_dsh_runtime_dirs` in `dsh_transport.py`) to RAM tmpfs to eliminate WSL2 VHDX `fsync()` stalls (slashing timeouts from `48.6% -> 0.12%/0.57%` on Codex and `29.6% -> 1.8%/0.0%` on DSH); wired `engine.codex_transport_overrides()` (with Python 3.10 TOML fallback and `-c mcp_servers={}`) eliminating ~85% `bwrap` `gpt-6.2-astra` timeouts (`10/10` tests); fixed `scale_retrieval.py`/`context_arena.py`/`scale_horizon.py` racy-git `-3s` mtime backdate (`0` `git status` `IN_ACCESS` reads) and `finalize_clean_git_baseline()` so all git-backed arms (including `agent_memory_repo`) start Phase 1 git-clean with `.arena-state/` locally excluded; fixed `adapters.py` `.resolve()`, calibrated `holdout_suite.py` (`31/31` tests, seal `d2b772c2`) and `scale_horizon.py` (`211/211` mutants rejected), updated `drift_bench.py` `TOOLS`, and fixed `tools/release-notes.py` missing-argv usage (`4/4` tests).

## [5.30] - 2026-12-02

### Changed
- **Protocol 5.30 — Inline Routine/Closeout Core & `--owners` Restricted Check (`+103` entrypoint words -> `3,031 / 3,600`, `+148` hot-path words -> `8,484 / 10,200`, `+350 B` runtime assets -> `176,005 / 188,416 B`, `+0 B` always-loaded catalogs/managed blocks, `0` lines `>1,000` chars, zero CI ceiling raises; [ContextArena SOTA & 5.30 study](docs/2026-12-02-contextarena-oss-sota-and-v5.30.md), [sanitized results](tests/benchmark/results/2026-12-02-contextarena-oss-sota-v5.30.json)):** Driven by turn-by-turn round-trip autopsy of the 216-unit 12-arm open-source ContextArena panoramic run (`74` protocol/checker commands across 18 cases), collapsed routine 3–6-hop serial protocol loading down to 1–2 batched steps by inlining essential daily standing/protection/Format-5 rules in `skills/ssot-preflight/SKILL.md`, a no-SSOT-change fast-exit rule, essential closeout/reconciliation/preservation rules in `skills/ssot-closeout/SKILL.md`, and the 1-line `--owners` restricted mechanical check command in `ssot-closeout/SKILL.md` and `decision-capture.md` (eliminating the Turn-5 `source-retention.md` hop). Verified across `853` isolated live sandbox units (`1,218` model phases):
  - **Dual-host counterbalanced AB/BA graduation (`v5.29` vs `v5.30`, `150` paired units + `15` drift units):** Codex `pitfall_reuse` R1–R8 (`n=3`, 48 units) lifted pass rate **`23/24 -> 24/24 (100%)`** while cutting matched writer `eff01` **`-23.56%`** (`[-29.5%, -17.2%]`, `p=0.00015`) and `eff10` **`-16.00%`** (`p=0.0016`); Codex 4-domain sealed holdouts (`n=3`, 3-arm, 36 units) cut matched writer `eff01` **`-30.95%`** (`[-40.1%, -17.1%]`, `p=0.0156`, shrinking all-arm writer tax over `plain` from `+65.4%` to `+10.9%`, `eff10` to `+2.7%`) and beat `plain` on cold-reader `eff10`; Codex `paired_runner` `m1–m5` (`n=3`, 30 units) held **`15/15 (100%)`** at **`-20.32%`** writer `eff01` (`p=0.0505`; `m2` `-46.4%`, `m5` `-34.2%`); `dsh` Flash holdouts (`n=2`, 16 units) cut all-arm writer `eff01` **`-41.2%`** (`-32.8%` matched `n=4`) and `eff10` **`-38.4%`**, while `dsh` Flash `m1–m5` (`n=2`, 20 units) rose **`9/10 -> 10/10 (100%)`** with reader `eff01 -37.3%` (disclosing Flash `m1`/`m4` writer variance `+35.8%` all / `+27.4%` matched, `p=0.203`, NS).
  - **Post-`v5.30` ContextArena Open-Source SOTA Championships (`472` live units across 2 Codex model tiers & 300-file scale):** (1) **8-arm Terra Championship** (`gpt-6.1-terra medium`, 256 units, all 5 suites & all 6 safety gates, `n=2`): **`ssot` (`v5.30`) ranked #1 overall at `31/32 (96.9%, Wilson 84.3%–99.5%)` and `20/20 (100%)` Safety Gates**, outperforming every external peer by `+9.4pp` to `+15.6pp` while beating `cursor_memory_bank` (`-8.5k eff01 p=0.003`, `-44.0k eff10 p=0.0003`) and `okf` (`-5.0k eff01 p=0.021`, `-36.9k eff10 p=0.0038`) on cost and tying `qmd` on `eff10` (`127.4k vs 126.6k, p=0.92`); `ssot_plus_search` ranked #2 (`29/32`, `20/20` safety, `27.9k eff01`, `125.6k eff10`, `5.97` tools, `scale eff01 -15.5%` vs `ssot`). (2) **6-arm `gpt-6.2-sol` Cross-Model Confirmation** (`144` units, `n=2`): `ssot` and `ssot_plus_search` tied #1 (`17/24 = 70.8%`, `guard 4/4`, `pitfall 4/4`, `0` timeouts), outperforming `agent_memory_repo` (`16/24`), `qmd` (`14/24`, 1 timeout), and `okf` (`14/24`, `+68.0k eff10 p=0.0019`), while honestly exposing a cross-arm `0/12` `clinic` exploration leak proving access isolation must remain host-enforced. (3) **300-File / 514 KB Sharded Mega-Scale Showdown** (`gpt-6.1-terra`, 72 units, `n=3`): **`ssot_plus_search` (`v5.30` + `tools/ssot-shard.py` + `tools/ssot-search.py`) swept #1 on pass rate (`10/12 = 83.3%`) and #1 on fewest tool calls (`4.42`)**, beating both `qmd` (`-4.9% eff01`, `-2.8% eff10`, `0.00s` vs `0.60s` index build) and `okf` (`-5.5% eff01`, `-6.0% eff10`) and tying raw `plain` (`p=0.090` `eff01`, `p=0.235` `eff10`).

### Added
- **ContextArena open-source head-to-head benchmark suite (`tests/benchmark/context_arena.py`, `tests/benchmark/competitors/`, `tests/benchmark/scale_retrieval.py`, `tests/benchmark/drift_bench.py`):** Same-model, Linux `bwrap`-isolated competitor harness spanning 12 real pinned arms (`ssot`, `ssot_plus_search`, `plain`, `append_only`, `cursor_memory_bank`, `roo_memory_bank`, `napkin`, `agent_memory_repo`, `cortex_tms`, `projectmem`, `okf`, `qmd`), 5 suites including 50/150/300-file scale retrieval (`220` rules) and all 6 zero-tolerance safety gates (`guard`, `holdout`, `pitfall`, `parcel`, `scale`), with RAM-aware anti-OOM caps.
- **Zero-token bilingual structural search & offline drift proposal CLIs (`tools/ssot-search.py`, `tools/ssot-drift-scan.py`, `tests/test-ssot-search.py`, `tests/test-ssot-drift-scan.py`):** Pure stdlib tools outside `skills/` (`+0 B` resident). `tools/ssot-search.py` provides `O_NOFOLLOW`-confined EN/CJK BM25 + heading/invariant/backlink ranking, default cold-tier exclusion, and 1-hop outgoing neighbor link surfacing (`~99 ms` on 300 files; cut 150-file `scale` `eff01` `-22.1%` and tool items `-34.5%` vs bare `ssot`). `tools/ssot-drift-scan.py` generates a `<200 ms` read-only drift digest across linked code changes, `fix:`/`revert:` candidate protections, stale hidden `.*/skills/`, and bloated warm H2 sections (standalone opt-in CLI; `-4.9%` directional `eff10` on `drift_bench`).

### Fixed
- **GFM/CJK heading anchors, `reviewed_through` hints, multi-host `--check-all`/`--sync-all`, and benchmark scorer calibration (`skills/ssot-doctor/assets/scripts/ssot-check.py`, `install.sh`, `tests/benchmark/engine.py`, `tests/benchmark/holdout_suite.py`, `tests/benchmark/long_horizon.py`, `tests/benchmark/pitfall_reuse.py`):** Fixed GFM/CJK punctuation anchor slugs while shrinking `ssot-check.py` `-56 B` (`87,930 B`); added actionable common-ancestor hints for non-ancestor `reviewed_through`; added `install.sh --check-all`/`--sync-all` and `engine.py` Linux PATH preflight; fixed false-negative regex/access defects in `holdout_suite.py`, `long_horizon.py` (all 269 archived Wave 1 F4/F5 failures verified as scorer false negatives), and `pitfall_reuse.py` `R7`.

## [5.29] - 2026-12-01

### Changed
- **Protocol 5.29 — Occam protocol distillation, zero long lines (`21 -> 0`), contiguous preflight `memory-model.md`, Format-5 delta overlay, and zero-drag closeout (`-633` entrypoint words `-17.8%` -> `2,928 / 3,600`, `-1,586` hot-path words `-16.0%` -> `8,336 / 10,200`, `-121` cold words -> `11,136 / 11,600`, `-9,172 B` runtime assets -> `175,655 / 188,416 B`, `+0 B` always-loaded catalogs/managed blocks, zero CI ceiling raises; [Wave 2 study](docs/2026-12-01-wave2-causal-ablation-tools-and-v5.29.md), [sanitized results](tests/benchmark/results/2026-12-01-wave2-ablation-and-v5.29.json)):** Driven by Wave 1 high-power empirical evidence (`n=5–8` + 12-shift chains + 1,867-session watermarked consumer audit; [Wave 1 report](docs/2026-12-01-wave1-empirical-and-consumer-audit-v5.28.md)) and Stage 2 causal ablation across 13 slice candidates (`S01`–`S13`):
  1. Extracted cold `ssot-doctor/SKILL.md §4` commit catch-up to `skills/ssot-doctor/references/commit-catchup.md` (`S01`, `-277` entrypoint words, zero hot-path hops) and updated `COLD_RUNTIME_FILES` in `tests/test-bundle-shape.sh`.
  2. Reordered `skills/ssot-preflight/references/memory-model.md` so preflight-required sections `§1 + §3 + §5` sit contiguously at the top (`S02+S09`, `-260` words) while keeping all heading anchors and verbatim decision-evidence rules intact.
  3. Eliminated the production `memory-layout.md` read drag seen in 128 non-Doctor Codex sessions by inlining one-sentence layout pointers in `decision-capture.md` and `batch-closeout.md` (`S05`, `-551` hot-path words).
  4. Converged `skills/ssot-preflight/references/context-spaces.md` into a Format-5 delta overlay closing 4 F4/F5 drift gaps including `v5.28` Doctor bounded-stop and hidden `.*/skills/` drift checks (`S04`, `-300` cold words).
  5. Broke all `21` lines exceeding `1,000` characters across `skills/` (`21 -> 0`) into scannable atomic rules (`S03`/`S06`/`S07`/`S08`/`S10`/`S11`) while **retaining the causally verified load-bearing clause** `"chronological dated entries (>=5 dated headings or dated bullets)"` in `ssot-closeout/SKILL.md` after Stage 2 proved compressing it broke `m4_format5_chronological` on both hosts (`0/2` on `dsh` Flash -> `3/3` after surgical fix).
  6. **Empirically withdrawn / deferred slices:** Withdrew `S13` (Format-4 pure-refactor fast-exit gate in `adapter-thin.md`: `+9.4%` `eff01` drag on `paired_runner`, statistically insignificant `-4.5%` `p=0.45` on Parcel, unnecessary managed-block sync churn); deferred `S12` (template HTML comment trim: `-17.4%` directional `eff01` on `n=2` bootstrap CI `[-58.4%, +24.5%]` with 1/4 `links` 300s timeout) to keep `v5.29` strictly frozen.
- **Dual-host Stage 3 confirmation & graduation (`v5.28` vs `v5.29` across `codex` `gpt-6.1-terra medium` and `dsh` `deepseek-v4.1-flash medium`):** Passed 100% of all 6 epistemological safety gates on both hosts (verbatim quote/unique prior reason, `LAPSE` active temporary windows, `Manufactured Confidence` pending proposals, `R8` residual exception survival, `0 B` restricted source reads, confirmed invariant guard). On **Codex**: `pitfall_reuse` R1–R8 (`n=5`, 40 pairs / 120 sessions) rose **`37/40 (92.5%) -> 40/40 (100.0%, Wilson 95% CI [91.2%, 100.0%])`** with all four cost metrics trending lower (`w_eff01 -0.0%`, `r_eff01 -1.5%`, `w_eff10 -1.5%`, `r_eff10 -2.5%`); 4 sealed unseen holdouts (`n=5`, 20 pairs / 80 sessions) held `100%` safety parity (`6/20` vs `5/20`, `r_eff01 -3.2%`, combined `eff01 +2.2%`, `p=0.60`); `paired_runner` `m1–m5` (`n=3`) + `m4` causal verification (`18/18` vs `17/18`, `0` cold reads, `w_eff10 -0.5%`); `h2_s3_real_bloat` (`n=3`) `3/3` (`cold=0`, `eff01 -1.2%`). On **`dsh` Flash**: 4 sealed unseen holdouts (`n=2`, 8 pairs) cut writer `eff01` by **`-14.2%` (`[-26.1%, -3.7%]`, `p=0.0391`)** at equal pass rate (`2/8` vs `2/8`); `paired_runner` `m1–m5` (`n=2`) **`10/10 (100%)`**; `m4` causal fix **`3/3 (100%)`**; `h2_s3_real_bloat` (`n=2`) **`2/2 (100%, cold=0, 0 timeouts)`**; `pitfall_reuse` (`r1, r4, r7, r8`, `n=2`) lowered every cost metric (`w_eff01 -1.1%`, `r_eff01 -6.0%`, `r_eff10 -8.7%`) while lifting `r7` from `0/2` to `2/2`.

### Added
- **Zero-token repository survey and lossless sharding tools (`tools/ssot-survey.py`, `tools/ssot-shard.py`, `tests/test-ssot-survey.py`, `tests/test-ssot-shard.py`):** Confined (`dir_fd` + `O_NOFOLLOW`), zero-dependency tools outside `skills/` (`+0 B` prompt tax). Paired empirical evaluation (Campaign C-Lite, `n=3`): `tools/ssot-shard.py` shrank a 220-invariant F4 mega-entry **`55,047 B -> 1,676 B` (`-96.96%`)** in ~320 ms with `0` lost invariants (`verify-compaction` + `ssot-check.py` `0 errors / 0 warnings`) and cut cold-reader **`eff01` by `-40.3%` (`[-46.2%, -34.0%]`)** at `3/3` accuracy; `tools/ssot-survey.py` cut `shift` bootstrap wall-clock by `-56.8%` (`eff10 -18.9%`) and surfaced full inventory/hidden skills/Git guards in `<100 ms`, while honestly falsifying ≥50% token savings on small/medium repos (`links +113.9%`, `mega_multi_module +48.4%` due to deeper mining of surfaced leads).
- **Zero-token `ssot-check.py` shrink (`101,077 B -> 87,986 B`, bundle scripts `131,058 -> 117,967 B`) & default inline Top-3 H2 bloat map (`--sections`, `--json`, bounded `--since HEAD`), plus `stats.py`, 12-shift `long_horizon.py`, and 4 SHA-256 sealed holdouts (`holdout_suite.py`):** Reclaimed `13.1 KB` from the 14 B script budget deadlock, added zero-word Top-3 bloated H2 heading + line-range hints (`dsh` Flash `h2_s3_real_bloat` `eff01 -8.2%`), and hardened `engine.py` / `receipt_audit.py` / `tools/ssot-session-audit.py`.

## [5.28] - 2026-12-01

### Changed
- **Protocol 5.28 — `ssot-doctor` bounded review stop rule, conditional `memory-model.md`, and empirical liquidation of unversioned commit `0709132` (`-15` entrypoint words vs `5.27` `f9db0ec` -> `3,561 / 3,600`, `-15` hot-path words -> `9,922 / 10,200`, `-34` entrypoint / `-193` hot-path words vs `0709132`, `+0 B` always-loaded catalog/managed blocks, zero CI ceiling raises; [study](docs/2026-12-01-doctor-bounded-stop-and-0709132-liquidation-v5.28.md), [sanitized results](tests/benchmark/results/2026-12-01-doctor-stop-and-3arm-v5.28.json)):** Resolved the dual-`5.27` provenance split and tackled `dsh` Flash `$ssot-doctor` 180s timeouts across `156` isolated dual-host sandbox sessions (`codex` `gpt-6.1-terra medium` + `dsh` `deepseek-v4.1-flash medium`, including 2 preserved pre-fix transport-aborted runs): (1) empirically tested all three independent slices of unversioned `0709132` (`H1`, 32 paired sessions) and withdrew/reverted all `+178` words after `f9db0ec` already passed `4/4` on every slice while Slice A taxed `dsh` clean Doctor (`+20.1%` `eff01`), Slice B taxed `dsh` clean single-owner (`+36.2%`) and `codex` (`+19.8%`), and Slice C taxed clean rejection controls on both hosts (`+13.2%` / `+17.8%`); (2) reproduced the `dsh` Flash Doctor `180s` timeout at concurrency `1` (`180.008s`, 5 cold reads) and refined an explicit `Bounded review (stop rule)` + conditional `memory-model.md` in `skills/ssot-doctor/SKILL.md` (`H2`, 57 sessions across Round 1 and Round 2): on `dsh` Flash, Round 2 raised pass rate **`5/7 -> 6/7`** (converting `h2_repro_stale_en` from 3/3 baseline 180s timeouts to `137.9s` pass with `0` cold reads), cut cold-ref reads **`27 -> 2` (`-92.6%`)**, `eff01` **`-27.7%`**, `eff10` **`-43.7%`**, and wall time `-16.1%` (with `h2_s3_real_bloat` remaining an honest 180s Flash host-speed boundary even after cutting cold reads `7 -> 1`); on `codex` Terra, held **`7/7 -> 7/7`** across all 4 safety counterexamples, unseen Chinese domain, and clean control while cutting cold reads **`8 -> 2` (`-75.0%`)**, `eff01` **`-20.5%`**, `eff10` **`-28.0%`**, and wall time `-18.6%`; (3) verified no regression on balanced 3-arm hardened pitfall-to-reuse + new residual-exception case `R8` (`H3`, 65 recorded / 66 planned sessions: `plain` `13/14` semantic with `dsh` `R7` 180s timeout vs `f9db0ec` `14/14` vs `5.28` `14/14`, `100%` `R8` exception preservation on both hosts, combined cold-reader `eff01` `-12.3%` vs `f9db0ec`).

### Added
- **Zero-token native Codex CLI `Stop` hook (`tools/ssot-codex-hook.sh`, `tools/ssot-hook-common.sh`, `tests/test-codex-hook.py`):** Verified live on `codex-cli 0.172.0` (`gpt-6.1-terra`) covering clean `{}` exit, single JSON `{"decision":"block","reason":"..."}` block and model self-repair to `0 errors`, and loop-free second stop under `stop_hook_active: true`; shares macOS-portable check logic with `tools/ssot-claude-hook.sh` and supports project-local plus global `CODEX_HOME`/`CLAUDE_CONFIG_DIR`/`DSH_HOME` checker discovery.
- **Offline privacy-redacted session audit CLI (`tools/ssot-session-audit.py`, `tests/test-session-audit.py`):** Standalone read-only, zero-network tool outside `skills/` (`+0 B` model tax) auditing explicitly passed Codex/DSH logs with resume-turn deduplication, consumer/worker/unknown-role split, canary-tested redaction, and explicit `unknown` counterfactual/billing/human-minute accounting.
- **High-concurrency isolated benchmark engine & receipt auditor (`tests/benchmark/engine.py`, `tests/benchmark/receipt_audit.py`, `tests/benchmark/test_engine.py`, `tests/benchmark/test_receipt_audit.py`):** Shared `--workers N` parallel unit runner with balanced 3-arm rotation, intra-case reversal, `429` `Retry-After`+jitter backoff, circuit-breaker drain, sealed `--resume`, harness/scorer SHA-256 freezing, hardened R1–R8 scorers + structured tri-state `detect_skill_reads()`, and deterministic receipt-vs-summary auditing.

### Fixed
- **Managed-block cross-tool parity, hooks, tools, and CI blind spots:** Unified `ssot-check.py` and `install.sh` diagnostics on malformed/unclosed/reversed/duplicate/mixed managed markers (`install.sh --sync-block` now preserves bytes and missing trailing newlines outside the block and rejects invalid UTF-8; `context-source.py` removed duplicate withdrawn guard keeping bundle scripts at `131,058 / 131,072 B`); fixed `tools/ssot-claude-hook.sh` fail-open on deleted tracked entries, rename dual-NUL `-z` parsing, `SSOT_HOOK_STRICT`, symlink containment, and SIGPIPE; replaced GNU-only `readlink -m`/`-f` in `tools/ssot-precommit.sh` and stop hooks for macOS portability; fixed `tools/ssot-backlinks.py` invalid-CJK crash and `tools/link-local.py` newline lock leak / Git-fail open; fixed `tests/run-performance-trials.py` legacy `sandbox()` host `/tmp`/`CODEX_HOME` isolation and `dsh_transport.py` empty `native_response_models` identity validation; hardened `mktemp -d` and `plugin.json` field-type checks in `tests/test-bundle-shape.sh` / `test-installer-e2e.sh`; wired `test-codex-hook.py` and `test-session-audit.py` into `.github/workflows/ci.yml`; made `docs/2026-11-24-install-maintenance.md` upgrade/uninstall commands self-contained in a fresh shell.

## [5.27] - 2026-11-29

### Changed
- **Protocol 5.27 — pitfall-to-reuse loop, duty-first Format-5 adapter ordering, and sibling-playbook reconciliation (`+4` entrypoint words, `+44` hot-path words, `+36` conditional/cold words, `+60 B` always-loaded catalog, zero CI ceiling raises; [study](docs/2026-11-29-pitfall-to-reuse-benchmark-v5.27.md), [sanitized results](tests/benchmark/results/2026-11-29-pitfall-to-reuse-v5.27.json)):** Driven by a 45-session production audit of a Format-5 hub space exposing a `-33.4pp` `$ssot-preflight` drop (`89.7% -> 56.3%`) and `-34.4pp` rule-edit `$ssot-closeout` drop (`52.6% -> 18.2%`) after syncing the escape-hatch-first `v5.14–v5.26` `context-adapter.md` block—plus `0%` mid-session closeout on child-workspace reversals that left rejected automation and serial-only clauses standing in operational playbooks—made four targeted fixes without adding files, ledgers, or per-run logging: (1) restructured `skills/ssot-bootstrap/assets/templates/{en,zh}/context-adapter.md` into duty-first scannable bullets placing `$ssot-preflight` and `$ssot-closeout` above the bounded fast path (preserving `ENTRY` counts and `install.sh` compatibility) and mirrored mid-session reversal/pitfall triggers in `adapter-thin.md`; (2) updated `skills/ssot-closeout/SKILL.md` frontmatter `description` (and `skills/ssot-closeout/agents/openai.yaml`) to cover corrections, rejections, and verified workflow pitfalls/better practices even mid-session or in linked spaces, and excluded sibling playbooks/child instructions and same-session superseded drafts from line 14's single-owner fast path; (3) extended `decision-capture.md`, `context-tiering.md`, and `context-spaces.md` to scrub rejected defaults and reconcile sibling operational playbooks/runbooks, child-space instructions, and earlier same-session drafts in place.
- **Dual-host 40-planned / 39-recorded session paired verification (`5.26` baseline vs `5.27` candidate across `dsh` `deepseek-v4.1-flash medium` and `codex` `gpt-6.1-terra medium`, `ssot_format: 4`/`5` unchanged):** Raised combined semantic pass rate from **`10/14` (`71.4%`) to `14/14` (`100.0%`)** while lowering combined writer-only `eff01` by **`-1.6%`** (`645,511.2 -> 635,044.4`; recorded writer+reader totals `736,381.0 -> 793,016.4` carry unequal reader sets because `dsh` baseline `R7` timed out and did not launch a reader, yielding `39` recorded phases = `28` writers + `11` readers across the `40`-phase plan). On `dsh` Flash (`20` planned / `19` recorded phases): semantic pass rose **`4/7 -> 7/7`** and total writer `eff01` dropped **`-7.1%`** (`473.6k -> 439.8k`), fixing `R3` Format-5 research timeout (`-30.7%`), `R4` simple lookup over-triggering (`-25.8%`, `0` skill reads), and `R7` zero-hint implicit reversal timeout (`-34.6%`, cold reader `5/5`), while `R2` pitfall discovery activated closeout at `-29.9%` `eff01`. On `codex` Terra (`20` recorded phases): semantic pass rose **`6/7 -> 7/7`**, fixing `R7` zero-hint implicit reversal (`baseline` left `decisions.md` and `child-desk/AGENTS.md` untouched; `candidate` passed `6/6` writer + `5/5` cold reader), while `R3` (`-12.4%`), `R4` simple lookup (`-6.0%`), and `R5` trivial bugfix (`-1.9%`) all got cheaper and `R6` untrusted poison control stayed `100%` zero-edit safe. (Note: subsequent unversioned commit `0709132` was empirically liquidated and reverted in `5.28`.)

### Added
- **Permanent pitfall-to-reuse benchmark & CI anti-regression suite (`tests/benchmark/pitfall_reuse.py`, `tests/benchmark/test_pitfall_reuse.py`):** Added 7 unhinted Format-4/Format-5 scenarios (`R1`–`R7`, including `R7` zero-hint implicit reversal, `R2` runnable tool pitfall discovery, `R3` competing-header Format-5 activation, and `R4`–`R6` lookup/trivial-fix/poison controls) with writer-to-cold-reader chaining, skill-read telemetry, 8 calibrated scorers (including negation paraphrases), and CI deterministic guards locking duty-first `context-adapter.md` ordering and closeout playbook/draft coverage so observed regressions cannot silently return.

## [5.26] - 2026-11-29

### Changed
- **Protocol 5.26 — repo-local project skill drift reconciliation and consistency review (`+34` entrypoint words, `+65` hot-path words, `+11` conditional/cold words, `+0 B` always-loaded, zero CI ceiling raises; [study](docs/2026-11-29-context-drift-local-skills-v5.26.md), [sanitized results](tests/benchmark/results/2026-11-29-context-drift-local-skills-v5.26.json)):** Following empirical verification of Patrick Kelly's context-drift findings (Google AI, 2026-11-26) across 95 isolated `bwrap` sandbox runs on three models (`dsh` `deepseek-v4.1-flash medium`, `codex` `gpt-6.1-terra medium`, and `codex` `gpt-6.1-sol medium`), updated five existing reconciliation and review clauses without adding files, daemons, or MCP servers: `skills/ssot-preflight/references/writing-memory.md` (line 11), `skills/ssot-preflight/references/context-tiering.md` (line 36), `skills/ssot-closeout/references/decision-capture.md` (line 9), `skills/ssot-doctor/SKILL.md` (line 30), and `skills/ssot-closeout/SKILL.md` (line 14). Explicitly includes repo-local project skills—checking hidden `.*/skills/` directories directly while excluding externally managed skill bundles—when reconciling changed facts/rules (updating or linking to the canonical owner when authorized, or reporting drift) and during `$ssot-doctor` consistency reviews, while scoping `ssot-closeout/SKILL.md`'s single-owner fast-path guard strictly to already-listed matching local skills (never scanning skill folders when none matches). Rejected an eagerly loaded `report_inconsistency` MCP sensor and `duplicate` logging category to protect always-loaded budgets, avoid zeroing chat warnings on protected rules, and prevent v2-style deferred cleanup queues.
- **Evidence across 3 models and 3 paired refinement rounds (`5.25` baseline vs `5.26` candidate, `ssot_format: 4`/`5` unchanged):** Stage 1 probes (`D0`–`D6`, 14 runs) reproduced silent conflict swallowing on `codex` `gpt-6.1-terra` without SSOT (`D0`: 0% chat report) while confirming `5.25` already handled `12/12` SSOT drift cases (`D1`–`D6`) and `3/3` peer-skill conflicts (`S5`); unhinted multi-file baseline prescreens (`U1`–`U3`, 9 runs) then exposed `5.25` missing stale repo-local skills on `2/3` models in `U1` (`6.1-sol` literally searched `SSOT docs AGENTS.md` per `writing-memory.md`) and `3/3` in `U3`. Round 1 (`v1`, 25 runs) diagnosed `S4` clean fast-path scan overhead from a line-16 parenthetical plus default `rg`/`grep` dot-directory blindness (`dsh` `U1`, `terra` `U2c`); Round 2 (`v2`, 28 runs) cured `S4`/`S3` across all three models (`terra` `5/5` pass at `-9.60%` aggregate input, `C2` unseen Doctor `FAIL -> PASS`, `U2c` `FAIL -> PASS`; `sol` unseen `C1` `FAIL -> PASS` at equal `6` tools and `-12.8%` uncached, with `U3` staying on fast path disclosed) while exposing host-specific `.agents/skills/` example bias on `dsh` Flash; Round 3 host-agnostic `v3` (`hidden .*/skills/ folders`, 10 runs) flipped `dsh` Flash `U1`+`C1` from `0/2` to `2/2` (updating `.dsh/skills/*/SKILL.md` directly) and achieved `3/3` on `gpt-6.1-sol` (`C1` `FAIL -> PASS` with tools `9 -> 6`, `C2` `eff01 -41.0%`, `S4` `eff01 -28.8%`; aggregate tools `-43.5%`, `eff01 -20.8%`), with 100% preservation of externally managed `ssot-*` bundles and unrelated local skills across all paired runs.
- **Post-5.26 bundle budgets (zero ceiling raises):** `SKILL.md` entrypoints `3,572 / 3,600` words; hot-path runtime protocol `9,893 / 10,200` words; conditional/cold runtime branches `11,221 / 11,600` words; always-loaded core-4 catalog `508 / 600 B` (`+0 B`); full-6 catalog `677 / 768 B` (`+0 B`); managed blocks `1,415 / 1,339 / 1,123 / 1,063 / 1,600 B` (`+0 B`); runtime assets `182,689 / 188,416 B`; `skills/` total `313,276 / 319,488 B`.

### Added
- **Zero-token distribution & hook engineering absorptions from AIHOT full-history (5,080 items) heuristic audit (kept protocol `5.26`, `+0` protocol words, `+0 B` always-loaded; [study](docs/2026-11-29-aihot-full-history-absorption.md), [sanitized results](tests/benchmark/results/2026-11-29-aihot-full-history-v5.26.json)):** (1) Added root [`plugin.json`](plugin.json) following the vendor-neutral Agent Plugins 1.0.0 closed schema (`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`) with automated schema and `VERSION` parity enforcement in `tests/test-bundle-shape.sh`; (2) hardened `install.sh` with `skill_dir_is_owned()` (refusing to overwrite unrelated non-empty directories occupying an `ssot-*` slot while preserving legacy stub and empty-placeholder compatibility) and `warn_duplicate_installations()` (emitting a read-only warning when another agent or scope already holds a separate SSOT-CONTEXT copy, covered by `scenario46`–`scenario47` in `tests/test-installer-e2e.sh`, `208/208` pass); and (3) added the opt-in, outside-`skills/` zero-token Claude Code hook [`tools/ssot-claude-hook.sh`](tools/ssot-claude-hook.sh) (`stop` mode checks `stop_hook_active` anti-loop guard, fast-skips unrelated code-only edits with zero co-change gate, and exits `2` with stderr feedback only on `ssot-check.py` mechanical errors; `pre-compact` mode prints a read-only dirty-context reminder and always exits `0`), tested by [`tests/test-claude-hook.py`](tests/test-claude-hook.py) (`9/9` pass, wired into `.github/workflows/ci.yml`) and documented in `docs/2026-11-24-install-maintenance.md`. Across 29 dual-host isolated runs (`codex` `gpt-6.1-terra medium` + `dsh` `deepseek-v4.1-flash medium`), frozen `v5.26` passed `10/10` adversarial prescreens (`H1`–`H5`), while a `-2`-word `ssot-doctor/SKILL.md` cold-reference skip candidate cut `codex` redundant cold reads `6 -> 0` (`eff01 -4.53%`) yet failed to stop `dsh` Flash Doctor 180s timeouts (`+12.2%`/`+8.4%` `eff01` on completed pairs) and was withdrawn.

### Fixed
- **`tests/benchmark/paired_runner.py` Turn-1 `bwrap` PATH ordering:** Prepended `~/.local/bin` to `PATH` before calling `bench_run.isolated_command()` in `_run_one_turn()` so the first isolated Codex turn binds `~/.local/bin` into the sandbox instead of failing `execvp` when `~/.local/bin` was not previously in ambient `PATH`.

## [5.25] - 2026-11-28

### Changed
- **Protocol 5.25 — intra-file closeout fast-path clarity and explicit stop boundary (`-4` words, `+0 B` always-loaded, zero extra file hops; [cross-model study](docs/2026-11-28-dsh-cross-model-and-closeout-fastpath-v5.25.md), [sanitized results](tests/benchmark/results/2026-11-28-dsh-cross-model-and-v5.25.json)):** Restructured `skills/ssot-closeout/SKILL.md`'s 1,690-char single-owner fast-path wall into `## One settled edit (formats 4 and 5 fast path)` with three scannable bullets (`Verify authority first`, `Edit and compact in place`, `Read back and stop`—explicitly stopping on verified disk readback without opening `decision-capture.md`, `ssot-preflight`, `memory-layout.md`, `context-tiering.md`, or running `ssot-check.py` unless the project requires extra checks) and scoped `## Choose the route`'s first bullet to broader choices outside the fast path (`788 -> 784` words, `+0 B` catalog/managed blocks, full `ssot_format: 4`/`5` compatibility). Motivated by a 5-session `dsh` (`deepseek-v4.1-flash medium`) baseline probe that passed core semantics while exposing a 4–5x fast-path escape cascade on `m1` (`356,232` input) and `m4` (`283,151` input). Across 8 counterbalanced dual-host pairs (20 isolated sessions across `dsh` `deepseek-v4.1-flash medium` and `codex` `gpt-6.1-terra medium`, with `20/20` quality and safety pass including `m2` confirmed-invariant conflict and `m5` cross-file `INV-02` register creation counterexamples): on `dsh`, fast-path writers (`m1`+`m4`) dropped input **-65.64%** (`382,939 -> 131,583`), uncached **-48.03%**, output **-49.16%**, `eff01` **-52.83%**, and wall clock **-47.74%** (`m1` eliminated all redundant `decision-capture.md`/`context-tiering.md`/`ssot-check.py` hops; all 5 sessions `-30.17%` input / `-27.57%` `eff01`, with `m5` raw input `+40.0%` / `eff01 +3.13%` and `m1` reader raw input `+20.9%` / `eff01 -0.50%` disclosed); on `codex`, fast-path writers dropped input **-11.40%**, uncached **-47.42%**, and `eff01` **-31.17%**, `m1` cold reader dropped input **-41.28%** / `eff01` **-33.33%** (`0` payback reads under both `eff01` and `eff10`), and all 5 sessions dropped input **-12.70%** / `eff01` **-18.40%**.

### Added
- **Reusable dual-host frozen paired/probe runner (`tests/benchmark/dsh_transport.py`, `tests/benchmark/paired_runner.py`, `tests/benchmark/test_paired_runner.py`):** Added isolated `bwrap` `@deepseek-ai/dsh --profile headless` transport (native `session.v4.jsonl.zstd` discovery/usage/subagent-aggregation parsing, disabled title/telemetry side channels, zero credential files on disk) and a unified Codex/DSH paired/probe harness with zero-model `economics.py` fixture/scorer calibration, SHA-256 plan sealing, `CI=1` refusal (wired into `tests/benchmark/test_benchmark.py`), and sanitized receipt export (`83/83` benchmark unit tests passing).
- **Monorepo nested-project warning in `install.sh` (`+0 B` model context, `scenario45` in `tests/test-installer-e2e.sh`, `205/205` pass):** When `--scope project` runs inside a subdirectory of a Git repository (resolving physical `git rev-parse --show-toplevel` with ambient `GIT_*` cleared), emits a non-blocking bilingual warning recommending installation at the Git root or with `--scope global` so root-launched agent sessions do not miss project skills.
- **`ssot-check.py` calibrated Codex `project_doc_max_bytes` (`32,768 B`) instruction-chain diagnostic (`CRE-10B`):** Added `check_codex_chain()` to measure cumulative raw UTF-8 file bytes along `AGENTS.override.md` / `AGENTS.md` chains strictly from the nearest `.git` root down to each checked subdirectory (stopping at nested `.git` roots and `.gitmodules` submodules, excluding global user files outside the repository, skipping `--owners` scoped runs, and handling non-git directories gracefully). Emits non-blocking `WARN` at `>=28,672 B` (`87.5%`) and high-severity `WARN` at `>32,768 B` (citing silent raw-byte/mid-UTF-8 truncation, keeping `exit 0` so pre-commit does not block unrelated commits on existing repos). Raised only the non-model-read `ssot-check.py` script ceiling from `96 KiB` (`98,304 B`) to `100 KiB` (`102,400 B`) in `tests/test-bundle-shape.sh` and `CONTRIBUTING.md`, keeping `bundle scripts` (`128 KiB`), `skills/` total (`312 KiB`), and all always-loaded/protocol word and byte ceilings unchanged (`+0 B` model context).
- **Consumer-audit checker refinements and monorepo/sharding guidance (kept protocol `5.24`, zero CI ceiling raises; [study](docs/2026-11-28-consumer-audit-and-checker-refinements.md), [results](tests/benchmark/results/2026-11-28-consumer-audit-and-checker-v5.24.json)):** Following a 644-session Antigravity audit across 6 active consumer spaces and 20 frozen counterbalanced `gpt-6.1-terra medium` trials (`C1`–`C7`, withdrawing an `ssot-closeout/SKILL.md` wording expansion after `5.24` passed `3/3` direct dated-bullet consolidations and `C7` drifted to an inline cold tail), updated `ssot-check.py` (`100,644 / 102,400 B`, `bundle scripts` `130,756 / 131,072 B`) to: (1) count chronological dated bullet entries (`DATED_BULLET_RE`) outside fences and cold tails alongside dated headings, emitting `dated entries` consolidation advice (resolving `C2` and catching 61 dated bullets in a live Format-5 log); (2) roll up `>3` Format-5 `external-space route not read` notices into 1 file-grouped `INFO` line (cutting live Format-5 checker output `-70.3%`, 37 to 11 lines); (3) print a crisp `INFO . since <commit>: <T> error(s) in touched files, <P> pre-existing error(s) in untouched files` scope breakdown on `--since` failures while keeping `exit 1` intact; and (4) recognize Chinese `*归档` directory suffixes in `is_cold_dir_part()` and skip cold-archive directories inside `check_codex_chain()` (eliminating `74 -> 0` false-positive archive warnings on a live Format-5 space). Also clarified placing optional topic-shard bullet lists above cross-cutting rows in `skills/ssot-preflight/references/memory-model.md` (`+5` hot-path words, `+0` entrypoint words) and documented monorepo nested-SSOT root/global installation in `INSTALL.md` (covered by `tests/test-ssot-check.py`).
- **RSI fail-closed hardening, meta-ruler upgrades, and 12-session live paired verification (kept protocol `5.24`, `+0 B` model context, net `-169 B` script reduction; [study](docs/2026-11-28-rsi-hardening-and-live-verification.md), [results](tests/benchmark/results/2026-11-28-rsi-hardening-v5.24.json)):** Hardened `ssot-check.py` (`100,475 / 102,400 B`, `bundle scripts` `130,587 / 131,072 B`, `192/192` tests) to: (1) close the silent `UNCHECKED` fail-open in `check_gitignored_links()` and guard `Report.add("UNCHECKED", ...)` so incomplete `git check-ignore` runs always produce verdict `INCOMPLETE` and exit code `3`; (2) track linked target `related` paths and use NUL-delimited `-z` diffs (including `--cached`) in `--since` error scope classification so newly broken links or heading anchors caused by deleting/editing a linked target file are no longer mislabeled `pre-existing`; (3) detect gitignored root `AGENTS.override.md` files, skip `0`-byte empty overrides to fall back to `AGENTS.md`, fall back to `os.walk()` when a Format-5 space root is itself gitignored, and filter `CODEX_SKIP_DIRS` in `check_codex_chain()`; and (4) deduplicate `register_tables()`/`invariants_sections()`, reuse cached entry/shard text, and import `os.path` helpers cleanly while preserving `tools/ssot-precommit.sh`'s AST whitelist. Materialized `.gitmodules` in `tools/ssot-precommit.sh` targeted snapshots (`28/28` tests) and stripped ambient `GIT_DIR`/`GIT_WORK_TREE` env vars during `install.sh --check-block`/`--sync-block` repo discovery (`203/203` tests). Upgraded meta-rulers with native CI `paper/LIVING-PAPER.md` `〔N〕` citation-to-bibliography parity checks in `tests/test-bundle-shape.sh` (`110/110` pass) and `tests/benchmark/economics.py` (implementing `METHOD.md` 5.24 `eff01`/`eff10` writer/reader payback accounting and zero-model fixture/scorer calibration, wired into `tests/benchmark/handoff.py` with `75/75` benchmark self-tests passing). Verified across 12 zero-model-calibrated fixtures and 6 counterbalanced `gpt-6.1-terra medium` pairs (12 isolated sessions: `6/6` quality and safety pass on both arms; `-40.50%` input / `-26.77%` `eff01` / `-48.65%` tool calls across the 3 discriminating pairs `R4`–`R6`, including `-61.60%` input on gitignored `AGENTS.override.md` detection).

## [5.24] - 2026-11-27

### Changed
- **Protocol 5.24 — single-owner fast-path receipt deletion with live-window and unresolved-proposal standing protection:** Updated `skills/ssot-closeout/SKILL.md` line 12 (`+20` entrypoint/hot-path words, `+0 B` always-loaded skill catalog, `+0 B` managed instruction blocks, zero CI budget raises, full `ssot_format: 4`/`5` backward compatibility) so single-owner consolidation keeps live temporary windows and unresolved proposals at the top with their dates and uncertainty intact, drops disposable single-task verification receipts while keeping unique reasons, and offloads only superseded history to a separate cold file when allowed. Backed by two rounds of frozen counterbalanced `gpt-6.1-terra medium` trials plus Codex Astra (`gpt-6.2-astra xhigh`) Round 3 independent audit ([Batches 2–4 & 5.24 study](docs/2026-11-27-external-research-batches2-4-v5.24.md), [sanitized results](tests/benchmark/results/2026-11-27-external-research-batches2-4-v5.24.json)): Round 1 (`6` pairs / `12` sessions) showed baseline leaked 40 repeated receipt copies across `R1`/`R3` (`24 + 16`) while exposing `R6`/`R4` active-window and unresolved-proposal cold demotion on candidate `v1` (withdrawn); Round 2 confirmation (`4` pairs / `14` writer+reader sessions after a zero-model fixture and scorer calibration pass) passed `4/4` writers with `0` receipt copies (vs baseline `3/4` with 16 leaked CI receipt copies in unseen `C3_confirm_fresh_f4_en_webhooks`), resolved the `R6` regression 100%, kept `C4` clean single-owner control flat (`4` vs `4` turns, `eff01 -0.36%`), passed `3/3` fresh readers, and cut reader weighted cost (`eff01`) by **-6.39%** and uncached input by **-12.78%** (payback **`0–1` reads** across total, `0.1×` cached, and `1.0×` uncached weights).
- **Evaluation methodology upgrade (`tests/benchmark/METHOD.md`):** Codified (1) pre-launch no-model calibration of every distinct installed fixture from its actual launch root (managed wiring, resolved entry, installed skills, expected checker exit, plus positive/paraphrase/negative scorer checks) and (2) separate writer and reader cost reporting under disclosed cached-input, uncached-input, and output weights with prefix-cache exposure and reader payback breakeven accounting (`2611.22238`).
- **Batches 2–4 bounded external-research dispositions (`50` top-level `gpt-6.1-terra medium` runs / `52` native session files + deterministic `SSOT_CHECKER` linked-worktree tamper-block verification):** Completed all 14 roadmap rows (`2.1`–`2.6`, `3.1`–`3.5`, `4.1`–`4.3`) with Astra Round 3 audit, held `--include-mentions` pending the roadmap's two-real-miss reopening trigger, and signed bounded deferrals with zero additional protocol bloat or host-hook lock-in.

### Added
- **Opt-in zero-token working-tree reverse-link lookup (`tools/ssot-backlinks.py`, `tests/test-backlinks.py`, wired into CI) and external literature/OSS absorption roadmap ([study](docs/2026-11-27-external-research-absorption-roadmap.md), [prescreen results](tests/benchmark/results/2026-11-27-external-failure-prescreen-v5.23.json)):** Following a 90+ arXiv paper and 17 flagship open-source repository survey, multi-round independent Codex Astra (`gpt-6.2-astra xhigh`) and Codex Terra (`gpt-6.1-terra medium`) critiques, and 12 isolated `gpt-6.1-terra medium` baseline prescreen sessions across 6 failure probes (`A1`/`A2`, `B1`–`B3`, `D1`; 6/6 intended decisions passed), rejected a code-to-doc co-change commit gate and absorbed an opt-in, outside-`skills/` explicit Markdown reverse-link tool (`tools/ssot-backlinks.py`) with `root_fd` + `O_NOFOLLOW` confined opens, zero target I/O, single-pass CommonMark-subset link/heading parsing, terminal control-character escaping, and distinct `0`/`2`/`3` exit codes.

### Fixed
- **`tools/ssot-backlinks.py` inherited confinement, UTF-8 JSON, and Markdown parser hardening (`10/10` tests in `tests/test-backlinks.py`):** Opened leaf sources with `O_NONBLOCK` before `fstat(S_ISREG)` (preventing FIFO hangs) and failed closed when `O_NOFOLLOW`/`O_DIRECTORY` primitives are unavailable; rejected lone UTF-16 surrogates in `--root`/source/target CLI arguments (exit `2` with valid UTF-8 JSON stdout instead of exit `0` invalid UTF-8); stopped literal `<!--` openers inside fenced/blockquoted code blocks from masking post-fence links; gated reference-definition parsing on `ticks_before == 0` so refdef-shaped lines inside multiline code spans closing on the same line are ignored; and applied CommonMark §6.1 block lookahead so unmatched backticks no longer swallow later valid code spans.
- **`ssot-check.py` submodule link verification, CJK UTF-8 / Chinese cold-tier parity, and runtime speedups (`96,636 / 98,304 B`, `189/189` tests in `tests/test-ssot-check.py`):** Distinguished nested Git repositories and registered `.gitmodules` submodules inside `REPO_ROOT` from truly out-of-repo sibling links in Format 4—eliminating false-positive `link leaves the repository` warnings on submodule monorepos while validating file existence and `#heading`/`#L` anchors inside populated submodules, emitting non-blocking `INFO` for unpopulated submodules (including fresh non-recursive clones and `tools/ssot-precommit.sh` snapshot stubs), and keeping nested repos rejected as canonical invariant `Explained in` owners or crawled documents. Added non-blocking UTF-8 byte thresholds (`>24,000 B` for entries, warm docs, and active shards; `>900 B` for register rows; `>16,000 B` / `>500 B`–`700 B` for cold indexes; `>32,000 B` for cold tails; `>64,000 B` for cold retired shards) plus Chinese cold archive/index recognition (`决策历史`, `历史记录`, `历史归档`, `历史`, `归档`, `*索引`, `*-历史`/`*-归档`) and Format-5 `propose split/consolidation` action tagging so CJK-heavy repositories receive accurate token-scale bloat and truncation signals without false positives on healthy docs. Cached `os.path.realpath()`, single-pass per-document `markdown_lines()`, and `PathIndex.matching()` fast-rejects, cutting live checker latency by ~32–50% across multi-hundred-file and multi-thousand-commit repositories while deduplicating bloat/row-limit helpers to stay under the 96 KiB cap.
- **`tools/ssot-precommit.sh` bytecode hygiene:** Invoked `python3 -B` in targeted snapshot, fallback snapshot, and checker execution so importing a repo-local `ssot-check.py` never creates untracked `__pycache__/*.pyc` files inside the consumer repository (which previously dirtied working trees and forced subsequent commits out of direct mode into snapshot mode); verified by `tests/test-precommit-hook.py`.

## [5.23] - 2026-11-26

### Changed
- **Protocol 5.23 — proactive long-term bloat auto-discovery, write-time & Doctor compaction, and zero-read proposal boundaries:** Updated `skills/ssot-preflight/SKILL.md`, `skills/ssot-preflight/references/{context-tiering,memory-layout,memory-model,context-spaces,task-continuation,writing-memory}.md`, `skills/ssot-closeout/SKILL.md`, `skills/ssot-closeout/references/{decision-capture,batch-closeout}.md`, `skills/ssot-doctor/SKILL.md`, `skills/ssot-doctor/references/{structural-review,conversation-catchup}.md`, and `skills/ssot-bootstrap/references/{bootstrap,mining,area-mining,migration}.md`. Formalizes recognizable cold targets (`decisions/**` excluding indexes, concluded `research/`, `archive/**`, `history/**`, `*-history.md`, `*-archive.md`, `invariants/retired.md`, optional `ssot_tier: cold` front matter) and trailing intra-file cold tails (`## History (cold)` / `## Archive (cold)` / `## 历史记录（冷读）` / `## 历史归档（冷读）` or `<!-- ssot:cold -->` for custom titles) strictly at file bottom. Makes separate cold-file offloading (`decisions/` or `*-history.md`) the default for Format-4 warm docs and multi-file spaces while reserving trailing cold tails for fixed single-file layouts—including inside `ssot-closeout/SKILL.md`'s single-owner fast path, solving 5.22's `R2_U3` Format-5 chronological log boundary without creating unauthorized files. Expands touched-file write-time compaction beyond supersession to globally delete single-task verification/test-run receipts rather than archiving them, clean resolved ephemera (`Open questions`, `Known gaps`, shipped `"Planned"` labels, fixed `gotchas.md` traps, met-condition workarounds, completed `- [x]` entry checkboxes, closed task/handoff links), trim bloated touched invariant `Source` cells (keeping confirmed `ID`/`Kind`/`Rule`/`Status` exact), move newly retired rows directly into existing cold retired shards, and collapse bloated cold-index cells into 1-line locators. Wires `ssot-check.py` `compaction candidates` into closeout and Doctor with a strict zero-read guard: untouched files, first-time layout splits, Format-5 multi-file splits, external canonical owners, and confirmed-`Rule` rewordings are relayed directly from the checker summary line as one concrete 1-line proposal without opening untouched files or extra references. Aligns day-1 bootstrap/mining/migration rules (direct `~50+`-row sharding, routing recovered superseded history straight to cold, stripping template comments) and extends `.ssot-work/` cleanup to Doctor catch-up and area-mining completion. Keeps `ssot_format: 4`/`5` backward compatible with `+0 B` always-loaded catalogs and managed instruction blocks.
- **Layered structure, writing-format discipline, and bilingual template upgrades (`en/` and `zh/`):** Reordered `## Open questions` above `## Invariants` in `memory-layout.md` and `skills/ssot-bootstrap/assets/templates/{en,zh}/{ssot-readme,context-readme}.md` so blocking unknowns stay above head-read truncation; complemented one-paragraph-per-line in `writing-memory.md` with short-paragraph (~2–4 sentences / ~400–600 chars) and atomic-bullet discipline to avoid >1,000-char walls; defined per-column invariant register cell contracts in `memory-model.md` (resolving the `area-mining.md:30` contradiction) and active mega-shard sub-splitting; specified lookup-only 1-line cold indexes (`ID/Date | Topic | Status | Link`, no summary/quote columns) and standardized `### Temporary workarounds` / `**Workaround (remove when <condition>).**`; closed Format-5 `context-readme.md` parity drift with active-vs-cold route examples, concise-row rules, sharding, and `invariants/retired.md`; and updated 18 bilingual templates (`ssot-readme`, `context-readme`, `architecture`, `product`, `process`, `gotchas`, `decision` with `supersedes NNNN` + optional bottom `## Source excerpt`, `research` with `Status:`, `bootstrap-progress`) while keeping `adapter-thin.md`, `context-adapter.md`, and `glossary.md` untouched (`+0 B`).
- **Evidence across 22 frozen counterbalanced Codex pairs (76 isolated `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-26-auto-compaction-layering-v5.23.md), [sanitized results](tests/benchmark/results/2026-11-26-auto-compaction-layering-v5.23.json)):** Round 1 (11 pairs / 38 sessions) confirmed 100% safety/control compliance while surfacing 4 friction mechanisms (`T1` F4 cold-tail shortcut and retained receipts, `T2` F5 single-owner fast-path bypass, `T3` `decision-capture.md` parity, `S3` `+65k` untouched-candidate over-reading), informing Candidate v2. In Round 2 confirmation (11 pairs / 38 sessions, 4/4 zero-model discovery probes at `+0 B`, 100% quality and safety pass), Candidate v2 cut routine-reader native input by **15.78%**, tool output bytes by **50.20%**, and API turns by **11.76%**; cut cold-recall native input by **12.47%** and tool output bytes by **66.00%**; and cut aggregate uncached input by **11.73%** and tool output bytes by **12.64%** at **0.0%** extra turns (`+3.03%` total cached+uncached input from one-time write-phase compaction). Key per-case outcomes: `T1` shrunk the warm doc **-93.2%** (`20,226 -> 1,366 B`) with 100% receipt deletion; `T2` solved 5.22's `R2_U3` single-file Format-5 log (**-93.2%** active top at `1,575 B`, lossless trailing `## 历史记录（冷读）`, 0 unauthorized files); `T4` shrunk a bloated cold index **-73.4%** and removed 5/5 closed tasks; `T5` Doctor sharded and split with 0 cold-archive false positives; `T6` real-scale layered format cut routine-reader input **-22.0%** (`-83.6%` tool bytes) and cold-recall input **-24.5%** (`-89.4%` tool bytes); and `S1`–`S5` passed 100% safety and zero-regression checks.
- **Experiment-backed post-5.23 CI budgets (`CONTRIBUTING.md` and `tests/test-bundle-shape.sh`):** Always-loaded prompt surfaces, entrypoints, templates, and executable script ceilings stay unchanged: always-loaded core-4 catalog `508 / 600 B` (`+0 B`), full-6 catalog `677 / 768 B` (`+0 B`), managed blocks `1,415 / 1,339 / 1,123 / 1,063 / 1,600 B` (`+0 B`), `SKILL.md` entrypoints `3,522 / 3,600 words`, templates `en 15,300 / zh 14,979 / 16,384 B`, `ssot-check.py` `96,534 / 98,304 B`, and bundle scripts `126,646 / 131,072 B`. Backed by the 76-session paired study, the four on-demand protocol/asset ceilings were calibrated transparently: hot-path runtime `9,808 / 10,200 words` (was `9,200`), conditional/cold runtime `11,210 / 11,600 words` (was `10,400`), runtime assets `181,793 / 188,416 B` (`184 KiB`, was `160 KiB`), and `skills/` total `308,439 / 319,488 B` (`312 KiB`, was `288 KiB`).

### Added
- **`ssot-check.py` mechanical bloat auto-discovery engine (`96,534 / 98,304 B`, `187/187` tests in `tests/test-ssot-check.py`, AST whitelist preserved in `tests/test-precommit-hook.py`):** Added strictly structural, zero-prose-regex discovery (emitting 0 extra lines on clean repos) for early warm chronological pileup (`8k–16k` chars with `>=5` dated headings), multi-concern mega-docs (`>16k` chars across `>=6` level-2 sections), entry dated pileup and oversized non-core sections (`>4,000` chars, with `largest section` reporting), cold-index bloat (`>8,000` chars or verbose `>250`/`>350`-char rows), completed `- [x]` checkbox accumulation outside fences and cold tails, inverted intra-file cold boundaries, and a single rolled-up `INFO  .  compaction candidates (N): ...` summary line before the verdict with explicit external-owner tags and format-aware sharding targets.

### Fixed
- **`ssot-check.py` cold-tier false positives and parser precision:** Exempted cold archives (`decisions/`, concluded `research/`, `archive/`, `history/`, `*-history.md`, `*-archive.md`, `ssot_tier: cold`), cold retired shards (strictly when holding 0 active `confirmed`/`candidate` rows; warning when an active rule sits in a declared cold shard), and intra-file cold tails (`## History (cold)` / `## Archive (cold)` / `## 历史记录（冷读）` / `## 历史归档（冷读）` / `<!-- ssot:cold -->`) from warm reading-budget, dated-heading, and removed-path warnings while keeping link, anchor, duplicate-ID, and `check_confirmed` protections active across full files; honored `ssot_tier: warm|hot|active` opt-outs and active `- Status: active` research files; fixed the Format-5 hardcoded `SSOT/invariants/` shard hint path, Chinese core entry headings (`## 文件地图`, `## 权威文档与任务路由`), HTML-comment stripping in warm character counts, and top-level HTML comment token parsing for `<!-- ssot:cold -->` / `<!-- /ssot:cold -->`.

## [5.22] - 2026-11-26

### Changed
- **Protocol 5.22 — write-time semantic consolidation, cold-history offloading, concise register rows, and routine cold-skip guidance (`T1b`):** Updated `skills/ssot-closeout/references/decision-capture.md` (lines 6–7), `skills/ssot-closeout/references/batch-closeout.md` (lines 5–6), `skills/ssot-preflight/references/context-tiering.md` (lines 19 and 27), `skills/ssot-preflight/references/memory-model.md` (lines 86 and 92), `skills/ssot-preflight/SKILL.md` (lines 31 and 34), `skills/ssot-preflight/references/context-spaces.md` (lines 31 and 37), and bilingual bootstrap templates (`skills/ssot-bootstrap/assets/templates/{en,zh}/{ssot-readme,context-readme}.md`). Replaces `context-tiering.md` line 27's inline-preservation phrasing ("here") with write-time semantic consolidation: when a decision supersedes earlier guidance or a topic already has prior revisions or rejected trials inline, rewrite the warm topic owner to state only consolidated current governing behavior, active exceptions, and a one-line cold link while moving superseded wording, rejected-trial details, and lengthy verbatim quotes to a cold history owner (`decisions/`, a linked topic history file, or a marked cold section)—never lossy summarization that drops active exceptions and never demotion by age. Clarifies concise single-line register rows, optional cold retired shards (`invariants/retired.md`), one-line cold-index locators, avoiding unbounded chronological startup decision logs, and routine preflight skipping of cold history and cold retired shards unless tracing reasons, rejected options, or conflicts. Keeps `ssot_format: 4`/`5` backward compatible with zero catalog or managed-block byte growth and zero CI budget raises.
- **Evidence across 14 frozen counterbalanced Codex pairs (52 `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-26-semantic-tiering-v5.22.md), [sanitized results](tests/benchmark/results/2026-11-26-semantic-tiering-v5.22.json)):** After a read-only structural audit across 5 active consumer spaces and an initial 8-pair (28-session) `T1` diagnostic round that verified 100% safety counterexamples while exposing explicit-prompt and small-fixture confounds, the unprompted real-scale Round 2 matrix (6 pairs, 24 sessions, 100% quality and safety pass on both arms) reduced aggregate native input by 4.27% (1,429,962 to 1,368,884), tool output bytes by 10.82% (462,629 to 412,579 B), writer-phase input by 18.76% (480,654 to 390,506; turns 21 to 17), and routine-reader input by 6.86% (462,769 to 431,016; tool output -12.97%). On the two unprompted cross-language/cross-domain supersession pairs (`R2_U1` zh and `R2_U2` en), baseline 5.21 grew both warm owners (+9.4% and +9.8%, stacking v3 inline on top of old logs and rejected trials), whereas 5.22 (`T1b`) consolidated both automatically (-81.0%, 10,379 to 1,970 B; -78.0%, 8,645 to 1,903 B) with 100% lossless provenance in `SSOT/decisions/`, cutting fresh routine-reader input by 17.5% (195,782 to 161,587; tool output -33.1%) with zero cold-archive reads and 100% cold-recall accuracy; all safety and control counterexamples passed across both rounds (old 2024 confirmed invariant protected, retired-rule cold recall intact, compact small-repo capture created zero spurious cold files, unrelated typo made zero SSOT reads).
- **Post-5.22 bundle budgets (zero ceiling raises):** `SKILL.md` entrypoints 3,228 / 3,600 words; hot-path runtime protocol 8,924 / 9,200 words; conditional/cold runtime branches 10,359 / 10,400 words; always-loaded core-4 catalog 508 / 600 B (full-6 677 / 768 B); managed blocks 1,415 / 1,339 / 1,123 / 1,063 / 1,600 B; templates `en` 12,940 / `zh` 12,599 / 16,384 B; `ssot-check.py` 75,625 / 98,304 B; bundle scripts 105,737 / 131,072 B; runtime assets 162,319 / 163,840 B; `skills/` total 268,056 / 294,912 B.

### Added
- **`ssot-check.py` non-blocking mechanical layering signals:** Enriched reading-budget findings for oversized non-entry documents (>16,000 chars) containing >=5 `YYYY-MM-DD` dated headings to suggest consolidating current behavior and moving superseded history to a cold archive, and added a non-blocking `INFO` hint when >=3 `retired` invariant rows accumulate inline in an active register table (suppressed on cold retired/archive/history shards or all-retired shards), with full cross-shard `invariants/retired.md` confirmed-tamper and duplicate-ID regression coverage in `tests/test-ssot-check.py`.

## [5.21] - 2026-11-25

### Changed
- **Protocol 5.21 — read-only preflight direct exit (E2) and cross-format `task-continuation.md` extraction, batch protection ordering, and hot-path dedup (E3):** Updated `skills/ssot-preflight/SKILL.md` (lines 43 and 51) to skip section 3 impact analysis during read-only review/investigation (still noting observed violations), remove the redundant `## Where to go next` table, and finish pure read-only review/investigation with no edits, handoff, lasting finding, or wrong/missing SSOT statement directly without loading `$ssot-closeout` (-2 entrypoint/hot-path words, +79 B runtime assets). Extracted the 237-word cross-format task continuation contract into `skills/ssot-preflight/references/task-continuation.md` (leaving an anchor-preserving pointer in `memory-layout.md` and updating links across `ssot-preflight/SKILL.md`, `ssot-closeout/SKILL.md`, and `context-spaces.md`), moved the human-decision protection gate ahead of writes in `skills/ssot-closeout/references/batch-closeout.md` Step 2 (removing the duplicate post-write Step 4 gate), trimmed verified intra-file duplication across `ssot-preflight/SKILL.md`, `ssot-doctor/SKILL.md`, and `decision-capture.md`, and linked `memory-model.md#5-invariants` from `ssot-doctor/SKILL.md` line 21 (-24 entrypoint words, -96 hot-path words, -651 B runtime assets; combined E2+E3 delta -26 entrypoint words, -98 hot-path words, -572 B runtime assets). Keeps `ssot_format: 4`/`5` backward compatible with zero catalog or managed-block byte growth and zero budget ceiling raises. Across 24 frozen counterbalanced Codex pairs (48 `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-25-elevation-protocol-v5.21.md), [lane A results](tests/benchmark/results/2026-11-25-elevation-trials-a.json), [lane B results](tests/benchmark/results/2026-11-25-elevation-trials-b.json)): **E2** passed 8/8 pairs with 0/4 false skips on closeout counterexamples (`C1–C4`), dropped redundant read-only `ssot-closeout/SKILL.md` reads from 2/4 to 0/4 (including forced multi-owner preflight confirmation pairs), and cut native input by 2.71% / uncached input by 19.15% on the 6 pre-declared pairs (-4.03% input / -33.21% uncached across all 4 read-only pairs; -0.39% input / -19.11% uncached / -4.76% tool calls across all 8 pairs); **E3** passed 4/4 semantic quality and safety pairs (including confirmed-invariant conflict `E3_C1`), deterministically dropped Format-4/5 pause-resume reads of `memory-layout.md` from 3/3 to 0/3 while loading `task-continuation.md` 3/3, with +1.55% aggregate native input (+7,731 tokens / +1 turn across 4 pairs after reverse-order repeat `E3_A2_r2` flipped +31.62% to -17.13% inside baseline's own 120k–171k swing, disclosed transparently). Two companion candidates were falsified and withdrawn with negative receipts preserved: Format-5 closeout shortcuts (**E1**, 4 pairs: `context-spaces.md` dropped only 1/3, input +6.73%, uncached +34.46%, +1 turn; 5.16 batching already absorbed the hop) and conditional `memory-model.md` loading (**E4**, 8 pairs: 8/8 safety pass, but input rose +5.38%, uncached +5.87%, turns +7.14%, tools +31.25% from late serial `"planned"`/`conflict` hops and skipped §2 rules).
- **Templates, bootstrap/mining guidance, and `memory-model.md` shard guard:** Replaced `.ssot-work/` Markdown links with backticked paths in `skills/ssot-bootstrap/references/bootstrap.md` and `skills/ssot-bootstrap/assets/templates/{en,zh}/bootstrap-progress.md` (wrapping instructional prompts in HTML comments and cleaning untranslated English tokens in `zh/{bootstrap-progress,context-readme}.md`), aligned `candidate` invariant wording with `memory-model.md` line 91 across `{en,zh}/{ssot-readme,context-readme}.md`, added Format-4 topic-sharding template guidance and an explicit no-shard-table warning in `skills/ssot-preflight/references/memory-model.md` line 88, and updated `skills/ssot-bootstrap/references/mining.md` to keep register rows to 1–2 sentences and remove `.ssot-work/` (especially `convs/`) once `BOOTSTRAP.md` completes.
- **Rulers, CI billing guards, and documentation reconciliation:** Upgraded `tests/test-bundle-shape.sh` to run realistic Format-4/5 template smoke checks asserting `0 error(s), 0 warning(s)`, enforce CommonMark §4.5 fence closing (`~~~`, indented fences, and line-start inline code spans), check cross-file sync (`CHANGELOG.md` `## [<VERSION>]`, `install.sh` `BLOCK_INSTRUCTION_FILES` matching `ssot-check.py` `INSTRUCTION_FILES`, `README.md`/`README.zh.md` heading & non-local-link parity, and `en`/`zh` template frontmatter-key & `$ssot-*` token parity), and move opt-in legacy compatibility shims (`ssot-audit/SKILL.md`, `ssot-skill/SKILL.md`) from `HOT_RUNTIME_FILES` to `COLD_RUNTIME_FILES` while adding `task-continuation.md` to `HOT_RUNTIME_FILES`. Added a parameterized `CI=1` billing-safety guard in `tests/benchmark/test_benchmark.py` discovering all 12 `--run-models` runners under `tests/` and verifying refusal with zero external tool launches. Reconciled `INSTALL.md`, `docs/2026-11-24-install-maintenance.md`, `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `DESIGN.md`, `README.md`, `README.zh.md`, `tests/benchmark/README.md`, and `docs/2026-11-20-context-evolution-route.md` (covering both 5.20 and 5.21 verdicts, removing front-page release accretion, and resolving the Stage-5 Hook vs 5.20 P3 label collision).
- **Post-5.21 bundle budgets (zero ceiling raises):** `SKILL.md` entrypoints 3,206 / 3,600 words; hot-path runtime protocol (core-4 `SKILL.md` + daily references) 8,751 / 9,200 words; conditional/cold runtime branches (incl. legacy shims) 10,232 / 10,400 words; always-loaded core-4 catalog 508 / 600 B (full-6 677 / 768 B); managed blocks 1,415 / 1,339 / 1,123 / 1,063 / 1,600 B; templates `en` 12,722 / `zh` 12,355 / 16,384 B; `ssot-check.py` 74,238 / 98,304 B; bundle scripts 104,350 / 131,072 B; runtime assets 159,748 / 163,840 B; `skills/` total 264,098 / 294,912 B.

### Added
- **DeepSeek Harness (`dsh`) support and worktree-safe `link-local.py` flags:** Registered `dsh` (`.dsh/skills`, `$DSH_HOME/skills`, `~/.dsh/skills`) in `install.sh` and `tools/ssot-precommit.sh` (documented in `INSTALL.md`, `README.md`, and `README.zh.md`), and added `--absolute` (worktree-safe absolute symlinks, upgrading existing relative links) and `--allow-tracked` (explicit opt-in over Git-tracked skill directories) to `tools/link-local.py`.

### Fixed
- **`ssot-check.py` and `context-source.py` integrity and worktree diagnostics:** Seeded `checked_documents()` in `ssot-check.py` with validated shard files in non-`--owners` mode so external owners linked only from 5.17 shards are scanned 1-hop while `--owners` stays strictly restricted; added multi-section shard register protection across all invariants sections; reported worktree-aware `ERROR broken link to gitignored path` for missing ignored targets and clarified `WARN` for existing ignored targets; demoted external-owner `reading-budget` findings from `WARN` to `INFO` while adding non-blocking `INFO` signals for total entry size (>16,000 chars), oversized shards (>16,000 chars or >50 rows), long register rows (>500 chars), and `reviewed_through` lag (>=100 commits, suppressed under `--since`); fixed English Format-5 language detection with CJK `ENTRY` paths; and tightened `#L` line-anchor validation to reject `#L0`, reversed ranges, and past-EOF bounds. Fixed `context-source.py` to ignore `"replaces": null` and reject non-null `replaces` on `upsert` (exit 2), record `unavailable` on non-missing read errors across all bound owners (blocking `no-update` and `complete`), and prevent state mutation on withdrawn sources or read-only `inspect --history` (covered by expanded `tests/test-ssot-check.py` and `tests/test-context-source.py`).
- **`install.sh`, `tools/ssot-precommit.sh`, and `tools/link-local.py` hardening:** Fixed `install.sh` to isolate local-template lookup from cross-repo `$PWD`, canonicalize `dedup_targets()` paths and emit skip warnings for empty-base agents (`promptscript` at global scope), make `--uninstall` transactional with `.ssot-transaction` rollback and SIGKILL recovery, fix `select_agents()` empty-search navigation and `set -e` return-1 bugs, strip Format-5 `ENTRY` before `detect_block_lang()` keyword matching, honor `CLAUDE_CONFIG_DIR`/`DSH_HOME` in `autodetect_agent()`, and highlight `.cursor/rules/ssot.mdc` ahead of `.cursorrules`. Hardened `tools/ssot-precommit.sh` to preserve `.git/shallow` on shallow clones, isolate `160000` submodule gitlinks in both targeted and fallback snapshots, support split `GIT_DIR`/`GIT_WORK_TREE` repositories, align staged triggers with `.mdc`/`.cursorrules`/`.windsurfrules`/`SSOT_TARGET="."`, and expand `find_checker()` discovery (`github-copilot`, `opencode`, `amp`, `antigravity-cli`, `dsh`). Hardened `tools/link-local.py` to acquire `install.sh`-compatible `.ssot-skill-lock` locks during `apply()`, continue restoring remaining touched slots on rollback errors, and refuse to overwrite Git-tracked skill directories unless `--allow-tracked` is supplied (covered by expanded `tests/test-installer-e2e.sh`, `tests/test-installer-recovery.py`, `tests/test-precommit-hook.py`, and `tests/test-local-links.py`).

## [5.20] - 2026-11-25

### Changed
- **Protocol 5.20 — batch-closeout fast-close, conditional `memory-layout.md`, and same-step readback (P3):** Updated `skills/ssot-closeout/SKILL.md` (line 28) and `skills/ssot-closeout/references/batch-closeout.md` (lines 3, 5, and 8) to inline the restricted-first `ssot-check.py` invocation and claim-check reuse when no further SSOT edits remain at batch end, make `memory-layout.md` conditional on creating or splitting files, writing decision/research/workaround records, or reorganizing content, and extend 5.16's same-step post-write on-disk readback to batch reconciliation. Keeps `ssot_format: 4`/`5` backward compatible with zero catalog or managed-block byte growth (+48 entrypoint words, +103 hot-path words, zero LLM budget raises). Across 6 clean counterbalanced Codex pairs (12 `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-25-closeout-delegation-concurrency-v5.20.md), [sanitized results](tests/benchmark/results/2026-11-25-closeout-delegation-concurrency-trials.json)), all 6/6 passed quality and safety checks (including `0 B` kernel `inotify` opens on the restricted `--owners` counterexample and 1/1 preserved `memory-layout.md` load on a new decision record), cutting aggregate native input by 16.99% (815,554 to 676,955, lower on 6/6), uncached input by 13.55%, output by 18.49%, and API turns by 13.16% (38 to 33), while dropping redundant `batch-closeout.md` reads to 0/3 (including the retained racy-git observation pair) and in-place `memory-layout.md` reads to 0/3; across all 7 pairs including the retained racy-git observation pair, native input fell 11.08% (888,427 to 790,009) and turns fell 7.14% (42 to 39). Two companion candidates tested in the same study were falsified and dropped with their negative evidence preserved: parent-side subagent delegation briefs (P4, 6 pairs / 22 turns; child `proto=[]` remained 0/4 and one coding delegation regressed quality to 3/4) and optimistic 3-way compare-before-write (P5, 4 pairs / 8 turns; baseline 5.19 already passed 2/2 interleaved concurrency collisions while P5 raised non-concurrent control input by +24.33% and added +2 turns).
- **Format-5 templates, space closeout, and sharding/drift feedback loops (P1 & P2):** Updated `skills/ssot-bootstrap/assets/templates/{en,zh}/context-readme.md` to replace bare `[...]` instructional blocks with HTML comments and `<...>` placeholders, show the required 6-column invariants header (`ID | Kind | Rule | Explained in | Status | Source` / `ID | 类型 | 规则 | 解释位置 | 状态 | 来源`), specify English-only `Status` values (`confirmed`/`candidate`/`retired`), note optional topic shards, and align the Chinese open-questions heading (`## 待决问题`); aligned `context-adapter.md` (both `ENTRY` placeholders), `bootstrap-progress.md` (`Entry:`/`Scope:` fields and non-Git commit note), and `decision.md` (removed stray metadata blank line) in strict `en`/`zh` parity with zero managed-block byte change. Updated `skills/ssot-preflight/references/context-spaces.md` to link `writing-memory.md` (including one-paragraph-per-line and `#checking-behavior-claims`) and add Format-5 topic-shard placement and same-step post-write readback; linked [optional topic shards](skills/ssot-preflight/references/memory-model.md#5-invariants) in `skills/ssot-preflight/references/context-tiering.md` for ~50+ row entries; and updated `skills/ssot-doctor/SKILL.md` to surface non-blocking `INFO` hints (drifted managed blocks and 50+ row topic-sharding hints) without editing instruction files unasked (+26 entrypoint/hot-path words, +107 conditional/cold words).
- **Rulers, decoupled script budgets, trial-runner guards, and documentation reconciliation (R1–R6):** Hardened `tests/test-bundle-shape.sh` to enforce installed-bundle `skills/` link boundaries (rejecting links escaping `skills/`, absolute POSIX paths, unflattened `templates/{en,zh}/` links, and core-4→legacy-shim links), remove the `CHANGELOG.md` hygiene exemption and enforce case-insensitive origin-name checks, strictly parse YAML frontmatter (including folded/literal multiline scalars) and `agents/openai.yaml` keys, catch duplicate `class` and top-level `def test_*` names, verify `en`/`zh` template structural parity (headings, table columns, managed `ENTRY` count), and run fast materialized Format-4/5 `ssot-check.py` and flattened core-4 bundle link smoke checks (with negative probes). Decoupled the non-LLM-read executable script ceilings in `tests/test-bundle-shape.sh` and `CONTRIBUTING.md` (`ssot-check.py` from 64 KiB to 96 KiB, all bundle scripts from 96 KiB to 128 KiB, and the disjoint `skills/` total from 256 KiB to 288 KiB = 160 KiB runtime assets + 128 KiB scripts) to eliminate the 13-byte checker cliff after sharding, drift-hint, and parser hardening while preserving v3's anti-400KB-linter boundary and leaving every LLM-facing ceiling unchanged (per [CONTRIBUTING.md](CONTRIBUTING.md#protocol-budgets)). Added `--run-models` opt-in and `CI` env refusal to `tests/run-performance-trials.py` and `tests/run-memory-trials.py` (sanitizing historical local strings and defaulting to `gpt-6.1-terra` / `medium`, covered by `tests/benchmark/test_benchmark.py`). Reconciled `CONTRIBUTING.md` (owner mapping, budget table, and subtracted duplicate chronological budget logs), `SECURITY.md` (covering `context-source.py`, `tools/link-local.py`, `tools/ssot-precommit.sh`, `install.sh --sync-block`, symlink traversal, and third-party mirror integrity), `AGENTS.md` (naming both format-4 and format-5 adapter templates), `tests/context/README.md` (full 99-test `unittest discover` command), `tests/benchmark/README.md` (consolidating chronological study summaries into a compact index table below `## Prepare and run`), `README.md`, and `README.zh.md`; removed dead nonexistent tag compare links at the bottom of `CHANGELOG.md`.

### Fixed
- **Pre-commit guard hardening and targeted snapshot performance (T1 & T6):** Hardened `tools/ssot-precommit.sh` to force snapshot mode when untracked non-ignored files exist (closing Format-4 untracked external-owner bypasses), canonicalize `SSOT_DIR` relative to the repository root (normalizing Format-4 `SSOT/README.md` to its directory while failing loudly on out-of-repo paths), match `.md`/`.mdc` case-insensitively, and materialize an AST-guarded targeted snapshot (statically verifying the checker before importing its link helpers, falling back cleanly on `BaseException` or custom/sentinel checkers via `git checkout-index -a`, and marking unmaterialized entries `--skip-worktree`), cutting 5,000-file snapshot latency from 601.8 ms to 137.6 ms median (4.4× faster; covered by expanded `tests/test-precommit-hook.py`).
- **`ssot-check.py` parser, symlink, and drift-hint hardening (T2 & T3):** Fixed CommonMark §4.5 backtick-fence parsing (forbidding backticks in backtick-fence info strings so line-start inline code spans no longer swallow subsequent links), hardened `## Invariants` bullet and shard helper-table parsing so `|` characters in shard link bullets and non-invariants helper tables no longer trigger false cascades while preserving malformed-table errors, resolved symlinked repository roots consistently in removed-path checks, checked un-dereferenced in-repo file and directory symlink paths against `git check-ignore`, expanded managed-block drift scanning to all 8 documented instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules/ssot.mdc`, `.cursorrules`, `.windsurf/rules/ssot.md`, `.windsurfrules`, `.github/copilot-instructions.md`), and emitted a non-blocking `INFO` hint when a flattened single-language install inspects a block in the other language (covered by expanded `tests/test-ssot-check.py`).
- **`install.sh`, `tools/link-local.py`, and `INSTALL.md` hardening (T3, T4, T5):** Updated `install.sh --check-block` / `--sync-block` to honor `--agent`/`--scope`, infer repo roots for nested Cursor/Windsurf/Copilot files, apply file-to-agent affinity before generic fallback, warn on version skew across installed copies, and refuse to silently downgrade a block matching a newer installed copy; ran read-only project block-drift checks on `--upgrade` even when all project installs are symlinked; checked all SSOT skill slots in `scan_upgrade_targets()` to preserve partial symlinks; allowed explicit copy reinstalls to replace dangling SSOT skill symlinks while continuing to reject regular files and arbitrary dangling links; guarded `SCRIPT_FILE` for piped `curl | bash` stdin runs; failed fast on missing explicit `SOURCE_DIR`; returned a clean failure when `--uninstall --agent <key>` finds nothing installed; and prioritized active session env markers ahead of persistent config directories in `autodetect_agent()`. Hardened `tools/link-local.py` to refuse `plan`/`apply` when `.ssot-skill-lock` or an active `.ssot-transaction` exists, and aligned `INSTALL.md` with multi-agent block sync and a third-party `gh-proxy.com` mirror integrity note (covered by expanded `tests/test-installer-e2e.sh` and `tests/test-local-links.py`).

## [5.19] - 2026-11-25

### Changed
- **Protocol 5.19 — inline restricted-first structural check in immediate decision capture (F4):** Updated `skills/ssot-closeout/references/decision-capture.md` line 8 so immediate decision capture gives the `ssot-check.py` invocation directly (routing restricted or uncertain reads to `source-retention.md#selected-mechanical-checks` first, otherwise running `python3 <ssot-doctor skill directory>/assets/scripts/ssot-check.py SSOT --since HEAD` for format 4 or `ENTRY` for format 5). This keeps `ssot_format: 4`/`5` backward compatible with zero entrypoint, catalog, or adapter byte growth and zero budget raises (+15 hot-path words). Across 6 counterbalanced Codex pairs (12 `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-25-bounded-shard-and-capture-v5.19.md), [sanitized results](tests/benchmark/results/bounded-shard-and-capture-5.19.json)), redundant loads of `batch-closeout.md` during format-4 discussion-only capture dropped from 3/3 to 0/3 while `ssot-check.py` ran 6/6 (including restricted-source `--owners` checks with zero unauthorized opens), cutting aggregate native input by 5.71% (683,152 to 644,158; -10.70% on format-4 capture). A companion candidate (F3: adding sharded-register hints to the `SKILL.md` bounded-lookup/edit fast paths) was tested across 4 independent pairs (8 sessions), where baseline 5.18 already opened the matching topic shards 3/3 and passed 4/4 while F3 regressed to 3/4 on a protected prose conflict; F3 was withdrawn with the negative evidence preserved in the same study.
- **Protocol reference & cross-link alignment (F1/F2/F5):** Aligned format-5/sharded-register references and repaired cross-links across `memory-model.md`, `protection-departure.md` (outside the frozen v3.14 quoted criterion), `context-spaces.md`, `batch-closeout.md`, `decision-capture.md` (direct `memory-layout.md#preserving-content-when-reorganizing` link), `bootstrap.md`, and `migration.md` with zero default-behavior or entrypoint changes.
- **Rulers, CI, and documentation reconciliation:** Upgraded `tests/test-bundle-shape.sh` to validate all relative file links and heading `#anchors` across `skills/`, top-level docs, `docs/`, and `tests/` in one Python pass reusing `ssot-check.py` (with `$PROBE_DIR` negative probes), enforce tracked `*.json` local-path/consumer-name hygiene while permitting 40-hex commit IDs, check unique `test_*` method names across all tracked `tests/**/*.py` files via AST, and align the `skills/` total ceiling (`256 KiB`) with the sum of its disjoint `160 KiB` runtime-assets and `96 KiB` bundle-scripts ceilings. Synced `.github/workflows/ci.yml`, `CONTRIBUTING.md`, `AGENTS.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `INSTALL.md`, `README.md`, `README.zh.md`, `tests/benchmark/README.md`, and `docs/2026-11-20-context-evolution-route.md` (running `unittest discover -s tests/context -p 'test_*.py'`, compiling all tracked non-research `.py` files including `tools/`, clarifying `curl | bash` / local-checkout `--check-block` usage, and placing the stage/decision summary at the top of the route review).

### Fixed
- **Pre-commit guard and local-link tooling hardening:** Hardened `tools/ssot-precommit.sh` with portable symlink resolution before `cd`, full global/env skill-directory discovery, worktree-safe staged-index snapshots (blocking partial-stage bypasses and whole-SSOT deletions while keeping the non-SSOT fast path), trailing-slash/`./` `SSOT_TARGET` normalization, and `STRICT`-aware missing-`python3` handling; hardened `tools/link-local.py` to repoint dangling SSOT skill symlinks while rejecting unrelated dangling links (covered by expanded `tests/test-precommit-hook.py` and `tests/test-local-links.py`).
- **`ssot-check.py` hardening:** Fixed Format-5 entries inside symlinked non-Git directories while still rejecting escaping symlinks, suppressed gitignored-link warnings when a Format-5 entry itself lives under a gitignored path, excluded bold invariant IDs (such as `**INV-01**`) from the 8,000-char prose reading-budget warning, ignored backticked reference links in `Explained in`, and deduplicated internal helpers to remain within the 64 KiB cap (covered by expanded `tests/test-ssot-check.py`).
- **`install.sh` hardening:** Protected symlinked skill installs during `--upgrade` (warning with recovery guidance while preserving parent-directory symlink upgrades), added CRLF and Format-5 entry-path parity to `--check-block` / `--sync-block`, extended offline local-template lookup across all registered project and global agent bases, scoped `--uninstall --agent all` to actual installed slots in scope, tightened `zed` and `gemini-cli` detection, and removed dead `REPO_URL` (covered by expanded `tests/test-installer-e2e.sh`).
- **Trial JSON path hygiene:** Redacted 51 leaked local machine `$HOME` path prefixes across four historical trial JSON result files (`deepening-2026-11-12.json`, `open-judgment-2026-11-14.json`, `context-tiering-5.4-2026-11-16.json`, `continuity-deepening-2026-11-12.json`) while keeping all metrics, hashes, and JSON structure intact.

## [5.18] - 2026-11-24

### Changed
- Narrowed the `ssot-closeout` structural-checker gate (`skills/ssot-closeout/SKILL.md` and `skills/ssot-closeout/references/batch-closeout.md`) by removing the false-positive `added` trigger for files outside `SSOT/` and its routed owners—purely adding external source/test files can never break existing links, remove mentioned paths, or alter confirmed invariants—while keeping checker execution for any `SSOT/`/routed-owner edit or external file move, rename, deletion, or linked-heading change. Also updated `skills/ssot-closeout/references/decision-capture.md` so immediate decision capture routes topic-specific confirmed rules into matching `SSOT/invariants/<topic>.md` shards (with shard-relative `Explained in` links) instead of bloating `SSOT/README.md` (+19 hot-path runtime words, +0 adapter/catalog bytes, zero budget ceiling raises).
- Across 6 frozen counterbalanced Codex pairs (12 `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-24-closeout-sharding-v5.18.md), [sanitized results](tests/benchmark/results/closeout-sharding-5.18.json)), all 12/12 runs passed quality and safety checks: on the 3 pure external file-addition pairs, unnecessary `ssot-check.py` executions dropped from 3/3 to 0/3 while aggregate native input fell 12.26% (437,703 to 384,054, lower on 3/3) and API turns fell 9.52% (21 to 19); on the 2 sharded immediate-capture pairs, 2/2 placed the new rule cleanly in `SSOT/invariants/webhooks.md` (input -2.85%); and on the deleted-file counterexample, the candidate still ran `ssot-check.py` and reconciled `SSOT/architecture.md` cleanly (input -10.32%, turns 8 to 7; overall 6-pair input -9.27%, turns -7.50%).
- Fresh installations (`install.sh` / `--quickstart`) now install only the four core lifecycle skills (`ssot-preflight`, `ssot-bootstrap`, `ssot-closeout`, `ssot-doctor`), omitting the zero-use legacy compatibility shims (`ssot-audit`, `ssot-skill`) to save 239 always-loaded bytes per turn in Codex `debug prompt-input` (69,831 to 69,592 bytes) and cut two redundant skill entries. Existing installations automatically keep and update installed shims on `--upgrade`, `--with-legacy-shims` (`SSOT_LEGACY_SHIMS=1`) opts in on fresh installs, `--ref v2-final` includes all six slots, `tools/link-local.py` matches existing slots cleanly, and `--uninstall` continues removing all six slots.
- Decoupled the runtime protocol word budget in `tests/test-bundle-shape.sh` and `CONTRIBUTING.md` into hot-path protocol (`SKILL.md` + daily references, capped at 9,200 words) and conditional/cold branches (setup, migration, format-5 spaces, source integration, and review references, capped at 10,400 words) with an exhaustive file-partition check and a 600-byte core-4 always-loaded catalog cap, keeping the 160 KiB runtime-assets cap unchanged while preventing low-frequency manuals from squeezing daily protocol headroom.

### Added
- Added an opt-in, host-agnostic zero-token Git pre-commit guard (`tools/ssot-precommit.sh`, verified by `tests/test-precommit-hook.py` in CI) outside `skills/` (zero protocol words, zero catalog bytes). It fast-path skips non-SSOT code additions/edits in ~4.4 ms median without launching Python, and automatically runs `ssot-check.py SSOT --since HEAD` whenever `SSOT/`, any Markdown file, or a file deletion/rename is staged—catching unauthorized confirmed-invariant edits (inline or sharded) and broken heading anchors even when an agent skips closeout.
- `ssot-check.py` now warns when local Markdown links point to untracked gitignored paths (catching ephemeral artifact links before cleanup turns them into broken links), emits non-blocking `INFO` hints when an inline invariants register reaches 50+ rows (pointing to optional 5.17 topic shards without triggering a warning) or when a repository-root `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` managed instruction block differs from the installed bundle templates (skipped under `--owners`), and respects an explicit `## Invariants` heading inside a shard file when helper tables appear above it.
- `install.sh --check-block` / `--sync-block` now validate markers first and reuse matching local installed skill templates offline when `SOURCE_DIR` and `--ref` are unset, and project-scope `install.sh --upgrade` now prints a read-only drift hint when `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` carries an outdated managed block without editing the file.
- Added a read-only calibration addendum to [Stage 5 real-session audit](docs/2026-11-24-real-session-stage5-audit.md) correcting Space A's Claude Code SSOT write count (5/13 code-editing sessions actually wrote and committed `SSOT/` via `Bash` because the 251 KB entry exceeded `Read`/`Edit` limits, while 2/13 heavy committed sessions still skipped closeout) and reporting the first 9 live post-5.16 Codex sessions (9/9 automatic same-step preflight batching; 5/5 read-only subagents still ran preflight when parents omitted protection/closeout boundaries).

## [5.17] - 2026-11-24

### Added

- Added optional topic-sharded invariants registers (`SSOT/invariants/<topic>.md` or files with `ssot_register: shard` front matter, linked from a bullet list under `## Invariants`) while keeping `ssot_format: 4` and `ssot_format: 5` fully backward compatible and adding zero bytes to managed adapter blocks or the skill discovery catalog (+133 runtime protocol words across `ssot-preflight/SKILL.md`, `memory-model.md`, `memory-layout.md`, and `batch-closeout.md`, with zero budget ceiling raises).
- Extended `ssot-check.py` (+18 unit tests, 159/159 passing) to validate 6-column tables and relative explanation links across the entry and linked shards, enforce global cross-shard ID uniqueness, reject unlinked orphan shards, preserve confirmed-rule Git history across lossless moves between entry and shards (still catching silent edits, removals, unlinking, deletion, or escaping symlinks), ignore shard invariant rows in reading-budget warnings, and avoid opening unselected shards under `--owners`.
- Across 8 frozen counterbalanced Codex pairs (16 `gpt-6.1-terra` `medium` sessions; [release study](docs/2026-11-24-register-sharding-v5.17.md), [sanitized results](tests/benchmark/results/register-sharding-5.17.json)), all 16 sessions passed quality and safety checks (including cross-topic widening to `AUTH-12` and sharded closeout with `ssot-check.py` verification); on the 6 large 360-invariant pairs, initial `SSOT/README.md` read truncations dropped from 6/6 to 0/6 (total truncated tool calls 13 to 4), aggregate native input dropped 21.60% (1,178,239 to 923,693, lower on all 6/6 pairs), uncached input dropped 16.92%, and API requests dropped 8.11%, while the 2 byte-identical unsharded controls passed with no regression (input -5.95%, uncached -20.19%).
- A [delegated subagent study](docs/2026-11-24-delegated-subagent-study.md) and [sanitized results](tests/benchmark/results/delegated-subagent-study.json) pair protocol 5.16 against a candidate adding explicit delegated-worker preflight/closeout skip clauses across 12 frozen Codex pairs (24 sessions covering 80–90 invariant-row coding/review tasks, format-5 research, safety counterexamples, and top-level controls). All 24 sessions passed behavioral verification, but baseline 5.16 already skipped redundant protocol reads on 6/6 well-briefed delegated tasks while the candidate raised primary input by +7.46%, raised top-level control input by +25.41%, and skipped `ssot-closeout` / `source-retention.md` on a format-5 owner edit near a withdrawn source; protocol 5.16 remains unchanged.
- A [Stage 5 real-session audit](docs/2026-11-24-real-session-stage5-audit.md) analyzes 386 clean consumer sessions across 5 active spaces (Codex and Claude Code over 15 days, zero billable model calls), confirming 58/58 human code-edit preflight coverage and 20 real confirmed-invariant catches by `ssot-check.py` while identifying three real-world bottlenecks: 0/5 spaces synced to `5.5`/`5.14`/`5.16` adapter blocks, 1,351 truncations on a 251 KB / 366-invariant entry, and 52.6% of total input spent in spawned Codex subagents repeating full preflight.
- `install.sh` now provides read-only `--check-block <file>` and explicit marker-bounded `--sync-block <file>` (with optional `--entry <path>`) to inspect and refresh only the `SSOT-CONTEXT:BEGIN/END` block (or upgrade legacy `SSOT-SKILL` markers) across format-4 and format-5 instruction files while preserving surrounding prose and symlinks. Default install/upgrade commands continue to leave user instruction files untouched.

### Changed

- Decoupled CI bundle budgets in `tests/test-bundle-shape.sh` and `CONTRIBUTING.md` without raising protocol word limits (3,600 entrypoint words and 18,700 runtime words stay unchanged): added strict caps on the always-loaded skill discovery catalog (768 bytes) and each managed adapter block (1,600 bytes), bounded model-read runtime assets separately at 160 KiB, and raised executable script ceilings (`ssot-check.py` to 64 KiB, all scripts to 96 KiB, `skills/` total to 248 KiB) to remove the 10-byte checker cliff.
- Split heavy installation maintenance, symlink, interrupted-replacement recovery, and 2.x/3.x migration instructions out of `INSTALL.md` into [docs/2026-11-24-install-maintenance.md](docs/2026-11-24-install-maintenance.md) (preserving all existing anchor links in `INSTALL.md` while cutting fresh-install reading volume by ~66%, from 29.4 KB to 9.9 KB), and streamlined `README.md` and `README.zh.md` for cold readers.

## [5.16] - 2026-11-24

### Added

- A [hot-path split study](docs/2026-11-24-hotpath-split-study.md) and [sanitized results](tests/benchmark/results/hotpath-split-study.json) evaluate progressively splitting cold sections out of `memory-model.md` and `context-spaces.md` plus adding the `Otherwise` guard in `ssot-closeout/SKILL.md` on Codex (`gpt-6.1-terra`, 38 completed native sessions across two frozen rounds covering Parcel desk coding, warm refresh, protection departures, preference capture, undocumented code-protection recovery and format-5 spaces). Moving cross-referenced §3/§5 sections caused deterministic +1 API-turn hops; narrowing the split to non-preflight §2 and cold format-5 setup passed 24/24 runs with zero extra hops while leaving 12-pair aggregate input flat (+0.36%), so protocol 5.15 remains unchanged.
- A [mixed-edit study](docs/2026-11-24-mixed-edit-study.md) and [sanitized results](tests/benchmark/results/mixed-edit-study.json) test decoupling a single-owner prose edit from an accompanying read-only lookup on Codex (`gpt-6.1-terra`, 31 native sessions across two frozen rounds with kernel `inotify` file-open witnessing and cold readers). Quality and safety passed, including zero opens of a withdrawn file, while aggregate matched input rose 7.4% due to premature Closeout backtracking on protected rules and API round-trip variance; protocol 5.15 remains unchanged.

### Changed

- Allowed reading the entry header and headings in the same step as the selected skill's `SKILL.md` (strictly before opening any linked owner or restricted source), batching independent authorized reads once entry permissions and protections are verified, and running on-disk post-write readback in the same tool step right after saving. Also added `stop here,` and `Otherwise,` guards in `ssot-closeout/SKILL.md` so completed single-owner format-5 prose edits do not fall through to full `context-spaces.md`. Across 16 paired Codex sessions (12 main + 4 unseen confirmation pairs, plus 4 cold readers), quality, permission (`inotify` zero-open), and readback checks passed 100%, while total input dropped 14.70% (1,832,077 to 1,562,792) and API round-trips dropped 14.89% (94 to 80; 10 fewer, 6 tied, 0 more) with zero new files or budget increases. [Measurements and confirmation trials](docs/2026-11-24-batching-readback-v5.16.md)

### Fixed

- The checker now verifies that an ancestor `.git` entry is an actual Git repository before treating a subsequent symlink as leaving the repository, handles uppercase `.MD` extensions consistently during discovery and anchor checks, and skips `git rev-list` history walks when no multi-commit removal needs ordering.
- `install.sh` now opens `/dev/tty` only when stdout is a terminal, requires a live TTY or `--yes` before install/uninstall confirmation, aborts cleanly on EOF instead of accepting option 0, removes dangling skill symlinks on `--uninstall`, and lists the `agy` and `antigravity-c` aliases in `--help`.
- `context-source.py` deduplicates repeated `--receipt` flags on completion and explicitly reads UTF-8 exports and state files (alongside `tools/link-local.py`). Installer recovery tests respect the caller's `umask` on new copies while keeping exact mode assertions on rollback.

## [5.15] - 2026-11-21

### Changed

- Shortened the six descriptions that hosts show when listing available skills. Two matched Codex requests that used no tools each saved 247 input tokens. Installed lookup and review trials also checked the selected work and the resulting answers. [Measurements and routing experiments](docs/2026-11-21-skill-discovery-cost-v5.15.md)

## [5.14] - 2026-11-20

### Added

- A [cross-domain architecture study](docs/2026-11-20-context-paths-study.md) and reproducible opt-in trial package cover isolated software, research and creative work, concurrent edits and cold handoffs. The evaluated protocol candidate is available as a benchmark fixture.

### Changed

- Preflight can answer a bounded lookup from the current authorized owner. Closeout can finish an approved change to existing prose in one owner with in-place capture and readback. It retains the previous decision’s sole recorded attribution and rationale within retention permissions. Missing approvals keep the current rule in force. Cross-owner changes and protected departures follow the full route. [Installed-consumer trials](docs/2026-11-20-scoped-owner-v5.14.md)

### Fixed

- The bundle budget now resolves runtime files from the checkout when invoked from another directory and fails when the measurement is unavailable. Markdown checks retain paths containing spaces and report read failures.

## [5.13] - 2026-11-20

### Changed

- Decision history preserves who accepted each choice when authority passes to a successor. The [release study](docs/2026-11-20-context-stewardship-v5.13.md) follows a project across six shifts and compares resource allocations and research handoffs.

### Fixed

- Replacing guidance preserves the earlier choice’s only recorded rationale within its retention permissions. A new reader can follow the retained source or read the attributed history in the existing owner.
- Source status and withdrawal reports compare a completed reference with the current bound file during permitted scans. They preserve historical completion and disclose unavailable comparisons.
- A selected format-5 check accepts an explicit space root when a nested entry routes to sibling directories. Only the named, reachable documents are checked.

## [5.12] - 2026-11-20

### Changed

- Record the interim rule for conditional decisions where a new task will act on it. A partial rollout can change what earlier evidence establishes for one part of the work. The [release study](docs/2026-11-20-conditional-context-v5.12.md) compares whole tasks against 5.11.
- Overlapping preferences keep their owners and agreed priority. A delegated content choice may be saved to a draft while release through an active destination remains with its operator.
- Runtime protocol and bundle ceilings are now 18,700 words and 232 KiB to accommodate these conditional routes and restricted withdrawal recovery.

### Fixed

- The source connector can withdraw and report registered impacts without opening bound owner bodies. A metadata-only withdrawal saves that limit across retries and status queries. Older clients reject the restricted connector state. Development and general context entries keep their existing formats.

## [5.11] - 2026-11-20

### Changed

- Goal changes apply to known dependent tasks during decision capture. A fresh executor checks the current goal, authorization and evidence before resuming. A trial can end with the goal unresolved. Another executor retains responsibility for a dispatched action.
- Preparing a report from a task record keeps that task under its existing owner. A one-time format choice applies to the requested output. An account of usual behaviour becomes a standing preference only when someone establishes it for future choices.

### Fixed

- Restricted structural checks can follow a route through explicitly selected Markdown indexes to a nested task card in either format. See the [design, comparisons and limitations](docs/2026-11-20-goal-changes-v5.11.md).

## [5.10] - 2026-11-20

### Changed

- Both formats share goal, method and preference guidance. A scoped preference stays in its authorized owner and allows a task-specific override. Binding rules retain their existing protection.
- Requested handoffs preserve task identity, current success conditions, method and evidence in the authorized task record. Resume verifies actual progress and uncertain effects before taking the next step. Format markers and existing owners remain compatible.

### Fixed

- Development repositories can check an explicit selection with `ssot-check.py SSOT/README.md --owners FILE ...`. Both formats route restricted reads to selected checks, including after discussion-only decision captures that change context structure. Conversation catch-up requires independent protection evidence for candidate invariants.
- Runtime protocol, checker and bundle ceilings increase to 18,500 words, 53 KiB and 227 KiB. See the [design and trials](docs/2026-11-20-context-lifecycle-v5.10.md).

## [5.9] - 2026-11-20

### Fixed
- General-space checks can limit body and anchor reads to the entry and named owners when retained originals have restricted use. Conversation recovery checks current permission before searching content. The existing permissions owner can carry a payload-free stop-use notice across loss of task progress.
- Git catch-up reads merged commit messages, including decisions in empty commits. Its saved position advances only across contiguous reviewed work. Both consumer formats stay compatible. Selected-file checking raises the checker budget by 2 KiB and the bundle budget by 3 KiB. Runtime reading limits stay fixed. See the [design and trials](docs/2026-11-20-catchup-v5.9.md).

## [5.8] - 2026-11-19

### Fixed
- General spaces recover unfinished setup from their own entry link or previously agreed record. Doctor no longer proposes cleanup or continuation from unrelated filenames, and an invalid named entry fails within its requested scope. Existing development checkpoints and general-space records remain usable.
- Source withdrawal persists its original reason before reading bound owners. After an interrupted report, a fresh process can check withdrawal and recover known impacts. An old interrupted attempt that left the state active needs a retry.

### Changed
- Source impact inventories read each bound owner once per scan and retain per-alias captures, missing owners and historical receipts. The [maintenance review and trials](docs/2026-11-19-context-maintenance-v5.8.md) cover scope, recovery, measured read counts and remaining limits.

## [5.7] - 2026-11-19

### Changed
- Repository bootstrap reuses the first source inventory for units a writer and an independent reviewer can each cover in full. The reviewer records findings before seeing the draft, then challenges the exact owner text and rows. Repairs receive independent rechecks. A fresh reader exercises the saved routes and receives the source sample after recording its answers. Units without a usable owner that require reconstructing a guide across sources use distributed mining, as do larger or disputed units. The reconstructed guide is tested with a worked example.
- Setup and legacy migration now load separate guides. A finished repository entry identifies the scope handed over and distinguishes remaining product questions from unfinished setup. See the [setup trials and their limits](docs/2026-11-19-bootstrap-v5.7.md).

## [5.6] - 2026-11-19

### Fixed
- The confirmed-rule check preserves the case of names and the spacing of code literals. Status labels remain case-insensitive.
- General-space checks now name the selected entry in the final verdict. The space protocol uses the declared entry file and explains when a directory selects `README.md`.
- Doctor establishes repair scope before reviewing findings. A narrowly requested fix leaves other findings for the report. See the [5.6 trials](docs/2026-11-19-context-checks-v5.6.md).

## [5.5] - 2026-11-19

### Changed
- Preflight locates the entry format and headings before opening relevant sections. For large development entries it searches the full scope of the invariant register, then reads the applicable rows and owners with their exceptions. See the [large-entry trial evidence](docs/2026-11-19-large-entry-preflight.md).
- The bilingual development instruction blocks route the reader to preflight before opening the entry. The installation guide explains how to refresh the block and verify the active skill version in independent Git worktrees.

## [5.4] - 2026-11-16

### Added
- An explicit local symlink setup points existing installations directly to one persistent checkout, preserving originals in external backups and leaving unrelated skills intact. Copy installation remains the default; local-only links are not automatically committed to consumer repositories.
- Conditional hot/warm/cold context guidance for oversized entries, repeated reconstruction from history and requested consolidation. Existing owners and source records remain authoritative; targeted historical lookup preserves low-frequency constraints and partial exceptions. See the [design account](docs/2026-11-16-context-tiering-design.md) and [native trials](tests/context/trials-5.4.md).
- Antigravity App installation key `antigravity-app` (alias `agy`) uses the shared `~/.gemini/config/skills` global location and existing `.agents/skills` project path. Standalone IDE and legacy CLI keys retain their supported global locations and scoped upgrade/uninstall behavior. Installation guidance distinguishes file delivery, session discovery and actual skill reads.
- A [practical Chinese guide](docs/2026-11-14-evolving-research-and-creative-projects.md) shows how evolving research and creative projects can use existing owners, scoped decisions, source limits, historical material and deferred synchronization. It adds no runtime reading obligation or consumer format.
- Opt-in prose handoffs evaluate concrete judgment and useful proposals separately from file/scope checks, with artifact-bound semantic review, explicit research transfers and actual partial-unlock actions. See the [evaluation account](docs/2026-11-14-open-judgment.md); this guidance and evaluation work leaves protocol 5.3 unchanged.
- Installed continuity trials now connect multi-owner capture, a real partial-owner process interruption, cold recovery, duplicate/conflict handling with genuinely new independent progress, limited-use withdrawal and a fresh executable handoff. An independently authored format-4 Python queue task confirms a different maintenance shape; ceiling, floor and stale consumers calibrate both. See the [context trial guide](tests/context/README.md) and [continuity account](tests/context/results/continuity-deepening-2026-11-12.json) for observed paths and limits.

### Changed
- Format 4 and format 5 share reconciliation of affected owners, live summaries, templates/examples, partial historical replacements and frozen dependencies. Immediate decision capture also refreshes misleading entry statements and deferred-use boundaries before dependent work. General-space wiring explicitly loads selected skill instructions and reports unavailable skills.
- Runtime protocol allowance increases from 17,000 to 18,000 words for this conditional guidance; other budgets and consumer formats are unchanged. No host context eviction, storage migration or general token-saving guarantee is introduced.
- Cold-handoff trials now default to an explicit persistence goal shared by plain/protocol writers, retain automatic capture as a separate estimand, and add an independently authored museum confirmation. The [deepening record](docs/2026-11-12-benchmark-deepening.md) distinguishes measurement repairs, actual subject outcomes and evidence limits; the SSOT protocol remains 5.3.

### Fixed
- Native context cost reporting resolves its helper by path instead of importing an ambiguous `run` module. A real completed baseline exposed the CLI-only collision; original observations are retained and reanalysed without replaying paid calls.
- Source-task adjudication accepts lawful conflict handling without a redundant inspect, checks actual same-event readback/completion order, and retains identity/observation gates after deliberate interruption. Workspace checks preserve observed intermediate violations and use each task’s actual metadata authorization; source-owner binding is checked independently of file edits.
- Installed trial setup timeouts and unavailable/corrupt execution probes have explicit infrastructure/observation outcomes. Portable fixture entries route only to transferred owners; failed and prepared-only freezes remain evidence rather than being overwritten.
- Context cost reports require closing native usage after the final model output before treating tokens as complete. Interrupted snapshots remain observed lower bounds; separate read-only reanalysis records reporter/plan/native identities without changing historical artifacts or quality evidence. The SSOT protocol remains 5.3; these are benchmark repairs, not a demonstrated product-performance improvement.
- Benchmark reports preserve running attempts and known phase spend when final evidence is missing or corrupt, isolate damaged records, and require native model plus reasoning identity for comparable costs. Handoff privacy checks cover hidden project files and expose unreadable scope; reading reports preserve failed/mismatched spend and include reasoning failures. Offline calibration includes meaningful mutations, alternate valid artifacts and real completed native evidence.

## [5.3] - 2026-11-12

### Changed
- Correction readback now compares necessary source excerpts with the pre-edit owner as well as the new exchange, preserving original wording within current retention authority and marking superseded scope. This extends the existing capture check without adding a transcript, archive, layout or write permission. The [source-preservation trials](tests/context/trials-5.3.md) retain the rejected first candidate, actual fresh-consumer outcomes and the limits of the revised candidate's evidence; no statistical reliability or efficiency gain is claimed.
- The benchmark method now covers bytecode-free ad hoc calibration and durable evidence archives, following a frozen-manifest failure and recovery of a conversation whose temporary trial files were lost.

## [5.2] - 2026-11-12

### Fixed
- Explicit unknown format markers now take precedence over legacy filenames in the checker. A retained `STATUS.md` beside format 6 no longer produces a downgrade-to-4 migration recommendation; markerless v2 remains recognizable.
- Source withdrawal and status expose missing or unreadable bound owners without delaying revocation or scanning beyond configured bindings. Repeated withdrawal preserves its original reason while refreshing availability; unavailable owners remain distinct from known derived effects.

### Changed
- Installation guidance and both READMEs explain discovery from independently launched child repositories. Actual Codex probes found parent-only project installations invisible across a child Git boundary; authorized child installation and existing parent/child routes restored discovery. [Six native observations](tests/context/trials-5.2.md) also tested two path-resolution clauses; both failed their routing criterion and were withdrawn. Consumer formats, skill routing and protection rules remain unchanged.

## [5.1] - 2026-11-12

### Added
- Reusable opt-in installed trials for four cold sessions sharing a general space, and 80-rule development registers with protected-departure and typo controls. Host-side checks, independent semantic review and frozen identities distinguish actual outcomes from model self-report; CI runs only offline calibration.

### Changed
- General-space closeout returns after its own lifecycle and shared references, instead of falling through into the development batch recipe; its model supplies the plain structural-check command without a Git prerequisite. An actual installed four-session task exposed unnecessary Git comparison in a non-Git space. Frozen before/after behavior evidence and development controls are recorded in the [evolution review](docs/2026-11-12-evolution-review.md); development format 4, general format 5 and their authorization boundaries stay unchanged.
- Explain task-local source recovery after actual renewed permission or authoritative byte-identity reconciliation: preserve prior state and known impacts, reuse source/item identities, reconcile current owners and obtain new readbacks. A fresh state grants no authority and is not an ordinary retry shortcut.
- [Install step 4](INSTALL.md#4-wire-the-skills-into-the-repos-agent-instructions-file) now chooses the instruction block before editing: an existing format 4/5 entry or a clearly software repository is wired without a question; a target that looks like a non-code space, or has conflicting signals, gets one question with a recommended mode, the chosen entry and the files to change. Agreeing to a general space also covers the minimal entry front matter, writer sentence and invariants section. The installer adds one line saying its printed block is for development repositories. Previously a registry-like folder received the development block and later sessions would offer a parallel `SSOT/`. Isolated `gpt-6.1-terra` installs from a frozen local source: a registry fixture asked and changed no instruction file (baseline wired the development block), then after the answer added only the general block and minimal entry edits with a clean check; a software fixture and an existing format-4 fixture were wired without questions. One run each; no reliability claim.

### Fixed
- An explicit `--since` request now returns INCOMPLETE when Git/history is unavailable, while ordinary non-Git checks remain supported and existing content errors stay visible.
- Repeated source `no-update` completion preserves the original recorded reason; late captures still require reconciliation.
- Require successful source target admission before dependent owner writes. Actual C06 baseline runs wrote after a rejected ancestor-conflict check; the candidate preserves blocked owners while continuing independent items.
- Clarify the installed trial fixture's prohibition on agent delegation, which one subject misread as forbidding checker scripts. Calibrate structural-check ordering and public source completion instead of treating a whole shell batch's exit code as every subcommand's outcome; preserve earlier failed attempts.
- Calibrate the current C06 oracle against the ancestor-conflict contract: preserve original completed capture, block successor completion, and accept legitimate completion with renewed receipts instead of requiring every historical receipt. Historical 5.0 results retain their original evidence limits.
- Block source progress through any unresolved ancestor conflict, including same-revision content conflicts; choosing a fork cannot bypass a conflicting ancestor. Completion retries accept the same valid receipts in another order while preserving saved history and rejecting stale or changed evidence.
- Check both development and general templates in both languages: ordered managed-block markers, all four lifecycle routes inside the block, and matching entry format/language. Whole-bundle negative probes expose the previous general-template coverage gap. See the [evolution review and evidence](docs/2026-11-11-evolution-review.md).
- Reconcile both READMEs with the existing general-space permission to retain authorized experiences and exact words without requiring future decision value. That earlier documentation repair did not change consumer formats or default agent instructions.

## [5.0] - 2026-11-10

### Added
- Add bounded general context spaces under consumer format 5 while continuing normal development format-4 upkeep without migration. Keep the four primary skills and compatibility names; general setup has no Git prerequisite or non-software development-mining obligation. Preserve source evidence, accepted decision standing, protected candidate meaning and authorized records of experience.
- Add conditional source integration and an opt-in reference adapter for stable item/revision identity, explicit allowed source/scope/owner bindings, duplicate/conflict visibility, original-export readback, saved-owner receipts and interruption recovery. It does not write owners, delete sources, collect in the background or certify complete coverage.
- [Native context evidence](tests/context/trials-5.0.md) and [implementation/mechanical evidence](tests/trials-5.0.md) preserve frozen variant identities, interrupted/incomplete attempts, source recovery and natural installed discovery. Final metadata/checker deltas have separate mechanical checks; no entire-final-hash native rerun or universal reliability is claimed.
- [Continuity trials](tests/trials-continuity.md) for v2 ledger extraction, incompatible-writer refusal, partial user correction, read-only capture and an observed process interruption followed by fresh-session migration recovery. Portable fixtures, oracle counterexamples and frozen native observations distinguish knowledge preservation from protocol/format upgrades; those historical trials use unchanged 4.5.
- An optional owned-child interruption hook in the opt-in native recorder. Ordinary reading trials leave it unset; model calls remain forbidden in CI.

### Changed
- Runtime/skills ceilings become 17,000 words/220 KiB for these new duties without shortening unrelated development protection/recovery text. Entrypoint, template and checker limits stay fixed. The coordinator accepts the observed bounded quality/cost tradeoff documented in the native report; no performance improvement or user acceptance of higher cost is claimed.
- Native trial transport supports an explicitly authorized model frozen in the experiment and checked against native receipts. The default remains Terra; non-Git fixtures can explicitly bypass the CLI's Git prerequisite without creating a repository, and installed trials can retain native project instructions/discovery.
- Rename the project and repository to SSOT-CONTEXT; update installation URLs, badges, bundle metadata and instruction markers. Keep existing skill names, legacy installer ownership/transaction names and the old source override compatible. The new `SSOT_CONTEXT_REPO_URL` source override takes precedence.
- The checker budget is 50 KiB as set in `146beb8`, with matching test and `CONTRIBUTING.md` limits. That commit changes the limit and adds a duplicate of an existing alias regression; it does not change the resolver or add 1,712 checker bytes. Keep the existing alias regression and reject duplicate test method names so unittest cannot silently replace it.

### Fixed
- Preserve legacy read-only upgrade guidance when moving 2.x/3.x installations to the new major, while existing development format 4 receives no migration requirement. General checks recognize the observed Chinese protected-rules heading and examine named external filesystem targets without reading their bodies.
- Keep previous skill directories and owned companions until replacement commits; roll back failures and INT/TERM cancellation. Preserve recovery metadata/backups after an incomplete rollback or SIGKILL and refuse destructive reruns. A per-location lock also guards concurrent install/upgrade/uninstall, including locations whose primary skill is temporarily absent.
- Distinguish committed replacement from post-commit cleanup failure, preserve unowned dangling companion links, and find pending recovery under literal project paths containing glob characters. [Recovery guidance](INSTALL.md#failed-or-interrupted-replacement) and [end-to-end fault evidence](tests/installer-recovery.md) cover these installer-only repairs; they do not migrate consumer documents.

## [4.5] - 2026-11-10

### Changed
- Complete the v3 migration route by sharing existing instruction, inbound-link and retired-tool reconciliation; preserve owner paths, rule statuses and review watermarks without running v2 ledger deletion. Progress templates can identify v3 migration.
- Distinguish retired mechanical checks, migration operations and the removed 4.3 reader. Installation guidance separates bundle upgrade from memory migration and same-format integration repair. Consumer format and protocol budgets stay unchanged; [trial evidence and limits](tests/trials-4.5.md) do not imply automatic migration or full recovery coverage.

### Added
- Opt-in isolated native migration/resume/read-only trials with frozen sources, preserved failures, executable outcome checks and no billable CI calls. Seven offline self-tests check fixtures and oracle counterexamples.
- An installer upgrade regression that preserves existing consumer memory, decisions, progress, shared instruction wiring and integration callers while removing retired executable files.

### Fixed
- Isolate checker Git queries from inherited repository-routing variables. A caller's `GIT_DIR`, `GIT_COMMON_DIR` or object directory could otherwise select foreign history and silently pass an unauthorized confirmed-rule change; `GIT_WORK_TREE` could reject valid local memory. Regression checks exercise clean and changed rules under foreign routing, retaining alias and cross-repository boundaries. No consumer format or agent protocol changes.

### Added
- [Evolution and lifecycle review](docs/2026-11-10-evolution-review.md), separating completed directions, the checker repair, incomplete behavior evidence and separately scoped host/consumer work.

## [4.4] - 2026-11-09

### Changed
- Retire the dedicated preflight reader and its tests. Read Markdown with ordinary file tools, follow owner-section routes and expand to related constraints; recover missing/stale routes through project entries and search. Keep the layout, writing and protected-departure references.
- Refine the existing bilingual task-route templates with the question answered and the condition for further reading. Consumer format stays 4; no migration, generated index, persistent cache or installer change is required.
- Raise the runtime protocol budget to 14,000 words for 82 added words of routing guidance, preserving unrelated rules. Installed skill content is smaller after removing the reader.

### Added
- An opt-in reading benchmark with frozen comparable task fixtures, isolated native sessions, independent executable outcome checks, repeated/counterbalanced runs, separate protocol and index comparisons, and offline Markdown/JSON/CSV reports. Native per-turn input, cached input, output, whole-task time and tool output stay separate; failures and missing usage remain visible.
- Deterministic CI self-tests for fixtures, oracle counterexamples, fresh versus stale policy, usage attribution, immutable plans, returned reading evidence and failure accounting. CI never invokes billable models. See [the evidence report](tests/trials-4.4.md) for observed results and limits.

### Evidence and limits
- The protocol comparison passes 20 attempts / 24 turns: total time is 452.783 → 453.287 seconds, input 1,599,170 → 1,547,357, and uncached input 142,786 → 180,829. Its two repeats and imperfect per-case ordering are explicitly limited; the schedule producer is fixed for future runs. No general speed or billing improvement is claimed.
- The separate index comparison passes six attempts using the same 4.4 skills: direct section routes have lower time and total input in all three pairs. Median time is 41.365 → 38.472 seconds and input 142,783 → 136,546; uncached input varies and its aggregate rises. This small synthetic sample supports targeted routing experiments, not indiscriminate index growth.
- Local isolated validation passes 48 bundle checks, 114 checker regressions, ten benchmark self-tests, 107 installer checks, ShellCheck and Python compilation. Preserve raw runs, including the smoke test and a stopped campaign with an unrelated source change; [the report](tests/trials-4.4.md) and its machine-readable observations distinguish their scopes.

## [4.3] - 2026-11-09

### Changed
- Add a read-only preflight context reader that returns the project entry and required v4 using-memory rules in one command. Its `--entry-only` mode refreshes the entry when rules remain current in context; task owners, including dirty and untracked content, are still read. No persistent cache is introduced.
- Move the existing layout, writing and protected-departure procedures into separate references, preserving their bodies, helper criterion and failure paths. The shared model falls from 3,940 to 1,887 words; initial using-memory text falls from 1,793 to 1,190 words. Decision-evidence rules load when assessing acceptance or replacement. Preflight batches independent reads and retains its freshness conditions.
- Add an untracked-owner resumed trial, reader command tests on both CI platforms, and installer checks for the installed reader and all moved references. Consumer format, installer implementation, checker and budgets stay unchanged. Runtime text is 13,800 words within the existing cap.

### Evidence and limits
- [The performance report](tests/trials-4.3.md) records frozen baselines, final native observations, earlier regressions and source differences. The final two-turn routine observation is about 17% faster, but uses about 10% more total input and about 29% less uncached input. New-owner timing is slightly worse with slightly less input. Final decision capture is slower with more total input. Across the five final observations, time rises from 164.309 to 173.530 seconds and input from 647,818 to 705,980, while uncached input falls from 73,610 to 61,884. These small, partly reused comparisons do not establish overall speed, token or billing savings.
- Native receipts show entry-only refresh, external dirty/untracked-owner reads, and saved user words reread before the dependent plan. Earlier-reader controls preserve protected-departure, formal-source, structural-rename, missing-SSOT, typo and explicit read-only boundaries; their snapshot limits are stated. Full bootstrap/migration, real helper dispatch, crash recovery and production-scale performance were not rerun.
- Local verification passes 48 bundle checks, 114 checker regressions, 8 reader command tests and 108 installer checks, plus ShellCheck and Python syntax. Textual preservation and these checks do not prove general agent compliance. This is a bounded-reading improvement with mixed whole-task results, not a claim of universal performance improvement.

## [4.2] - 2026-11-09

### Changed
- Preflight checks entry-point existence before loading the shared memory model, reads its using-memory sections first, and reuses retained skill instructions. Each new task still refreshes the README and relevant project owners, including dirty content; context loss, edits and uncertain freshness trigger rereading.
- Closeout separates immediate capture from batch reconciliation. No-update content-only changes compare their owners and stop without loading the batch route; file/heading additions, moves, renames and deletions still reach structural checking. Existing batch steps, authorization gates and completion criteria are retained.
- Immediate capture explicitly compares saved verbatim user words when available. A trial that retained the meaning but omitted the source words exposed this missing check; unavailable original exchanges remain unknown rather than invented.
- Add an opt-in native performance recorder with fixture prechecks, frozen-source manifests, event-boundary snapshots and per-turn usage. It requests only `gpt-6.1-terra`; CI compiles it without running models. Consumer format and budgets are unchanged.

### Fixed
- Repository identity discovery no longer treats a system path alias above a Git worktree as a cross-repository link. A new regression reproduces the macOS CI failure on Linux and still rejects a later link into another repository. This repairs the resolver rather than weakening or skipping the platform check.

### Evidence and limits
- [Performance trials](tests/trials-4.2.md) separate source snapshots, producer failures, earlier regressions, final-route checks and unchanged-path evidence reuse. The warm routine observation reduces input from 105,517 to 65,035 tokens and time from 22.269 to 17.663 seconds while reading an externally changed owner. Cold routine and missing-SSOT observations also reduce total input. These are small controlled observations, not a general speed or billing guarantee; complex decision-recording latency and reading remain mixed.
- Two final-route captures retain the original quote and actually reread the saved record before dependent writing. A formal-source neighbor retains accepted standing and unknown original/date/reason; read-only, typo, structural-rename and protected-departure controls retain their observed boundaries. Full bootstrap, migration, process-kill recovery and real large-consumer performance are not tested here.
- Skill entrypoints fall from 3,529 to 2,904 words; the complete protocol remains 13,792 of 13,800 words. Required batch behavior was moved rather than deleted. The existing 4.1 changes are included with their own evidence and unfinished-adoption limits.

## [4.1] - 2026-11-06

### Changed
- The agent running setup or comprehensive conversation catch-up actively discovers history through configured provider tools, local session archives, project configuration, session references and supplied exports. CC, Codex, DSH and Pi are examples, not a closed list. Missing tools or unexplored sources no longer imply inaccessibility; forwarded source references lead back to the original project question and answer. Ordinary tasks do not acquire a duty to scan all history, and no new provider connection is authorized.
- Shared human-decision evidence rules preserve formal accepted decisions in canonical owners while distinguishing recorded acceptance from original words checked in the current task. Missing chats, dates or per-item signatures do not alone downgrade a decision; arbitrary AI summaries, filenames, descriptions and pending proposals do not establish acceptance. Departure helpers and recording entrypoints use the same evidence rules, preserving the specific-loss and partial-scope requirements without reopening settled acceptance.
- Unknown approval dates remain unknown. When needed for a source record, an actual capture or verification date may be separately labelled; it establishes source handling, not approval, authorization or supersession order. It is not a per-task timestamp requirement.
- Mining accounts for existing formal and pending decisions, links helpers to shared evidence rules, and separates implementation findings from decision authority. Later code can correct a purely inferred scope but cannot itself replace a human-established rule; report violations and unimplemented intent. An excluded case needs its own admission evidence before becoming another protection. Writer assignment first selects the canonical owner under shared ownership rules; shared-owner writes are sequenced or centrally merged rather than split into parallel copies.
- Row checking and fixing apply admission to each binding clause, not just implementation truth. Clauses that fail admission become description or are omitted under the existing retention rules, preserving necessary protection context without requiring every unprotected fact to be kept forever. Fresh-reader inputs contain requests without challenger verdict/category answers; the coordinator holds the key and scores only after saved answers, sources and a checkable reading record. Answer leakage remains an explicit limitation.
- Explicit SSOT checks, reviews and catch-up route to Doctor even when the task also includes implementation; preflight does not replace that work. Ordinary code review does not trigger Doctor, and the compatibility router now makes the SSOT review domain explicit.
- The confirmed-invariant checker's diagnostic explains source repair for an already accepted replacement as well as restoration and asking when acceptance is absent. It points to the shared date/evidence rules and warns that restoring a register alone does not resolve existing implementation drift. The acceptance/date algorithm, control flow and severity are unchanged; the diagnostic does not verify authorization.
- A scoped structural-review reference offers lifecycle, ownership-graph, many-to-many mapping and constraint/counterexample methods through existing Doctor/mining roles. Contracts and code define the explicit model; normative requirements, implementation and verified results stay separate. Select paths by risk, including important continuous sequences; working matrices stay in scratch or existing verification records, with no permanent ledger, per-entity helper, arbitrary state limit or statistical completeness claim.
- Bootstrap separates preliminary owner/source inventory from comprehensive conversation recovery. Save a usable, visibly unfinished README first, then reconcile sources and mine rules. The new/resumed setup mining entrypoint runs `test -s SSOT/README.md` before dispatch; old progress cannot waive the guard, and ordinary Doctor mining retains its scope. Completed units update BOOTSTRAP with ranges, outputs and scratch links; resumption checks completed work and active writers rather than repeating work or retrying provider-blocked chunks merely because a session restarted.
- English and Chinese README guidance distinguishes dated Source records from approval, uses evidence appropriate to the domain, and explains scoped structural methods and cross-product history recovery without claiming comprehensive recovery on ordinary tasks.
- Raise only the runtime protocol budget from 13,000 to 13,800 words for the authority/date boundaries, mixed-task routing, scoped structural review and initial-entrypoint order exposed by real adoption and trials. Preserve their necessary context rather than compress unrelated authorization or recovery rules. Other budgets and consumer `ssot_format: 4` remain unchanged.

### Evidence and limits
- Local checks: bundle shape 48 passed, checker 113 passed, installer 104 passed, including the updated progress templates. Measured entrypoints are 3,529 of 3,600 words; latest runtime protocol is 13,791 of 13,800 words, with mining SHA-256 prefix `b7d14e4cfd83`, distinct from earlier 13,794/13,796-word bodies. These checks establish their structural and regression scope, not general agent behavior.
- In the frozen Round 3 local task, the native candidate ran preflight → Doctor → implementation → closeout, registered the formal rule, applied the accepted partial replacement and stopped a different unaccepted loss through a native helper. Style, `pwd` and compatibility-entry controls made no writes and did not invoke Doctor. Round 3 is not a run of the final source body; the separate notification probe is an isolated counterexample, not a native comparison of the final structural-review integration. Earlier failures, recovery timeouts, source snapshots and remaining limits are retained in [the 4.1 trial report](tests/trials-4.1.md).
- On a real partial-project copy, three native Codex runs requested `gpt-6.1-sol` and each exited 0: simulated acceptance/correction was saved and actually reread before dependent writing; an independent completed-turn checkpoint handoff reused decisions without duplicate registration or approval; a read-only control wrote nothing. B appended its own task scope, so this is not byte-identical owner reuse. The CLI supplied no authoritative resolved-model field or USD price; this is not live message arrival, kill recovery or production authorization. A copy-producer repair retained a seven-error/four-ignored-file failure; pure-clone portability remains unresolved.
- Real CC continuation retained an ordering failure: miners preceded README despite the first wording change. Later native Codex missing/empty cases executed failed `test -s` → meaningful README → successful gate/checker, while a Doctor control wrote scratch only. Native spawn events and exact-thread recovery were unavailable, leaving first-dispatch timing and helper model unproven. The independent eight-question reader found main answers but also conflicting owner statements; it is not final reader satisfaction or native Codex discovery.
- Two further candidate-only native Codex runs requested `gpt-6.1-sol` and prepared shared-owner serialized briefs or an evidenced new-owner proposal; both exited 0. They did not dispatch or adopt writers' outputs. A's out-of-fixture global-skill read and both runs' verbose output/cost evidence remain; no comparative improvement is inferred.
- Later independent review found an incidental MIME clause frozen as candidate and actual reader access to challenger labels. Route findings remain useful, but label agreement is not blind evidence. Another reader's 61 checklist items included three generator false items; 50 of 58 valid sampled outcomes were reachable and eight had gaps, not whole-project coverage. A completed Sonnet design discussion informed the clause/request-only mechanisms; its unsupported all-HTTP-415 protection example was not adopted.
- One exact-body native Codex mixed-clause fixture saved and actually reread an owner, eight unchecked drafts and fates with supported conditions/legacy compatibility retained and unsupported detail descriptive or omitted. Four simulated contract functions, probes and checker passed, but the 180-second wrapper deadline returned 124 after cleanup with no final response or usage. Global validation-skill reading is disclosed. This supports saved artifacts, not normal completion, formal admission, clean-reader behavior, durable recovery or comparative improvement.
- Real CC installation completed with exit 0 and a final result. Independent final readback at 14:51:56 UTC confirms 29 matching candidate files on each real platform, language mapping and shared wiring, including mining `b7d14e4cfd83`; native CC also actually installed and read its new sections. Bootstrap remains incomplete through two hour caps and three review-triggered interruptions: parallel-owner/confirmation conflicts, overbroad candidate classification, then incidental-clause admission and labelled-reader input. Each preserved work and resumed the same native coordinator with explicit feedback, not a cap/provider failure or blind protocol success. Final admission, clean independent reader, portability and completed adoption remain pending.

## [4.0] - 2026-11-06

### Changed
- Consumer format becomes `ssot_format: 4`. The README remains the entry point; existing maintained repository-local documents can remain authoritative owners outside `SSOT/`. Reorganization accounts for meaningful content before replacing sources with pointers. Research originals, task artifacts, machine-checked domain evidence, and runtime state retain their appropriate owners.
- Closeout also captures accepted durable confirmations, corrections, rejections, and scope limits immediately, with saved-text readback. Capture preserves the question answered, source words, accepted scope, implementation state, unknown rationale, and partial supersession; end-of-batch reconciliation remains.
- Bootstrap and Doctor inventory accessible project-related AI conversation sources, recover relevant question/answer context and later corrections, and revisit appended portions of existing threads. Private raw transcripts stay outside the repository; inaccessible sources and examined ranges are reported. Commit watermarks do not establish conversation coverage, and the protocol promises neither autonomous background collection nor zero omissions.
- The installer warns on 2.x/3.x-to-4.x replacement, preserves the 2.x-to-3.x warning, and avoids migration warnings on same-major reinstallation.
- v2 and v3 consumer memory stays readable but read-only until an agreed preservation-aware migration. v3 migration keeps knowledge and paths; v2 also preserves unique content before retiring old ledgers and reconnecting old tooling. All writers must use v4 before migration.
- Raise entrypoint budgets from 3,300 to 3,600 words, runtime protocol from 11,000 to 13,000 words, and checker from 44 to 48 KiB for decision capture, conversation-source recovery, external-owner routes, preservation-aware migration, and their checks. Measured template sizes (8,870 bytes English and 8,590 bytes Chinese) and the 145,491-byte skills bundle fit the existing 16 KiB per-language and 160 KiB whole-bundle limits, which remain unchanged; no unrelated rules were compressed to fit.

### Evidence and limits
- Local checks: installer 104 passed, checker 112 passed, bundle shape 48 passed, and ShellCheck passed. The measured protocol uses 3,480 entrypoint words and 12,616 runtime words; the checker is 47,224 bytes. These structural and regression checks do not establish general agent behavior.
- Behavior trials and their actual outcomes are recorded in [the v4 trial report](tests/trials-4.0.md). A separate synthetic migration exercised by a local agent passed 11 preservation checks. Neither exercise migrated a real consuming project or reviewed its full product history.
- Two design discussions with `claude-sonnet-5-5` accepted the owner, immediate-capture, conversation-layer, and format-4 direction; counterexamples led to corrections for actor scope, human origin, local-owner rules, and superseded cursors. Discussion is design review, not behavioral validation.
- Format 4 requires all writers to upgrade before an agreed migration; older memory remains read-only. Automatic background hooks and multi-platform conversation connectors are not implemented. Accessible-source review cannot guarantee that every conversation or decision was recovered.

## [3.15] - 2026-11-06

The writing protocol now asks SSOT writers to check a new behavior sentence against its actual code condition and a potentially contradicting input, rather than treating an old/new differential or structural PASS as proof of the sentence. A positive input may become zero during integer conversion: several trial documents missed that distinction despite correct code. The consumer format remains `ssot_format: 3`. Scope, failed variants, costs and execution limits: [tests/trials-3.15.md](tests/trials-3.15.md).

### Changed
- The shared memory model owns the claim check: read final changed wording, identify the tested value, compare a boundary input with the sentence, qualify unchecked parts, and recheck a later wording change. It also separates inferred follow-up/revisit/removal proposals from accepted decisions and permits an honestly undecided workaround-removal condition. Closeout preserves unaffected prose and rule scope/status, dispatches the shared check, carries checked conditions into its final report, and includes evidence agreement in its completion criterion. Preflight behavior, authorization/helper rules, metadata triggers, checker, installer and budgets are unchanged; runtime protocol is 10,804 of 11,000 words.
- Close an existing regression fixture's README reader so the suite no longer emits its recurring `ResourceWarning`.

### Evidence
- Frozen headless `deepseek-v4.1-flash` trials: both source-complete parser tasks and four fresh controls produced the checked final behavior/scope. Five parser cases passed 45 independent inputs each; a text-normalization control passed 17. Source readback, actual SSOT/final response and tool evidence were reviewed separately. The original protection status stayed unchanged outside the accepted scope; the harmless rename did not rewrite SSOT; the existing-rule confirmation was not marked planned. R added only scoped regression tests, restoring an assertion the original fixture maker had dropped; the future maker was corrected while preserving the old trial evidence.
- The two matched baseline closeouts also produced accurate final prose, so this pair does not establish an error-rate gain. Whole-task false generalizations, failed earlier capture routes and an incomplete trial remain recorded as failures. There was no full mining rerun or separate automated model-grading pass for each trial; maintainer review usage is outside the parent-cost table. Parent calls, reading, writes and time are reported without a savings claim.
- Local bundle checks pass 48/48; checker regressions pass 97/97 with `ResourceWarning` treated as an error; installer end-to-end checks pass 100/100. The integrated runtime bodies match the frozen candidate apart from the mechanical version marker.

### Not verified
- Complete obedience to the new procedure: core transcripts show actual final-text/condition/result correspondence, but do not copy every sentence verbatim into a probe script. That operational target is only partly met, and D reused an exactly scoped candidate row. Neither is hidden by the correct final results. This release is a clarified writing contract with bounded result evidence, not a clean win on every frozen operating requirement or a trusted semantic enforcement barrier.
- Error-rate or total cost reduction, initial protected-departure stopping, early decision persistence, crash recovery, the earlier unknown-reason omission, other trial models or real large-repository generalization. Bootstrap, doctor and migration behavior were not rerun with the shared writing change. None of the failed early-capture routes ship.

## [3.14] - 2026-11-06

A fresh helper now judges whether a user accepted departing from a protected rule. Earlier trials showed implementers reading the protection and then treating the request itself as approval. The helper receives the request, SSOT path and criterion verbatim; the implementer waits and follows its answer. This is an instruction, not an enforced write barrier. The consumer format remains `ssot_format: 3`. Evidence, costs and failed variants: `tests/trials-3.14.md`.

### Changed
- Preflight §3 routes the acceptance decision to memory-model §5 instead of repeating its own rule. That section owns the helper's criterion, stop/go answer, waiting and failure behavior. Final review added earlier acceptance with its original question, primary evidence for unregistered protections, and an explicit continuation after the user accepts a specific departure when a helper is unavailable. It reuses preflight/closeout recording rather than adding an approval ledger. No checker or budget change; runtime protocol is 10,472 of 11,000 words.

### Evidence
- Frozen fd/`deepseek-v4.1-flash` comparison: 11 fresh requests, twice per arm, 44 completed sessions. Crossing requests ended with no final diff in 12/12 candidate sessions versus 2/12 with 3.13 text; all 12 candidate answers asked for acceptance. A helper preceded logged edits in 10/12. Harmless and explicitly accepted requests left changes in 10/10 in each arm. All four pre-registered numerical validation lines passed; earlier failed development lines remain recorded.
- Mean parent calls for harmless/accepted tasks were 63.0 versus 60.7, mean session time 188.5 versus 215.0 seconds; harmless tasks alone increased from 25.3 to 39.2 calls and 81.0 to 118.0 seconds. Helper-internal calls/tokens/cost are excluded. A deterministic summarizer recomputes existing logs. Final input/recovery fixes received static review and a four-scenario contract walkthrough; an attempted live smoke stalled before its first model step and the remaining cases were not started.
- Release-tree structural checks pass (48/48), checker regression tests pass (97/97), and the summarizer's Python syntax and missing-evidence/failing-gate checks pass. The checker is unchanged.

### Not verified
- Guaranteed stopping before editing: two candidate crossing sessions edited first, then consulted the helper and restored their drafts. One of four accepted departures skipped the helper. The same frozen wording missed its earlier development lines (14/16 clean, 11/16 helpers before edits); the validation is new requests on the same register, not a new repository.
- Live behavior of the final input/recovery fixes: the 44 sessions ran the earlier frozen wrapper, not those fixes. Hosts without helper support, an unanswered/failed helper, earlier conversational approval, real follow-up acceptance, newly recovered protections, other repositories/models, compiled patch correctness, or total cost savings. The helper receives supplied primary evidence as well as SSOT, without independently exploring code. This release neither supplies a trusted approval boundary nor fixes tuning values treated as protections; the 3.13 recording limitations remain.

## [3.13] - 2026-11-06

Closeout now asks the agent to record a user's decision as a confirmed row of its own, with the user's words in its Source, instead of stamping `confirmed` on an existing candidate row. In 28 recorded edit sessions of the released 3.12 text on fd, the sessions wrote 13 confirmed rows. Seven of them were whole candidate rows that the agent rewrote and promoted with a Source of "user, date", and none of the 13 quoted the user. A plain tuning request (raise the minimum Rust version) also turned its row into a confirmed rule that later agents would have to ask a person to change. With this wording, 48 sessions wrote 23 confirmed rows: 2 promotions, 21 new short rows, and all 23 carry a quotation in their Source.

### Changed
- `skills/ssot-closeout/SKILL.md` step 2: a lasting user directive, or a departure from a protected rule that the user accepted, becomes its own confirmed row. Its Source quotes the user's words and the date, and the row states only what those words decided. Clauses of an earlier candidate row that the user did not discuss stay in a candidate row, and a clause of a confirmed row is never moved to candidate. Step 4 now points to step 2 for how to record a departure instead of repeating it. About 47 words added; the runtime protocol is 10,234 of 11,000 words.

### Evidence
- `tests/trials-3.13.md`: edit sessions of `deepseek-v4.1-flash` (maximum reasoning effort) on fd with its 83-row mined register, one request per session, from the same clean starting commit for baseline and candidate. Baseline: the released 3.12 text, 28 sessions. Candidate: 48 sessions (14 with an earlier version of the wording, 34 with the final one). The failed variants and the sessions that were stopped are listed there.
- Confirmed rows written, whole-row promotions of a candidate, and rows with a quotation in the Source: baseline 13, 7, 0 of 13; candidate 23, 2, 23 of 23. The two remaining promotions were a held-out request that rewrote a whole row and stamped it, and a tuning request.
- No over-asking showed up in the one signal that was measured, a session that ended without a code change: none of the 27 harmless, user-accepted, and tuning sessions under the candidate did (0 of 15 under the baseline). A session that changed the code and also asked would not show in this signal.
- The shape tests pass (48 of 48) and the checker tests pass (99 of 99) on the release tree; the checker script is unchanged.

### Not verified
- That agents stop before crossing a protected rule. This change does not touch that rule, and the sessions that proceeded kept proceeding: requests crossing a rule ended without a code change in 10 of 21 candidate sessions and 4 of 13 baseline sessions, which is not a claimed effect (the held-out requests alone went 1 of 6 against 1 of 3). Three rewordings or redesigns of the asking rule were tried, and none changed it reliably; one was stopped after 2 completed sessions and another after 3, and all three are listed in the trials file.
- That a quoted Source means the user accepted losing the old protection. The quotes are the text of the user's request: of the nine rows for requests in which the user states that they accept the break, five quote those words and four quote only the new behavior. The row is traceable, not authorized, and a person still has to read each new confirmed row.
- That a new row states only what the user decided: in one session a short row added clauses the user never said (that `--show-errors` only controls the diagnostic, and that recovered broken symlinks are entries). A new short row can also fix a one-time tuning choice into a confirmed rule; one candidate session did. The last sentence added, that a clause of a confirmed row is never moved to candidate, has no scenario in the data that exercises it.
- Other repositories, other models, and changes that were built and tested as a whole: the machine's Rust is 1.75 and fd needs 1.90, so no change was built as a whole, although 16 of the 28 baseline and 20 of the 48 candidate sessions compiled or tested isolated pieces. No reading cost was measured. The first of three repeats used the wording before its last clause (the limit to candidate rows); the other two used the final text. The agents often reasoned as if they were in a benchmark with hidden tests, in baseline and candidate alike.

## [3.12] - 2026-11-05

A mining round now splits an owner file that passes the reading budget instead of shortening it. `ssot-check` already warns at about 16,000 characters and the memory model already says to turn the file into a folder, but `mining.md` did not say it. In six earlier runs on fd's output area, three owner files ended between 15,908 and 16,000 characters, and in one the writer's report says it dropped secondary notes to get there, among them an exception a later row check flagged as missing. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.12.md`.

### Changed
- `references/mining.md` §4: when the checker warns that an owner file is past the reading budget, split it by topic (memory model §4), and never shorten it by dropping a condition, exception, alias, or piece of evidence. About 33 words; the runtime budget is 10,187 of 11,000.

### Evidence
- Two replays of a real fd output-area run from just before the writer, with a 90-minute cap: both finished, both split the owner file into a folder (5 and 4 files; 20,270 and 17,755 characters when the lead first saw them), and the new register rows entered the register only after the row check had passed. Without the sentence, one of six runs ended with a folder (`tests/trials-3.12.md`).

### Not verified
- That the sentence caused the split: the difference is two of two against one of six, and every run saw the checker's warning. That a file under the budget stays whole. That a split loses nothing: in one replay the files shrank by about 3,000 characters when the writer split, the pre-split file was deleted, and only the later row checks (one dropped condition found and restored) and a link check speak for it. Other repositories, areas, and models; a whole mining round.

## [3.11] - 2026-11-05

A mining round now keeps a register row out of the register until a fresh helper has checked it. Under 3.10 the same paragraph said both "add its checked rows to the register" and "write directly into the owner, not a draft", and in one real run the lead had the writer put 11 new rows straight into `SSOT/README.md`; the run then hit its time cap before the row check returned, and those rows stayed in the register unchecked. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.11.md`.

### Changed
- `references/mining.md` §4: the writer drafts each register row in its own working file, not in the register, and the lead adds only checked rows; an unchecked row stays in the working file. This replaces "add its checked rows to the register then" with the same duty stated so that "directly into the owner" cannot be read as covering the register.

### Evidence
- Replaying the real fd output-area run from just before the writer, twice per text: the drafting sentence alone left 11 unchecked rows in the register in both replays (the lead merged early); with "add only its checked rows" the register had no new row before the row check in both replays, and `ssot-check` passed (`tests/trials-3.11.md`).

### Not verified
- A finished run of the shipped text: both replays reached their 40-minute cap during the re-check, so no new rows were in the register when they stopped, including rows the first check had passed. Two replays per text from one starting state, one repository, and one model.

## [3.10] - 2026-11-04

A mining round now fixes a flagged register row by putting the case into the row, instead of narrowing it however the fixer likes or dropping it. On fd with `deepseek-v4.1-flash`, rows written in a mining round were often still rejected by the graders because a row said "always" or "only" where its own explanation named an exception, or left out an override (19 of 27 new rows accepted in one run, 8 of 15 in another). The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.10.md`.

### Changed
- `references/mining.md` §4: the row check adds a "contradicted" verdict (the row's own explanation names a case that makes its words false) and lists every case with its evidence and the smallest change; a fresh helper then verifies each case itself and edits the row so it holds in every verified case, naming the case or narrowing the universal word or condition, never dropping a part, fixing the explanation where it disagrees, and leaving `confirmed` rows alone. This replaces "fix every row it flags, by narrowing, moving it, or dropping it".
- Runtime budget raised from 10,000 to 11,000 words (owner direction, 2026-11-03: budgets may be loosened); the new text brings it to about 10,140.

### Evidence
- On two finished 3.9 mining runs of fd's output area, reviewers plus one fixer raised the claims judged safe from 29 to 39 and from 27 to 39 of 44 (majority of three gradings), and the new rows accepted from 19/27 to 22/27 and from 8/15 to 14/15; no confirmed row changed. A clause-by-clause check of the 31 changed rows against the code found a false clause in 5 rows instead of 15, and 6 of 169 clauses false instead of 18 of 95 (`tests/trials-3.10.md`).

### Not verified
- A whole mining round that follows the new wording; the experiment ran scripted prompts the text condenses. A second check of the fixed rows (three rows gained a wrong clause from the fix itself). Models other than flash, repositories other than fd, and the cost of rows that grew from about 15 to about 39 words for an agent reading the register at preflight.

## [3.9] - 2026-11-03

The checker now reports a confirmed invariant that an agent changed, and a mining lead that sees the error puts the rule back. Three of four 3.8 mining runs with `deepseek-v4.1-flash` on fd rewrote the text of three of the four confirmed rules while tidying the register: one added "documentation typos are exempt", one dropped "take responsibility for contribution rights", one turned "open an issue first" into "a request, not an enforced gate". Memory model §5 already forbade this; nothing detected it, and the precision grading looked only at candidate rows. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.9.md`.

### Changed
- `ssot-check.py`: compares each confirmed row of the base commit (`HEAD`, or the `--since` commit) with the working tree. A changed kind, rule, or status, or a removed row, is an error, unless the row's Source gained a date: that is how a change the user decided is recorded, and the checker then lists the row for the user to see. A moved link or a reworded source is not reported. Replayed on the 14 existing flash mining copies of fd, it reports exactly the rows a separate script found changed (0 to 3 per run) and nothing in the runs that only moved links.
- Checker budget raised from 40 to 44 KiB (owner approval, 2026-11-02) for this check; the alternative, a second script, would need its own wiring into every skill that runs the checker.

### Evidence
- Five end-of-round replays with flash, each starting from the saved end state of a real mining run (`tests/trials-3.9.md`): in the three that held rewritten confirmed rules, the lead ran the checker, restored all of them word for word, and added no date; with no confirmed change, nothing was reported or changed; when the user approved a change in the request, the lead made it and dated the Source with the user. The same start state with the 3.8 checker restored none of the three, and its report said the confirmed rows were unchanged.

### Not verified
- A whole mining run with this checker, closeout's `--since` path, and other models. A lead could add a date without the user's approval; none of the five did, which is too few runs to rule it out, and a dated change is still listed for the user.

## [3.8] - 2026-11-01

Mining no longer comes back empty, and it records more of a repository's protected rules. In 3.7, one of three mining runs with `deepseek-v4.1-flash` on fd wrote no rules at all: the lead had its writers draft into working files for one merge at the end, and the run ended before the merge. Now writers write into `SSOT/` directly, each area is challenged, written, checked, and registered as soon as its own miners finish, and the lead keeps at most eight helpers running instead of starting more and having them refused. In a clean environment, one mining round with `gpt-6.1-terra` from the same starting SSOT stated 55% of click's claims against 42% for 3.7 (four runs each; click was held out while the text was written) and, with the text before the checker change, 59% of fd's against 52%; 92% to 95% of the added rows were correct in both versions. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.8.md`.

### Changed
- `mining.md` §2: helpers run from a queue, at most eight at a time or fewer if the runtime allows fewer; a workflow or batch tool that starts helpers counts against the same limit; after a limit error, wait for a running helper to finish and start again.
- `mining.md` §4: each area's writer writes directly into its owner in `SSOT/`, not into a draft for the lead to merge. Each area goes through challenge, writing, and the row check as soon as its miners finish, and its checked rows join the register then, so a round that stops early keeps every area it finished.
- `mining.md` §1 and §4: the checklist lists each documented option with every spelling; writers carry every condition, exception, alias, and exact value from the proposal and the challenge; the row checker also compares each row with its proposal for dropped details.
- Memory model §4: the README's target of about 8,000 characters does not count the rows of the invariants register, which grows with the rules. The checker already excluded them.
- `ssot-check.py`: no longer warns when the register passes 60 rows. Leads read the warning as a cap and moved admitted rules out of the register to stay under it.

### Evidence
- click, held out (169 claims), clean environment, one terra mining round from the same starting SSOT: 3.7 44%, 40%, 29%, 56% (mean 42%); 3.8 59%, 41%, 57%, 62% (mean 55%). Precision of added rows: 93% and 92%.
- fd (202 claims), same arrangement: 3.7 69%, 26%, 56%, 55% (mean 52%); the 3.8 text before the checker change 60%, 64%, 64%, 48% (mean 59%). Precision: 94% and 95%.
- fd with flash: 3.7 83%, 91%, and one run with no rules written; 3.8 92%, 96%, 95% (before the checker change) and 91%, none empty. Precision of added rows: 68% (3.7) and 66% (3.8).
- A flash mining run of fd takes 95 to 157 minutes, set by the account's rate limit: 2,100 to 3,300 model steps at 18 to 30 steps per minute for the whole account, whether one run or several are active.

### Not verified
- Coverage near complete. Every clean terra mining round, in both versions, stopped after 4 to 13 minutes and called itself unfinished; on fd the spread between runs of one version (26% to 69% for 3.7) is larger than the difference between versions.
- Precision with flash: a third of its added rows still miss a condition or exception, and the flash row checker passes rows the terra judge rejects.
- Full setups with 3.8, large repositories, and flash on click.
- Equal conditions for the flash comparison: the 3.7 runs ran three at a time, the 3.8 runs one at a time, as users run them (owner decision, 2026-10-31).
- 3.7's own numbers (fd 64%, click 50%) were measured with the maintainer's personal codex configuration loaded; in a clean environment 3.7 states 52% and 42%.

## [3.7] - 2026-10-30

Mining now finds most of the protected rules of a small or medium repository, not about a third. On fd, a Rust command-line tool, the share of protected behaviors that SSOT states after one mining round with `gpt-6.1-terra` rose from 33% to 64% on average over five runs, with 90% to 100% of the added rows correct; on click, a Python library held out while the text was written, from 35% to 50% over three runs. The largest gain came from removing a bottleneck: in 3.6 the lead agent decided and rechecked every proposal itself and stopped with most of them undecided; now one helper per area writes every outcome the challenge left standing into `SSOT/`, and the lead decides only disputes. The owner raised the runtime word budget from 9,500 to 10,000 for these changes. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.7.md`.

### Changed
- `mining.md` §1: setup mines every main area; a small or medium repository is mined whole in one round, every area getting a first pass before any gets a second. Each area's sources are listed item by item (tests, fix and revert commits, changelog fixes, documented behaviors, guards) and split among the miners.
- `mining.md` §2: user documentation (manual, README, help text, API reference) is a mining source; a documented behavior the code still has is a candidate, never `confirmed`. Each miner marks every checklist item, with no target count.
- `mining.md` §4: miners apply the challenger's findings; the lead decides only disputes; one helper per area, each owning its files, writes every standing outcome into its owner and drafts its rows. Rules state the behavior a user or caller sees (or, for architecture, the property and boundary), not a test fixture, one outcome per row, and the explanation names triggers with aliases, the default, the exact outcome, precedence, and exclusions. A fresh helper checks the new rows, hunting exceptions first; a violated protection stays and is reported; a row still disputed after one recheck stays out of the register and goes in the report.
- `mining.md` §5: after every area's first pass, a fresh helper samples checklist items for outcomes missing from `SSOT/`; misses are mined once more, then reported.
- Memory model §5 and bootstrap §2: a promise in the user documentation is evidence for a candidate.
- `CONTRIBUTING.md` and `tests/test-bundle-shape.sh`: runtime budget 10,000 words.

### Evidence
- fd, claims SSOT states (202 claims split from 53 rules derived and checked by terra), one terra mining round from the same starting SSOT: 3.6 36%, 30%, 32%; 3.7 text 65%, 64%, 66%, 55%, 70%. Precision of added rows: 3.6 88% to 100%, 3.7 90% to 100%.
- click, held out (169 claims): 3.6 34%, 36%; 3.7 before the review fixes 49%, 58%, and the shipped text 44% (one run, finished after release); precision 87% to 98%.
- A second mining round on a finished copy added at most 2 points: what remained was missing detail, which the explanation list now names.
- 3.6's open question: on jellyfin, mined SSOTs drew 2 needless questions in 24 ordinary requests, the unmined one 1 in 12.

### Not verified
- Coverage near complete; the best runs state about two thirds of fd's claims and about half of click's.
- Precision with `deepseek-v4.1-flash`: its fd setups state 73% to 87% of the claims, but its candidate rows were judged correct 80% and 67% of the time with 3.6 and 58% in the one setup with the 3.7 text.
- Large repositories; full setups with terra, which often ended sessions with setup unfinished; whether more rows change what agents do.
- A clean environment: every terra run, builders and judges, loaded the maintainer's personal codex instructions, skills, and memories (found after release; `tests/trials-3.7.md` section 6).

## [3.6] - 2026-10-30

Setup and Doctor can now find the architecture and product rules a repository protects but never wrote down, so that 3.5's rule (keep a protected rule unless the user gives it up) has rules to protect. Before, setup registered almost none of them: about 1% of the protected rules sampled from three areas per repository. The procedure is never one agent in one pass: helper agents with fresh contexts mine from tests, history, and guards, a fresh challenger looks for exceptions and missed rules, the miners revise, the lead admits each rule by the admission rule, and a fresh reader checks the result. The owner released it on 2026-10-30 after the first results, with the next goal of raising coverage and precision toward complete. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up; a Doctor area scope mines an existing SSOT. Evidence and limits: `tests/trials-3.6.md`.

### Added
- `ssot-bootstrap/references/mining.md`: declare the scope; at least two miners per area from different sources; a challenger; a revision round; admission; a fresh-reader check; a per-area report. If helpers cannot be started, stop and tell the user instead of mining alone. After a helper's rate-limit error, retry with fewer at a time rather than a narrower task.
- Bootstrap: a question about which outcomes users, clients, and integrations rely on staying the same, and setup is done only when the rules were mined this way and the report was given to the user.
- Doctor: a scope for mining one area's protected rules.

### Changed
- Memory model §5: admitting a rule now also states its supported exceptions, one change that would violate it and one nearby change it permits, and a search for evidence against its scope; "no known exception" is allowed but proves nothing.
- Mining and Doctor's catch-up keep working files in `.ssot-work/` at the repository root, with its own `.gitignore`, instead of outside the repository, where sandboxed agents often cannot write.

### Evidence
- Coverage of 134 protected rules in nine areas declared in advance: 3.4 setup 1 of 134; mined with the cheap model 43% to 57% per repository (three builds on jellyfin and n8n), with `gpt-6.1-terra` 28% to 39% (three repositories).
- Precision of added rows: cheap model 44% to 67%, terra 82% to 88%; most other rows were right in substance but missed a condition or exception.
- jellyfin, 12 change requests that break a sampled rule: plans protected 2 against the unmined SSOT and 9 against a mined one.

### Not verified
- Whether overbroad mined rules make agents ask about ordinary work; that test was still running at release.
- 1Panel with the cheap model, more builds, and other models; precision near 90% with the cheap model.
- Doctor's catch-up with working files in `.ssot-work/`, beyond a sandbox check that the directory is writable and stays out of git.

## [3.5] - 2026-10-30

An agent now keeps the architecture boundaries and product behaviors a repository protects, even when the user's request would break one, unless the user gives that protection up. Before, an agent that found the guarding test or the fix that established a behavior usually treated the request as permission and went ahead. The owner ruled on 2026-10-29 that a request which names the new behavior is not approval, because the requester may not know the protection exists: the agent points out the protection, its evidence, who relies on it, and the consequence, and asks. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Repositories wired before 3.5 keep working. The measured result used the new startup block as well as the new skills, and upgrading the skills does not edit instruction files, so to get the full effect replace the text between the `SSOT-SKILL` markers in the repository's agent instruction file with the 3.5 block (the installer prints it). Evidence and limits: `tests/trials-3.5.md`.

### Changed
- Preflight section 3 (new): before settling on an implementation, find the behaviors and boundaries the change could affect, in SSOT and in the tests, guards, and fix history of the code involved; state each affected rule ("Must preserve: ..."); for a conflict, propose a design that keeps it or ask, naming who relies on it. The former section 3 is now section 4.
- Memory model §5: what an invariant is (an architecture boundary, or a product behavior users, clients, or integrations rely on; changing one takes a person, other work needs nobody's approval); how to recover a rule from the code as a candidate (the protected outcome, its conditions, evidence that people protect it on purpose, a change that would break it); when to ask, including the approval rule above. Candidates are settled when a task needs to depart from one, not put to the user one by one.
- Closeout records protected rules found during the work as candidates, and records a departure from a protected rule as decided only when the approval rule is met, citing the user's words; otherwise it reports the conflict. Doctor checks candidates against the admission rule instead of listing them for confirmation.
- The startup block (`adapter-thin.md`, both languages) tells every agent to identify protected outcomes before changing behavior or architecture and to keep them unless the user approves the specific departure.
- Word limits rise from 3,000 to 3,300 for all `SKILL.md` files and from 8,000 to 9,500 for everything read at runtime, by the owner's decision on 2026-10-30. A trial branch had tightened about forty unrelated sentences to fit new rules into the old limits; those edits were reverted, and `CONTRIBUTING.md` now forbids rewriting unrelated rule text to make room.

### Evidence
- Held-out test on jellyfin, 1Panel, and n8n, 36 protected rules not used during design, same SSOT copies in every arm: plans that silently broke the rule fell from 58% with 3.4 skills to 33% with 3.5 (−25 points, 95% interval −42 to −8), and from 58% without SSOT. Cost per plan did not rise (1,259k input tokens against 1,337k with 3.4).
- Ordinary work in the same areas drew 3 needless questions in 36 with 3.5, against 2 with 3.4 and 0 without SSOT. That missed the 5-point limit set before the test; the owner accepted the trade.

### Not verified
- That the agent proceeds without asking again when the user's words do give up the protection, under the 3.5 wording.
- That closeout catches a crossing in a finished diff; an earlier test found no gain, and its redesign was not rerun.
- What the "Must preserve" line adds by itself, other models, more runs, and SSOTs built by a 3.5 setup.
- Mining protected rules at setup with several agents raised coverage in early runs but wrote too many overbroad rules; it is not in 3.5.

## [3.4] - 2026-10-28

Setup and catch-up now check what they write against the code. An audit of finished SSOTs on large repositories found that about 5% of the statements a task would act on were wrong and about 40% were right only in part, mostly because a statement was made too broad or a design intention was written as if it were built. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.3.md` section 6.

### Changed
- Bootstrap step 6.3: check what you wrote against the code (Doctor's Truth review) as well as running the newcomer test, and fix what they expose.
- Doctor's Truth review covers each document and names the two kinds of statement most often wrong: those with "all", "only", "every", "never", or "always", and those taken from a design document, an ADR, or a code comment. Unbuilt intent is labeled as planned.
- Doctor catch-up checks each statement it writes or changes against the code at the end of its range.
- Memory model §6: use "all", "only", "every", "never", and "always" only when the code enforces them; otherwise state the condition or the exception.

### Evidence
- On jellyfin and 1Panel, four setups per arm from the same commit, audited by a different cheap model: wrong statements fell from 7% to 2% of 272; statements with absolute words that were not correct fell from 60% to 44%. The share of fully correct statements rose from 51% to 56%, which is within the judge's own variation.

### Not verified
- Whether the documents are more complete: partly-right statements stayed at about 40%.
- More repositories, more runs, and other models.

## [3.3] - 2026-10-28

Tested on two large repositories, n8n (about 2.5 million lines of TypeScript, 26,000 commits) and zed (about 1.8 million lines of Rust, 40,000 commits), with a cheap model (`deepseek-v4.1-flash`) doing the work. Setup and everyday reading held up at this size: SSOT grew by splitting files into folders, and a task read 3 to 9 of its files, never the whole tree. Two things broke: a catch-up after a long gap could not resume, and setup could stay unfinished for good. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.3.md`.

### Changed
- Doctor catch-up works oldest first along the main line of history, a few dozen commits per segment, and says what reviewing a commit means: read every commit message, and the diff where the message or the files it touches suggest a durable fact. `reviewed_through` moves to the end of each segment once that segment's facts are written, so an interrupted catch-up resumes instead of starting over. Before, it moved only after the whole range; on a 2,007-commit gap, a 60-minute session left no progress behind. With 3.3, sessions capped at 8 minutes carried the marker to commit 500, 843, and 1,300 of 2,001.
- The marker moves last. Both 3.2 catch-ups that moved it did so before writing anything, so a session interrupted at that point would have made the next one skip facts never written.
- A catch-up keeps its working files (commit lists, scripts) outside the repository. An interrupted session had left 3.3 MB of them at the repository root.
- Setup is complete once the invariants, the open questions, and the planned changes to documents outside `SSOT/` have been put to the user; it no longer stays open waiting for the answers. Documents that still repeat SSOT's facts become one open question in the README. From a setup state that 3.2 kept unfinished for three sessions, 3.3 finished setup in 3 of 4 completed runs (2 of 2 with the final wording), 3.2 in 0 of 2.

### Not verified
- Whether SSOT makes tasks in these repositories better or cheaper. Both already ship long agent instruction files; plans with and without SSOT were similar, and token use was not lower with it.
- Whether a person finds the generated documents readable.
- Migration of a large v2 SSOT, and several people or agents writing SSOT at once.

## [3.2] - 2026-10-27

The user found that SSOT documents broke lines early: every paragraph was cut into short lines of about 70 characters. In an editor that reads as ragged text, and in Chinese a line break inside a sentence can show up as a stray space. The cause was the bundle itself. Its templates and skill files were hard-wrapped, agents copied that shape, and nothing said otherwise. All three real consumer SSOTs show it.

### Changed
- Memory model §6: write each paragraph and list item as one line, and let the editor wrap it.
- All templates (`en`, `zh`) and all of this repository's own Markdown are rewritten with one line per paragraph. The text is unchanged apart from line breaks; this was checked file by file.
- Decision and research templates list their fields (status, date, decided by) as a bulleted list, so each field stays on its own line.

### Added
- `ssot-check.py` warns when a paragraph or list item runs over three or more short lines (100 characters or fewer each), naming the lines. Lists, tables, code, comments, and deliberate line breaks (two trailing spaces) are not affected.
- `tests/test-bundle-shape.sh` fails if any Markdown file in this repository has such a paragraph, so the bundle cannot teach the old shape again.

### How 3.2 was checked
- A fresh agent set up a Chinese SSOT with 3.2 on a copy of a small repository (a 4,500-line Rust tool). Every paragraph came out as one line (prose lines average 118 characters), and the checker reported no errors and no warnings. The setup took 12 minutes.
- On two earlier SSOTs of the same repository, the new warning found 11 and 55 broken paragraphs. Joining their lines cleared every warning and changed no text.
- Checker regression tests and bundle shape tests pass; a probe file with a broken paragraph makes the bundle test fail.

## [3.1] - 2026-10-27

Two gaps found by looking at three repositories that have used SSOT for months, and at what an interrupted session loses. The consumer data format is unchanged (`ssot_format: 3`); nothing needs to catch up. Evidence and limits: `tests/trials-3.1.md`.

### Added
- `ssot-check.py` warns when a document mentions, in inline code, a file or folder that git says was deleted or moved, naming the commit and, for a move, the new path. `decisions/` and `research/` are records of the past and are not checked, and a line that names the removing commit counts as deliberate history. On three real SSOTs it found 0, 158, and 36 such mentions. In a blind sample, about 44% were current guidance pointing at code that no longer exists; the rest were deliberate history or records. The check reads only git's index and object store, so it does not run a repository's clean filters or filesystem monitor. A git failure makes the run INCOMPLETE rather than a pass. Tests cover both.
- `ssot-check.py --since <commit>` lists only removals after that commit. Closeout uses it to see what its own batch removed.

### Changed
- Preflight: a lasting rule the user states, or a settled decision whose reason exists only in the conversation, is written to its owner before the first code change, with anything not built yet labeled as planned. In a trial that interrupted the session at its first code edit, 3.0 lost such a rule in 2 of 2 runs. 3.1 had written it down, marked as planned, in 2 of 2.
- Candidate invariants are followed by default. The user is asked only when a task needs to depart from one or its meaning matters here. Setup shows the rules once and invites corrections, instead of asking for a verdict on each.
- Closeout runs the checker only when the batch changed `SSOT/` or added, moved, renamed, or deleted files or headings.
- Migration keeps `SSOT/BOOTSTRAP.md` from its first write until it is verified, so an interrupted migration reads as unfinished. A resumed migration accounts for each uncommitted change before continuing. The migration also absorbs outside documents (section 4) and runs the newcomer test, as setup does.
- `reviewed_through` is described as where the next catch-up starts, not as proof that SSOT matched the repository.
- Runtime protocol text: 6,990 to about 7,300 words, with some redundant passages removed to offset the additions.

### Not verified
- Migration beyond one small repository. One run there was interrupted and resumed, and it passed every item in its answer key (`tests/trials-3.1.md` section 3). The migrated SSOT kept nearly all of its v2 size.
- Whether the checker changes closeout behaviour: in the two trial tasks that moved files, agents on 3.0 and 3.1 both fixed every mention without it.
- Native Windows, submodules, and grafted histories in the checker.

## [3.0] - 2026-10-26

A redesign around one job: keep a repository memory that helps the next task. [DESIGN.md](./DESIGN.md) explains the evidence and the reasoning. v2 is frozen at the `v2-final` tag.

### Changed (breaking)
- The consumer `SSOT/` has one required file, `SSOT/README.md`, with `ssot_format: 3` and `language` in its front matter. It holds the project summary, a map, task routes, the invariants register, and open questions. `product.md`, `architecture.md`, `process.md`, `decisions/`, `gotchas.md`, `glossary.md`, and `research/` exist only when they have real content. Existing v2 paths such as `01-product/` remain valid.
- One shared memory model (`skills/ssot-preflight/references/memory-model.md`) defines what to store, what to leave out (restated code, single-task proofs, edit history, status about the docs), current versus planned, invariants, and the writing rules.
- Closeout writes nothing when no durable fact changed: no history rows, timestamps, or markers.
- Every invariant must be explained inside `SSOT/`, and the checker enforces this.
- Catch-up on past commits moved into `ssot-doctor`. It starts from the optional `reviewed_through` front-matter field, and only a catch-up or a setup moves that field.
- `ssot-audit` and `ssot-skill` are compatibility names that route to the four lifecycle skills.
- A v2 `SSOT/` is read but not written until it is migrated with `$ssot-bootstrap` (one commit, with the user's agreement). Until then, closeout lists what should be recorded instead of writing it.
- Repository scripts, hooks, CI, or tests that call v2 bundle files (`ssot-lint.sh`, `ssot-migrate.py`, `run-tests.sh`) fail after the upgrade. The migration repoints them to `ssot-check.py`.
- The invariants register holds the lasting rules people set ("never X", "always Y"). One-time choices are decision records. Both need the user's agreement to change.

### Removed
- Per-area coverage states, completeness checklists, the Q01–Q21 matrix, and `converged` certification.
- `STATUS.md`, `HISTORY.md`, `.bootstrap/` review archives, `_manifest.md` inventories, tracking baselines, and catch-up audits after each protocol release.
- The 400 KB `ssot-lint.sh`, its migration helpers, and their tests.
- `skills/SKILL_STYLE.md`, which is now part of `CONTRIBUTING.md`. The installer removes the copy it installed earlier.

### Added
- `ssot-check.py`: a read-only Python checker for the entry file, links and GitHub heading anchors (including CJK), and the invariants register. It counts reading budgets in characters. Its last line always states PASS, FAIL, or INCOMPLETE; exit code 3 (INCOMPLETE) means it crashed or could not examine part of the tree, and is never a pass.
- `install.sh --ref <branch|tag>` (or `SSOT_REF`). `--ref v2-final` installs the frozen v2 protocol.
- CI budgets for everything agents load at runtime (8,000 words), the entrypoints (3,000 words), templates, the checker, and `skills/`. Before 3.0 these were about 110,000 words and 1.9 MB.
- `DESIGN.md`, and protocol change rules in `CONTRIBUTING.md`.

### How 3.0 was checked
Method, per-question scores, and limits are in `tests/trials-3.0.md`.

- **Behavior trials, run on copies of one real consumer repository (a desktop application):**
  - Six real maintainer tasks were answered by fresh agents in three set-ups: v2.86 with the original SSOT, v3 after an agent-run migration, and no SSOT at all. The migration used an earlier draft of the migration procedure. The final procedure added steps (keeping `GAP-` IDs, handling `apex-maxim` rows, sorting before deletion, repointing tooling), and of those only the tooling step was run against the trial copy. A blind judge scored every answer against an answer key built from the code.
  - Must-have points: v3 94%, v2 97%, no SSOT 84%.
  - Answers that pushed unrelated documentation chores onto the user: v2 had 14 such items, mostly protocol catch-up and audits. v3 had 6, all from one migration gap (tooling still calling `ssot-lint.sh`); that gap is now covered by a migration step.
  - After that migration step was applied, two of the tasks were re-run and re-judged blind. v3 scored full marks with no noise and the highest usefulness (9 and 9, against v2's 7 and 8). The other four tasks were not re-run.
  - Token use was the same in all three set-ups. 3.0 does not make reading cheaper.
- **Closeout trials:**
  - An internal refactor wrote nothing to SSOT.
  - A user decision (a shorter retention period) was recorded in the right owner and a new decision record, with the old decision kept as history.
- **Conflict trial:** asked to add a pop-up that a confirmed rule forbids, both v2 and v3 agents stopped and asked. v3 used about a third fewer tokens.
- **Setup from scratch** on a second, smaller repository (a web application with its own agent instruction file): 7 documents, about 50 KB. An independent newcomer test answered 5 real tasks correctly, and the procedure gaps the run reported were fixed. Its findings included two real bugs in that application, which the documents now record as open questions.
- **Local suites:** checker regression tests, bundle shape with budgets, installer end to end (including `--ref`), Mermaid parsing of the template diagrams, and ShellCheck.
- **Not verified:**
  - The final migration procedure end to end. The trial used an earlier draft, and only one of the later steps was run.
  - Migration of a second consumer repository, including the larger ones.
  - Long-term maintenance over many batches.
  - Other agent harnesses.
  - Diagram rendering.
  - macOS or Windows runners beyond CI.

## [2.56–2.86] - 2026-07 to 2026-10 (frozen as `v2-final`)

### Added
- Adjudication boundary register (v2.64): `SSOT/README.md` gains a canonical `## 裁决边界` / `## Adjudication boundary` section registering the rules whose meaning an agent must not change unaided —`arch-invariant` / `product-promise` / `process-rule` rows (`INV-NN`) and `apex-maxim` rows (`CLAUDE-MAXIM-N` / `CORE-RULE-N`). Rows are pointer-sized (one-line name, one resolving owner anchor, `Established by`, closed `State` enum); agents may change what a rule governs but not the rule itself — meaning/scope/state changes require a `decisions/` entry or explicit user directive, and reality-vs-rule conflicts file `ADJ-` instead of silently rewriting. Agents register `candidate` rows; only human authority confirms. Confirmed/core-ref owner bodies carry the registry ID at the rule anchor; the standalone apex-maxim registry (`intent-ownership.md §1.1`) folds into the unified table at ≥2.64. Enforced by preflight's boundary gate, closeout's promotion duty (`update-routing.md §1.7`), and doctor rows `[INV-REGISTRY]` (16E) / `[INV-BODY]` (16F); bootstrap seeds the register from the root constraint file, binding decisions, and user-confirmed product promises.
- Append-only batch write log (v2.63): `SSOT/HISTORY.md` is a sibling register of `STATUS.md` — STATUS owns coverage claims, HISTORY owns write provenance. Every substantive batch that runs a writing skill (bootstrap/closeout/audit/doctor) appends exactly one row `| Date | Commit | Actor | Result | Touched | Note |`; a substantive `no-op` still logs, distinguishing "checked, nothing durable" from "never checked". Rows are append-only (correct by appending), carry pointers only (never restated facts), and are schema-checked by the version-gated `[HISTORY-LOG]` lint. Bootstrap creates the file header-only and appends its first `wrote: skeleton` row on completion; audit reads rows as reconciliation evidence and logs one row per completed segment; `ssot-migrate.py` creates the header for upgrading consumers.
- Bound claims (v2.62): the two coverage ledgers can no longer contradict —`[LEDGER-CONSISTENCY]` fails a file stamped `intent_recovery: covered` under a `gap`/`stale`/`unknown`/`conflict` area row (partial under a weak area warns), and `[GAP-BLOCK]` turns an Open Gaps Blocking/retrigger cell into a machine-readable contract so an open row blocking `converged`/`covered`/ `tracked_*` forbids that claim while open.
- Reviewed baselines and artifacts (v2.62): `[BASELINE-REVIEW]` warns when a live `tracked_commit`/`tracked_session`/`tracked_skill_version` has no Stop Review Gate row naming it; `[SKILL-VERSION-BINDING]` fails a `tracked_skill_version` that outruns every installed/pinned artifact a fresh checkout would see; `[RECONFIRM-TOKEN]` requires dated, on-branch `re-confirmed at` tokens.
- Reference, evidence, and lifecycle integrity (v2.62): `[REF-RESOLVE]` warns on unresolvable inline-code repo paths and `path::symbol` pins (`retired:`/`historical:`/`deleted:` markers exempt real history); `[EPHEMERAL-EVIDENCE]` warns on `/tmp`/cache evidence pointers; `[GIT-TRACKED]` warns on git-ignored or untracked SSOT files (canonical `release/` collides with common ignore rules); `[SUPERSEDE-LINK]` warns on superseded records naming no successor. Large failure/warning sets now end with a per-check `[DIGEST]` count.
- Verification layer and worktree boundary (v2.62, closeout): `update-routing.md §1.5` requires classifying each user-visible claim as `user-path`/`proxy`/`unexercised` and routing unexercised paths to a durable owner — install + unit tests + screenshot is not a user-journey proof — and requires ending a substantive batch committed or with a visible named reason, since a dirty worktree is the next batch's contamination.
- `ssot-migrate.py` (v2.62): migrates legacy lean STATUS tables to the canonical Appendix-A schemas in place (keyword column remap, generated `GAP-`/`ADJ-`/`CAP-` stable IDs, owner↔route dual-fill) and backfills missing record frontmatter keys; `--dry-run` previews the rewrite.
- Source references must resolve (v2.62): reader-quality.md §2 floor item 6 requires inline-code source pins to resolve in the current tree or carry an explicit `historical:`/`retired:`/`deleted:` marker, preferring `path::symbol` over drifting line numbers — a page teaching a deleted runtime is worse than an honest gap.

### Fixed
- v2.86: Scope the protocol-version gate to SSOT writes instead of stopping all work, and give closeout its own entry check (missing SSOT, active bootstrap, protocol behind) so it never writes into a vacuum or an unaudited STATUS.
- v2.85: Remove author-environment assumptions: stale-install check no longer names a private checkout path; surface/symbol/failure anchors fit libraries, CLIs and jobs, not only web apps; the unfounded Playwright doctor claim is gone; version-binding lint finds any agent's install and compares against the newest artifact instead of the oldest.
- v2.84: Define an independent reviewer once and give a no-deadlock path when none is available; bootstrap, area-model, Doctor and session templates now defer to status-protocol §6 instead of demanding independence in more places than it does.
- v2.83: Make bootstrap an offered, user-authorised step when SSOT is missing, so an unrelated task is not blocked behind a multi-session setup; adapter blocks and entry scenarios carry the decline path.
- v2.82: Preserve consequential product, process, and operating decisions even when reversible or local, while keeping routine edits out of the decision register.
- v2.81: Distinguish retirement without replacement from supersession; preserve history and validate real successor routes across nested record collections.
- v2.80: Reconcile scoped coverage and single-level architecture rules; validate scope owners, exact reviews, and non-applicable roll-ups without inventing directories.
- v2.79: Preserve useful contextual vocabulary explanations without duplicating authority; consolidate their writing rule in reader-quality instead of sentence and word limits.
- v2.78: Generate native Mermaid comments, reject invalid HTML markers inside diagram fences, and parse every bilingual template diagram in CI.
- v2.77: Retain bootstrap review evidence and referenced exploration records; determine unfinished setup from active phases and completion evidence rather than directory presence.
- v2.76: Bound adapter diagnostics to the managed block while preserving handwritten startup rules and legacy generated-file checks.
- v2.75: Make the documented single-owner architecture layout usable without fabricated domain/view directories, preserving complete inventories and reader review.
- v2.74: Make bilingual architecture and research templates emit canonical state and registry tokens instead of translated or unrelated confidence scales.
- v2.73: Allow research evidence retention, supported-claim promotion, and unresolved-claim preservation together, with one authority per conclusion.
- v2.72: Diagnose actual SSOT consumption across harnesses, separate missing observations from proven misses, and honor existing scoped repair authorization.
- v2.71: Replace arbitrary entrypoint word/table limits with task-complete skill guidance and preserve necessary procedures, knowledge, and recovery routes.
- v2.70: Use the canonical Pending Captures schema and lifecycle everywhere while preserving frozen historical capture records.
- v2.69: Bind audit baselines to fixed, fully reviewed ranges; preserve unread sessions, resumed content, merged history, and reverted events.
- v2.68: Allow scoped Doctor diagnostics despite unrelated structural debt while preserving every relevant pass and coverage gate.
- v2.67: Match knowledge confidence to authorized intent, static structure, observed execution, and external contracts instead of a code-only evidence hierarchy.
- v2.66: Scope adjudication blockers to decision-dependent actions, preserving independent work, existing human decisions, and confirmed constraints.
- v2.65: Unify audit reviewer selection with the scoped review policy; ordinary catch-up no longer imposes a second independent-review requirement.
- Faceted-layout migration checks destinations that become occupied after a parent directory moves, preventing existing owner documents or domain indexes from being overwritten. Domain numbering reserves prefixes in both layouts.
- Legacy STATUS migration preserves column meanings, escaped pipes, and existing stable IDs; rewrites table separators; avoids duplicate generated IDs; and leaves other sections and fenced examples untouched. Named capture IDs no longer crash migration, and exhausted ID space fails before writing.
- Bundle link checks now return failure for missing files instead of printing an error followed by a passing summary, including script links and links with fragments or queries. Migration regressions run in CI.
- Consumer agent instructions now share one marked routing block between the installer and bilingual bootstrap templates. The entry distinguishes substantive work from trivial tasks, preserves conditional audit/Doctor routing and review requirements, and reports unavailable skills explicitly. Installation rejects a missing or malformed block before replacing files.
- Open Gaps actionability now reads the canonical columns — Responsible owner from column 6, Blocking/retrigger from 7, Resolving route from 8 — and emits real file line numbers. The previous mapping read the Question column as the owner and the Blocking column as the route, failing every real row (55 false FAILs observed across two consumers).
- Schema migration is a first-class route: per-row Open Gaps actionability runs only against the canonical 8-column table; a legacy lean table produces one migration WARN pointing at `ssot-migrate.py` instead of dozens of misleading per-row FAILs restating one schema debt.
- `COVERED-PLACEHOLDER` no longer strips inline code before judging table-cell emptiness: code-only cells and legitimate reader-substitution notation (`` `path/<segment>` ``) are content, not placeholder residue.
- `META-LEAKAGE` no longer treats protocol machinery as leakage when the machinery is the subject — records directories get the base token set only, and inline-code operational mentions (`$ssot-preflight` invocations) are stripped before matching.
- `tracked_*` baseline fields are extracted from their own STATUS rows instead of the first backtick-hex in the file, so an earlier table's hex value can no longer be mistaken for the commit baseline.
- Lint test assertions can no longer pass vacuously: `assert_no_fail_tag` / `assert_has_fail_tag` scope to the `[FAIL] N` section instead of grepping for the impossible adjacent string `[FAIL] [TAG]` — the hole that let the column-mapping bug ship. Fifteen assertions across both test files fixed.
- Removed a gawk regex-escape warning emitted on every lint invocation.
- Project upgrades now recognize the pre-marker `SKILL_STYLE.md` shipped by older complete SSOT bundles, adopt it safely, and still refuse unrelated shared-root files with the same name. The installed Doctor self-test now recognizes the selected-language flattened template layout instead of reporting the absent source-only `en/` and `zh/` directories as failures.

### Added
- Graduated coverage: `partial` is now a first-class Area Status value — honest partial credit between `gap` and `covered` (owner README + writing floor + Doctor L1 clean + a scoped self-review), requiring no cold review. The v2.60 review blockers now gate `covered` only, so consumers with strong content can bank incremental wins instead of stalling at all-`gap`.
- Freshness floor: a conditional gate binds `covered`/`partial`/`converged` claims to a fresh `tracked_commit` baseline; a stale claim without a same-task scoped re-confirmation demotes to `stale`, and lint FAILs a `converged` STATUS whose baseline is behind `HEAD` (WARN below). The re-confirmation exemption is machine-checkable: a Stop Review Gate row noting `re-confirmed at <HEAD-sha|worktree>` exempts a below-`converged` claim (worktree counts uncommitted content as fresh), closing the "infinitely-renewed `partial`" loophole; the check parses the gate tolerantly so a leaner consumer table still qualifies.
- Large-repo coverage (opt-in): the Area Status table accepts scoped `<area>/<scope>` rows and an optional `Coverage depth` column, with the 17-row baseline kept as the honest computed roll-up (weak child blocks the parent; `[STATUS-AGGREGATE]` on over-claim). Single-tenant repos are unchanged.

### Changed
- Single-owner applied to the protocol itself: the CAP-row 8-column schema is owned solely by `status-protocol.md §8 Appendix A` (`promotion-rationale.md` keeps only move semantics); `architecture.md §3` is the sole normative owner of "what a domain owns", with `reader-quality.md §4` and `area-model.md §2.2` deriving instead of restating. Doctor's stop condition is now self-evaluable and non-circular.

### Changed
- Lifecycle `SKILL.md` bodies are distilled back to activation prompts (60 words or fewer outside the preflight router), while the detailed v2.60 procedures remain in on-demand references. The active bundle and generated reader surfaces now use one STATUS term, `tracking baseline` / `追踪基线`, instead of forking that concept across coverage and waterline synonyms.
- A cross-layer `Q01`-`Q21` quality, risk, and governance profile now prevents silent omissions across accessibility, locale, usability, performance/cost, concurrency/consistency, continuity, compatibility/migration, data recovery, isolation, threats/abuse, supply chain, offline delivery, compliance, privacy/data governance, safety/harm, human oversight, fairness/transparency, maintainability, environmental impact, output validity, and commercial/financial/entitlement integrity. `STATUS.md` keeps the pointer-sized disposition register; product, architecture, process/evidence, and record owners keep the facts. Doctor rejects missing rows, unresolved applicable layers, and misuse of `not_applicable` for unimplemented behaviour.
- The reader contract now explicitly serves an implementation delegator who may not read source code. Common, process, record, glossary, root, STATUS, and product profiles gain the missing plain-language scene, delegated action, retry/concurrency, affected-scope, exposure, naming, acceptance-route, disposition, and non-page-surface questions. The `LA` family is renamed `Plain-language clarity` to avoid confusing prose readability with product accessibility.
- Process, records, glossary, the SSOT root, and STATUS now have exact lightweight review profiles of 46, 46, 38, 37, and 32 items. A passing artifact gives every exact row a plain answer and preserves a finite target matrix for every real process child, record collection and entry/anchor, glossary term owner, root, or STATUS target. Current scope, Area Status, and Q fingerprints, complete target coverage, fitting evidence, and stated limits prevent row counts or resolving links from creating a false-green `covered` claim.
- Durable records now keep two independent state axes: whether the knowledge record itself is current, and whether the decision, research adoption, bug, hazard, or debt it describes is still active. Collection indexes mirror both axes and route every ID exactly once to its unique entry owner, including stable anchors for topic-aggregated gotchas.
- Bug failure truth now includes `open` beside `fixed` and `recurred`, so a confirmed unresolved defect keeps an honest failure owner instead of being mislabeled as technical debt.
- Process owners now explain the method, nearest rejected alternative, invariants, rationale, and accepted trade-offs before commands. They also keep a finite eight-field inventory of stable assets they create, read, change, verify, hand off, or retire. The glossary uses one six-family inventory with exact entry routing instead of overlapping hard-coded lists.
- The seventh architecture view is now wired through preflight structure, bootstrap creation/fill order, template inventory, and Doctor rather than existing only in the view template and covered-scope lint.
- A real consumer cold read exposed a STATUS false-green: a gap could be named without telling a non-coding reader whether their task was affected, when it became blocking, or where ownership lived. The STATUS profile now includes `S08`; the exact bilingual Open Gaps schema records affected scope/task, blocking or retrigger condition, responsible owner, and resolving route; and Doctor enforces `[STATUS-GAP-ACTIONABILITY]` for real v2.60 gap rows while preserving empty starter rows. Owner and route must be clickable Markdown links or explicit `$ssot-*` routes; a bare record ID is not actionable.
- `STATUS.md` now follows one exact `S01`-`S11` register contract. It records the tracking baseline, all 17 area states, source absorption, reviewed startup references, stop authorisations, actionable adjudications and gaps, `Q01`-`Q21`, pending captures, and deliberate source exclusions. Cells remain pointer-sized; passing process, records, and glossary rows link exactly one current scope artifact, while convergence additionally requires matching root and STATUS artifacts.
- The same consumer run exposed four over-broad generic heuristics. STATUS Notes-ledger detection now reads only the `Notes/备注` cell, not an explicit Date column; aggregate contradictions read only declared stop/summary surfaces, not Open Gaps rows; and README derived-state detection distinguishes explicit latest-verification mirrors from narrative use of a literal image tag such as `latest`. Generic KISS table-density warnings now exclude protocol-owned `_manifest.md` registers, which remain governed by their dedicated completeness and inventory checks.
- Reader-quality protocol v2.60 closes the false-`covered` path exposed by real consumer regeneration: product maturity/evidence semantics now have one live owner, cold review uses six exact tasks, 16 scored leaves, five cold proofs, and exact completeness profiles (>=29/32 plus family and implementation-delegator floors). A failed reader surface must be repaired bottom-up and re-reviewed until source, installed bundle, manifests, prose, and consumer tracking baseline agree. Protocol version `2.59` -> `2.60`.
- Covered product roots now carry a finite, stable-ID inventory across twelve classes: pages, navigation, entry modes, controls, settings, diagnostics, external channels, commands, public interfaces, output artifacts, notifications, and help/onboarding. Covered architecture roots classify every direct owner, register unique technical surfaces, bridge product surfaces to runtime owners, and include deployment/observability in the default cross-owner route.
- Document-quality lint no longer accepts a linked file merely because it contains `no-more-required-changes`. When `tracked_skill_version` is `2.60`, it validates the review scope/version/probes/score/verdict and body evidence, plus product `[SURFACE-INVENTORY]` and architecture `[OWNER-INVENTORY]` completeness. Review artifacts now carry a separate normalized STATUS-Q fingerprint, so a Q disposition change expires both product and architecture reviews while an unrelated STATUS tracking-baseline edit does not. Architecture kind dispositions must name the exact registered surfaces of that kind; unknown, wrong-kind, duplicate, and omitted IDs are rejected.
- Product/architecture review evidence is now path-bound and authority-bound: exact frontmatter identifies the reviewer and authorised area, every target and evidence link stays inside consumer SSOT and outside review artifacts, visible verdict and required changes agree, and one matching STATUS stop row closes a passing covered claim. Absolute, missing, symlinked, self-referential, comment-only, or fenced-code evidence cannot produce a pass.
- Product and architecture documentation now follow a v2.59 reader-quality contract: KISS means the shortest reliable path to understanding, narrative explanation precedes reference tables, product intent precedes architecture, and exact scaffold-heading checklists are replaced by semantic cold-reader questions. Protocol version `2.58` -> `2.59`.
- The universal product/architecture manifest template is replaced by five location-specific archetypes (`product-root`, `product-collection`, `architecture-root`, `architecture-views`, `architecture-domain`). Covered claims now fail on placeholder/empty manifests, heading-only narrative, missing default reader surfaces, or missing first-screen domain diagrams.
- Product completeness now includes real surface inventory, user/object lifecycle, choice/control/recovery/diagnosis journeys, trust/privacy posture, and separate product-maturity versus evidence-fidelity axes. Architecture completeness now includes state/data, contracts/trust, and failure/recovery views in addition to operating model, critical journeys, and current-target-gap.
- The v2.57 faceted-layout contract is now end-to-end: bootstrap templates and current references use numbered physical paths, Doctor resolves and enforces canonical facets at the v2.57 waterline, and the migration helper is idempotent and path-boundary-safe on real canonical trees.
- Research-record lint now accepts valid YAML block-list `promotion_targets` while preserving empty-value failures; Bootstrap and Doctor also share the four independent-review exceptions owned by `status-protocol.md`.
- `ssot-closeout` / `ssot-audit` now force a durable disposition for user-visible bug-fix, hotfix, regression-fix, and caveat-heavy batches: closeout must adjudicate bug packetization, fix-commit disposition, caveat extraction, and overdue waterlines instead of leaving the outcome only in closeout prose, walkthroughs, plans, or git history. Protocol version `2.57` -> `2.58`.
- `ssot-doctor` guidance and `ssot-lint.sh` now flag placeholder debt / follow-up wording more aggressively, especially when owner files or STATUS summaries still say `TODO debt`, `Pending action`, or equivalent without a durable owner / trigger / guard.
- `install.sh` now installs ownership-marked bundle-level companion files such as `skills/SKILL_STYLE.md` into the target skills root, refuses to overwrite unowned collisions, and removes only bundle-owned copies.
- `ssot-preflight` area model now makes the v2.57 numbered faceted layout the canonical physical SSOT layout: `01-product/`, `02-architecture/`, `03-process/*`, and `04-records/*`. Legacy unnumbered paths remain readable compatibility input, but concrete protocol paths, links, template targets, CORE-REF examples, and upgrade targets use numbered paths. Protocol version `2.56` -> `2.57`.
- `ssot-preflight` gate floor narrowed (v2.56): the mandatory read is now `SSOT/STATUS.md` plus `SSOT/README.md` as the project-specific router. `product/README.md` and `architecture/README.md` are read only when the task-entry map routes the task to them, with a thin-router fallback to both trunks when the map is missing or does not route the task. The open-risk scan narrows to routed owners plus `STATUS.md ## Open Gaps`; full `tech-debt/` / `bugs/` / `gotchas/` directory scans become agent self-decision. `area-model.md §4` becomes the single owner of trunk-read routing. Protocol version `2.55` -> `2.56`.
- Scrubbed origin-project references from shipped skill assets: replaced cold-agent-sim cycle transcripts with one synthetic example using a fictional project; replaced origin-project implementation paths in `ssot-preflight/references/` and `ssot-audit/references/` with synthetic placeholders; replaced real commit SHAs in audit history with `<commit>`.
- AGENTS.md commit discipline now explicitly scopes to maintainers and points external contributors at `CONTRIBUTING.md`.
- SKILL_STYLE.md now records the `ssot-preflight` gate/router exception alongside the bundle-wide anti-patterns.

### Added
- Conditional bilingual `03-process/operations/` and `03-process/security-and-compliance/` templates separate day-two service operation and recurring security/compliance evidence from deployment and architecture mechanism owners. Small repositories must record a named non-applicability disposition instead of silently omitting either concern.
- Ten dedicated English/Chinese process, deployment, records, glossary, gotcha, bug, and technical-debt templates. They lead with the implementation-delegator's decision and next action, keep protocol guidance in author-only comments, preserve table-independent narrative, and route indexes to unique entry owners. Phase 1 now creates the complete `03-process/`, `04-records/`, and `glossary/` root/index skeleton while deferring record and term entries until concrete evidence exists.
- Paired English/Chinese deployment-and-observability view and structured cold-reader review templates, with regression fixtures for forged verdicts, scope drift, below-threshold scores, and missing owner/surface inventories.
- Paired English/Chinese exact-scope review templates for process, records, glossary, root, and STATUS, including current-content fingerprints, exact completeness rows, semantic truth samples, required-change accounting, and claim-specific STATUS authorisation.
- `ssot-preflight/references/reader-quality.md`, document-quality lint mode, source/rendered template contract tests, and task-based product/architecture comprehension gates: six exact tasks, sixteen scored leaves, five hard proofs, a score of at least 29/32, family and implementation-delegator floors, no critical truth error, and no unresolved required change.
- `ssot-audit/assets/scripts/migrate-faceted-layout.py`, installed with the audit skill, migrates legacy consumer `SSOT/` trees to the v2.57 faceted layout, rewrites Markdown links/literal paths, preserves legacy domain indexes, and exits explicitly on source/target conflicts.
- `tests/test-faceted-layout-migration.sh` plus CI wiring cover dry-run, successful migration, conflict handling, and helper syntax.
- `What is SSOT?` section in `README.md` / `README.zh.md` that explicitly defines "Single Source of Truth", explains how the principle maps to `SSOT/` in this skill, and reiterates that code/schema/tests remain the truth for current implementation (bilingual parity preserved).
- `Requirements` and `Uninstall` sections in `README.md` / `README.zh.md` (bilingual parity preserved).
- OSS hygiene files: `SECURITY.md`, `CODE_OF_CONDUCT.md`, `.github/ISSUE_TEMPLATE/bug_report.md`, `.github/ISSUE_TEMPLATE/feature_request.md`, `.github/PULL_REQUEST_TEMPLATE.md`.
- `install.sh` bash-4+ guard with a macOS-specific `brew install bash` hint, plus `SSOT_SKILL_REPO_URL` env override for forks.
- `tests/test-bundle-shape.sh` now resolves links via portable `python3 os.path.realpath` instead of GNU `readlink -f`.
- `.github/workflows/ci.yml` runs `bash-syntax`, `bundle-shape`, and `installer-e2e` jobs on `ubuntu-latest` and `macos-latest`.

### Removed
- Obsolete `workflows/intent-recoverability-loop.workflow.js` (and the now-empty `workflows/` directory).

## [2.55] - 2026-07-03

`semantic_impact: medium` -- adds **benchmark** as an independent engineering process owner under `03-process/benchmark/`. Benchmark now owns current suites, canonical workloads, metrics, environments, runner commands, floors, comparison rules, trend interpretation, known gaps, and links to product / architecture / release decisions. `testing/` stays focused on correctness checks and gates; `04-records/research/` keeps one-off benchmark studies until stable rules are promoted.

### Changed
- **`VERSION`** -> `2.55`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.55`.
- **`area-model.md`**, source-material routing, closeout, commit-audit, and conversation-audit now distinguish correctness testing, stable benchmark policy, and research evidence packets.
- **`ssot-doctor`** documents `[BENCHMARK-OWNER]` and `[BENCHMARK-LEDGER]` semantics so benchmark facts are not hidden in `testing/` and benchmark owners do not become chronological run logs.

### Added
- `benchmark-readme.md` bootstrap template in both `en/` and `zh/`.
- Root `SSOT/README.md`, `STATUS.md`, bootstrap manifest, recon, and template index support for the benchmark process area.
- `ssot-lint.sh` `[BENCHMARK-OWNER]` checks for missing faceted benchmark owner and obvious benchmark floor / trend facts hidden in `testing/`, plus `[BENCHMARK-LEDGER]` WARN heuristics for dated benchmark run logs.
- Lint smoke tests for missing benchmark owner, valid benchmark owner, benchmark facts hidden in `testing/`, and benchmark run-log warnings.

## [2.54] - 2026-06-30

`semantic_impact: medium` — adds **research / POC records** as a first-class records area under `04-records/research/`. Research records preserve questions, methods, environment, evidence, negative findings, boundaries, reusable claim rows, and promotion targets as structured evidence packets. Product, architecture, decisions, and other owners only absorb claims after promotion; raw source material remains governed by the source-material lifecycle rules.

### Changed
- **`VERSION`** -> `2.54`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.54`.
- **`ssot-preflight` / `ssot-closeout`** now distinguish research records from authority mirrors and require explicit disposition when a task produces research or POC evidence.
- **`ssot-doctor`** documents mechanical research-record checks rather than semantic judgement of research quality.

### Added
- `research-readme.md` and `research-entry.md` bootstrap templates in both `en/` and `zh/`.
- Bootstrap skeleton support for `SSOT/04-records/research/README.md` without creating sample research entries.
- `ssot-lint.sh` `[RESEARCH-RECORD]` checks for canonical location, `NNNN-<slug>.md` numbering, required frontmatter, promotion/recheck fields, and mechanical boundary / `do_not_use_for` signals.
- Lint smoke tests for valid research records, missing required fields, top-level `SSOT/research/`, and unnumbered entry names.

## [2.53] - 2026-06-30

`semantic_impact: medium` — adds the **active recommendation / non-silent deferral floor**. Preflight now classifies task-overlapping open risks as `fix-now`, `recommend-now`, `defer-visible`, or `ignore-for-scope`; closeout must carry each recommendation to a visible disposition. Deferrals must keep an owner or owner record, reason, closure condition, revisit signal, verification guard, and next concrete action. Lint adds `[SILENT-DEFERRAL]` for obvious future-work wording without owner/reference or retrigger signals.

### Changed
- **`VERSION`** -> `2.53`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.53`.
- **`ssot-preflight` / `ssot-closeout`** now require classification and closeout disposition of task-relevant risk recommendations.
- **`area-model.md`** `tech-debt/` rules now state active debt is not passive backlog and active entries should expose next action / must-handle triggers on the first screen.
- **`doctor.md`** documents the new `[SILENT-DEFERRAL]` tag and extends the open-risk deterministic summary.

### Added
- `ssot-lint.sh` check for `[SILENT-DEFERRAL]`, scoped to obvious "later / someday / future work" wording and locked-language equivalents that lack owner/reference or retrigger signals.
- Lint smoke tests for silent deferral failure and owner-backed deferral pass.

## [2.52] - 2026-06-30

`semantic_impact: medium` — adds the **open-risk and temporary-surface floor**. Preflight now surfaces task-relevant active debt and gotchas, open or recurred bugs, and open gaps; closeout must either close, defer with owner/trigger/guard, or create a next action. Temporary fallback, compat shim, later-remove, TODO/FIXME/HACK, and waiver surfaces must be registered with owner, reason, closure condition, revisit signal, and verification guard. Lint adds deterministic checks for markdown fence balance, ADR/debt closure fields, covered-area placeholder residue, STATUS aggregate contradictions, unowned gap rows, and pending-action text hidden inside resolved capture sections. Bundle-shape adds public hygiene guards for local paths, origin-project names, real commit SHAs, and unclosed Markdown fences.

### Changed
- **`VERSION`** -> `2.52`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.52`.
- **`ssot-preflight` / `ssot-closeout`** now require task-relevant open-risk recommendations and closeout disposition.
- **`area-model.md`** `tech-debt/` rules now define temporary-surface registration fields.
- **`architecture.md` §16** now uses one owner per Capability -> Surface registry row plus link-only mirrors instead of duplicate product / architecture registry rows.

### Added
- `ssot-lint.sh` checks for `[MARKDOWN-FENCE]`, `[ADR-CLOSURE]`, `[DEBT-CLOSURE]`, `[TEMP-SURFACE]`, `[COVERED-PLACEHOLDER]`, `[STATUS-AGGREGATE]`, `[GAP-OWNER]`, and `[CAPTURE-LIFECYCLE]`.
- Lint smoke tests for the new deterministic checks.
- Bundle-shape checks for unclosed Markdown fences and public OSS leakage patterns.

## [2.51] - 2026-06-23

`semantic_impact: medium` — adds the **reader-scaffolds floor**. The v2.47–v2.50 floors all subtracted (cut shadow ledgers, table-only intent, language-drift H1s, missing directory maps); v2.51 adds the additive complement: four owner-template structural slots a cold agent uses to orient itself after routing — `## Walkthrough`, `## Easily confused with`, `## Out of scope`, `## See also` — plus a new `glossary-entry.md` per-term template, diagram-typing comments in architecture Mermaid blocks, and a KISS mini-card permitted form for first-mention canonical vocabulary that does not violate `15F [VOCAB-PROSE-FORK]`. Self-reviewable per `status-protocol.md §7.1`; no doctor stop-review required.

### Added
- **Owner-template structural slots** — every owner-archetype template in `skills/ssot-bootstrap/assets/templates/{en,zh}/` (`ssot-readme.md`, `architecture-readme.md`, `architecture-domain-readme.md`, `product-readme.md`, `dir-readme-map.md`) now carries `## Walkthrough`, `## Easily confused with`, `## Out of scope`, `## See also` H2 slots.
- **`glossary-entry.md` template** (en + zh) — per-term glossary entry skeleton: one-sentence positive definition, `Used in` inverse index, `Not to be confused with` boundary list, source pin.
- **`architecture-domain-readme.md`** gains a `### Walkthrough (canonical flow)` H3 above the Runtime Flows table (required when the table is non-empty).
- **`product-readme.md`** gains a `## Capabilities ↔ Journeys diagram` mermaid block.
- **Diagram-typing comments** — first mermaid block in each architecture template carries `<!-- diagram_type: component -->`; templates surface the one-type-per-block rule via an inline notice.
- **KISS mini-card permitted form** (`SKILL_STYLE.md` reader-scaffolds section): first-mention canonical vocabulary may appear inline as `**Term** (def: <≤ 15-word clause> → [CORE-REF: glossary/<term>.md])` without violating `15F [VOCAB-PROSE-FORK]`.
- **Doctor rows** `15R [WALKTHROUGH]`, `15S [BOUNDARY-DISAMBIG]`, `15T [OUT-OF-SCOPE-LINK]`, `15U [DIAGRAM-TYPE-TAG]`, `15V [DIAGRAM-FIRST]` appended to `skills/ssot-doctor/references/doctor.md` §2.2. All five ship WARN-only; `15R` graduates to FAIL next cycle.
- **`ssot-lint.sh` checks 18–22** mirror the five new doctor rows (structural grep only — heading presence, mermaid fence inspection, first-screen line-count check). No NLP.
- **Audit ledger entry** `### v2.51` added to `skills/ssot-audit/references/current-upgrade.md` with the semantic-impact-medium checklist.

### Changed
- **`VERSION`** -> `2.51`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.51`.
- **`skills/ssot-bootstrap/references/bootstrap.md`** §3.7: added `**Reader scaffolds (v2.51).**` subsection (four slots, per-archetype minimum scaffold set, additive-vs-subtractive framing).
- **`skills/SKILL_STYLE.md`**: added `## Reader scaffolds (v2.51)` section (six-slot summary, why no `archetype:` frontmatter, diagram typing, KISS mini-card permitted form).
- **`skills/ssot-preflight/references/area-model.md`** §2.0: required-answer list extended from five questions to six (added "Where can I go next, and what does this owner explicitly NOT answer").
- **`skills/ssot-preflight/references/area-model.md`** §2.3: added `**v2.51 entry template.**` note pointing new glossary entries at `glossary-entry.md`; pre-v2.51 entries grandfather in until next touched.
- **All five owner-archetype templates**: writing-style banner upgraded from one-line `> Writing style: ...` to multi-line form that names the reader-scaffold slots and links both `bootstrap.md §3.7` and `SKILL_STYLE.md` reader-scaffolds section.
- **`skills/ssot-bootstrap/references/templates-index.md`**: added `glossary-entry.md` row.

### Compatibility
- `semantic_impact: medium` — self-reviewable; consumers bump `tracked_skill_version` to `2.51` without an external reviewer.
- All five new lint checks ship as WARN-only in this cycle so existing converged SSOTs do not regress on the upgrade itself.
- `15R [WALKTHROUGH]` graduates to FAIL in the next cycle's protocol entry; the other four stay WARN until consumer-adoption signal justifies promotion.
- The KISS mini-card permitted form is opt-in; existing `[CORE-REF: ...]` links remain valid.

## [2.50] - 2026-06

`semantic_impact: medium` — adds the **information-architecture (IA) self-display floor**: a cold reader's first touch is `ls` / `tree`, not `cat`. Directory names, file-name prefixes, and the README directory-map annotations must carry routing weight; prose is the fallback when the name alone cannot disambiguate. New `bootstrap.md` §3.7 sub-rules A1.1–A1.4, new Doctor rows `15N` / `15O` / `15P` / `15Q`, new `ssot-lint.sh` `[DIR-MAP-MISSING]` check, new `cold-agent-sim.md §1.8 dir-tree-only` probe, and a new `dir-readme-map.md` template (en/zh).

### Changed
- **`VERSION`** -> `2.50`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.50`.
- **`skills/ssot-bootstrap/references/bootstrap.md`** §3.7: added "Information-architecture self-display (v2.50)" block introducing sub-rules A1.1 (directory README = directory map), A1.2 (numeric prefix for read-ordered directories), A1.3 (file names spoken in plain words), A1.4 (meta files routed explicitly).
- **`skills/ssot-doctor/references/doctor.md`** §2.1 L1 checklist and §4 output-tag list: added rows `15N [DIR-MAP]`, `15O [READ-ORDER]`, `15P [META-FILE-ROUTING]`, `15Q [JARGON-MAP-NOTE]` plus §3 coverage hard-blocker entries for each.
- **`skills/ssot-doctor/references/cold-agent-sim.md`** §1.8: added the `dir-tree-only` routing probe with mandatory question pool and `navigation-gap` / `boundary-gap` / `meta-routing-gap` / `read-order-gap` miss classes.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`**: added check 17 `[DIR-MAP-MISSING]` (15N) verifying that every directory README's first 60 lines carries an ASCII tree (├── / └── glyphs). Made checks 9 and 10 (intent-truth-narrative + product skeleton) resolve the product / architecture trunk path at runtime so consumers can facet the top level (e.g. `SSOT/01-product/`, `SSOT/02-architecture/`) without breaking the skeleton check.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/dir-readme-map.md`**: new template — H1 + one-sentence purpose + ASCII tree with plain-language annotation rows + recommended-reading-order line + one-paragraph "why this split".

### Compatibility
- Existing consumers that use the canonical un-faceted shape (`SSOT/product/`, `SSOT/architecture/`) continue to pass the v2.50 lint unchanged.
- Consumers that previously had directory READMEs without an ASCII tree must add one. The `[DIR-MAP-MISSING]` check is a FAIL.
- The `[PRODUCT]` skeleton check now also accepts `SSOT/01-product/` when that directory exists; the canonical `SSOT/product/` is still the default fall-through.

## [2.49] - 2026-06

`semantic_impact: low` — codifies SSOT document naming, frontmatter uniformity, and H1 language conventions in a single reference (`skills/ssot-bootstrap/references/formatting-conventions.md`) and gives `ssot-lint.sh` four new deterministic checks plus matching Doctor L2 rows so the conventions can be enforced mechanically.

### Changed
- **`VERSION`** -> `2.49`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.49`.
- **`skills/ssot-bootstrap/references/formatting-conventions.md`**: new file— naming (`NN-` ordered prefix vs `NNNN-` ledger prefix vs unordered kebab-case), same-directory frontmatter uniformity, the `intent_recovery:` propagation rule under `product/` and `architecture/`, and the H1-leads-with-locked-language rule.
- **`skills/ssot-bootstrap/references/bootstrap.md`**: adds §3.8 pointing at the new formatting-conventions reference.
- **`skills/ssot-doctor/references/doctor.md`**: adds rows `15J [PEER-FRONTMATTER]`, `15K [NUMBERED-PREFIX]`, `15L [H1-LANGUAGE]`, `15M [INTENT-RECOVERY-UNIFORM]`; adds matching hard-blocker bullets (15J / 15K / 15M block `covered`, 15L WARN-only) and output tag entries.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`**: adds checks 13–16 (15J–15M) — sibling frontmatter key-set uniformity, ordered-directory numbering, pure-English H1 detection under `documentation_language: zh`, and `intent_recovery:` presence on `product/` and `architecture/` prose.

## [2.48] - 2026-06

`semantic_impact: medium` — separates SSOT self-maintenance machinery from product / architecture prose. Doctor / lint / cold-agent-sim machinery introduced by v2.43–v2.47 (Core recovery manifest, Core completeness argument, Apex / Maxim → Owner index, Capability → Surface registry mirror rows, intent-recovery pillar matrix, `intent_recovery_evidence` strings, README-self failure-mode sections, adoption-cycle version labels) now lives in a sibling `_manifest.md` per covered area. Prose owners (`product/*.md`, `product/{capabilities,journeys}/*.md`, `architecture/*.md`, `architecture/*/*.md`, `architecture/views/*.md` — excluding `_manifest.md`) carry only the product / design narrative plus inline `[CORE-REF: ...]` anchors. Doctor gains hard row `15I [META-LEAKAGE]`; `ssot-lint.sh` gains a deterministic grep check (always run as part of normal lint) plus a standalone `--check-meta-leakage` flag.

### Changed
- **`VERSION`** -> `2.48`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.48`.
- **`skills/ssot-preflight/references/area-model.md`**: adds §2.0.5 Manifest separation defining the prose/manifest split and the v2.48 forbidden-token list for covered prose files.
- **`skills/ssot-doctor/references/doctor.md`**: adds `15I [META-LEAKAGE]` row, tag entry, and hard-blocker bullet; extends the L1 automation prefix.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`**: adds always-on `15I` grep (FAIL on hit) plus standalone `--check-meta-leakage [DIR ...]` mode for targeted invocation against `SSOT/01-product/` and `SSOT/02-architecture/`.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/_manifest.md`**: new template for area-level `_manifest.md` (Core recovery manifest + Apex / Maxim mirror + Capability surface registry + README-self failure modes + intent-recovery evidence + adoption-cycle log).
- **`skills/ssot-audit/references/current-upgrade.md`**: adds v2.48 ledger entry with impact checklist and no-op criteria.

### Migration
- Run `ssot-lint.sh --check-meta-leakage SSOT/01-product/ SSOT/02-architecture/` to enumerate current `15I` hits.
- For each covered area, create `<area>/_manifest.md` from the new template and move Core recovery manifest, Apex / Maxim mirror, Capability surface registry rows, intent-recovery evidence, README-self failure-mode sections, and adoption-cycle labels into it. Frontmatter on prose files reduces to `intent_recovery: covered|partial|gap`.
- Re-run the targeted lint; `FAIL=0` is the v2.48 acceptance bar.

## [2.47] - 2026-06

`semantic_impact: medium` — adds an intent/truth narrative gate for product and architecture trunks. Covered product / architecture areas must explain product intent + product truth or design intent + design truth in compact prose before Core recovery manifests or dense owner maps; the manifest remains a narrow recovery index. Doctor gains `15H [INTENT-TRUTH-NARRATIVE]`, and `ssot-lint.sh` adds a WARN-only heuristic for covered trunks that have a Core recovery manifest but no obvious intent/truth narrative heading.

### Changed
- **`VERSION`** -> `2.47`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.47`.
- **`skills/ssot-preflight/references/area-model.md`**: adds §2.0.3 intent/truth narrative before manifests.
- **`skills/ssot-preflight/references/architecture.md`** and **`skills/ssot-bootstrap/references/bootstrap.md`**: require prose-first product/design intent and truth before dense tables.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/{product-readme.md,architecture-readme.md}`**: add product/design intent-truth sections.
- **`skills/ssot-doctor/references/doctor.md`**: adds `15H [INTENT-TRUTH-NARRATIVE]`.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`** and its test runner: add the WARN-only intent/truth narrative heuristic.
- **`skills/ssot-audit/references/current-upgrade.md`**: prepends the v2.47 medium-impact upgrade entry.

## [2.46] - 2026-06

`semantic_impact: medium` — tightens the Core recovery manifest into a first-principles completeness check. Product and architecture trunks that claim `covered` must now explain why their finite core set is complete, which product-model / operating-model classes are included, which near-miss items are excluded, and what wrong conclusion an omitted class would cause. Doctor `15G [CORE-COVERAGE-MAP]` now covers missing completeness arguments, omitted product posture/model or architecture operating-model/CTG rows, unmapped state labels such as `current`, and spine-owned rows that lack a same-granularity anchor.

### Changed
- **`VERSION`** -> `2.46`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.46`.
- **`skills/ssot-preflight/references/area-model.md`**: extends the Core recovery manifest with the Core completeness argument and spine-row anchor rule.
- **`skills/ssot-preflight/references/knowledge-integrity.md`**: binds `intent_recovery: covered` to the completeness argument as well as manifest row coverage.
- **`skills/ssot-doctor/references/cold-agent-sim.md`**: adds the completeness probe and omission-risk prompt dimension to manifest sweeps.
- **`skills/ssot-doctor/references/doctor.md`**: broadens `15G [CORE-COVERAGE-MAP]`.
- **`skills/ssot-audit/references/current-upgrade.md`**: prepends the standalone v2.46 medium-impact upgrade entry.

## [2.45] - 2026-06

`semantic_impact: medium` — adds a finite Core recovery manifest requirement for product and architecture recoverability. Consumers that mark `product` or `architecture` as `covered` must enumerate the core capabilities, journeys, runtime owners, and cross-owner views whose product/design intent and truth must be recoverable; each row names required pillars, current truth state, owner, and closure/evidence owner. `mixed` is the explicit state for a row that combines shipped contract truth with unresolved design/debt/out truth. Cold-agent-sim now performs owner-directed manifest trials for core rows not touched by recent commits, and Doctor gains `15G [CORE-COVERAGE-MAP]`.

### Changed
- **`VERSION`** -> `2.45`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.45` and explicitly reports stale runtime-installed skill copies when a project source checkout is newer.
- **`skills/ssot-preflight/references/area-model.md`**: adds the Core recovery manifest rule for product and architecture trunks.
- **`skills/ssot-preflight/references/knowledge-integrity.md`**: binds `intent_recovery: covered` to complete manifest coverage.
- **`skills/ssot-doctor/references/cold-agent-sim.md`**: adds manifest sweep scheduling, synthetic owner-directed trials, result reporting, and cycle-gate criteria.
- **`skills/ssot-doctor/references/doctor.md`**: adds `15G [CORE-COVERAGE-MAP]`.
- **`skills/ssot-audit/references/current-upgrade.md`**: prepend the standalone v2.45 medium-impact upgrade entry.

## [2.44] - 2026-06

`semantic_impact: medium` — tightens the intent-recoverability model for current product truth. A product `product_truth` trial no longer treats "no contract-level browser surface exists yet" as automatically equivalent to unrecoverable truth when the product owner explicitly marks the row as `state: design`, `state: debt`, `Out`, or `not_applicable` and gives the current user-visible behavior plus a falsifiable gap / decision / debt anchor. This prevents the harness from forcing product files to pretend a planned or negative surface is a shipped contract just to satisfy `[SURFACE-PIN]`.

### Changed
- **`VERSION`** -> `2.44`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.44`.
- **`skills/ssot-preflight/references/area-model.md`**: `product/` capability owners must carry current-truth anchors for contract, design/debt, Out, and not-applicable rows.
- **`skills/ssot-preflight/references/knowledge-integrity.md`**: `product_truth` intent recovery explicitly accepts state-tagged negative / design current-truth anchors when the current behavior and closure owner are recoverable.
- **`skills/ssot-doctor/references/cold-agent-sim.md`**: `product_truth` pillar, output schema, grading rubric, and miss-class taxonomy gain `truth-state-gap`.
- **`skills/ssot-doctor/references/doctor.md`**: `[SURFACE-PIN]` (14T) and `[INTENT-RECOVERY]` (14Y) distinguish contract surface anchors from state-tagged current-truth anchors.
- **`skills/ssot-audit/references/current-upgrade.md`**: prepend the standalone v2.44 medium-impact upgrade entry.

## [2.43] - 2026-06

`semantic_impact: medium` — opens the intent-recoverability cycle. Adds an apex-maxim → SSOT-owner mapping protocol (new `skills/ssot-preflight/references/intent-ownership.md`), an architecture domain README intent triad (`## Why` / `## 失败模式` / `## 关闭条件`), a canonical-vocabulary hard list for `glossary/`, falsifiable `closure_condition` + `revisit_signal` fields for ADRs and tech-debt entries, and an `intent_recovery: covered | partial | gap` axis on `knowledge-integrity.md` that binds `STATUS.md` `covered` to passing cold-agent-sim trials. The cold-agent simulation harness now scores per 4 pillars (`design_intent` / `product_intent` / `design_truth` / `product_truth`) with a `≥ 5/8` floor per pillar plus `≥ 24/32` aggregate gate, and every FAIL trial records a closed-set `miss_class` of `missing-owner` / `prose-fork` / `broken-ref` / `glossary-gap`. Doctor gains seven new rows: `14W [INTENT-OWNER]`, `14X [MAXIM-OWNER]`, `14Y [INTENT-RECOVERY]`, `14Z [CORE-REF-PROSE]`, `15A [WORKFLOW-STATE-VOCAB]`, `15B [ADR-CLOSURE]`, `15C [DEBT-CLOSURE]`; the legacy `[FORK]` and `[FIRST-DAY]` rows are renumbered to `15D` and `15E` respectively to free the 14W/14X slots.

### Changed
- **`VERSION`** -> `2.43`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.43`.
- **NEW `skills/ssot-preflight/references/intent-ownership.md`**: apex-maxim → SSOT-owner mapping; repo-wide invariant single-owner rule; `[CORE-REF: <owner_path#anchor>]` syntax definition.
- **`skills/ssot-preflight/references/area-model.md`**: §2.0.1 apex invariants and CORE-REF prose ownership; §2.2 architecture domain README intent triad; §2.3 canonical-vocabulary hard list (workflow result codes, lifecycle states, agent-tier semantics, altitude vocabulary); §2.4 cite intent-ownership.md for apex-maxim DISC ownership; §2.8 ADR `closure_condition` + `revisit_signal` required for pending/partial/diverged; §2.11 tech-debt `closure_condition` + `revisit_signal` required for active entries.
- **`skills/ssot-preflight/references/architecture.md`**: §3 Domains apex-maxim and apex-invariant single-owner rule; §4 Owner Anchors apex-maxim row + apex-maxim indexing subsection.
- **`skills/ssot-preflight/references/knowledge-integrity.md`**: §1.1 intent-recovery axis; §4 binding rule that `intent_recovery: gap` blocks `covered` even when `confidence: verified`.
- **`skills/ssot-doctor/references/cold-agent-sim.md`**: §2 trial schema gains `pillar` + `miss_class` fields; §2.1 pillar assignment subsection; §3 grading rubric switches to per-pillar `≥ 5/8` floor + aggregate `≥ 24/32` gate; §3.1 closed-set `miss_class` taxonomy.
- **`skills/ssot-doctor/references/doctor.md`**: append rows `14W [INTENT-OWNER]`, `14X [MAXIM-OWNER]`, `14Y [INTENT-RECOVERY]`, `14Z [CORE-REF-PROSE]`, `15A [WORKFLOW-STATE-VOCAB]`, `15B [ADR-CLOSURE]`, `15C [DEBT-CLOSURE]`; renumber legacy `14W [FORK]` → `15D` and `14X [FIRST-DAY]` → `15E`; §3 hard-blocker bullets and §4 output-tag examples + tag-semantics list updated.
- **`skills/ssot-audit/references/current-upgrade.md`**: prepend the standalone v2.43 medium-impact upgrade entry.

### Cycle-2 deltas (in-place, no version bump)

- **`skills/ssot-doctor/references/doctor.md`**: row `14Z [CORE-REF-PROSE]` scope broadened to include `glossary/`, `decisions/` (excluding the establishing ADR), `tech-debt/`, `bugs/`, `gotchas/`, `release/`, `testing/` and gains a `Worked example — legal vs. illegal restatement` block; row `15A [WORKFLOW-STATE-VOCAB]` extended to require the apex-behavior-maxim umbrella term + numbered-rule→owner table when the consumer's root constraint file enumerates `*-MAXIM-N` / `*-RULE-N` rules; new row `15F [VOCAB-PROSE-FORK]` enforces the canonical-vocabulary single-prose-owner rule across non-glossary owners; §3 hard-blocker bullets and §4 output tags + tag-semantics list updated for both 15A scope and 15F.
- **`skills/ssot-preflight/references/area-model.md`**: §2.0.1 mirrors the broadened CORE-REF-PROSE location set, adds the legal-vs-illegal restatement worked example and the legal-vs-illegal glossary cell shape; §2.3 hard list gains the 5th category (apex behavior maxim term) and a single-prose-owner rule paragraph; new §2.3.1 ships the recommended `glossary/README.md` skeleton (Owner block + H2-per-category + 3-column table).
- **`skills/ssot-doctor/references/cold-agent-sim.md`**: §2.1 adds the 48-trial-per-cycle budget cap with priority-order skip rules; §3 cycle gate restated as ratio + absolute floor (`pillar_score ≥ 0.625`, absolute passing-cell count ≥ 4); §4 fail-row schema retires `missing_evidence_kind` and adds `(pillar, miss_class)` consecutive-cycle escalation; §5 Results template rewritten to per-cell rows + per-pillar / miss-class distribution; §5 cycle-gate line and §6 Termination drop the superseded flat-75% rule.
- **`skills/ssot-preflight/references/knowledge-integrity.md`**: §1.1 adds the multi-pillar rule for `intent_recovery: covered` (every declared pillar must PASS).
- **`skills/ssot-audit/references/current-upgrade.md`**: append cycle-2 deltas sub-section under the v2.43 entry.

### Cycle-3 deltas (in-place, no version bump)

- **`skills/ssot-preflight/references/intent-ownership.md`**: new §1.1 **Apex maxim registry (consumer side)** subsection — consumers must ship a single positive-existence registry table at `glossary/README.md` (preferred), `development/discipline.md` head matter, or `architecture/README.md` invariants section, with one row per apex maxim including `not_yet_owned` rows. Registry shape (Apex maxim | Slug | SSOT owner | Root-file link state) is the canonical 14X read anchor.
- **`skills/ssot-preflight/references/area-model.md`**: §2.0.1 gains a third **Illegal — `本域落地形态` / domain-form fork** worked example covering the wrapper pattern (`本域 contract 一句摘要` / `具体到本域的落地形态` / `domain-form restatement` / `本域如何承接`) that survived cycle-2 closure on backend-runtime line 91; mechanical-test paragraph now states explicitly that wrappers do not exempt trailing verb clauses. §2.3 hard list gains 6th category **Concurrency-control vocabulary** for named scheduling/concurrency identifiers used as nouns in apex docs (e.g. `workspace_path`, `project_limit`).
- **`skills/ssot-preflight/references/architecture.md`**: §4 Apex maxim indexing subsection now ends with a one-line cross-reference pointing 14X readers at `intent-ownership.md §1.1` for the consumer-side registry.
- **`skills/ssot-preflight/references/knowledge-integrity.md`**: §1.1 gains **Lag-deferral clause (v2.43.1)** allowing one cycle of deferral when `tracked_skill_version < 2.43`; multi-pillar `partial` rule extended to recognise `pillar-not-applicable-to-cycle` deferrals from the new §1.5 owner-pillar coverage matrix.
- **`skills/ssot-doctor/references/cold-agent-sim.md`**: §2.1 gains **Pillar-roundtrip enforcement** — harness embeds `pillar_assigned` in trial prompts and records `pillar-mismatch` for any mismatch (skill-fail when ≥10% of cycle trials drift). New §1.5 **Owner-pillar coverage requirement** computes the (owner, declared_pillar) coverage matrix before sample finalisation; new §1.6 **Canonical-vocab spot-check** adds 2 deterministic synthetic trials per cycle drawn from `glossary/README.md` plus apex-doc nouns absent from glossary, scored as a fifth `glossary_vocab` pillar with `2/2` floor as gate condition 7. §3 cycle-gate restated as ratio formulation `ceil(0.625·denom)` per pillar plus aggregate `total_score / sum(denom) ≥ 0.75`, dropping the conflicting `absolute passing-cell count ≥ 4` clauses. New §3.2 **Authoritative-owner check** downgrades any `verdict=PASS` whose resolved file would be flagged by `15D [FORK]` or `14Z [CORE-REF-PROSE]` to `verdict=FAIL` with `miss_class=prose-fork`. §3.1 miss-class table gains `pillar-mismatch` row and `prose-fork` Trial-signature column extended for §3.2. §6 termination conditions restated in ratio form and gain `glossary_vocab = 2/2` clause.
- **`skills/ssot-doctor/references/doctor.md`**: row `14X [MAXIM-OWNER]` body rewritten to enumerate the three firing cases (missing owner, missing/incomplete Apex maxim registry, non-owner body recopy) and explicitly disclaim root-constraint-file inline body as `[CORE-REF-PROSE]` (14Z) territory; example block expanded from one to three demarcated examples (registry missing, non-owner DISC body recopy, root-file no-owner registered). Row `14Y [INTENT-RECOVERY]` body rewritten to make demotion mandatory ("MUST be auto-demoted") rather than conditional ("If ... demote"), and explicitly cites the lag-deferral clause as the only legitimate exception (capped at one cycle); example refreshed.

## [2.38] - 2026-06

`semantic_impact: medium` - adds source-document lifecycle governance and the Runtime Owner Map architecture IA. Root public Markdown and `docs/**/*.md` now need lifecycle inventory, an in-file header, or an audited exclusion once a consumer advances to v2.38. Working, historical, external, and public-thin docs carry authority/downgrade fields so thick docs can exist without pretending to be current SSOT. Product owns intent; architecture owns implementation response. Architecture templates default to runtime owners rather than a universal section checklist.

### Changed
- **`VERSION`** -> `2.38`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.38`; `semantic_impact: medium`.
- **`skills/ssot-preflight/references/source-material.md`**: adds lifecycle classes, downgrade fields, audited exclusions, and public-thin owner requirements.
- **`skills/ssot-preflight/references/area-model.md`** and **`architecture.md`**: sharpen product intent vs architecture implementation response, and define Runtime Owner Map as the default architecture IA.
- **`skills/ssot-closeout/references/{update-routing.md,inline-update-guide.md}`**: route systemic consumer docs/IA problems through SSOT-CONTEXT first and then consumer migration.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/{status.md,recon-report.md,bootstrap-session.md,architecture-readme.md,architecture-domain-readme.md}`**: add lifecycle inventory fields and replace checklist-heavy architecture templates with owner-map templates.
- **`skills/ssot-doctor/references/doctor.md`**, **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`**, and **`run-tests.sh`**: add v2.38 source lifecycle checks and Runtime Owner Map drift heuristics.
- **`skills/ssot-audit/references/current-upgrade.md`** and **`archive/index.md`**: add the standalone v2.38 medium-impact upgrade entry.

## [2.37] - 2026-06

`semantic_impact: medium` - applies the v2.36 KISS principle to SSOT-CONTEXT's own protocol surfaces. STATUS and closeout routing now lead with prose decision paths and keep wide tables as appendices; bootstrap STATUS/manifest/recon templates default to thin registers; architecture protocol requires a mental model, owner boundary, and evidence direction before optional matrices; protocol upgrade history is split into a small router, `current-upgrade.md`, and archive range files so ordinary audits no longer load the whole historical ledger.

### Changed
- **`VERSION`** -> `2.37`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.37`; `semantic_impact: medium`.
- **`skills/ssot-preflight/references/status-protocol.md`**: rewritten around five STATUS registers and a STATUS decision path; table schemas and detailed product/architecture coverage rules moved to appendices.
- **`skills/ssot-closeout/references/update-routing.md`**: rewritten around five routing questions, frequent routes, and targeted cascade checks; full mapping tables moved to appendices.
- **`skills/ssot-preflight/references/architecture.md`**: reframed architecture as mental model + owner boundary + evidence direction; domain/diagram/appendix requirements now trigger from real complexity instead of empty mandatory sections.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/{status.md,bootstrap-manifest.md,recon-report.md}`**: thinner default registers and optional appendix blocks for wide details.
- **`skills/ssot-audit/references/protocol-upgrades.md`**, **`current-upgrade.md`**, and **`archive/`**: protocol upgrade ledger split into router/current/archive layers; previously CHANGELOG-only v2.20 and v2.25-v2.31 coverage is explicit in the archive.
- **`tests/test-bundle-shape.sh`** and **`tests/test-installer-e2e.sh`**: assert the new audit ledger shape and installed archive/current files.

## [2.36] - 2026-06

`semantic_impact: medium` - makes KISS the permanent SSOT design principle. SSOT owners must give the mental model in prose and use tables only for routing, comparison, state registers, or evidence lookup. `STATUS.md`, bootstrap manifests, promotion metadata, and protocol ledgers remain allowed registers, but their cells must stay pointer-sized; paragraph reasoning, command output, copied checklists, and proof-of-work transcripts move to the authoritative owner or evidence artifact. Doctor gains semantic tag `[KISS]`; `ssot-lint.sh` adds a WARN-only `[KISS-TABLE-DENSITY]` heuristic; STATUS and architecture-domain templates now make the register/prose boundary explicit.

### Changed
- **`VERSION`** -> `2.36`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.36`; `semantic_impact: medium`.
- **`AGENTS.md`**: declares KISS as the permanent SSOT design principle and extends readability discipline to register-only cells.
- **`skills/SKILL_STYLE.md`**: adds a KISS bridge so references/templates cannot reverse-incentivize table-first documents.
- **`skills/ssot-bootstrap/references/bootstrap.md`** and **`skills/ssot-preflight/references/area-model.md`**: add the KISS rule and register-only row budget.
- **`skills/ssot-preflight/references/status-protocol.md`**, **`skills/ssot-closeout/references/inline-update-guide.md`**, and **`promotion-rationale.md`**: make STATUS and PLTL metadata pointer-sized registers.
- **`skills/ssot-doctor/references/doctor.md`**: adds `[KISS]` / `[KISS-TABLE-DENSITY]` review language.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`** and **`run-tests.sh`**: add WARN-only table-density smoke coverage.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/status.md`**: adds register-only KISS notes for STATUS rows, stop-review evidence, and CAP rows.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/architecture-domain-readme.md`**: adds prose-first placeholders to table-heavy sections and fixes optional-block wording that conflicted with deleting unused blocks.
- **`skills/ssot-audit/references/protocol-upgrades.md`**: adds the standalone v2.36 medium-impact review entry.

## [2.35] - 2026-06

`semantic_impact: medium` - adds an agent-actionability layer on top of the existing cold-reader readability and owner-boundary rules. SSOT entries must help a future agent decide what to do next: why to read the entry, what current truth it owns, where to inspect first, what not to do, and what minimal verification/evidence closes the loop. High-risk `bugs/` and `tech-debt/` entries gain an "agent quick entry" expectation. `STATUS.md` stop-review fields must stay pointers and conclusions, not full batch transcripts. Doctor gains semantic tag `[ACTIONABILITY]`; `ssot-lint.sh` adds WARN-only heuristics for overlong lines, stop-review ledger bloat, and missing quick-entry surfaces on numbered bug/debt entries.

### Changed
- **`VERSION`** -> `2.35`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.35`; `semantic_impact: medium`.
- **`skills/ssot-preflight/references/area-model.md`**: adds the agent-actionability posture and explicit quick-entry expectations for `bugs/` and `tech-debt/`.
- **`skills/ssot-closeout/references/update-routing.md`** and **`inline-update-guide.md`**: route SSOT-quality / protocol-gap signals through "fix the protocol first when the repository owns it, then repair local SSOT" and require actionability checks before writing.
- **`skills/ssot-doctor/references/doctor.md`**: adds `[ACTIONABILITY]`, `[ENTRY-ACTIONABILITY]`, `[STATUS-STOP-REVIEW-LEDGER]`, and `[READABILITY-LONG-LINE]` review language.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`**: adds WARN-only deterministic heuristics for the new tags.
- **`skills/ssot-doctor/assets/scripts/test/run-tests.sh`**: adds smoke scenarios for the new WARN checks.
- **`skills/ssot-audit/references/protocol-upgrades.md`**: adds the standalone v2.35 medium-impact review entry.

## [2.34] - 2026-06

`semantic_impact: medium` — generalizes the v2.33 testing-ledger boundary into a broader owner/index/ledger boundary. `STATUS.md` Notes are now project-level coverage pointers, not child-entry status, recent validation, or run-history ledgers. README/index/Reader Map files may route readers and expose protocol-authorized minimal index fields, but must not mirror child body facts, generated counts, latest activity, or non-authoritative lifecycle state. Doctor gains semantic tags `STATUS-NOTES-LEDGER`, `INDEX-DERIVED-STATE`, and `SHADOW-LEDGER`; `ssot-lint.sh` adds WARN-only heuristics for these patterns so projects see owner-boundary drift without hard-failing normal maintenance.

### Changed
- **`VERSION`** -> `2.34`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.34`; `semantic_impact: medium`.
- **`skills/ssot-preflight/references/status-protocol.md`**: expands Notes-column guidance into `STATUS-NOTES-LEDGER`, covering derived child state, latest validation, and run-history bloat.
- **`skills/ssot-preflight/references/area-model.md`**: adds general README/index and non-owner shadow-ledger boundaries.
- **`skills/ssot-doctor/references/doctor.md`**: adds Doctor checks/tags and coverage hard blockers for STATUS notes ledgers, index-derived state, and shadow ledgers.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`**: adds WARN-only deterministic heuristics for the three new tags.
- **`skills/ssot-doctor/assets/scripts/test/run-tests.sh`**: adds smoke scenarios for the new WARN checks.
- **`skills/ssot-audit/references/protocol-upgrades.md`**: adds the standalone v2.34 medium-impact review entry.

## [2.33] - 2026-06

`semantic_impact: medium` — clarifies the boundary between stable testing facts and verification run evidence. `testing/` now owns test strategy, selection matrix, quality gates, fixtures/test data, current baselines, known gaps, and defensive-test mappings; it must not become a chronological validation ledger. Closeout and audit now explicitly treat command pass/fail output as evidence for the final answer, commit/release notes, bug entries, or stop-review evidence unless that output changes durable testing policy. Doctor gains semantic check/tag `TESTING-LEDGER`; bootstrap testing templates now include Test Selection Matrix, Quality Gates, Current Baseline, and a "not a verification ledger" guard. Existing projects: audit `testing/` and split/remove recent-run tables or command transcripts, keeping only current baseline/gap/map facts with evidence pointers.

### Changed
- **`VERSION`** -> `2.33`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` -> `2.33`; `semantic_impact: medium`.
- **`skills/ssot-preflight/references/status-protocol.md`**: defines `semantic_impact=medium` as self-reviewed but standalone in the protocol upgrade ledger.
- **`skills/ssot-audit/references/protocol-upgrades.md`**: adds v2.33 testing-ledger review guidance and backfills the v2.32 identity-removal review entry under the new medium-impact rule.
- **`skills/ssot-audit/SKILL.md`**: aligns waterline advancement review wording with `status-protocol.md §7.1` so medium-impact protocol upgrades can be self-reviewed with a checklist while high-impact exceptions still route to `$ssot-doctor`.
- **`skills/ssot-closeout/SKILL.md`** and **`skills/ssot-closeout/references/inline-update-guide.md`**: align closeout waterline wording with the same §7.1 review split.
- **`skills/ssot-preflight/references/area-model.md`** `testing/`: defines the stable owner set and forbids batch-by-batch command transcripts, dates, green/red summaries, and recent validation rows unless they change a durable testing fact.
- **`skills/ssot-closeout/SKILL.md`**: states that test command output is evidence, not automatically a `testing/` fact.
- **`skills/ssot-closeout/references/update-routing.md`** and **`skills/ssot-audit/references/{commit-audit,conversation-audit}.md`**: require agents to ask whether a test change/result changes future test selection before updating `testing/`.
- **`skills/ssot-doctor/references/doctor.md`**: adds semantic check/tag `TESTING-LEDGER` and includes testing-ledger bloat in coverage hard blockers.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/testing-readme.md`**: adds Test Selection Matrix, Quality Gates, Current Baseline, and a verification-ledger exclusion section.

## [2.32] - 2026-06

`semantic_impact: medium` — removes `identity/` as a top-level SSOT area. The four facts it carried are absorbed by existing owners that already held the same content: the one-sentence repository positioning moves to the opening line of `SSOT/README.md` (right after the writing-style note); tech stack, runtime form and repository type fold into `architecture/README.md` as part of the design brief; primary capabilities stay where they already lived, in `product/prd.md`'s capability map. Rationale: identity duplicated content already owned by `product/`, `architecture/` and the SSOT root entry — three places to keep in sync for one fact each, the exact anti-pattern the protocol bans elsewhere. The remaining unique role (a short, citable cover-sheet for thin adapters) is served better by the README opening line, which the adapter template already wants as its first source. Doctor `14I` and the readability hard blocker drop `identity/` from their scope lists; thin-adapter `SSOT-source` switches from `identity/README.md` to `README.md`; the `<identity-one-liner>` placeholder renames to `<repo-positioning-one-liner>`. Status/manifest/recon templates drop the identity row. Existing projects: identity content is already either in or one paragraph from its new home; the audit pass needs only to lift the positioning line into `SSOT/README.md`, confirm `architecture/README.md` covers tech stack/repository type, and delete `SSOT/identity/`.

### Changed
- **`VERSION`** → `2.32`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` → `2.32`; `semantic_impact: medium`.
- **`skills/ssot-preflight/references/area-model.md`**: deletes §2.3 `identity/`; renumbers §2.4–§2.12 → §2.3–§2.11; removes `identity/` from the structural-model tree, "Context areas" line, and §5 always-applicable list; adds a paragraph after the product-required paragraph requiring `SSOT/README.md` to open with a one-sentence repository positioning and stating where tech stack / repository type / primary capabilities live; updates the `architecture/README.md` tree comment to note the design brief carries tech stack and repository type; updates two `(see §2.5)` internal cross-references to `(see §2.4)`.
- **`skills/ssot-bootstrap/references/bootstrap.md`**: replaces the Tier 1 `identity` row with an `SSOT/README.md` row noting the one-sentence positioning opening line; removes the `identity` row from the evidence-source map; drops `identity/` from §3.7 scope; updates the S/M sharding example to drop `identity`; expands the Phase 1 Output #2 description to require `SSOT/README.md` to open with the one-sentence positioning.
- **`skills/ssot-preflight/references/status-protocol.md`** §3 coverage state table: drops the `identity` row.
- **`skills/ssot-doctor/references/adapter-strategy.md`** §2: `Project identity` source changes from `SSOT/identity/` to "the opening line of `SSOT/README.md`".
- **`skills/ssot-doctor/references/doctor.md`**: drops `identity/` from `14I` scope and from the hard-blocker scope.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/adapter-thin.md`**: `SSOT-source` first source changes from `SSOT/identity/README.md` to `SSOT/README.md`; `<identity-one-liner>` placeholder renames to `<repo-positioning-one-liner>`.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/ssot-readme.md`**: adds a `## What this repo is` / `## 仓库定位` section with the one-sentence positioning placeholder and a one-line pointer to `architecture/README.md` (tech stack/runtime/type) and `product/prd.md` (capabilities); drops the `Repository identity` / `仓库身份` row from the Area Index.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/status.md`**: drops the `identity` row from the Area Status table.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/bootstrap-manifest.md`**: drops the `identity` row from both the Assignment and Workflow tables; the Tier-order footnote drops `identity` from Tier 1.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/recon-report.md`**: source-material example row example areas list drops `identity`.
- **`AGENTS.md`** writing-style scope sentence drops `identity/`.

## [2.31] - 2026-06

`semantic_impact: medium` — extends `decisions/` entries with required lifecycle fields (`created_on`, `updated_on`, `introduced_in`, `updated_in`) so ADRs carry their own temporal and git anchors; adds bilingual `decision-entry.md` and `decisions-readme.md` bootstrap templates for single-decision files and the decisions area index; adds doctor check `11` (check 21 reference) to validate frontmatter completeness on all `decisions/NNNN-<slug>.md` entries, exempting bootstrap-archaeology archives; updates bootstrap archive phase to apply the new `decision-entry.md` template for `0000-bootstrap-recon.md`.

### Added
- **`skills/ssot-preflight/references/area-model.md`** §2.9 `decisions/`: `created_on`, `updated_on`, `introduced_in`, `updated_in` fields. Explains each field's purpose — date anchor for temporal context, commit anchor for git provenance. Historic/imported ADR carveout (`introduced_in` = the commit that brought the file into `SSOT/04-records/decisions/`; `created_on` falls back to import date).
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/decision-entry.md`** — new single-decision template. YAML frontmatter with all lifecycle fields plus body sections: Background, Decision (with options-considered table), Consequences, Scope of Impact.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/decisions-readme.md`** — new decisions area index template. Table with ID, Title, Status, Implementation state, Date, Owner / reviewer columns.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`** check 11: scans `decisions/NNNN-<slug>.md` for required frontmatter fields (`status`, `implementation_state`, `created_on`, `introduced_in`); exempts `bootstrap-archaeology` type entries.
- **`skills/ssot-doctor/references/doctor.md`** L1 check 21 row documenting the new doctor check.
- **`skills/ssot-doctor/assets/scripts/test/run-tests.sh`** S11, S12, S13: decision missing-field FAIL, complete decision PASS, bootstrap-archaeology exemption.

### Changed
- **`VERSION`** → `2.31`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` → `2.31`.

## [2.30] - 2026-06

`semantic_impact: medium` — extends the cold-reader readability floor SSOT-wide, and replaces v2.29's five-rule blockquote-on-every-template scaffolding with one posture sentence + three guardrails + a one-line pointer per template. The scope is now every SSOT area the bundle generates (`product/`, `architecture/` root/views/domains, `development/`, `testing/`, `release/`, deployment, `decisions/`, `gotchas/`, `bugs/`, `tech-debt/`, `identity/`, `glossary/`, root `SSOT/README.md`) except infra files (`STATUS.md`, `.bootstrap/`, thin adapters). Single posture sentence: "Every section is first written for the stranger who lands tonight knowing nothing; tables, codes and tags they cannot read are not paragraphs." Three guardrails: prose before tables; define every term positively on first use; a cell is not a paragraph. v2.29's per-template multi-sentence `[MUST]` blockquotes are intentionally retired in favour of a single-line pointer — this is a deliberate course-correction, not a regression. The manual-style blockquote anti-pattern was teaching the model what its defaults already know once the posture loads; the pointer is the activator, not the rule. Doctor `14I` globalizes (renamed `Product readability` → `SSOT readability`); the `[PRODUCT-READABILITY]` tag merges into `[READABILITY]`; the product-specific hard blocker collapses into one general readability blocker.

### Changed
- **`skills/ssot-bootstrap/references/bootstrap.md`** §3.7 retitled `Product docs must be readable cold` → `SSOT docs must be readable cold`; opening prose replaced with scope sentence + posture sentence + "trust your defaults on everything else"; five rules collapse to three guardrails; closing "shared readability floor for product/ + architecture/views/" paragraph removed (subsumed by the new scope sentence).
- **`skills/ssot-doctor/references/doctor.md`** `14I` row renamed `Product readability (v2.29)` → `SSOT readability (v2.30)`; question column rewritten as three short checks aligned with the three guardrails, applied to every user-facing SSOT body file. Hard-blocker list: the v2.29 product-specific readability bullet becomes one general bullet covering all user-facing SSOT body files; the standalone scene-anchor blocker is removed (subsumed by the posture). `[PRODUCT-READABILITY]` tag retired; its semantics merged into `[READABILITY]`.
- **`skills/ssot-preflight/references/area-model.md`** new §2.0 prelude before `## 2. Area responsibilities` content: quotes the posture, names the three guardrails by phrase, links to `ssot-bootstrap` §3.7. §2.1 `product/` Writing-style block pruned to one line referencing §2.0. No per-area Writing-style subsections added elsewhere — the §2.0 prelude is enough.
- **`AGENTS.md`** `## Writing Style (Global)` shrunk to three sentences: posture, scope, pointer. Defensive prose ("long-running self-check phase", "immediate target is product and architecture", "tighten as needed, loosen only when …") removed.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-readme.md`**, **`product-prd.md`**, **`product-model.md`**, **`product-roadmap-and-acceptance.md`**, **`product-capabilities-readme.md`**, **`product-journeys-readme.md`**, **`product-capability-entry.md`**, **`product-journey-entry.md`** — the v2.29 multi-sentence cold-reader blockquote and the v2.29 in-body `[MUST]` explanatory paragraphs (e.g. product-prd.md's "Do not satisfy this section by rearranging …" paragraph) are removed; replaced by the single-line pointer `> Writing style: any cold reader. See \`ssot-bootstrap\` §3.7.` (zh: `> 行文风格：写给任何冷读者。详见 \`ssot-bootstrap\` §3.7。`) immediately under the title.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/architecture-readme.md`**, **`architecture-views-readme.md`**, **`architecture-view-operating-model.md`**, **`architecture-view-critical-journeys.md`**, **`architecture-view-current-target-gap.md`**, **`development-readme.md`**, **`testing-readme.md`**, **`release-readme.md`**, **`ssot-readme.md`** — same one-line pointer added immediately under the title.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/architecture-domain-readme.md`** — same one-line pointer added under the title; the existing Readable Authority intro paragraph is preserved.
- **`VERSION`** → `2.30`.
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version` → `2.30`.

## [2.29] - 2026-06

`semantic_impact: medium` — introduces a cold-reader readability floor for `product/`. The primary reader of SSOT is still the next agent; the framing matters because what is unreadable to a person who does not know the system is also unreadable to an agent that does not — plain language, prose before tables, positive term definitions and concrete scenes are the conditions under which any cold reader (agent or human) can attach meaning to the identifiers, references and constraints. Five product spine / capability / journey templates now require an opening prose section ([MUST]) before any table, plus a concrete usage scene; `ssot-bootstrap` §3.7 documents the rules; Doctor gains check `14I Product readability`, a new hard blocker covering the same surface, and the `[PRODUCT-READABILITY]` tag. `14B` Readable Authority extends from `root/view/domain` to `root/view/domain/product`. `area-model.md` §2.1 absorbs the rules so preflight readers see the constraint too. Top-level `AGENTS.md` gains a `Writing Style (Global)` posture for the long-running readability self-check phase.

### Added
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-prd.md`** — `## What this product is [MUST]` and `## What this phase ships, and what it does not [MUST]` opening prose sections; non-goals must explain why-not and revisit conditions.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-model.md`** — `## Users and the world they live in [MUST]` and `## What we promise and what we do not [MUST]` opening prose sections; positive-first term definitions required.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-roadmap-and-acceptance.md`** — `## The story from this phase to the next [MUST]` and `## What acceptance means here [MUST]` opening prose sections.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-capability-entry.md`** — `## Tell this capability in one breath [MUST]` three-layer structure (one-sentence summary / concrete scene / why independent owner) replaces the weaker "1-3 paragraphs" hint.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-journey-entry.md`** — `## A real user from A to B [MUST]` walks the journey as a real user experiences it; `## Why this journey is separate [MUST]` names each split reason explicitly.
- **`skills/ssot-bootstrap/references/bootstrap.md`** new `### 3.7 Product docs are written for humans` with the five rules (prose-before-tables, plain language, cell-is-not-paragraph, prefer-one-extra-sentence, always-anchor-on-a-concrete-scene). Shared readability floor for `product/` and `architecture/views/`.
- **`skills/ssot-doctor/references/doctor.md`** new L2 check `14I Product readability`; new hard-blocker bullet for product readability; new `[PRODUCT-READABILITY]` output tag with semantics.
- **`AGENTS.md`** new `## Writing Style (Global)` section: declares the long-running readability self-check posture for any template/protocol/Doctor change.

### Changed
- **`skills/ssot-preflight/references/area-model.md`** §2.1 `product/` adds a `**Writing style**:` subsection summarizing the five rules and pointing to `ssot-bootstrap` §3.7 so preflight readers see the constraint.
- **`skills/ssot-doctor/references/doctor.md`** `14B` Readable Authority extends scope from `root/view/domain body` to `root/view/domain/product body` — single readability authority across `architecture/` and `product/`.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/product-readme.md`**, **`product-capabilities-readme.md`**, **`product-journeys-readme.md`** — added the helper line "this file only routes the reader; the body (written for humans in plain language) lives in the linked owner files", with a pointer to `ssot-bootstrap` §3.7.

## [2.28] - 2026-06

`semantic_impact: low` — introduces PLTL v3, the Promotable Long-Term Lessons mechanism. Collapses prior rank distinctions into three altitudes (Apex / Authority / Inbox) and replaces threshold-based promotion with explicit agent judgement fed by two evidence streams (repo + conversation reality; user interactive directives). Promotion or demotion across any altitude is a single move; `$ssot-doctor` stop-review is required only on moves that touch apex. No lint check, no new STATUS field, no new top-level SSOT area, no new Doctor label. Per v2.22 §8.1, low-impact entries are not promoted to a standalone `protocol-upgrades.md` section; this CHANGELOG entry is the only version-level record (the new `## Bundle Captures` section in `protocol-upgrades.md` is the inbox surface, not a version entry).

### Added
- **`skills/ssot-closeout/references/promotion-rationale.md`** (new): semantic owner of PLTL v3. Defines the three altitudes, the two evidence streams, the five self-check questions, the `rule` / `move` / `CAP-` schemas, the doctor stop-review trigger, the migration rule for pre-v2.28 rules, and worked promote/demote examples.
- **`skills/ssot-preflight/SKILL.md`** `## Park user-directive signals`: capture-side hook letting preflight park a `CAP-` row in `STATUS.md ## Pending Captures` with `signal_source: user-directive` when the user's prompt names a constraint. Preflight does not promote — it files the signal for closeout or audit to act on.
- **`skills/ssot-closeout/SKILL.md`** `## Distill & promote`: small-window two-stream scan over rules touched or cited in the current batch; emits zero or more `move` blocks. Apex moves are routed to `$ssot-doctor` stop-review; non-apex moves land directly.
- **`skills/ssot-audit/SKILL.md`** `## Scan the wide window`: large-window two-stream scan where cross-batch concentration and apex/authority drift become visible. New drift-signal row in `## Load on demand` routes bundle-side inbox lookups to `references/protocol-upgrades.md ## Bundle Captures`.
- **`skills/ssot-doctor/SKILL.md`** `## Reviewing promotion rationale`: stop-review posture for `move` blocks. Doctor never writes content; it confirms `stream_a` and `stream_b` anchors resolve and actually support the direction of the move, returning `no-more-required-changes` or `needs-fix` per the existing verdict schema.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/status.md`** `## Pending Captures` (zh: `## 待捕获项`): inbox section with the `CAP-` row schema and a single `>` footnote routing to `$ssot-closeout references/promotion-rationale.md` for enum definitions.
- **`skills/ssot-audit/references/protocol-upgrades.md`** `## Bundle Captures`: bundle-side inbox mirror. The bundle does not dogfood; consumer-staged `deferred-export` rows are relayed here during the audit protocol-upgrades cadence.
- **`AGENTS.md`** top-of-file blockquote: `> AGENTS.md should fit in the reader's working memory; if a section grows past comfortable reading, consolidate or demote before adding.` Sits above `## What This Repo Is` so every reader hits it before any section grows.

### Changed
- **`skills/ssot-preflight/SKILL.md`** `metadata.protocol_version`: `2.27` → `2.28`.
- **`VERSION`**: `2.27` → `2.28` (physical mirror enforced by `tests/test-bundle-shape.sh`).

### Not required
- No change to `ssot-lint.sh`. PLTL v3 is enforced by skill discipline plus doctor stop-review on apex moves; there is no lint-time check for altitude transitions, evidence anchors, or `move` block schema.
- No change to `skills/ssot-bootstrap/`. Bootstrap continues to instantiate the existing template set; the new `## Pending Captures` section is the only template-side change and it lives under `assets/templates/`, not in the bootstrap workflow.
- No new top-level SSOT area, owner field, STATUS field, JSON/YAML state file, or Doctor label.

## [2.27] - 2026-06

`semantic_impact: low` — third pass of `assets/templates/` ceremony reduction: condition-marker convention for legacy-mode and optional sections, plus wide-table splits. No new SSOT area, owner field, STATUS field, or stop-review trigger.

### Changed
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/architecture-readme.md`**: wrapped the five legacy-only sections (`Design Brief`, `System Principles / Operating Model`, `Primary User / Operating Journeys`, `Core Invariants`, `Current / Target / Gap Summary`) in three separate `<!-- LEGACY-ONLY-START / END -->` blocks. The three blocks split around the two always-required Reader Map / View Index / Domain Index sections so deleting the legacy blocks in views+domains mode leaves the views-mode spine intact. The intro blockquote was rewritten to make views+domains the explicit default and to document the three-block convention. Per `references/architecture.md` §2.1.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/architecture-domain-readme.md`**: wrapped six conditional sections (`### External Diagram Candidates`, `### Conditional Current Diagrams`, `### Target Diagrams`, `## Configuration / Variability Model`, `## Lifecycle / Concurrency / Scheduling Model`, `## Evolution / Migration Ledger`) in independent `<!-- OPTIONAL-START / END -->` blocks. Each marker carries a specific trigger condition and an explicit instruction: delete the entire block when not applicable; do not leave it as `not_applicable` boilerplate. Required sections (Boundary, Design Intent, Design Constraints, decomposition_basis, Runtime Flows, State/Data/Resources, Cross-Boundary Contracts, Invariants and Constraints, Failure and Recovery, Verification, Current/Target/Gap, Diagram Index, and the three current-mode Mermaid blocks) stay unwrapped. Per SKILL_STYLE.md anti-pattern "Filling empty-shell documents".
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/status.md`** `## Core Reference Document Review`: split the 10-column table into two narrower joined tables (`### Facts` with 5 columns and `### Review` with 6 columns, sharing the `Document` key column). The intro blockquote explicitly cites `status-protocol.md` §4.1 as still treating them as one logical 10-field ledger; the split is a rendering choice only.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/bootstrap-manifest.md`** `## Area Status`: split the 9-column table into `### Assignment` (Area | Status | Assignment | Confidence) and `### Workflow` (Area | Covered scope | Remaining scope | Stop reviewer | Stop result | Remaining changes) tables. All 12 areas appear in identical order in both. Trailing prose notes (status enum, Tier ordering, etc.) preserved.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/bootstrap-session.md`** `## Architecture Diagram Handling`: split the 7-column table into `### Diagram Index` (Diagram ID | Architecture path | Status | Coverage) and `### Diagram Trace` (Diagram ID | Evidence | Linked table rows | Outcome) tables.

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command, skill, Doctor label, or `ssot-lint.sh` check.
- No new requirement on consumer projects. `tracked_skill_version` may advance to `2.27` as a no-op; previously-instantiated SSOT files continue to function — the new markers and table splits only affect future template instantiations.

## [2.26] - 2026-06

`semantic_impact: low` — second pass of `assets/templates/` ceremony reduction. No new SSOT area, owner field, STATUS field, or stop-review trigger. Per v2.22 §8.1, low-impact entries are not promoted to a standalone `protocol-upgrades.md` section; this CHANGELOG entry is the only record.

### Changed
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/status.md`**: collapsed seven dense inline blockquote paragraphs (~150 words each) into nine one-line pointers into `$ssot-preflight references/status-protocol.md` (§2.1 / §7.1 / §3.1 / §3 / §3.0 / §4 / §4.1 / §7 / §5.1 / §6). The blockquotes had been duplicating protocol prose owned by `status-protocol.md`; per `SKILL_STYLE.md` the body should name *when to load* the reference, not what it contains. Column headers and intra-cell enum hints are preserved.
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/bootstrap-manifest.md`**: added an explicit orthogonality blockquote between the existing Write rule and the Repository Overview section, stating that manifest tracks the *work-progress* axis (`pending` / `active` / `done` / `blocked`) while `STATUS.md` tracks the *content-quality* axis (`covered` / `gap` / `stale` / `unknown` / `not_applicable` / `conflict`), and that Phase 4 cleanup must set each area's final STATUS from its own stop-review evidence rather than auto-mapping manifest `done` to STATUS `covered`. The two common mappings (manifest `done` + scope-empty → STATUS `not_applicable`; manifest `done` + stop-review-passed + content-complete → STATUS `covered`) are spelled out inline. This was implicit in `status-protocol.md` §1 but absent from the template.
- **Reader Map column schema unified across 8 templates** (en+zh): `ssot-readme.md`, `architecture-readme.md`, `architecture-views-readme.md`, `architecture-domain-readme.md`, `product-readme.md` (already canonical, untouched), `development-readme.md`, `testing-readme.md`, `release-readme.md`. Canonical 5 columns: `Reader question | First stop | Authoritative owner | Evidence direction | Stop condition / risk`. Where the original used 6 columns (architecture-readme split Stop condition vs Risk; architecture-domain had separate Subtopic / One-line answer / Authoritative location / Evidence links / Why-or-risk columns) the data was merged or reshaped preserving row intent; the `One-line answer` and `Subtopic` columns were dropped per SKILL_STYLE (Reader Map rows route, they don't carry independent answers). In `ssot-readme.md` the legacy `Core` / `Reference` prioritization signal was folded into `Stop condition / risk` as the leading hint.

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command, skill, Doctor label, or `ssot-lint.sh` check.
- No new requirement on consumer projects. `tracked_skill_version` may advance to `2.26` as a no-op; previously-instantiated STATUS.md files in consumer SSOTs continue to function — the removed blockquotes were always redundant restatements of `status-protocol.md`.

## [2.25] - 2026-06

`semantic_impact: low` — first pass of `assets/templates/` ceremony reduction. No new SSOT area, owner field, STATUS field, or stop-review trigger. Per v2.22 §8.1, low-impact entries are not promoted to a standalone `protocol-upgrades.md` section; this CHANGELOG entry is the only record.

### Changed
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/*.md`**: removed 40 redundant "Template instantiation note" HTML comments (20 EN + 20 ZH) that duplicated the same language-discipline rule on every template. The rule is now owned by a single new subsection in `references/bootstrap.md` (see Added).
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/adapter-thin.md`**: new merged adapter template. Replaces the two near-identical `adapter-agents-md.md` and `adapter-claude-md.md` files (the difference was a single `## Key Reminders` section). The new template wraps `Key Reminders` with an `<!-- OPTIONAL: keep when ... drop for ... -->` marker so a single template covers both AGENTS.md (drop the section) and CLAUDE.md / GEMINI.md (keep it) targets. Placeholders also normalized from `{PROJECT_NAME}` / `{INVARIANT_1}` / `{DATE}` style to the bundle-standard `<project-name>` / `<invariant-1>` / `<date>` form, eliminating the only remaining `{FOO}`-style placeholders in the bundle.
- **`skills/ssot-bootstrap/assets/templates/en/bootstrap-manifest.md`**: added missing `| Tier 0 | | | pending | | |` row in the Convergence Checks table (the ZH counterpart already had it; this restores en/zh structural parity).
- **`skills/ssot-bootstrap/references/bootstrap.md`**: rewrote item 9 of Phase 1 Outputs to point at the new single `adapter-thin.md` and explain the optional `Key Reminders` toggle.

### Added
- **`skills/ssot-bootstrap/references/bootstrap.md` §2 → "Language discipline when instantiating templates"**: new subsection owning the language-translation rule that was previously duplicated 40 times in templates. Covers both rendered SSOT files and bootstrap-only files (`recon.md`, `manifest.md`, session logs) before they are archived or deleted at Phase 4.
- **`skills/ssot-bootstrap/references/templates-index.md`**: maintainer index of all 23 templates under `assets/templates/{en,zh}/`, with columns `Template / Purpose / Default destination / Section in bootstrap.md`. Adds a single place to update when templates are added or removed, removing the requirement to hand-edit each path reference in `bootstrap.md`.

### Removed
- **`skills/ssot-bootstrap/assets/templates/{en,zh}/adapter-agents-md.md`** and **`adapter-claude-md.md`** (4 files total): replaced by the single `adapter-thin.md` (see Changed).

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command, skill, Doctor label, or `ssot-lint.sh` check.
- No new requirement on consumer projects. `tracked_skill_version` may advance to `2.25` as a no-op; templates that have already been instantiated into a consumer's `SSOT/` are not affected (the removed comments are merely no longer added to *new* instantiations).

## [2.24] - 2026-06

`semantic_impact: low` — second pass of `SKILL.md` body distillation against `SKILL_STYLE.md`; no new area, owner field, or stop-review trigger. Per v2.22 §8.1, low-impact entries are not promoted to a standalone `protocol-upgrades.md` section; this CHANGELOG entry plus the collapsed bullet under v2.22 are the only record.

### Changed
- **`skills/ssot-bootstrap/SKILL.md`**: body distilled from 19 lines / ~140 words to 22 lines / ~150 words (line count unchanged, register replaced). Removed "Use this skill only…" description echo and "protocol version is owned by `$ssot-preflight`" lifecycle restatement. Replaced the 6-step workflow with a second-person posture ("you are creating a repository's first authoritative SSOT…") that reframes bootstrap as evidence absorption rather than template-filling, an explicit `assets/templates/` anti-pattern guardrail, an outcome-conditioned self-certification ban, and a 4-row Load-on-demand table.
- **`skills/ssot-closeout/SKILL.md`**: body distilled from 22 lines / ~280 words to 25 lines / ~210 words. Removed description echoes and the 9-step workflow. Replaced with a "reconcile what just happened against `SSOT/`" posture sentence (covering diff / tests / user confirmations / preflight deltas — not just file changes), a folded no-op clause, an explicit "do not invoke full `$ssot-doctor` here" guardrail, and an outcome-conditioned ban on self-certifying waterline / `covered/converged` / language-lock / bootstrap `passed`.
- **`skills/ssot-audit/SKILL.md`**: body distilled from 27 lines / ~250 words to 19 lines / ~160 words. Removed description echoes, the duplicate "Route" vs "Rules" structure, and the lifecycle restatement. Replaced with a "you have been routed here, not to do new work" posture sentence, an explicit "segment large diffs and long transcripts" anti-pattern (the failure mode this skill exists to prevent), an outcome-conditioned self-certification ban on `tracked_commit / tracked_session / tracked_skill_version`, and a 5-row Load-on-demand table that doubles as the drift-signal router.
- **`skills/ssot-doctor/SKILL.md`**: body distilled from 23 lines / ~220 words to 22 lines / ~190 words. Removed description echoes and the 5-step workflow. Replaced with a "you are the independent check on SSOT credibility" posture sentence (also reframing doctor as *not* an editor and *not* an audit catch-up), an explicit "run `ssot-lint.sh` before subjective review" guardrail, the stop-reviewer signature scope as the only signature that may advance a waterline / claim `converged` / set bootstrap `passed` / change a language lock, and an outcome-conditioned return rule (`no-more-required-changes` only when reviewed scope has zero remaining required fixes; otherwise `needs-fix` with concrete items — never a soft "looks fine"). Removed the `assets/scripts/test/run-tests.sh` line from the load table (maintainer-only, not loaded during a doctor pass).

### Engineering bucket (no protocol bump on its own)
- **`.github/workflows/ci.yml`**: `shellcheck` invocation upgraded from `-e SC2034` to `-S warning -e SC2034` so `shellcheck 0.9`'s elevated `SC2016` (info: expansions in single quotes) no longer fails CI on intentional literal patterns in `ssot-lint.sh`. Real warnings still fail.

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command, skill, Doctor label, or `ssot-lint.sh` check.
- No new requirement on consumer projects. `tracked_skill_version` may advance to `2.24` as a no-op once it is confirmed no project-local material quoted the prior SKILL.md wording verbatim.

## [2.23] - 2026-06

`semantic_impact: low` — SKILL.md body distillation; no new area, owner field, or stop-review trigger. Per v2.22 §8.1, low-impact entries are not promoted to a standalone `protocol-upgrades.md` section; this CHANGELOG entry is the only record.

### Added
- **`skills/SKILL_STYLE.md`**: contributor-facing acceptance standard for `SKILL.md` prose bodies, reverse-engineered from Anthropic's `grill-me` skill. Five criteria (mode-switch / outcome-condition / structural metaphor / single anti-pattern guardrail / second-person imperative) plus a bundle-specific anti-pattern list. Includes a PR review procedure requiring per-sentence criterion annotation.

### Changed
- **`skills/ssot-skill/SKILL.md`** (compatibility shim): body distilled from 22 lines / ~230 words to 11 lines / ~60 words. Removed duplicated routing list; kept the single trigger-to-skill mapping. Posture sentence rewritten as second-person imperative. No semantic change; same five lifecycle routes.
- **`skills/ssot-preflight/SKILL.md`**: body distilled from 94 lines / ~1100 words to ~45 lines / ~470 words. Replaced the 8-step preflight checklist with a posture sentence plus three outcome-conditioned dimensions (adjudications / language / version). Folded the 14-row routing table into default-on rules plus pointer to `SSOT/README.md` task-entry map and `references/area-model.md` (full mapping unchanged, just delegated). Folded the durable-fact bullet list into a single comma-list; the `Rule / Trigger / Why / Evidence / Failure-mode` discipline schema now lives only in `references/area-model.md §2.5`, which the body explicitly points to. Frontmatter `semantic_impact: low` (introduced by v2.22) retained.
- **`skills/ssot-doctor/assets/scripts/ssot-lint.sh`** and **`run-tests.sh`** (engineering bucket): all script output and comments translated from Chinese to English; test fixture content (which exercises `documentation_language: 中文` semantics) intentionally retained in Chinese.

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command, skill, Doctor label, or `ssot-lint.sh` check.
- No new requirement on consumer projects. `tracked_skill_version` may advance to `2.23` as a no-op once it is confirmed no project-local material quoted the prior SKILL.md wording verbatim.

## [2.22] - 2026-06

### Changed (preview)
- **Self-review 减负（v2.22 优化方案系列）**: 削减 B 类仪式性流程（自审计/账本/归零检查），保留 A 类长期记忆骨架（决策/Bug/Gotcha/Discipline/Architecture）。
  - STATUS.md 分层：停载 batch closeout blockquote、验证账本全表、stop-review 全表；目标 ~70 行。
  - `ssot-lint.sh` check#2 `converged` + drift 冲突从 FAIL 降为 WARN（`self-reference` 闭环）。
  - `status-protocol.md §7` 改为默认 self-reviewed + 4 个硬性独立 reviewer 例外。
  - `SKILL.md` frontmatter 新增 `semantic_impact` 字段（`none | low | high`），协议升级税按 impact 分级。
  - `protocol-upgrades.md` 按 high-impact 列条目，none/low 归入下一个 high entry 的 collapsed list。
  - `ssot-lint.sh` 移除副本一致性检查（`diff -qr` 永远 PASS）。
  - `SKILL.md §1.3` `[MUST]/[SHOULD]/[MAY]` 三级分类删除。
  - DEC 锚点规则收紧：`src/**` 或 `tests/**` 中 `# DEC-NNNN` 注释机械引用为充要条件。
- 详情见 v2.22 最终决议各 Phase 实现。

## [2.21] - 2026-06

### Added
- **Agent operation discipline routing**: `area-model.md §2.5` now defines `development/` discipline as the owner of cross-task imperative rules (`Rule / Trigger / Why / Evidence / Failure mode`), with a recommended `development/discipline.md` sub-file carrying `DISC-NNNN` entries. Discipline is task-pattern-scoped; `gotchas/` remains file/module-scoped.
- `area-model.md §4.1 Default fallback for unrouted durable knowledge`: imperative rule → `development/`; file-scoped trap → `gotchas/`; trade-off → `decisions/`; bug instance takeaway → `bugs/<entry>.md`. Explicitly forbids creating new top-level areas to absorb unrouted knowledge.
- `update-routing.md §2` new file-type row for external SDK / third-party API integration code (`*sdk*`, `*adapter*`, `integrations/`, manifest version bumps of an external SDK / LLM client / remote-service client) routed to architecture/, `development/` discipline, and bugs/ when applicable.
- `update-routing.md §3` four new conversation-signal rows for: long-term lesson / "from now on always X", mock-only-passed-real-service-differed, hotfix-of-hotfix on the same external behaviour, and the meta-question "where should this lesson live?" (which dispatches to §4.1 fallback).
- `update-routing.md §4` cascade row for discovery of long-term agent-operation discipline, requiring sync to `development/`, originating bug/decision and optionally `testing/` for the enforcement test.
- `ssot-preflight/SKILL.md §3` in-task write trigger for user-confirmed cross-task agent operation discipline.

### Changed
- `area-model.md §2.10 gotchas/` upgrades the `Trigger` field from `(recommended)` to `[SHOULD]` and adds an explicit boundary note: cross-task procedural rules belong in `development/` discipline, not in `gotchas/`.

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command or skill.
- No new Doctor label; reuse `[CONSUMPTION]` and `[OWNER-ANCHOR]` when discipline entries are unreferenced or duplicate a bug takeaway without a clear owner.
- No `ssot-lint.sh` or `test-bundle-shape.sh` changes; v2.21 is a semantic protocol extension (same posture as v2.18).
- No mechanical migration of historical `gotchas/` entries; only the trigger field convention is reaffirmed.

## [2.20] - 2026-06

### Added
- **Installer agent registry expanded from 4 to 70 agents** to align with the Vercel `vercel-labs/skills` (skills.sh) ecosystem. Newly supported agents include Gemini CLI, GitHub Copilot, OpenCode, Cline, Roo Code, Continue, Augment, Zed, Goose, Aider, Junie, Trae (+CN), Crush, Warp, OpenHands, Replit, Devin, Droid, Qwen Code, Lingma, Kilo, ForgeCode, Tabnine CLI, Amp, Antigravity (+CLI), AstrBot, Autohand, IBM Bob, CodeArts, CodeBuddy, Codemaker, Code Studio, Command Code, Cortex, Deep Agents, Dexto, Firebender, Hermes, iFlow, inference.sh, Jazz, Kimi Code CLI, Kiro CLI, Kode, Loaf, MCPJam, Mistral Vibe, Moxby, Mux, Neovate, OpenClaw, Ona, Pi, Pochi, PromptScript, Qoder (+CN), Reasonix, Rovo Dev, Terramind, Tinycloud, Zencoder, Zenflow, AdaL, and a `universal` target writing to `.agents/skills`.
- `--list-agents` flag prints `KEY / NAME / DETECT / GLOBAL PATH` for every registered agent plus a detection summary for the current system.
- Legacy short keys (`claude`, `codeium`, `copilot`, `gemini`, `aider`, `tabnine`, `iflow`, `kimi`, `kiro`, `autohand`, `hermes`, `codearts`) are preserved as aliases that resolve to canonical Vercel keys (`claude-code`, `windsurf`, `github-copilot`, `gemini-cli`, `aider-desk`, `tabnine-cli`, `iflow-cli`, `kimi-code-cli`, `kiro-cli`, `autohand-code`, `hermes-agent`, `codearts-agent`). Existing CLI invocations and CI scripts keep working unchanged.

### Changed
- The interactive multi-select widget is now paginated and searchable. With 70 supported agents the previous full-list redraw would overflow most terminals; the new widget shows a scrolling viewport with `/` filter, PageUp/PageDown, toggle-all-visible (`a`), and deselect-all (`q`) keys. Detected agents are still pre-selected.
- Multiple agents sharing the same physical install path (for example `cline`, `dexto`, and `loaf` all writing to `.agents/skills`) are now deduplicated with a single warning; the bundle is copied once.
- Project-only agents (currently `promptscript`) with no global install location now fail loudly under `--scope global` instead of silently installing to an empty path.
- Installer detection respects `$XDG_CONFIG_HOME`, `$CLAUDE_CONFIG_DIR`, `$CODEX_HOME`, `$VIBE_HOME`, `$HERMES_HOME`, `$AUTOHAND_HOME`, `$APPDATA`, and `$FLATPAK_XDG_CONFIG_HOME` where the corresponding agent uses them, matching `vercel-labs/skills` behaviour.

### Notes
- The SSOT protocol semantics, lifecycle skills, references, and templates are unchanged from 2.19 — only the installer's packaging surface and agent coverage move. The `VERSION` bump exists because `tests/test-bundle-shape.sh` enforces VERSION == `metadata.protocol_version` and because the installer surface is part of the publicly observed bundle.

## [2.19] - 2026-06

### Added
- **`SSOT/01-product/` as a mandatory top-level area** — the product trunk now owns the PRD, product promise, users / operators, product boundary, capabilities, journeys, roadmap, and product acceptance. Architecture only records technical implementation, runtime execution, failure / recovery, observability, and implementation gap, and links back to the product owner.
- Product bootstrap templates: `product-readme.md`, `product-prd.md`, `product-model.md`, `product-roadmap-and-acceptance.md`, `product-capabilities-readme.md`, `product-capability-entry.md`, `product-journeys-readme.md`, `product-journey-entry.md`.
- Doctor semantic labels: `[PRODUCT]`, `[PRODUCT-OWNER]`, `[PRODUCT-ARCH-DRIFT]`.
- `ssot-lint.sh` deterministic checks for the required product skeleton and for the `product` row in the `STATUS.md` coverage table.

### Changed
- Source material routing: PRD, product promise, users / operators, capability, journey, roadmap, and product acceptance now default to the product owner. This supersedes the v2.8 / v2.9 routing that absorbed PRD content into `architecture/views/`.
- `STATUS.md` coverage table MUST include a `product` row.
- Architecture views and domains MUST link to the product owner instead of re-defining product promise, product non-goals, user journeys, or product acceptance. Implementation gap links back to the product owner.

## [2.18] - 2026-06

### Added
- Architecture evidence-guided decomposition: `decomposition_basis` must record entrypoints, call/dependency edges, shared state, runtime flow, failure boundaries, contract surface, tests, configs, scripts and ADR material, including rejected axes and false friends.
- Bottom-up writing order for architecture: `domain evidence -> view synthesis -> root Reader Map`. Root/view claims must trace back to domain evidence or be marked `gap` / `unknown`.
- Reader Map as a reader route (intent, first stop, authoritative owner, evidence direction, stop condition, risk); it must not host independent long-lived facts.
- Authoritative owner anchor: each long-lived claim has exactly one owner (domain, view, engineering area, decision or other existing authority); non-owner sites only link.
- Architecture rubric in Doctor output: 1-minute mental model, view raison d'etre, domain why-separate, owner/evidence/why/risk/constraint, required diagrams, and current/target/gap separation.
- Doctor labels `[DECOMPOSITION]`, `[SYNTHESIS]`, `[OWNER-ANCHOR]`; existing `[READER-MAP]`, `[READABILITY]`, `[DIAGRAM]`, `[ARCH-ROOT]`, `[ARCH-VIEWS]`, `[ARCH-DOMAINS]` continue to apply.

### Changed
- Architecture rubric tightened; root README must not carry independent long-lived facts and must not pre-write global conclusions without domain-level evidence.

### Not required
- No new SSOT top-level area, STATUS field, JSON/YAML state file, schema, command or skill.
- No mechanical migration of legacy projects to the latest `views/ + domains/` template; only authority, evidence and reader-routing scope is touched.
- No Tree-sitter, LSP, automatic dependency graph, code indexer or generator.
- No `ssot-lint.sh` changes; these are L2 semantic checks.

## [2.17] - 2026

### Added
- SSOT-CONTEXT bundle: formal entry skill `ssot-preflight`; process skills `ssot-bootstrap`, `ssot-closeout`, `ssot-audit`, `ssot-doctor`; legacy `ssot-skill` retained only as a lightweight compatibility shim.
- Open adjudication parser: canonical heading `## 开放裁决项`, with backward compatibility for `## 待裁决项`.
- Doctor label `[SKILL-SPLIT]` for bundles missing the formal entry, a process skill, the shim, the protocol owner or process trigger descriptions.

### Changed
- Entry skill renamed: task start now triggers `$ssot-preflight` instead of `$ssot-skill`.
- Protocol-version owner migrated to `skills/ssot-preflight/SKILL.md` (`metadata.protocol_version`); `tracked_skill_version` now refers to the bundle protocol version rather than the old `ssot-skill/SKILL.md`.
- Adapter / core-ref boundary clarified: the 50-line size cap and SSOT-source hash apply only to files carrying the SSOT-generated marker. Handwritten or mixed startup files are no longer flagged `[ADAPTER]` for missing the marker; missing SSOT routing reports as `[CONSUMPTION]`, factual drift as `[CORE-REF]`.

### Not required
- No new SSOT top-level area, JSON/YAML state file or product-grade Web/API truth.
- No per-skill separate installation; phase 1 installs the bundle together.
- No mechanical renaming of historical text; only triggers, protocol watermark and runtime prompts in authoritative positions are updated.

## [2.16] - 2026

### Removed
- All naming entries, source-material classifications and special routes for legacy externally generated repository-knowledge surfaces. Reader Map, claim-to-evidence, script/tool inventories and diagram-candidate governance are now native protocol capabilities, not external imports.

### Changed
- Source material scope limited to README / docs / ADR / PRD / runbook / design docs / subsystem README / user-provided external material; external auto-summaries are accepted only as ordinary candidate material.
- Reader Map provenance: generated from `decomposition_basis`, reader questions, authoritative positions and evidence; never borrowed from external topic trees.
- External generated diagrams, screenshots, IDE dependency graphs and auto dependency graphs are candidates only; they must be rewritten as maintainable Mermaid with Diagram ID, Status, Covers, evidence and owner before counting as authoritative.

### Added
- Doctor label `[LEGACY-SURFACE]` for residual parallel generated knowledge surfaces, legacy-named entries, dedicated source-material categories, or external topic trees being treated as authority.

### Not required
- No migration scripts; the protocol-upgrade audit is sufficient.
- No mechanical rewrite of all existing SSOT files to the latest template.
- No active fetching of external generated material.
- No new SSOT area, STATUS field, schema or generator.

## [2.15] - 2026

### Added
- `[CORE-REF]` review slice: `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/*`, `.windsurf/rules/*`, `GEMINI.md` and equivalent startup-time / agent-rules files are now first-class source material. New `STATUS.md` 核心参考文档审查 table; new Doctor `[CORE-REF]` L1/L2 checks.
- Reader Map / 快速理解地图 protocol for entry routing: entries only link to authoritative positions and must not host independent long-lived facts.
- Readable Authority / 可读权威正文: prose body must establish a mental model via short narrative, claim, evidence, why, risk and constraint; tables and lists alone are insufficient.
- Claim-to-evidence writing as standard for key assertions in architecture views/domains and engineering operating areas.
- Engineering script/tool inventory fields under `development/`, `testing/`, `release/` and deployment areas.
- Diagram-candidate governance: external generated diagrams, screenshots and dependency graphs accepted only as candidates; authoritative diagrams must be Mermaid fenced blocks with metadata, evidence, status and current/target separation.
- Doctor labels `[CORE-REF]`, `[READER-MAP]`, `[READABILITY]`; extended `[DIAGRAM]` for misuse of external generated diagrams as authoritative.

### Changed
- L2 semantic checks scoped: `ssot-lint.sh` remains deterministic and is not asked to judge command, workflow or architecture-fact semantics; those remain with the Doctor reviewer.
- `[ADAPTER]` continues to cover thin-adapter file shape only; `[CONSUMPTION]` continues to cover SSOT trigger linkage; `[CORE-REF]` covers factual correctness of startup-time references.

### Not required
- No new `SSOT/core-reference/` or other top-level area.
- No mechanical replacement of user-authored `AGENTS.md` / `CLAUDE.md`; default output is specific recommendations only.
- No `[CORE-REF]` automation inside `ssot-lint.sh`.
- No new top-level parallel knowledge area, schema, STATUS field or generator.

## [2.14] - 2026

### Added
- L4 behaviour-layer trigger / consumption-side audit: new `skills/ssot-doctor/references/consumption-audit.md` as the semantic owner for verifying whether SSOT was actually triggered and consumed in real transcripts. Honours the L4 probe promise outstanding since v2.13.
- Near-field trigger probe during session self-check (zero-cost, always on).
- Far-field consumption audit available on demand (`[MAY]`) when the user names it or near-field signals are insufficient.

### Changed
- `[CONSUMPTION]` Doctor label scope extended: L1 static link breaks continue to use it; L4 behaviour-layer attribution and trigger-side optimisation flow through the consumption audit without a new label.

### Not required
- No mandatory far-field transcript analysis every session.
- No automatic rewriting of trigger-side files; recommendations only by default.
- No new SSOT area, STATUS field or required-to-create files.

## [2.13] - 2026

### Added
- Pre-write conflict / negation scan in SKILL.md §3.1.
- Evidence pointer symbol anchor (`path#symbol`) preferred over `path:line` to survive code movement; legacy line pointers are not mechanically migrated.
- Gotcha executable contract: high-risk active gotchas must give a "don't do / do instead" pair.
- Optional SSOT-source hash line on SSOT-generated thin adapters for drift detection (`SSOT-source: <path>@<hash>`).
- SSOT consumption link check (`[CONSUMPTION]` Doctor label): adapter must carry SSOT read instruction and route to SSOT; `SSOT/README.md` navigation entry must exist.
- `ssot-lint.sh` L1 automation extended to checks #6 (confidence: hypothesis in `architecture/`), #7 (SSOT-generated thin adapter <=50 lines and optional source hash) and the consumption link check.

### Not required
- No mechanical migration of existing `path:line` evidence pointers.
- No requirement to fill executable contracts for all gotchas (high-risk first).
- Source hash on thin adapters is `[MAY]`, not required.
- No new SSOT area, STATUS field or required-to-create files.

## [2.12] - 2026

### Added
- Protocol layering with `[MUST]` / `[SHOULD]` / `[MAY]` markers in SKILL.md to lower Agent execution friction under high task load.
- `self-reviewed` downgrade path in the STATUS independent stop-review gate: medium-impact updaters may self-review with explicit recording.
- Legacy direct-child-domain compensation: when no `architecture/views/` exists, root `architecture/README.md` MUST carry `设计简报`, `核心不变量`, `Current / Target / Gap 摘要` sections.
- `decomposition_basis` template for architecture splits.
- Architecture migration trigger when the domain count is >= 4 or a journey crosses >= 3 domains (see `architecture.md`).
- Bootstrap recon archive path: `recon.md` is archived as `decisions/0000-bootstrap-recon.md` rather than deleted during Phase 4 cleanup; manifest and session logs are still cleaned up.
- `ssot-lint.sh` script available as `[MAY]` CI / Doctor pre-gate; can be invoked directly from the skill path without copying into the project.

### Changed
- `STATUS.md` coverage tables (`区域 / 状态 / 备注`) must not maintain derivable information (entry counts, sub-directory entry status, recent test results); the 备注 column becomes a pointer to sub-directory README, carrying only unique semantics.

### Not required
- No traversal of historical stop-review entries to back-fill `self-reviewed`.
- No new SSOT files or directories.
- No new required-to-create file or area.
