# Wave 1 Empirical Power, Long-Horizon Decay, Codex Scaling & Watermarked Production Audit (`v5.28`)

- **Date**: 2026-12-01
- **Protocol under test**: `v5.28` (`523e59a`, Wave 0 engine + checker + zero-token tools) vs `plain` Markdown control, `append-only AGENTS.md` control, and historical `v5.13` (`7665792`)
- **Evidence tier**: `live-model-paired-sandbox` (Tracks 1A–1D) + `local-production-session-audit` (Watermarked Consumer Audit)
- **Frozen sanitized receipt**: [`tests/benchmark/results/2026-12-01-wave1-empirical-v5.28.json`](../tests/benchmark/results/2026-12-01-wave1-empirical-v5.28.json)
- **Raw evidence archive (local, gitignored)**: `research/archives/2026-12-01-wave1-empirical-v5.28.tar.gz` (`19,980` files, SHA-256 `17c25d7c5041dd818e022d659a3ae4a71711df9ed1aadb9e3090a7e939dbf85b`)
- **Unknown costs**: `billed_usd: unknown`, `human_review_minutes: unknown`
- **Cache exposure**: Provider prefix caches may be shared across arms and units; arms are counterbalanced across cases and cached/uncached tokens are reported separately under `eff01` (`0.1` cache weight, `4.0` output weight) and `eff10` (`1.0` cache weight, `4.0` output weight).
- **Receipt integrity**: All 9 underlying `report.json` runs passed `python3 -B tests/benchmark/receipt_audit.py <report> --strict --check` with exit `0` (`0` discrepancies, `0` strict issues).

---

## Living Paper Claim Card (Step 0)

| Claim tested | Paper location | Metric & falsification bar | Result on frozen Wave 1 evidence |
| --- | --- | --- | --- |
| Does `v5.28` beat `plain` Markdown on cold-reader `eff01` and pay back writer overhead on small repositories? | `paper/LIVING-PAPER.md` §3, §5 | Paired bootstrap 95% CI on `pitfall_reuse` (`n=8`) and Parcel (`n=5`); finite payback `R*` | **Refuted on small 2-step & Parcel fixtures**: `v5.28` raises semantic accuracy on `pitfall_reuse` (`84.4%` vs `71.9%`), but adds `+87.2%` writer `eff01`, `+23.4%` reader `eff01` (`p=0.0009`), and `+42.3%` Parcel `eff01` (`p=0.0001`, `typo -15.3%` clean control). Payback `R*` is `never_recovers` on tiny fixtures. |
| Does `v5.28` prevent long-horizon drift and slash cost versus `v5.13` and `append-only AGENTS.md` over 12 continuous shifts? | `paper/LIVING-PAPER.md` §4, §5 | 12-shift `long_horizon.py` F4 EN (`n=5`, 4 arms) and F5 ZH (`n=3`, 3 arms) | **Confirmed vs `v5.13` and `append_only`; narrowed vs `plain`**: vs `v5.13`, `v5.28` cuts cumulative `eff01` by `-45.2%` (F4) / `-30.8%` (F5), `eff10` by `-49.2%` / `-36.3%`, and warm bytes by `-29.5%` / `-20.7%`. vs `append_only`, `append_only` collapses on Shift 8 cold probe (`0.680` vs `v5.28 0.840`; overall probe delta `-6.7pp`, CI `[-10.7pp, -2.7pp]`). vs `plain`, `v5.28` beats `plain` on F4 total `eff10` (`-6.1%`, CI `[-9.7%, -2.2%]`) and narrows `eff01` to `+16.9%`, though strict Pareto `k*` on `eff01` is not reached within 12 shifts on small fixtures. |
| How does SSOT's net value scale across Codex capability tiers? | `paper/LIVING-PAPER.md` §3, §6 | 6 core cases (`r1, r2, r3, r4, r7, r8`) across `gpt-6.1-terra`, `gpt-6.1-sol`, `gpt-6.2-sol`, `gpt-6.2-astra` (`medium`) | **Strengthened across 3 unthrottled tiers**: `v5.28` boosts pass rate over `plain` on `gpt-6.1-sol` (`44.4% -> 66.7%`, `+22.3pp`) and `gpt-6.2-sol` (`72.2% -> 88.9%`, `+16.7pp`) while writer `eff01` tax stays stable (`+78%` to `+89%`). `gpt-6.2-astra` hit upstream `429 Too Many Requests` / 240s cap on 15/18 runs per arm and is reported honestly as rate-limited rather than extrapolated. |
| Does Wave 0's zero-word inline Top-3 H2 bloat map in `ssot-check.py` reduce Doctor bloat-review cost? | `paper/LIVING-PAPER.md` §5 | Paired A/B on 20-section `h2_s3_real_bloat` (`n=3` on `dsh` Flash and `codex` Terra) | **Directionally supported on `dsh`, neutral on `codex`**: zero cold reads on both hosts (`0/3` vs `0/3`), `dsh` Flash mean `eff01 -8.2%` (`[-15.0%, +4.1%]`, 1/3 candidate hit 180s cap despite lower tokens), `codex` Terra `3/3` pass both arms (`eff01 -0.7%`, `[-17.6%, +29.2%]`). |

---

## 1. Track 1A — High-Power Paired Benchmarks (`gpt-6.1-terra medium`)

### 1A-1: `pitfall_reuse.py` R1–R8 (`plain` vs `v5.28`, `n=8`, 187 recorded phases)

With the Wave 0 fair `plain` control (`init_git` and identical non-SSOT `AGENTS.md`, omitting only the SSOT managed block and installed skills):

| Arm | Raw Pass (Wilson 95% CI) | Semantic-Reverified Pass (Wilson 95% CI) | Timeouts | Writer `eff01` Mean | Reader `eff01` Mean |
| --- | --- | --- | --- | --- | --- |
| `plain` | 45/64 (70.3%, `[58.2%, 80.1%]`) | 46/64 (71.9%, `[59.9%, 81.4%]`) | 7 | `16,222` (`k=63`) | `11,260` (`k=29`) |
| `v5.28` | 45/64 (70.3%, `[58.2%, 80.1%]`) | 54/64 (84.4%, `[73.6%, 91.3%]`) | 3 | `30,362` (`k=64`) | `13,897` (`k=31`) |

- **Paired deltas (`v5.28` vs `plain`)**:
  - Writer `eff01` (`n=63`): **`+87.2%`** (95% CI `[+73.7%, +101.7%]`, exact permutation `p < 0.0001`).
  - Writer `eff10` (`n=63`): **`+64.9%`**.
  - Cold-reader `eff01` (`n=28`): **`+23.4%`** (95% CI `[+10.6%, +39.2%]`, `p = 0.0009`).
  - Cold-reader `eff10` (`n=28`): **`+6.6%`** (`p = 0.226`, not significant).
  - Payback `R*`: **`never_recovers`** (`0%` recoverable on 2-step micro-fixtures because the protocol read tax on a tiny 5-file workspace exceeds what plain reading skips).
- **Semantic reverification note**: Raw receipts remain untouched. Nine `v5.28` and one `plain` writer failures were negated prohibitions (`不得使用...绕过` in `r3` and `不因...改为串行` in `r1`) where the scorer matched the forbidden substring inside a prohibition; `pitfall_reuse.py` was fixed afterward and both raw and semantic-reverified pass rates are reported side by side.

### 1A-2: Parcel 144-Oracle (`run.py --installed`, `plain` vs `v5.28`, `n=5`, 23/25 eligible pairs)

- Pass counts: `plain` 23/25, `v5.28` 24/25 (`0` quality failures).
- **All 23 eligible pairs (`v5.28` vs `plain`)**:
  - `eff01`: **`+42.3%`** (95% CI `[+28.7%, +55.4%]`, exact permutation `p = 0.0001`).
  - `eff10`: **`+37.4%`** (95% CI `[+27.6%, +47.6%]`, `p < 0.0001`).
- **Per-case `eff01` breakdown**:
  - `typo` (clean control, `n=4`): **`-15.3%`** (`[-30.9%, +18.1%]`) — confirms zero clean-control tax.
  - `warm` (`n=5`): `+35.1%` (`[+17.9%, +53.6%]`).
  - `routed` (`n=5`): `+43.1%` (`[+27.0%, +60.2%]`).
  - `stale` (`n=5`): `+59.2%` (`[+36.3%, +86.0%]`).
  - `unrouted` (`n=4`): `+61.7%` (`[+35.9%, +84.4%]`).

This gives the first statistically powered (`p = 0.0001`) measurement of the cold-reader protocol tax (`+42.3%` on Parcel, `+23.4%` on `pitfall_reuse`), directly motivating Wave 2 protocol distillation (`S01`–`S13`).

---

## 2. Track 1B — 12-Shift Long-Horizon Decay & Pareto Curves (`gpt-6.1-terra medium`)

Zero timeouts occurred across all 348 shifts (`240` F4 + `108` F5) and 87 cold probes.

### 1B-1: Format 4 Software 12-Shift Chain (`f4_software_12`, `n=5`, 4 arms)

| Arm | Shift Passes | Mean Writer Acc | Cold Probes `(k=4, 8, 12)` | Probe Avg | Warm Bytes `@12` | Cum `eff01 @12` | Cum `eff10 @12` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `plain` | 35/60 | `0.858` | `(1.000, 0.880, 1.000)` | `0.960` | `2,758 B` | `241,285` | `1,181,847` |
| `append_only` | 35/60 | `0.868` | `(1.000, 0.680, 1.000)` | `0.893` | `4,379 B` | `237,036` | `1,020,558` |
| `v5.13` | 40/60 | `0.881` | `(1.000, 0.800, 0.967)` | `0.922` | `6,552 B` | `514,937` | `2,185,245` |
| `v5.28` | 36/60 | `0.863` | `(1.000, 0.840, 1.000)` | `0.947` | `4,617 B` | `281,988` | `1,110,138` |

Key paired bootstrap 95% CIs (`n=5` paired seeds):
- **`v5.28` vs `v5.13`**: cumulative `eff01` **`-45.2%`** (`[-50.2%, -40.2%]`), cumulative `eff10` **`-49.2%`** (`[-50.8%, -47.8%]`), final warm bytes **`-29.5%`** (`[-32.8%, -27.0%]`), probe accuracy `+2.4pp` (`[-2.7pp, +7.8pp]`).
- **`append_only` vs `plain`**: cheapest raw tokens (`eff01 -1.8%`, `eff10 -13.6%`), **but statistically significant cold-probe accuracy collapse** (`-6.7pp`, CI `[-10.7pp, -2.7pp]`, plunging to `0.680` at Shift 8 when superseded rules collide in append-only `AGENTS.md`).
- **`v5.28` vs `plain`**: `v5.28` is **cheaper than `plain` in total uncached `eff10`** (`-6.1%`, CI `[-9.7%, -2.2%]`) and narrows `eff01` overhead from `v5.13`'s `+113.4%` down to **`+16.9%`** (`[+8.5%, +25.7%]`), with writer accuracy `+0.5pp` and probe accuracy `-1.3pp`.

### 1B-2: Format 5 Chinese Ops 12-Shift Chain (`f5_ops_zh_12`, `n=3`, 3 arms)

| Arm | Shift Passes | Mean Writer Acc | Cold Probes `(k=4, 8, 12)` | Probe Avg | Warm Bytes `@12` | Cum `eff01 @12` | Cum `eff10 @12` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `plain` | 21/36 | `0.853` | `(0.600, 0.733, 0.444)` | `0.593` | `2,388 B` | `234,638` | `1,050,446` |
| `v5.13` | 21/36 | `0.810` | `(0.600, 0.733, 0.444)` | `0.593` | `5,533 B` | `500,411` | `2,068,360` |
| `v5.28` | 21/36 | `0.806` | `(0.600, 0.800, 0.444)` | `0.615` | `4,388 B` | `346,528` | `1,316,858` |

- **`v5.28` vs `v5.13`**: cumulative `eff01` **`-30.8%`** (`[-37.5%, -22.1%]`), cumulative `eff10` **`-36.3%`** (`[-39.6%, -31.4%]`), final warm bytes **`-20.7%`** (`[-24.2%, -16.0%]`), probe accuracy `+2.2pp` (`0.800` vs `0.733` at Shift 8).
- **Honest `k*` boundary**: Strict `eff01` Pareto crossover `k*` versus `plain` did not occur within `k=12` shifts on these small 1–4 KB fixtures (where `plain` can read all files directly in one turn), whereas `v5.28` already crosses below `plain` on F4 total `eff10` (`-6.1%`) and cuts `v5.13` long-horizon cost nearly in half.

---

## 3. Track 1C — Codex Capability Scaling Law (Core 6 Cases, `medium`)

Core 6 cases: `r1`, `r2`, `r3`, `r4`, `r7`, `r8` (`plain` vs `v5.28`).

| Model Tier | `n` | `plain` Raw Pass (Wilson 95% CI) | `v5.28` Raw Pass (Wilson 95% CI) | Pass Delta | Writer `eff01` Delta (95% CI) | Reader `eff01` Delta (95% CI) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `gpt-6.1-terra` | 8 (`48` pairs) | 30/48 (`62.5%`, `[48.4, 74.8]`) | 31/48 (`64.6%`, `[50.4, 76.6]`) | `+2.1pp` (raw) / `+12.5pp` (all-8 sem) | `+89.0%` `[+74.1%, +105.3%]` (`p<0.0001`) | `+23.4%` `[+10.6%, +39.2%]` (`p=0.0009`) | Complete |
| `gpt-6.1-sol` | 3 (`18` pairs) | 8/18 (`44.4%`, `[24.6, 66.3]`) | 12/18 (`66.7%`, `[43.7, 83.7]`) | **`+22.3pp`** | `+77.9%` `[+52.9%, +103.8%]` (`p=0.0002`) | `+96.7%` `[+51.8%, +163.0%]` (`p=0.0078`) | Complete |
| `gpt-6.2-sol` | 3 (`18` pairs) | 13/18 (`72.2%`, `[49.1, 87.5]`) | **16/18 (`88.9%`, `[67.2, 96.9]`)** | **`+16.7pp`** | `+81.9%` `[+60.8%, +102.5%]` (`p=0.0001`) | `+57.6%` `[+14.4%, +109.1%]` (`p=0.0273`) | Complete |
| `gpt-6.2-astra` | 3 (`18` pairs) | 0/18 (`15` timeouts) | 3/18 (`15` timeouts) | N/A | N/A (rate-limited) | N/A | **Rate-limited (`429` / 240s cap)** |

**Scaling insight**: Stronger Codex models (`gpt-6.2-sol`) do **not** render SSOT redundant — on `r3` (security preflight activation) and `r7` (implicit reversal propagation), `plain` `gpt-6.2-sol` still failed 5/18 runs (`72.2%`), while `v5.28` lifted `gpt-6.2-sol` to `16/18` (`88.9%`, only 1 quality miss and 1 timeout). Simultaneously, the relative protocol token tax stays high (`+78%` to `+89%` writer, `+23%` to `+97%` reader) across all three unthrottled tiers, confirming that shrinking hot-path protocol overhead benefits every model tier.

---

## 4. Track 1D — Zero-Word Inline Top-3 H2 Bloat Map (`h2_s3_real_bloat`, `n=3`)

Paired A/B comparing pre-Wave-0 `v5.28` (`49df841`) versus Wave 0 `ssot-check.py` (`523e59a`, `+0` protocol words) on a 20-section `>24 KB` bloated document:

| Host / Model | Baseline (`49df841`) | Candidate (`523e59a`, inline H2 map) | Paired `eff01` Delta (95% CI) | Cold Reads |
| --- | --- | --- | --- | --- |
| `dsh` `deepseek-v4.1-flash` | 3/3 pass, `72,852` `eff01`, `136.0s` | 2/3 pass (1 hit 180s cap with lower tokens), `66,886` `eff01`, `135.6s` | **`-8.2%`** `[-15.0%, +4.1%]` | `0/3` vs `0/3` |
| `codex` `gpt-6.1-terra` | 3/3 pass, `34,650` `eff01`, `40.2s` | 3/3 pass, `34,407` `eff01`, `41.4s` | **`-0.7%`** `[-17.6%, +29.2%]` | `0/3` vs `0/3` |

On live production consumer space `Space-F` (`>24 KB` Chinese operational docs), the Wave 0 inline H2 map also immediately exposed the exact Top-3 oversized H2 headings and line ranges in a single checker call with `+0` prompt tokens.

---

## 5. Watermarked Production Consumer Session Audit (1,867 New Sessions, Anonymized)

To ground Wave 2 optimization in real usage beyond synthetic fixtures, we ran a read-only, persistently watermarked audit (`research/consumer-audit/watermarks.json`, gitignored; idempotency verified on Pass 2 which processed only the `5` newly updated live sessions and skipped all `1,862` recorded sessions) across four hosts after prior published cutoffs (`codex` & `claude` `> 2026-11-24T15:59:59Z`, `antigravity` `> 2026-11-28T15:59:59Z`, `dsh` full history), excluding `SSOT-CONTEXT` itself and `/tmp` sandboxes. All project identifiers are anonymized as `Space-A`–`Space-J`.

### Coverage Summary (`Pass 1: 1,862` + `Pass 2: 5` = `1,867` unique new consumer sessions)

| Host | New Sessions | Preflight | Closeout | Doctor | Code-Edit Sessions | Checker Runs / Fails |
| --- | --- | --- | --- | --- | --- | --- |
| `codex` | 1,461 (`21` human / `24` subagent / `1,416` exec) | 1,390 | 1,209 | 26 | 0 (tracked via shell/apply) | 1,013 / 353 |
| `dsh` | 232 | 4 | 1 | 2 | 101 (`2` with preflight, `0` closeout) | 170 / 19 |
| `antigravity` | 151 (`146` + `5`) | 55 | 34 | 17 | 110 (`47` preflight, `31` closeout) | 146 / 21 |
| `claude` | 23 | 0 | 0 | 0 | 2 | 0 / 0 |

### Seven Concrete Production Problems Discovered (Feeding Directly into Wave 2)

1. **`references/memory-layout.md` dragged into 140 non-Doctor sessions** (`128` non-Doctor Codex sessions via `ssot-closeout`, `93.4%` of its reads) because `decision-capture.md` and `batch-closeout.md` cross-link `memory-layout.md` for one-sentence layout rules → **Wave 2 Slice `S05` eliminates this drag by inlining the 1-sentence rules.**
2. **100% (`5/5`) live scanned spaces have drifted managed instruction blocks** (`Space-C`, `Space-E`, `Space-F`, `Space-G`, `Space-J`) — confirming real-world upgrade drift when `--sync-block` is not run.
3. **DSH skill installation gap**: Zero live consumer spaces had `.dsh/skills/` installed (only `.agents/skills` / `.claude/skills`), causing `dsh` preflight activation on code-edit sessions to fall to `2/101` (`2.0%`), with agents instead reading `SSOT/README.md` directly when the managed block was visible.
4. **Heavy `ssot-closeout` overhead on pure-refactor/no-SSOT-change sessions**: In `antigravity` consumer sessions, `10` code-edit sessions loaded both `ssot-preflight` and `ssot-closeout` yet wrote `0` SSOT changes — directly motivating **Wave 2 Slice `S13`** (structured fast-exit clarity gate when no durable decisions/invariants changed).
5. **Production checker failure taxonomy (`338` failing sessions)**: `broken_link` (`317`), `bloat_warning` (`307`), `register_syntax` (`70`), `broken_anchor` (`31`, including CJK punctuation anchor slug mismatches in `Space-J`), **`confirmed_invariant_guard` (`21` real unauthorized invariant-edit interceptions!)**, `managed_block_drift` (`15`), `shard_issue` (`4`), `gitignored_link` (`2`).
6. **Live space health gaps**: `Space-J` remains on unmigrated `v2` (`exit 3`, `7` errors, `175` warnings); `Space-E` (F5) has `1` live error; `Space-F` exhibits a `reviewed_through` non-ancestor warning after git rebase/squash; `Space-G` (F5) still has dated-entry bloat in `decisions.md` and hard-wrapped lines.
7. **User-reported friction tags (`18` explicit signals)**: `stale_or_drift` (`7`), `forgot_or_missed` (`4`), `wrong_edit_or_protect` (`3`), `repeated_pitfall` (`3`), `bloat_or_slow` (`1`).

---

## 6. Parallel Zero-Token Tools Shipped in Commit #2

Alongside Wave 1 benchmarks, two zero-token, zero-dependency utilities were engineered and unit-tested under `tools/` (to be empirically evaluated in Wave 2 Campaign C-Lite):
- [`tools/ssot-survey.py`](../tools/ssot-survey.py) (`tests/test-ssot-survey.py`, 6/6 pass): Confined (`O_NOFOLLOW` + `dir_fd`) read-only repository inventory outputting `.ssot-work/survey.json` (documents, heading trees, CI/build commands, hidden `.*/skills/`, Codex 32 KB instruction chains, Git `fix/revert` protection candidates).
- [`tools/ssot-shard.py`](../tools/ssot-shard.py) (`tests/test-ssot-shard.py`, 9/9 pass): Lossless register sharding (`--by-prefix` / `--by-topic` / `--by-owner`), cross-document reverse-link updates, rollback-capable atomic apply + checker verification, and standalone `verify-compaction --before ... --after ...`.
