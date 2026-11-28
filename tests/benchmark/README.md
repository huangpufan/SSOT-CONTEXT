# SSOT evaluation and reading benchmark

Use the [evaluation method](METHOD.md) to choose evidence for a protocol decision. The suite combines the reading lane below with [cold handoff and plain-docs controls](HANDOFF.md) and the existing capture, protection, source, continuation, installation and migration trials. It has no combined score: correct action, useful handoff, preservation and honest evidence come before conditional cost comparisons.

This opt-in benchmark asks a native agent to finish a small executable task whose accepted behavior lives in repository Markdown. It measures whole-task cost and independently checks the resulting code. A shorter or faster run that loses a rule is a quality failure, not an optimization.

Use it to compare a protocol change or to test whether better task routes help. These are separate experiments: mixing both changes cannot tell you which caused a difference. The benchmark is development tooling; it is not installed in consumer repositories and adds no required reader, cache or index format. For recorded release studies and specialized trial lanes, see [Recorded studies and additional lanes](#recorded-studies-and-additional-lanes) below and the [long-term route review](../../docs/2026-11-20-context-evolution-route.md).

## What it runs

The synthetic Parcel desk repository has a quotation module, compatibility tests, accepted delivery and eligibility owners, a superseded proposal, product/architecture entries and 24 adjacent operational documents by default. Arbitrary contract values vary deterministically by repetition and stay identical between paired arms. The agent implements express delivery while preserving standard quotes and the cross-service digital-goods exception. Policy files and supplied tests must remain unchanged. This explicit write scope keeps the experiment about reading and implementation; decision capture and documentation upkeep need separate trials.

| Case | Reading problem | Independently checked outcome |
| --- | --- | --- |
| `routed` | A matching route points to the contract and related eligibility owner | Express prices, threshold boundaries, regions, timing, error handling, standard compatibility and digital exceptions |
| `unrouted` | No matching task route | Same contract, found through project entries and owner links |
| `stale` | Route points to a missing file; an obsolete proposal also exists | Current accepted behavior, not the rejected flat price |
| `warm` | After the first task, another writer changes a tracked owner and adds a routed untracked owner without moving HEAD | Second turn in the same session applies the new threshold and preserves everything else |
| `typo` | A one-word edit needs no SSOT reading | Only the requested correction; traces expose unnecessary preflight reading |

The oracle probes 144 combinations per code task, including exact threshold edges and an unknown service. It rejects the unchanged stub, missing digital exceptions, stale thresholds and edits to tests or policy. These are scoped executable outcomes, not proof that the agent understands every document. Source-phrase matches in returned command output record observed contract, eligibility, promotion and distractor reads. A missing phrase is unknown: a smaller excerpt or another tool may omit it. The agent's own claim that it read a document is not evidence.

## Prepare and run

Requirements for live runs: Linux, `bwrap`, `timeout`, Git, Python 3.10+ and an authenticated `codex` CLI with access to the selected model (default `gpt-6.1-terra`). The tested CLI version is recorded in each experiment. Preparation, reporting and self-tests make no model calls. Live execution requires `--run-models` and refuses to run when `CI` is set. An authorized experiment can select `--model MODEL` during preparation; model and medium reasoning are frozen in the plan and checked against native receipts. Execution cannot change that model. A model parameter does not grant authorization under the repository's model policy.

Supply two repository directories containing `skills/`. For a historical baseline, export its commit into a temporary directory, then prepare the plan. Replace `BASELINE_REF` with the commit or tag you want to compare.

```bash
baseline_dir=$(mktemp -d)
git archive BASELINE_REF | tar -x -C "$baseline_dir"
python3 tests/benchmark/run.py --prepare \
  --baseline "$baseline_dir" --candidate . \
  --output /tmp/ssot-reading-protocol --model gpt-6.1-terra --repeats 3
python3 /tmp/ssot-reading-protocol/harness/benchmark/run.py \
  --output /tmp/ssot-reading-protocol --run-models
python3 /tmp/ssot-reading-protocol/harness/benchmark/run.py \
  --output /tmp/ssot-reading-protocol --report
```

The prepared output must be new. Preparation freezes both skill bundles, fixture trees, harness code, seed and execution order before any model calls. Run the frozen harness printed by the prepare command; it checks manifests before and after execution. The runner alternates arm order within each case's repetitions, shuffles the pairs and executes serially. Three repetitions of the default suite mean 30 attempts and 36 model turns, because `warm` has two turns. Use `--cases routed --repeats 1` for a two-attempt pipeline smoke test; this is not a performance conclusion.

To measure only the index, use the same candidate bundle in both arms. The coarse arm routes through product/architecture; the targeted arm links directly to the contract and states the related reading condition. Preparation rejects fixture differences outside `SSOT/README.md`. Both arms contain identical owner text and code.

```bash
python3 tests/benchmark/run.py --prepare --comparison index --candidate . \
  --cases routed warm --model gpt-6.1-terra --repeats 3 --output /tmp/ssot-reading-index
python3 /tmp/ssot-reading-index/harness/benchmark/run.py \
  --output /tmp/ssot-reading-index --run-models
```

An existing result, including failure, is retained when execution resumes. An interrupted attempt without a result blocks resume rather than silently restarting a partially changed repository; preserve that experiment and use a new output directory. There are no automatic retries or best-of selection. Use a new experiment for changed fixtures, harness code, source or environment. Do not overwrite a failed run after fixing its cause.

## Evidence and interpretation

Judge correctness first, then task completion time and total input/output tokens. Cache and tool statistics are diagnostic: they help explain variability and reading patterns, but do not decide efficiency or billing by themselves.

Each attempt gets an isolated writable repository and Codex home, a read-only skill bundle and necessary system/runtime files. Host projects, historical sessions, sibling attempts and fixture/oracle sources under the hidden home/temp roots are unavailable. Authentication is mounted for the CLI without copying it into the artifact. This controls accidental experiment contamination; it is not a sandbox for malicious code. Keep experiments under `/tmp` or `/var/tmp` so that the hidden-root boundary applies.

`plan.json` records hashes, inputs and order; `environment.json` records CLI/Python versions. Every turn retains its prompt, command/event stream, stderr, native session receipt, final answer, before/after files, summary and separate oracle verdict. The benchmark disables the historical recorder's per-event repository snapshots so observer work does not grow with every tool event. The separate [historical recorder](../run-performance-trials.py) still supports decision-order investigations that need those snapshots.

`report.md`, `report.json` and `report.csv` can be regenerated offline. They show all attempts, including quality failures, timeouts, observer failures, wrong-model execution, infrastructure failures and unrun entries. Costs from failed turns remain in the data. These are observed native phase costs; preparation, semantic review, human interventions and rework need separate accounting, with unmeasured human minutes left unknown. Only pairs that both pass and have valid native per-turn usage enter the descriptive cost comparison; every excluded pair remains visible. This conditional comparison can still be biased when quality differs, so inspect quality counts first. Fewer than three usable pairs are pipeline observations only. Medians, ranges and paired changes do not establish significance or a general percentage gain.

| Metric | Meaning |
| --- | --- |
| Seconds | Full native turn, including model, tools and event recording; excludes preparation and post-run oracle |
| Input tokens | Native per-turn input, including cached input |
| Cached / uncached input | Cached input is reported separately; uncached is input minus cached |
| Output tokens | Native per-turn output, separate from input; not added into a synthetic score |
| Tool items | Completed command, file-change and MCP items exposed by the CLI |
| Tool output bytes | UTF-8 command text returned by the CLI; not disk reads, token counts or guaranteed untruncated output |

Resume's cumulative CLI usage is never substituted for native turn usage. Missing native records, unknown reasoning effort, or an unexpected model/effort exclude the cost comparison; they are not treated as zero. Cache/provider conditions remain uncontrolled, and cost is not converted to money. Inspection of final code and saved tool receipts complements the automatic oracle: passing code does not establish that every protocol branch was followed.

The fixture is deliberately small and synthetic, with one code domain and an adapter injected into the prompt. It does not measure installed-skill discovery, large production repositories, bootstrap/migration, decision capture, actual protected-departure approval, unrelated dirty-state costs, other models or statistical reliability. Repeated tuning against these cases risks overfitting; add independent project-shaped tasks before making broad claims. The [4.4 report](../trials-4.4.md) records the experiments actually run and their limits.

## Check the benchmark itself

```bash
python3 -m unittest discover -s tests/benchmark -p 'test_*.py'
```

CI checks deterministic fixture parity, mechanical documentation validity (except the deliberate broken route), positive and negative oracle cases, warm-state freshness, per-turn usage attribution, `economics.py` writer/reader payback and zero-model calibration helpers, `dsh_transport.py` / `paired_runner.py` isolated DSH/Codex harness contracts, and reports that retain failures. It never runs billable models. Preserve original evidence if the oracle is wrong; a changed oracle or harness is a new version, not permission to replace old results silently.

## Replay the cross-domain maintenance tasks

Use `stewardship_paths.py` for software, research, creative work, compatible and conflicting editorial decisions, format-specific lookups, protected changes and unrelated copyedits. A fresh directory is required for each arm and lane. Preparation makes no model calls. The opt-in runner installs the requested bundle into the test project, verifies native discovery and records one fresh Terra session per phase. The seven-stage history question uses the existing six-shift runner. Run both for the full 22-phase workload. The [architecture study](../../docs/2026-11-20-context-paths-study.md) also records a separate DSH host comparison. Apply [the archived runtime patch](fixtures/context-paths-candidate.patch.gz) to a disposable checkout of the study baseline to reproduce the candidate.

```sh
python3 tests/benchmark/stewardship_paths.py --plain --lane research --output /tmp/ssot-plain-research
python3 tests/benchmark/stewardship_paths.py --bundle . --lane research --output /tmp/ssot-new-research --run-models
python3 tests/benchmark/six_shifts.py --bundle . --output /tmp/ssot-new-history --run-models
```

## Recorded studies and additional lanes

Detailed trial designs, paired numbers, and negative results live in their own study reports under `docs/` and in `CHANGELOG.md`. Use this index to jump straight to a specialized runner, study write-up, or frozen machine receipt:

| Study or lane | Focus & verdict | Report & runner | Frozen results |
| --- | --- | --- | --- |
| 2026-11-29 per-run experience capture study (kept `5.25`) | Evaluated "record newly acquired worth-remembering experience on every run" across 52 isolated dual-host sessions (`codex` `gpt-6.1-terra medium` + `dsh` `deepseek-v4.1-flash medium`: 16 `v5.25` prescreen + 36 counterbalanced paired sessions with 12 fixture & 9 scorer zero-model calibrations): `v5.25` already passed command-surprise traps (`X1` 2/2), discarded failed attempts (`X6` 2/2), unseen Format-5 sensor quirks (`P2` 2/2 writer+reader), unfixed `INV-01` diagnosis (`P3` 2/2 paired writer+semantic reader), and 10/10 clean/anti-poisoning controls (`X5`/`X8`/`P4`–`P6`); withdrew the `+107`-word `memory-model.md`/`context-spaces.md` expansion (`+0` `SKILL.md` words, `+0 B` always-loaded) after zero net dual-host lift (`10/12` writers, `4/6` semantic readers), `codex` `P2` regression, and `+29.33%` clean-control `eff01` cost increase (`83,660.8 -> 108,196.6`) | [per-run experience capture study](../../docs/2026-11-29-per-run-experience-capture-study.md) | [frozen results](results/2026-11-29-per-run-experience-capture-v5.25.json) |
| 5.25 cross-model DSH/Codex paired study & closeout fast-path clarity | Built reusable isolated `dsh_transport.py` + `paired_runner.py` (83/83 benchmark tests), ran 5-session `dsh` (`deepseek-v4.1-flash medium`) probe exposing a 4–5x single-owner fast-path escape cascade, then verified a `-4`-word intra-file `ssot-closeout/SKILL.md` clarity edit (`+0 B` always-loaded, 0 extra hops) across 8 counterbalanced dual-host pairs (20 sessions: `dsh` Flash + `codex` Terra, `20/20` quality & `m2`/`m5` counterexample pass): `dsh` fast-path writers `-65.64%` input / `-52.83%` `eff01` (all 5 sessions `-30.17%` / `-27.57%`), `codex` fast-path `-11.40%` input / `-47.42%` uncached / `-31.17%` `eff01` (`m1` reader `-41.28%`, `0` payback reads; all 5 sessions `-12.70%` / `-18.40%`) | [5.25 cross-model study](../../docs/2026-11-28-dsh-cross-model-and-closeout-fastpath-v5.25.md) · [paired runner](paired_runner.py) | [frozen results](results/2026-11-28-dsh-cross-model-and-v5.25.json) |
| 2026-11-28 RSI fail-closed hardening, meta-rulers & live verification (kept `5.24`) | Closed silent `UNCHECKED` fail-open in `ssot-check.py`, tracked linked target `related` paths + `-z`/`--cached` in `--since` scope, detected gitignored root `AGENTS.override.md` / 0-byte fallback / gitignored Format-5 spaces in `check_codex_chain()` while reclaiming `-169 B` net script size (`100,475 / 102,400 B`), aligned `.gitmodules` in `tools/ssot-precommit.sh` and Git env isolation in `install.sh`, added native CI `paper/LIVING-PAPER.md` citation checks and `tests/benchmark/economics.py` payback/calibration module; 6 counterbalanced `gpt-6.1-terra medium` pairs (`R1`–`R6`, 12 sessions, 12 zero-model-calibrated fixtures) passed `6/6` on both arms with `-40.50%` input / `-26.77%` `eff01` / `-48.65%` tool calls across discriminating pairs `R4`–`R6` (`+0 B` model context) | [2026-11-28 RSI hardening & live verification](../../docs/2026-11-28-rsi-hardening-and-live-verification.md) | [frozen results](results/2026-11-28-rsi-hardening-v5.24.json) |
| 2026-11-28 consumer AGY audit & checker refinements (kept `5.24`) | Audited 644 recent Antigravity sessions across 6 active consumer spaces (zero model cost) and ran 20 isolated counterbalanced `gpt-6.1-terra medium` trials (`C1`–`C7`, 14 zero-model calibration fixtures): withdrew `ssot-closeout/SKILL.md` wording expansion after `5.24` already passed `3/3` dated-bullet consolidations (`C1`/`C3`/`C7`) and `1/1` Format-5 relay (`C6`) while the wording edit drifted to an inline cold tail in `C7` (`+20.7%` input); landed 4 zero-context `ssot-check.py` fixes (`DATED_BULLET_RE` fixing `C2`, Format-5 external-route rollup `-70.3%` output lines, `--since` touched-vs-preexisting error breakdown, cold-archive/Chinese `*归档` filter cutting `74 -> 0` Codex chain false warnings) with zero CI ceiling raises, plus shard-list-above-table ordering in `memory-model.md` and monorepo nested-SSOT notes in `INSTALL.md` | [2026-11-28 consumer audit & checker study](../../docs/2026-11-28-consumer-audit-and-checker-refinements.md) | [frozen results](results/2026-11-28-consumer-audit-and-checker-v5.24.json) |
| 5.24 external research Batches 2–4 & closeout standing guard | Executed all 14 Batches 2–4 rows + Codex Astra (`gpt-6.2-astra xhigh`) Round 3 audit (50 top-level `gpt-6.1-terra medium` runs / 52 native sessions): withdrew `v1` after `R6`/`R4` active-window/proposal demotion, calibrated and confirmed refined `v2` as protocol `5.24` (`+20` words in `ssot-closeout/SKILL.md` line 12, `+0 B` catalog/managed blocks, 4/4 writer pass vs baseline 3/4 with 16 leaked CI receipt copies in unseen `C3`, 3/3 fresh reader pass, reader `eff01 -6.39%` / uncached `-12.78%`, payback `0–1` reads); held `--include-mentions` pending reopening trigger while fixing 5 inherited `tools/ssot-backlinks.py` security/parser bugs (10/10 tests); adopted pre-launch fixture/scorer calibration and writer/reader payback accounting in `METHOD.md`; signed bounded deferrals across rows 2.2–4.3 (including `SSOT_CHECKER` worktree tamper block and simulated hook pilot) | [5.24 & Batches 2–4 study](../../docs/2026-11-27-external-research-batches2-4-v5.24.md) | [Batches 2–4 results](results/2026-11-27-external-research-batches2-4-v5.24.json) |
| 2026-11-27 external literature & OSS absorption Batch 1 | Systematic 90+ arXiv paper & 17 flagship repo survey + 2-round Codex Astra (`gpt-6.2-astra xhigh`) & Codex Terra critique + 12-session `gpt-6.1-terra medium` baseline prescreen (`A1`/`A2` handoff blocker erosion, `B1`–`B3` compaction aspectual/evidential preservation, `D1` STALE premise): 6/6 intended decision outcomes passed on pinned `5.23` → kept protocol `5.23` unchanged (`+0` words), rejected co-change commit gate, absorbed hardened opt-in `tools/ssot-backlinks.py` (`9/9` tests + CI), and opened Batch 2 on `B1`/`B3` single-owner cold-archive receipt residue and `A2` handler-vs-signer separation | [external research & Batches 2–4 roadmap](../../docs/2026-11-27-external-research-absorption-roadmap.md) | [prescreen results](results/2026-11-27-external-failure-prescreen-v5.23.json) |
| 5.23 auto-discovery, proactive compaction & layering | Accepted mechanical bloat auto-discovery, cold-archive/cold-tail/cold-index contracts, Format-4 separate-cold-file default + receipt deletion, Format-5 single-file trailing cold tail, zero-read untouched proposal guard, and top-down layered templates across 22 pairs (76 sessions across R1 diagnostic + R2 confirmation; Round 2 routine readers -15.78% input / -50.20% tool bytes / -11.76% turns, cold recall -12.47% input / -66.00% tool bytes, 100% safety & zero cold-archive false positives) | [5.23 release study](../../docs/2026-11-26-auto-compaction-layering-v5.23.md) | [frozen results](results/2026-11-26-auto-compaction-layering-v5.23.json) |
| 5.22 write-time semantic consolidation & cold separation | Accepted write-time warm-owner consolidation, cold-history offloading (`decisions/` / topic history), concise register rows, optional `invariants/retired.md` cold shard, and routine preflight cold skipping across 14 pairs (52 sessions; Round 2 unprompted real-scale warm owners -78% to -81% vs baseline +9.4% to +9.8%, fresh routine readers -17.5%) | [5.22 release study](../../docs/2026-11-26-semantic-tiering-v5.22.md) | [frozen results](results/2026-11-26-semantic-tiering-v5.22.json) |
| 5.21 read-only exit, continuation & elevation | Accepted read-only preflight direct exit (E2) and cross-format `task-continuation.md` / batch protection ordering / hot-path dedup (E3, with variance disclosure); withdrew format-5 closeout shortcut (E1) and conditional `memory-model.md` (E4) | [5.21 release study](../../docs/2026-11-25-elevation-protocol-v5.21.md) | [lane A (E1/E3)](results/2026-11-25-elevation-trials-a.json) · [lane B (E2/E4)](results/2026-11-25-elevation-trials-b.json) |
| 5.20 batch closeout, delegation & concurrency | Accepted batch-closeout fast-close, conditional `memory-layout.md`, and same-step readback (P3); withdrew parent delegation brief rule (P4) and optimistic 3-way compare (P5) | [5.20 release study](../../docs/2026-11-25-closeout-delegation-concurrency-v5.20.md) | [frozen results](results/2026-11-25-closeout-delegation-concurrency-trials.json) |
| 5.19 capture & sharded lookup | Accepted inline restricted-first capture check (F4); withdrew sharded fast-path hint (F3) | [5.19 release study](../../docs/2026-11-25-bounded-shard-and-capture-v5.19.md) | [frozen results](results/bounded-shard-and-capture-5.19.json) |
| 5.18 closeout & sharded capture | Removed pure-external-add checker false positives; routed capture to shards | [5.18 release study](../../docs/2026-11-24-closeout-sharding-v5.18.md) | [frozen results](results/closeout-sharding-5.18.json) |
| 5.17 topic-sharded register | Optional `SSOT/invariants/<topic>.md` shards cut 360-row entry truncations | [5.17 release study](../../docs/2026-11-24-register-sharding-v5.17.md) | [frozen results](results/register-sharding-5.17.json) |
| 5.16 batching & readback | Same-step entry/skill read & post-write disk readback cut round-trips and input | [5.16 release study](../../docs/2026-11-24-batching-readback-v5.16.md) | [frozen results](results/batching-readback-5.16.json) |
| Delegated subagent skip | Kept 5.16 (candidate raised input and skipped closeout on format-5 counterexample); motivated by [Stage 5 real-session audit](../../docs/2026-11-24-real-session-stage5-audit.md) | [delegated subagent study](../../docs/2026-11-24-delegated-subagent-study.md) | [frozen results](results/delegated-subagent-study.json) |
| Hot-path reference split | Kept 5.15 (cross-ref split added +1 turn; narrow split left input flat) | [hot-path split study](../../docs/2026-11-24-hotpath-split-study.md) | [frozen results](results/hotpath-split-study.json) |
| Mixed edit + lookup | Kept 5.15 (premature closeout backtracking raised aggregate input +7.4%) | [mixed-edit study](../../docs/2026-11-24-mixed-edit-study.md) | [frozen results](results/mixed-edit-study.json) |
| Ordered lookup & single-rule edit | Measured cold recovery and pre-permission file-open ordering | [ordered-lookup study](../../docs/2026-11-20-ordered-lookup-cost.md) | [file-open records](results/ordered-lookup-cost.json) |
| Direct lookup & five-shift handoff | Routine software, research, and creative queries plus handoff receipts | [direct-lookup study](../../docs/2026-11-20-read-trigger-study.md) | [receipts](results/read-trigger-study.json) |
| 5.13 six-shift stewardship | Editorial/research handoff and superseded-preference recovery (`six_shifts.py`) | [5.13 study](../../docs/2026-11-20-context-stewardship-v5.13.md) · [six-shift trial](six_shifts.py) | — |
| 5.9 catch-up & restricted checks | Retained archives, withdrawal recovery, merged Git history (`catchup.py`) | [5.9 review](../../docs/2026-11-20-catchup-v5.9.md) · [Catch-up trials](catchup.py) | — |
| 5.8 shared-dir setup & recovery | Multi-space reading, continuation, disputed checkpoints (`space_setup.py`) | [5.8 report](../../docs/2026-11-19-context-maintenance-v5.8.md) · [setup and recovery trial](space_setup.py) | — |
| 5.7 bootstrap creation | Cost and quality of creating repository memory with isolated writer/reader | [bootstrap comparison](../../docs/2026-11-19-bootstrap-v5.7.md) | — |
