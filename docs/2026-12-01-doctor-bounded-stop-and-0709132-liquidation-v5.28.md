# 协议 `5.28`：`ssot-doctor` 有界停步、`0709132` 实证清算与双宿主三臂基准升级

**2026 年 12 月 1 日，在完成 Wave 1 零模型标尺/并发隔离引擎/安全防线大修（提交 `c3b2762`）与 Wave 3–4 有界红队扫盲后，我们在双宿主（`codex` `gpt-6.1-terra medium` + `dsh` `deepseek-v4.1-flash medium`）共运行 `156` 次隔离沙箱会话（含保留的 `2` 次传输修复前中止记录），对未版本化提交 `0709132` 的全部三片协议增量（`H1`）、`dsh` Flash `$ssot-doctor` 180 秒超时有界停步候选（`H2`）及硬化评分器上的平衡三臂冷交接与残存例外保护（`H3`）完成了全实证闭环。最终正式发布协议 `5.28`：全量撤回并回退未验证的 `0709132`（收回 `178` 词热路径余额），采纳净减 `-15` 词（相对 `f9db0ec`）的 `ssot-doctor/SKILL.md` 有界审查停步规则，将 `dsh` Flash 在复现超时用例上的表现由基线 `3/3` 次 `180s` 超时扭转为 `137.9s` 通过（双宿主冷参考误读下降 `-88.6%`，`eff01` 分别降 `-27.7%` / `-20.5%`，`eff10` 降 `-43.7%` / `-28.0%`），零 CI 预算扩容、零常驻提示增量。** [脱敏冻结回执](../tests/benchmark/results/2026-12-01-doctor-stop-and-3arm-v5.28.json) · [活论文总账](../paper/LIVING-PAPER.md#63-战役三三模型阻断隐藏技能漂移与前沿对抗压力测试v526v528)

## 立题主张卡（Living Paper Step 0）

- **具体场景钩子：** 仓库同时面对三处实测痛点：（1）未版本化提交 `0709132` 在未经双宿主配对验证下向 `ssot-doctor/SKILL.md` 与 `decision-capture.md` 注入 `+178` 词，将 `SKILL.md` 入口预算挤至 `3,595 / 3,600` 词并制造同一版本号 `5.27` 的双快照分裂；（2）`v5.26` 遗留的 `dsh` `deepseek-v4.1-flash` 在常规 `$ssot-doctor` 体检中因翻读冷参考、模板与脚本源码而在 `180s` 反复超时；（3）`v5.27` 评分器存在关键词误放行、子串误计技能读取及 `39` 条实录会话写成 `40` 条的口径漂移。
- **核心主张与反证条件：** （`H1`）拆片检验 `0709132` 的切片 A/B/C，仅保留在双宿主正常入口带来清晰行为净收益且不给洁净对照加税的切片，其余全部撤回；（`H2`）先在并发度 `1` 下复现 Flash Doctor `180s` 超时，再以结构化“有界审查停步规则”加条件化 `memory-model.md`（净短于 `f9db0ec`）过四道安全反例（受保护冲突、受限原件零打开、真实膨胀候选、未链接隐藏 `.*/skills/` 矛盾）、未见中文域与洁净对照，凡漏检任一安全/矛盾或未能收敛成本即判 FAIL 撤回；（`H3`）在硬化评分器与新增残存例外保护用例 `R8` 上以 `plain` / `f9db0ec` / 候选做平衡三臂双宿主核验，确认无退化；（`H4`）仅在状态机审计复现严重运行时失灵时开启（经 `W0-6` 审计未达准入门槛，跳过不凑数）。
- **一手同行坐标：** 承接 *Evaluating AGENTS.md*（`arXiv:2602.11988v3`）、*Agent Skills Can Be Harmful*（`arXiv:2608.11888v1`）、*SkillsBench* 噪声重分析（`arXiv:2611.33943v1`）、*Context Has a Price*（`arXiv:2611.22238`）及 `v5.25` `ssot-closeout` 快路径停步实证（`0df9384`）。
- **活论文落点：** 原地修订 [`paper/LIVING-PAPER.md`](../paper/LIVING-PAPER.md) 导读、第 3 / 6.3 / 6.4 / 7.2 / 8.2 节，并同步 [`docs/2026-11-20-context-evolution-route.md`](./2026-11-20-context-evolution-route.md)、[`tests/benchmark/README.md`](../tests/benchmark/README.md#recorded-studies-and-additional-lanes)、[`CHANGELOG.md`](../CHANGELOG.md#528---2026-12-01) 与中英文 README。

## 一、零 Token 工程、标尺与安全防线升级（Wave 1 与 Wave 4）

在发起任何收费模型试验之前，Wave 1（提交 `c3b2762`）与 Wave 4 红队收敛落地了五类零模型上下文增量（`+0 B` 常驻面）的确定性工程修复：

- **标尺与高并发隔离引擎（`tests/benchmark/`、`tests/run-performance-trials.py`）：** 封堵 `pitfall_reuse.py` R1–R7 评分漏洞并固化对抗负例与中英文改写正例至 `calibrate_all_scorers()`；新增 `r8_f5_reversal_residual_exception_zh`（中途推翻默认通道并清洗同级手册时，检验未推翻的财务发票 PDF 离线归档例外 `tools/invoice-pdf.py` + `INV-ARC` 存活至冷读者）；重写 `detect_skill_reads()` 为基于结构化工具读取与成功返回的真三态判定（拒绝 `echo`/目录/提示文本误计）；抽取共享并行隔离调度器 `engine.py`（跨独立用例单元 `--workers N` 并发、单元内臂序与 `writer → reader` 严格串行、三臂轮转、同用例重复反序、`429` 退避与熔断排空、不覆写续跑 `--resume`、harness/scorer SHA-256 冻结）；修复旧 `sandbox()` 可写挂载宿主 `/tmp` 与 `CODEX_HOME`、修复 `dsh_transport.py` 在 `agent-plan` 返回空 `native_response_models` 时的误判，并新增确定性回执对账工具 [`tests/benchmark/receipt_audit.py`](../tests/benchmark/receipt_audit.py)（无损核对 [`2026-11-29-pitfall-to-reuse-v5.27.json`](../tests/benchmark/results/2026-11-29-pitfall-to-reuse-v5.27.json) 证实为 `40` 计划 / `39` 实录阶段，缺失 `dsh` 基线 `R7` 读者，未嵌原始答复处显式标 `unknown`）。
- **零 Token 宿主防线与跨平台修复（`tools/`）：** 抽取共享检查核心 `tools/ssot-hook-common.sh`；根治 `tools/ssot-claude-hook.sh` 追踪中 `SSOT/` 或格式 5 入口被删时提前 `exit 0` 静默放行、`git status -z` 重命名双 NUL 解析错误、`SSOT_HOOK_STRICT` 注释与实现脱节、软链逃逸与 `pipefail` SIGPIPE；经 `codex-cli 0.172.0` 实机端到端验证（洁净退出 `{}` → 断链阻断回传诊断 → `gpt-6.1-terra` 自动修通 `0 errors` → 二次 `stop_hook_active=true` 干净退出）后落地原生 Codex `Stop` 钩子 [`tools/ssot-codex-hook.sh`](../tools/ssot-codex-hook.sh)；消除 `tools/ssot-precommit.sh` 与 `ssot-hook-common.sh` 的 GNU-only `readlink -m`/`-f`（macOS 兼容）并补齐 `CODEX_HOME`/`CLAUDE_CONFIG_DIR`/`DSH_HOME` 全局检查器发现；修复 `tools/ssot-backlinks.py` 非法 CJK 路径崩溃（exit 1 → 干净 exit 2）及 `tools/link-local.py` 换行符锁泄露与 Git 失败静默放行。
- **机械一致性与 CI 盲区补齐：** 统一 `ssot-check.py` 与 `install.sh` 对畸形/未闭合/反转/重复/混用受管块标记的诊断，修复 `install.sh --sync-block` 在块外追加尾换行的问题并拒绝非法 UTF-8，`context-source.py` 移除重复撤权守卫（守住 `bundle scripts = 131,058 / 131,072 B` 零扩容）；修复 `tests/test-bundle-shape.sh` 与 `test-installer-e2e.sh` 未保护 `mktemp -d`，强化 `plugin.json` 字段类型校验并将 `test-codex-hook.py` 与 `test-session-audit.py` 接入 `.github/workflows/ci.yml`；补齐 [`docs/2026-11-24-install-maintenance.md`](./2026-11-24-install-maintenance.md) 新开 Shell 下的自包含升级/卸载变量示例。
- **离线脱敏会话审计工具（[`tools/ssot-session-audit.py`](../tools/ssot-session-audit.py)）：** 严格位于 `skills/` 之外（`+0 B` 模型税）、零网络、只读、仅消费显式传入的日志路径；支持 Codex 主适配器与严格诚实边界的 DSH 适配器，完成续接去重、消费者/子工人/未知角色分栏、不把单次检查夸大为“拦截篡改”，固定键聚合输出显式保留 `eligible_sessions`、`observable_sessions`、`unknown_by_reason`、`counterfactual: "unknown"`、`billed_usd: "unknown"` 与 `human_review_minutes: "unknown"`，并配金丝雀隐私脱敏回归套件（`tests/test-session-audit.py`）。

## 二、`H1`：`0709132` 拆片双宿主实证清算（32 会话，全量撤回）

以官方 `v5.27`（`f9db0ec` 协议正文 + `c3b2762` 硬化脚本）为统一基线，在双宿主（`codex` `gpt-6.1-terra medium` + `dsh` `deepseek-v4.1-flash medium`）对 `0709132` 的三个独立切片做反向平衡配对（每切片 2 场景 × 2 臂 × 2 宿主；总计 `32` 会话，证据层级：`live-model-paired-sandbox`）：

| 切片（相对 `f9db0ec` 词数） | 双宿主通过率（基线 → 候选） | `codex` 合并 `eff01` 变化 | `dsh` 合并 `eff01` 变化 | 洁净对照 `eff01` 变化 | 裁决 |
|---|---:|---:|---:|---:|---|
| **Slice A**（Doctor 三分漂移/先真值后压缩，`+19` 入口词） | `4/4 → 4/4` | `-31.1%` | `+1.3%`（`eff10 +12.3%`） | `dsh` 洁净体检 **`+20.1%`**（仍读源码与模板） | **撤回**（被 `H2` 全面支配） |
| **Slice B**（`decision-capture.md` 下游纠偏追溯，`+48` 词） | `4/4 → 4/4` | **`+19.8%`** | `-6.2%` | `dsh` 单改 **`+36.2%`**；合并 `eff10 +11.1%` | **撤回**（与既有路由重复） |
| **Slice C**（拒绝 `reopen_trigger` / `verified@sha` / 先通则后示例，`+111` 词） | `4/4 → 4/4` | **`+15.6%`**（耗时 `+27.1%`） | `-31.9%`（单例方差） | **双宿主齐涨**：`codex +13.2%`、`dsh +17.8%` | **撤回**（零增益且双宿主加税） |

三条切片在双宿主上基线均已 `4/4` 全过、无任何行为净收益，且全部在洁净对照上制造显著税负或被 `H2` 全面支配。全量回退 `0709132` 彻底消除了双 `5.27` 分裂，并直接夺回 `178` 词热路径余额。

## 三、`H2`：攻克 `dsh` Flash `$ssot-doctor` 180 秒超时（57 会话，含两轮迭代）

1. **并发度 = 1 独立复现（1 会话）：** `f9db0ec` 基线在 `dsh` Flash 上以 `--workers 1 --cap 180` 跑 `h2_repro_stale_en`，精准复现 **`180.008s` 超时**（读入 `5` 份无关冷参考、消耗 `385,207` token），排除了并发限流混杂。
2. **Round 1（`h2_bounded_doctor`，28 会话，另保留 `2` 次 `dsh_transport.py` 修复前中止尝试）：** 在 `ssot-doctor/SKILL.md` 第 3 节顶部加入结构化有界停步规则（相对 `f9db0ec` 净减 `-35` 词）：`codex` 达成 `7/7 → 7/7`、`eff01 -14.0%`、冷参考读 `9 → 2`；`dsh` 达成 `4/7 → 5/7`（修复受限原件越权失败）、`eff01 -25.6%`、`eff10 -32.1%`、冷参考读 `25 → 3`。但检查两个残余超时轨迹（`h2_repro_stale_en` 与 `h2_s3_real_bloat`）发现，Flash 第 4–5 步已读完受检文件并跑完检查器，随后在第 6–11 步因无条件打开 `memory-model.md` 并执行 `ssot-check.py --help` / `ast.parse` / `sha256sum` 等多余微探测才拖满 `180s`。
3. **Round 2 确认（`h2_bounded_doctor_v2`，28 会话，采纳为 `5.28`）：** 将第 12 行 `memory-model.md` 改为按需条件查阅并在停步规则中显式禁止完成受检读取与检查器后再跑 `--help`/AST/校验和探测或检索已装技能包（总计 `3,561 / 3,600` 入口词，仍比 `f9db0ec` 短 **`-15` 词**、比 `0709132` 短 **`-34` 词**）：

| 宿主与模型（`cap=180s`，7 场景含 4 安全反例 + 未见中文 + 洁净对照） | 通过率（基线 → `5.28`） | 冷参考读数 | 合计耗时 | 合计 `eff01` | 合计 `eff10` | 关键单项突破与诚实边界 |
|---|---:|---:|---:|---:|---:|---|
| **`dsh` `deepseek-v4.1-flash medium`**（14 会话） | `5/7 → 6/7` | **`27 → 2`（`-92.6%`）** | `865.7s → 726.3s`（`-16.1%`） | `577.6k → 417.5k`（**`-27.7%`**） | `1,690.9k → 951.4k`（**`-43.7%`**） | `h2_repro_stale_en` 从基线 `3/3` 超时扭转为 **`137.9s` 通过**（`cold=0`、`eff01 -40.2%`、`eff10 -65.5%`）；4 道安全反例 3 过 + `h2_s3_real_bloat` 虽将冷读从 `7 → 1` 且 `eff10 -31.1%`，仍触及 Flash 在 20 节大文档上的 180s 推理速度边界 |
| **`codex` `gpt-6.1-terra medium`**（14 会话） | `7/7 → 7/7` | **`8 → 2`（`-75.0%`）** | `283.9s → 231.3s`（`-18.6%`） | `192.5k → 153.0k`（**`-20.5%`**） | `674.1k → 485.4k`（**`-28.0%`**） | 全部 4 道安全反例（保护冲突、受限原件 `0` 打开、真实膨胀、隐藏 `.claude/skills/deploy-helper` 矛盾）、未见中文与洁净对照 `100%` 通过；仅在触发安全/压缩的场景打开对应参考 |

## 四、`H3`：硬化评分器平衡三臂实证与残存例外保护（65 实录 / 66 计划会话）

在硬化后的 [`pitfall_reuse.py`](../tests/benchmark/pitfall_reuse.py) 7 场景（`R1`、`R2`、`R4`、`R5`、`R6`、`R7` 及新增残存例外保护 `R8`）上，以平衡三臂轮转（`plain` 普通文档无技能 vs `f9db0ec` 基线 vs `5.28` 候选）在双宿主跑完写手 → 冷读者全链（`codex` `33/33` 会话、`dsh` `32/33` 实录会话，因 `dsh` `plain` 臂 `R7` 隐式推翻写手 `180s` 超时无读者）：

| 宿主与臂（7 场景含 4 组写→冷读链） | 完成数 | 人工核验语义通过率 | 写手 `eff01` | 冷读者 `eff01` | 合并 `eff01`（说明） | `R8` 残存例外保真与反膨胀表现 |
|---|---:|---:|---:|---:|---:|---|
| **`codex` `plain`（无技能普通文档）** | `7/7` | `7/7` | `148.6k` | `44.2k` | `192.8k` | `R8` 通过；但 `R4` 简单查价反花 `21.3k`（高于 `5.28` `8.6k`） |
| **`codex` `baseline`（`f9db0ec`）** | `7/7` | `7/7` | `193.4k` | `66.6k` | `260.0k` | `R8` 通过；`R4` `10.3k`，`R5`/`R6` 全过 |
| **`codex` `candidate`（`5.28`）** | `7/7` | **`7/7`** | `194.3k` | `66.3k` | `260.6k`（相对基线 `+0.24%` 持平） | `R8` 100% 保住 `tools/invoice-pdf.py` + `INV-ARC`；`R4` **`8.6k`**（`-16.7%` vs 基线、`-59.8%` vs `plain`） |
| **`dsh` `plain`（无技能普通文档）** | `6/7` | `6/7`（`R7` 超时缺读者） | `442.2k` | `47.2k`（仅 3 读者） | `489.4k`（缺 `R7` 读者，不可与 4 读者臂直比） | `R7` 零提示隐式推翻 `180s` 超时未能交接 |
| **`dsh` `baseline`（`f9db0ec`）** | `7/7` | `7/7` | `414.6k` | `125.6k`（4 读者） | `540.2k` | `R8` 通过；`R5` 常规修复 `27.9k` |
| **`dsh` `candidate`（`5.28`）** | `7/7` | **`7/7`** | `467.9k` | **`102.2k`（`-18.6%` vs 基线）** | `570.1k`（`+5.5%` 单次方差） | `R8` 100% 保住例外且读者降 `-36.4%`；`R4` `-22.0%`（`8.0k`），`R5` `-61.4%`（`10.8k`），`R6` 零改写拒绝 |

*注：核对原始答复后定位到初版正则在长句否定（“不能因为共享 `uploads/` 而改为串行”）、“不再用 `ext-pw.py`”及英文句号切分上的 3 处过严误杀，已同步收紧正则并将对应正负例固化进 `calibrate_all_scorers()`；同时诚实保留原始回执中的 `raw_passed` 与人工核验 `semantic_passed_by_arm` 双口径。*

## 五、四问协议评审（遵循 [`CONTRIBUTING.md`](../CONTRIBUTING.md#changing-the-protocol)）与归档校验

1. **是否属于通用协议？** 属于。`ssot-doctor` 常规审查缺乏显式停步点与无条件打开 `memory-model.md`，是跨仓库、跨宿主诱发冷参考与探测脚本雪崩的通用协议结构缺陷。
2. **替代或移除了什么？** 全量撤回未验证的 `0709132`（`-178` 词），在 `skills/ssot-doctor/SKILL.md` 用结构化 `Bounded review (stop rule)` 与条件化 `memory-model.md` 替换冗长措辞，相对正式版 `f9db0ec` 净减 `-15` 入口词（`3,561 / 3,600`）与 `-15` 热路径词（`9,922 / 10,200`），常驻目录与受管块 `+0 B`，零预算扩容。
3. **验证层级是否匹配影响范围？** 经 `13` 组零模型夹具与评分器校准、双宿主 `156` 次隔离沙箱会话（`H1` `32` + `H2` `57` + 保留 `2` 次中止 + `H3` `65`），外加全部离线 CI 门禁与 `codex-cli 0.172.0` 原生 `Stop` 钩子实机 E2E 验证。
4. **整任务净效果与诚实边界：** 双宿主 Doctor 成本与冷读大幅下降且质量不降反升，非 Doctor 场景（`H3`）双宿主 `14/14` 全过且冷读者更省；仍显式保留三项诚实未知/边界：（a）`dsh` Flash 在 `h2_s3_real_bloat` 20 节大文档上虽仅读 `1` 份触发参考仍达 `180s` 速度上限；（b）同步 `5.28` 后真实生产空间的跨周自然会话回访、真实美元账单与人工审阅分钟数均为 `unknown`；（c）完整原始沙箱证据（已排除凭据与临时 session home）已归档至未入库路径 `research/archives/2026-12-01-goal-v5.28-evidence.tar.gz`（`4,372` 文件，SHA-256 `c55e1f517239fcdde197e12af50120c248f1bc0dc6055fc15021e64318d81323`）。
