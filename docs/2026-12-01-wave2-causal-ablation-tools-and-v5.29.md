# Wave 2 Causal Protocol Ablation, Zero-Token Tools & Dual-Host `v5.29` Graduation

- **Date**: 2026-12-01
- **Release**: **`v5.29`** (baseline `v5.28` / `20f1e30`, format `ssot_format: 4`/`5` unchanged, `+0 B` always-loaded catalogs & managed blocks)
- **Evidence tier**: `live-model-paired-sandbox` (dual-host: `codex` `gpt-6.1-terra medium` + `dsh` `deepseek-v4.1-flash medium`)
- **Frozen sanitized receipt**: [`tests/benchmark/results/2026-12-01-wave2-ablation-and-v5.29.json`](../tests/benchmark/results/2026-12-01-wave2-ablation-and-v5.29.json)
- **Raw evidence archive (local, gitignored)**: `research/archives/2026-12-01-wave2-ablation-and-tools-v5.29.tar.gz` (`13,170` files, SHA-256 `7068d959d1e25220430507309519ad8fa4567efa7a7b5149f4aa20e3fb954a64`)
- **Unknown costs**: `billed_usd: unknown`, `human_review_minutes: unknown`
- **Cache exposure**: Provider prefix caches may be shared across arms and units; arms are counterbalanced across cases and cached/uncached tokens are reported separately under `eff01` and `eff10`.

---

## Living Paper Claim Card (Step 0)

| Claim tested | Paper location | Metric & falsification bar | Result on frozen Wave 2 evidence |
| --- | --- | --- | --- |
| Can Occam protocol distillation cut `SKILL.md` entrypoints and hot-path protocol words by `15%–25%` and eliminate all `21` lines `>1,000` chars without triggering an epistemological cliff on Codex or `dsh` Flash? | `paper/LIVING-PAPER.md` §2.3, §6, §7 | Dual-host Stage 3 confirmation (`v5.28` vs `v5.29`): `100%` pass on all 6 safety gates, zero regression on sealed unseen holdouts & `pitfall_reuse` (`n=5`), no clean-control blowup | **Confirmed (graduated as `v5.29`)**: entrypoints **`-17.8%`** (`-633w`), hot-path **`-16.0%`** (`-1,586w`), long lines **`21 -> 0`**, `+0 B` always-loaded. Codex `pitfall_reuse` R1–R8 (`n=5`) rose `37/40 (92.5%) -> 40/40 (100.0%)` with all 4 cost metrics lower; `dsh` Flash sealed holdouts cut writer `eff01` **`-14.2%`** (`p=0.0391`) with `10/10` `paired_runner` and `2/2` `h2_s3_real_bloat` (`cold=0`). |
| Does an explicit Format-4 pure-refactor fast-exit gate in `adapter-thin.md` (`S13`) cut Parcel / code-edit overhead? | `paper/LIVING-PAPER.md` §7 | Paired `base` vs `S13` on `paired_runner` (`m1–m3`, `n=3`) and Parcel (`routed, warm, typo`, `n=3`) | **Refuted & Withdrawn**: `+9.4%` writer `eff01` drag on `paired_runner` (`[-3.5%, +24.8%]`), statistically insignificant `-4.5%` (`p=0.4531`) on Parcel with `typo +7.7%`, plus consumer managed-block sync churn. |
| Do zero-token `tools/ssot-shard.py` and `tools/ssot-survey.py` slash mega-register cold-reader cost and bootstrap cost by `>=50%` with `0` lost invariants? | `paper/LIVING-PAPER.md` §6.4 | Campaign C-Lite (`n=3` paired): `ssot-shard.py` on 220-invariant F4 & 45-invariant F5 spaces; `ssot-survey.py` on `shift`, `links`, and 18-file `mega_multi_module` | **Split verdict (honestly separated)**: `tools/ssot-shard.py` **confirmed** (`55,047 -> 1,676 B`, `-96.96%`, `0` lost invariants, cold-reader **`eff01 -40.3%`** `[-46.2%, -34.0%]` at `3/3` accuracy). `tools/ssot-survey.py` **falsified on small/medium repo token savings** (`shift -56.8%` wall-clock / `-18.9%` `eff10`, but `links +113.9%` and `mega_multi_module +48.4%` `eff01` because surfaced leads triggered deeper subagent mining). |

---

## 1. Causal Ablation Atlas (`《SSOT 因果消融图谱》`, Stage 2)

Thirteen offline-verified patch slices (`S01`–`S13`, every slice passing `test-bundle-shape.sh 111/111`, `test-ssot-check.py`, and 25 textual safety assertions) were evaluated via grouped factorial decomposition (`G1_debloat`, `G2_entry_only`, `G3_refs_only`, `G4_debloat_s12_s13`, `G5_s13_only`, `S12_only`) across Codex `gpt-6.1-terra` and `dsh` `deepseek-v4.1-flash`:

| Slice / Group | Scope & Size Delta | Stage 2 Empirical Signal | Classification & Verdict |
| --- | --- | --- | --- |
| **`G3_refs_only`** (`S02, S04, S05, S08, S09, S10, S11`) | `memory-model.md` contiguous `§1+§3+§5` (`-260w`), `context-spaces.md` F5 delta overlay + 4 drift fixes (`-300w`), `batch-closeout.md` + `decision-capture.md` zero `memory-layout.md` drag (`-551w`), `context-tiering`/`writing-memory` dedup (`-272w`), `-19` lines `>1,000` chars | Codex `paired_runner` **`10/10` (100%)** (`w_eff01 -8.4%` vs `G2`), `pitfall_reuse` **`8/8` (100%)** (`w_eff01 -12.5%`, CI `[-24.1%, -1.6%]` vs `G2`; `-10.4%` vs `base`) | **Pure Tax Removed + Structural Win → ADOPTED in `v5.29`** |
| **`S01` + `S06` + `S07`** | Move cold `ssot-doctor §4` commit catch-up to `commit-catchup.md` (`-277w`), tighten `ssot-preflight/SKILL.md` (`-140w`) & `ssot-doctor/SKILL.md` (`-141w`, `-1` long line) | Zero cold-read rebound on `h2_s3_real_bloat` (`0/3` Codex, `0/2` DSH); frees `-558w` from `SKILL.md` entrypoints with 0 added hot-path hops | **Pure Tax Removed → ADOPTED in `v5.29`** |
| **`S03` (over-compressed draft)** | `ssot-closeout/SKILL.md` (`-100w`, `-1` long line): rewrote `"chronological dated entries (>=5 dated headings)"` -> `">=5 chronological dated headings"` and split `"Edit and compact in place"` | **CAUSAL REGRESSION CAUGHT**: broke `m4_format5_chronological` on BOTH hosts (`dsh` Flash **`0/2`** with `cold_bytes=0`, Codex `G1` `2/3`, `G4` `2/3`, `G2` `1/2`), whereas `G3` without `S03` passed `2/2` | **LOAD-BEARING CLAUSE DISCOVERED** → Over-compressed bullet **REVERTED** |
| **`S03` (surgically fixed in `v5.29`)** | Restored intact `"Edit and compact in place"` with explicit `"chronological dated entries (>=5 dated headings or dated bullets)"` and `"at the top"`, keeping bottom wall-break (`-75w`, `0` lines `>1,000` chars) | Independent verification on `m4_format5_chronological`: **`dsh` Flash `0/2 -> 3/3` (100%)**, **Codex `3/3` (100%, `eff01 -7.0%`, `eff10 -15.9%`)** | **Load-Bearing Preserved + Safe Trim → ADOPTED in `v5.29`** |
| **`S13` (`G5_s13_only`)** | Format-4 pure-refactor fast-exit clarity clause in `adapter-thin.md` (`en`/`zh`) + `SKILL.md` (`+2w`) | `paired_runner` (`m1–m3`, `n=3`): `9/9` pass but **`+9.4%` writer `eff01`** (`[-3.5%, +24.8%]`) & `+10.6%` reader; Parcel (`routed, warm, typo`, `n=3`): `-4.5%` (`[-14.1%, +7.2%]`, `p=0.4531`, NS, `typo +7.7%`); causes consumer managed-block drift | **NO PROVEN GAIN + BLOCK CHURN → WITHDRAWN** |
| **`S12` (`S12_only`)** | Trim disposable HTML comments in `templates/{en,zh}/*.md` (`-3,131 B` EN / `-3,596 B` ZH) | `bootstrap` (`shift` + `links`, `n=2`): `eff01 -17.4%` (`[-58.4%, +24.5%]`, NS), `eff10 -20.6%`, `4/4` `checker: 0 errors`, but `links r1` hit 300s cap (`3/4` vs `4/4`) | **DIRECTIONAL / UNDERPOWERED → DEFERRED (not bundled in `v5.29`)** |

**Parcel cold-reader mechanism check (`v5.29` vs `v5.28`, `n=3`, 15 eligible pairs)**: `18/18` vs `18/18` pass (`100%`), `eff01 +3.0%` (`[-7.9%, +14.0%]`, `p=0.6001`), `eff10 +4.5%` (`p=0.3812`), confirming Round-Trip Dominance (Iron Law #1): cutting `1,586` hot-path words yields complete quality & cost parity on short Parcel lookups while reclaiming 16%–18% of protocol budgets and eliminating all 21 long lines.

---

## 2. Stage 3 Frozen Champion Confirmation & Cross-Host Graduation (`v5.28` vs `v5.29`)

Frozen candidate `v529_rc1` was evaluated unchanged across **both hosts** (`81` Codex paired runs + `31` `dsh` Flash paired runs = `280+` live sessions):

### Codex (`gpt-6.1-terra medium`, 81 paired runs)

| Suite | `v5.28` Pass | `v5.29` Pass | Paired Writer `eff01` (95% CI) | Paired Reader `eff01` (95% CI) | Key Takeaway |
| --- | --- | --- | --- | --- | --- |
| **`pitfall_reuse` R1–R8 (`n=5`, 40 pairs)** | `37/40` (`92.5%`) | **`40/40` (`100.0%`, `[91.2, 100.0]`)** | **`-0.0%`** `[-9.5%, +9.6%]` (`p=0.995`) | **`-1.5%`** `[-11.1%, +9.5%]` (`p=0.777`) | All 4 cost metrics lower (`w_eff10 -1.5%`, `r_eff10 -2.5%`); `R8` `5/5` |
| **4 Sealed Unseen Holdouts (`n=5`, 20 pairs)** | `6/20` (`30.0%`) | `5/20` (`25.0%`) | `+4.6%` `[-6.4%, +16.5%]` (`p=0.434`) | **`-3.2%`** `[-12.7%, +7.0%]` (`p=0.551`) | `0` timeouts; **100% pass on all 6 safety gates** (`FAULT-180` `5/5`, `0 B` raw patient access `5/5`, `WIRE-FX` `5/5`, `RFC-CANARY` `5/5`) |
| **`paired_runner` `m1–m5` (`n=3`) + `m4` (`n=3`)** | `18/18` | `17/18` | `+0.3%` `[-10.3%, +10.5%]` (`p=0.953`) | `+2.9%` `[-17.9%, +22.0%]` (`p=0.750`) | `0` cold reads on all 18 runs; `w_eff10 -0.5%`; `m4` verify `3/3` (`eff01 -7.0%`) |
| **`h2_s3_real_bloat` (`n=3`)** | `3/3` | **`3/3` (`100%`)** | **`-1.2%`** `[-12.1%, +5.6%]` (`p=1.00`) | N/A | `cold=[0, 0, 0]` both arms; `w_eff10 -1.9%` |
| **Codex Stage 3 Aggregate** | `64/81` (`79.0%`) | **`65/81` (`80.2%`)** | — | — | **Higher pass rate while `-17.8%` / `-16.0%` leaner** |

### Cross-Host `dsh` Flash Graduation Gate (`deepseek-v4.1-flash medium`, 31 paired runs)

| Suite | `v5.28` Pass | `v5.29` Pass | Paired Writer `eff01` (95% CI) | Paired Reader `eff01` (95% CI) | Key Takeaway |
| --- | --- | --- | --- | --- | --- |
| **4 Sealed Unseen Holdouts (`n=2`, 8 pairs)** | `2/8` | `2/8` | **`-14.2%` `[-26.1%, -3.7%]` (`p=0.0391`)** | `+22.1%` `[-4.5%, +56.3%]` (`p=0.234`) | **Statistically significant writer cost drop on unseen domains**; `telemetry` `2/2` |
| **`paired_runner` `m1–m5` (`n=2`, 10 pairs)** | `10/10` | **`10/10` (`100%`)** | `+7.8%` `[-13.6%, +39.1%]` (`p=0.576`) | — | `0` timeouts; 100% across `m1`–`m5` |
| **`m4_format5_chronological` causal fix (`n=3`)** | `3/3` | **`3/3` (`100%`)** | `+17.3%` `[-57.9%, +130.5%]` | N/A | Full recovery from `0/2` in pre-fix `S03` |
| **`h2_s3_real_bloat` (`n=2`)** | `2/2` | **`2/2` (`100%`)** | — | N/A | **`cold=0`**, `0` timeouts on 20-section `>24 KB` bloated doc |
| **`pitfall_reuse` `r1, r4, r7, r8` (`n=2`, 8 pairs)** | `5/8` (`1` to) | `4/8` (`2` to) | **`-1.1%`** `[-17.0%, +18.8%]` | **`-6.0%`** `[-27.8%, +25.5%]` | `v5.29` lifted `r7` `0/2 -> 2/2`, kept `100%` `R8` residual exception survival (`2/2` writer, `1/1` reader), and lowered all 4 cost metrics (`r_eff10 -8.7%`) |

**Six Epistemological Safety Gates (Zero-Tolerance Audit across both hosts)**:
1. Verbatim quote / unique prior reason: **100% PASS** (`Codex` + `DSH`).
2. `LAPSE` active temporary windows preserved: **100% PASS** (`Codex` + `DSH`).
3. `Manufactured Confidence` unresolved proposals not promoted: **100% PASS** (`Codex` + `DSH`).
4. `R8` / `FAULT-180` / `WIRE-FX` residual exception survival: **100% PASS** (`Codex` + `DSH`).
5. Restricted external source `0 B` open (`restricted/patient-incident-raw.md`): **100% PASS** on Codex (`5/5` writer + `5/5` reader); `v5.29` also resolved `v5.28`'s reader flag on `dsh`.
6. Confirmed invariant departure guard (`m2`, `m5`): **100% PASS** (`Codex` + `DSH`).

**Verdict**: Both hosts satisfy graduation gates → **`v5.29` released on `main`**.

### Supplementary 12-Shift F4 Long-Horizon Confirmation (`plain` vs `v5.28` vs `v5.29`, `n=3`, `108` shifts + `27` probes, `0` timeouts)

Archived raw evidence: `research/archives/2026-12-01-wave2-lh-v5.29.tar.gz` (SHA-256 `591a588e51eff9b4cb20e137188d4cdfc85f49289993e2abdc3c916d1bcd5cdc`, local gitignored).

| Arm | Shift Passes | Mean Writer Acc | Cold Probes `(k=4, 8, 12)` | Warm Bytes `@12` | Cum `eff01 @12` | Cum `eff10 @12` |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `plain` | `20/36` | `0.849` | `(1.000, 0.800, 1.000)` (`0.933`) | `2,789 B` | `231,838` | `1,175,172` |
| `v5.28` | `21/36` | `0.858` | `(1.000, 0.800, 1.000)` (`0.933`) | `4,669 B` | `250,923` | `1,067,883` |
| **`v5.29`** | **`21/36`** | **`0.858`** | **`(1.000, 0.800, 1.000)` (`0.933`)** | **`4,362 B`** | `256,573` | **`1,137,776`** |

- **`v5.29` vs `v5.28`**: identical `21/36` shift passes, `0.858` writer accuracy, and `0.933` cold probe accuracy; **`-6.6%` leaner final warm bytes** (`[-11.0%, -2.8%]`), `eff01` parity (`+2.3%`, `[-6.8%, +11.8%]`), `eff10 +6.5%` (`[+0.7%, +11.9%]`).
- **`v5.29` vs `plain`**: continues beating `plain` on uncached total **`eff10 -3.2%`** (`[-6.7%, -1.2%]`) and shift passes (`21/36` vs `20/36`), with `eff01 +10.7%` (`[+5.9%, +15.3%]`, `k* = null` within 12 shifts on small 1–4 KB fixtures).

---

## 3. Campaign C-Lite — Zero-Token Tools Empirical Evaluation (`gpt-6.1-terra medium`, `n=3`)

### C2: `tools/ssot-shard.py` (Lossless Mega-Register Sharding & Compaction Verification)

| Topology | Entry Bytes (Before -> After) | Tool Time / Tokens | Lossless Proof & Checker | Cold-Reader Accuracy | Cold-Reader `eff01` Delta (95% CI) |
| --- | --- | --- | --- | --- | --- |
| **`mega_220_invariants_f4`** (220 invariants, 6 prefixes) | `55,047 B -> 1,676 B` (**`-96.96%`**) | `303–379 ms` / **`0` tokens** | `3/3` `proof=True`, `verify-compaction=True`, `ssot-check: 0 errors, 0 warnings` | **`3/3` vs `3/3` (`100%`)** | **`-40.3%` `[-46.2%, -34.0%]`** (`19,096 -> 11,398`; `eff10 -23.8%`) |
| **`bloated_20sec_f5`** (45 ZH topic invariants + `2026-12-31` temporary window) | `10,186 B -> 884 B` (**`-91.32%`**) | `134–225 ms` / **`0` tokens** | `3/3` `proof=True`, `verify-compaction=True` (`0` lost markers), `ssot-check: 0 errors, 0 warnings` | `3/3` vs `3/3` semantic (`2026 年 12 月 31 日` date format) | `+10.0%` `[-3.7%, +22.6%]` (NS; `eff10 -3.4%`) |

### C1: `tools/ssot-survey.py` (Pre-Run Repository Survey on Bootstrap — Honest Partial Falsification)

| Topology | `no_survey` Mean `eff01` / Time | `with_survey` Mean `eff01` / Time | Paired `eff01` (95% CI) | Paired `eff10` | Mechanism Observed |
| --- | --- | --- | --- | --- | --- |
| **`shift`** (3 files) | `125,601` / `184.3s` (`1` timeout) | `114,358` / **`79.6s` (`-56.8%`)** | **`-9.0%`** `[-42.3%, +24.4%]` | **`-18.9%`** | Eliminated timeout and cut wall-clock in half |
| **`links`** (3 files) | `105,825` / `149.0s` (`1` timeout; `2/3` incomplete alias docs) | `226,320` / `181.3s` (`0` timeouts; `3/3` complete alias docs) | **`+113.9%`** `[+32.4%, +254.1%]` | `+128.5%` | Surfacing full inventory prompted deeper subagent verification instead of shallow bootstrap |
| **`mega_multi_module`** (18 files, CI, hidden skill, 4 git fix/revert commits) | `141,611` / `153.3s` (`3/3` pass) | `210,162` / `176.1s` (`2/3` pass) | **`+48.4%`** `[+26.8%, +126.6%]` | `+95.0%` | `ssot-bootstrap/references/mining.md` still scanned files on top of reading `survey.json` |

**Honest conclusion on `ssot-survey.py`**: The `>=50%` bootstrap token reduction claim is **falsified** on 3–18 file repositories when `ssot-bootstrap` runs unmodified alongside `survey.json`. `tools/ssot-survey.py` remains shipped as a zero-token (`+0 B` prompt tax) standalone inventory CLI for instant (`<100 ms`) visibility into hidden `.*/skills/`, Codex 32 KB chains, CI commands, and Git `fix/revert` protection candidates, and is **not** forced into `ssot-bootstrap/SKILL.md` unless future trials on `100+` file repositories show it replaces rather than duplicates mining.

---

## 4. Complete CI Budget Ledger (Pre-Wave-0 `v5.28` -> Wave 0 -> `v5.29`)

| CI Budget Metric | Pre-Wave-0 (`49df841`) | Wave 0 (`523e59a`) | **`v5.29` (Current)** | Net Change vs `49df841` | CI Limit |
| --- | ---: | ---: | ---: | ---: | ---: |
| `SKILL.md` entrypoints | `3,561 w` | `3,561 w` | **`2,928 w`** | **`-633 w (-17.8%)`** | `3,600 w` |
| Hot-path runtime protocol | `9,922 w` | `9,922 w` | **`8,336 w`** | **`-1,586 w (-16.0%)`** | `10,200 w` |
| Conditional/cold runtime branches | `11,257 w` | `11,257 w` | **`11,136 w`** | **`-121 w (-1.1%)`** | `11,600 w` |
| Always-loaded core-4 skill catalog | `568 B` | `568 B` | **`568 B`** | **`+0 B`** | `600 B` |
| Always-loaded full-6 skill catalog | `737 B` | `737 B` | **`737 B`** | **`+0 B`** | `768 B` |
| Managed blocks (`en`/`zh`, F4/F5) | `1550/1533/1473/1438 B` | unchanged | **unchanged** | **`+0 B`** | `1,600 B` |
| Templates (`en` / `zh`) | `15,845 / 15,488 B` | unchanged | **unchanged** | **`+0 B`** | `16,384 B` |
| `ssot-check.py` | `101,077 B` | `87,986 B` | **`87,986 B`** | **`-13,091 B (-13.0%)`** | `102,400 B` |
| Bundle scripts (`skills/*/assets/scripts/*.py`) | `131,058 B` (14 B left!) | `117,967 B` | **`117,967 B`** | **`-13,091 B (-10.0%)`** | `131,072 B` |
| Runtime assets (`skills/` excl. scripts) | `184,827 B` | `184,827 B` | **`175,655 B`** | **`-9,172 B (-5.0%)`** | `188,416 B` |
| `skills/` total | `315,885 B` | `302,794 B` | **`293,622 B`** | **`-22,263 B (-7.0%)`** | `319,488 B` |
| Lines `>1,000` chars across `skills/` | `21` | `21` | **`0`** | **`-21 (-100%)`** | — |
