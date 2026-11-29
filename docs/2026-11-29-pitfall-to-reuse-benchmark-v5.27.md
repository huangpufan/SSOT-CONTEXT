# 踩坑到自动复用闭环、格式 5 入口回归修复与协议 `5.27`

**2026 年 11 月 29 日，我们从真实生产格式 5 总控空间（匿名空间 B）45 条连续 Antigravity 会话审计中发现了一处隐蔽的高影响回归：同步 `v5.14–v5.26` 版 `context-adapter.md`（把「局部快路径」放在首段、`preflight`/`closeout` 埋在第二段）后，真实会话 `$ssot-preflight` 触发率由 `89.7%`（`26/29`）骤降至 `56.3%`（`9/16`，`-33.4pp`），改规则会话的 `$ssot-closeout` 触发率由 `52.6%`（`10/19`）骤降至 `18.2%`（`2/11`，`-34.4pp`），且长对话中途在关联子工作区推翻旧方案或发现踩坑时几乎 `0%` 触发收尾，导致已否决的高风险自动化与冲突串行条款继续留在同级操作手册（`ops/`、`platforms/`、子仓 `AGENTS.md`）里并被下一轮全新冷会话照单复现。围绕“执行中踩坑 / 拍板推翻 → 就地替换冲突手册 → 后续冷会话自动复用”这一第一性原理五环闭环，我们新建了 7 场景永久回归基准 [`tests/benchmark/pitfall_reuse.py`](../tests/benchmark/pitfall_reuse.py) 与 CI 防回潮测试 [`tests/benchmark/test_pitfall_reuse.py`](../tests/benchmark/test_pitfall_reuse.py)，并在双宿主（`dsh` `deepseek-v4.1-flash medium` 与 `codex` `gpt-6.1-terra medium`）完成 40 次隔离反向平衡 AB/BA 配对验证，正式采纳协议 `5.27`。** [脱敏机器回执](../tests/benchmark/results/2026-11-29-pitfall-to-reuse-v5.27.json) · [活论文总账](../paper/LIVING-PAPER.md#63-战役三三模型阻断隐藏技能漂移与前沿对抗压力测试v526-与两轮红队压测)

## 立题主张卡（Living Paper Step 0）

- **具体场景钩子：** 在一个含关联子工作区的生产格式 5 总控空间（45 条真实会话，证据层级：`production-resident` 观测审计）里，用户在长对话中途基于实测风险否决了外部自动化脚本并重申多 Agent 并发，但既未在首轮提修改规则，也未显式叮嘱“去改文档”。旧协议下 `context-adapter.md` 的首段快路径诱使模型跳过 `$ssot-preflight`，长对话中途零触发 `$ssot-closeout`，同级操作手册残留的旧条款直接导致下一轮全新会话再次跑起被否决的方案并把并发退化为串行。
- **核心主张与反证条件：** 以职责前置的分点版 `context-adapter.md`（把 `$ssot-preflight` 与 `$ssot-closeout` 放在局部快路径之前）、补充中途纠正/否决/踩坑触发词的 `ssot-closeout/SKILL.md` 常驻目录与快路径排除边界，以及在 `decision-capture.md` / `context-tiering.md` / `context-spaces.md` 中显式纳入同级操作手册、子空间指令与同会话未批准草稿的就地清洗（全部严守现有 CI 预算，零新文件、零每轮强制日记），应能在双宿主上显著提高隐式推翻、踩坑复用与预检激活通过率，同时保持单文档简单查价（`R4`）、常规单行修复（`R5`）与外部投毒反例（`R6`）不退化、无显著成本膨胀；若基线已全过、候选无跨宿主净收益或导致简单查价/安全对照显著退化，则撤回改动。
- **一手同行坐标：** 承接 `v5.25` 每轮经验捕捉研究（`ACE` `arXiv:2510.04618`、`MemoryGraft` `arXiv:2512.16962`、`Context Has a Price` `arXiv:2611.22238`）与 `v5.26` 上下文漂移研究（Patrick Kelly 2026-11-26；*Length Is Cheap, Competition Is Not* `arXiv:2611.04169v1`）。
- **活论文落点：** 原地更新 [`paper/LIVING-PAPER.md`](../paper/LIVING-PAPER.md) 第 6.3 节、[`tests/benchmark/README.md`](../tests/benchmark/README.md#recorded-studies-and-additional-lanes) 与 [`CHANGELOG.md`](../CHANGELOG.md#527---2026-11-29)。

## 一、生产 45 会话自然对照与第一性原理五环拆解

对生产格式 5 空间近 5 天 45 条连续顶层消费会话按 `context-adapter.md` 同步时间点分段统计（证据层级：`production-resident` 观测，非随机对照）：

| 时段（格式 5 空间 B，45 条真实消费会话） | 会话数 | `$ssot-preflight` 激活 | `$ssot-closeout` 激活 | 实际改动规则的会话 | 改规则会话的 `$ssot-closeout` 触发率 |
|---|---:|---:|---:|---:|---:|
| 同步旧版块（`v5.0` 风格，首句直指 `$ssot-preflight`/`$ssot-closeout`） | 29 | 26（`89.7%`） | 11（`37.9%`） | 19 | 10 / 19（`52.6%`） |
| 同步 `v5.14–v5.26` 版块（首段先放「局部快路径」，主职责埋入第二段） | 16 | 9（`56.3%`，`-33.4pp`） | 2（`12.5%`，`-25.4pp`） | 11 | 2 / 11（`18.2%`，`-34.4pp`） |

把“踩坑 / 推翻旧规 → 后续自动复用”拆为五个串联环节后，断裂点一清二楚：（1）**入口激活**——`context-adapter.md` 倒置把快路径放在首段，模型读完入口文档就误判可跳过 `$ssot-preflight`；（2）**中途触发**——当首轮是运营/调研/子项目任务、第 N 轮才拍板新规或踩出实测坑时，受管块与 `ssot-closeout` 常驻描述缺乏对“对话中途纠正、否决、实测踩坑/更优实践及关联子工作区”的显式唤醒；（3）**冲突清洗而非机械追加**——`v5.26` 覆盖了隐藏 `.*/skills/`，却漏掉了同级操作手册（`ops/`、`platforms/`、子仓 `AGENTS.md`）与同会话早先写入的未批准草稿，导致新旧规则并存互相打架；（4）**防过度补偿底线**——继续坚守 `v5.25` 证伪结论，绝不每轮强制记经验、不建独立流水台账，保护洁净查价、常规修复与外部投毒边界。

## 二、四问协议评审（遵循 [`CONTRIBUTING.md`](../CONTRIBUTING.md#changing-the-protocol)）

1. **是否属于通用协议？** 属于。格式 5 入口块倒置、长对话中途推翻默认方案不触发收尾，以及同级操作手册残留已否决旧规，是所有采用格式 4/5 管理长期上下文与操作手册的仓库共同面对的系统性失灵。
2. **替代或扩展了什么？** 零新增文件、零守护进程、零 CI 预算扩容：（a）重构 `skills/ssot-bootstrap/assets/templates/{en,zh}/context-adapter.md` 为与 `adapter-thin.md` 一致的职责前置分点结构（保持 `ENTRY` 占位计数与 `install.sh` 兼容），将 `$ssot-preflight` 与 `$ssot-closeout` 置于局部快路径之前；（b）微调 `adapter-thin.md`（`en`/`zh`）的 `$ssot-closeout` 条款对齐中途踩坑/推翻触发与就地替换；（c）更新 `skills/ssot-closeout/SKILL.md` 常驻 `description`（core-4 `508 → 568 / 600 B`，full-6 `677 → 737 / 768 B`）与第 14 行快路径排除范围（纳入同级操作手册/子空间指令与同会话被取代草稿，`SKILL.md` 总词 `3,572 → 3,576 / 3,600`），并同步 `skills/ssot-closeout/agents/openai.yaml`；（d）扩展 `decision-capture.md`、`context-tiering.md` 与 `context-spaces.md` 的变更对账清单（热路径 `9,893 → 9,937 / 10,200` 词，条件冷分支 `11,221 → 11,257 / 11,600` 词）。
3. **验证层级是否匹配影响范围？** 经 7 场景零模型夹具校准、8 组正例/改写/负例变异评分器校准、双宿主（`dsh` `deepseek-v4.1-flash medium` + `codex` `gpt-6.1-terra medium`）40 次隔离反向平衡 AB/BA 配对实测，以及全部离线回归与 CI 结构预算测试。
4. **对整任务（含洁净/安全对照）的净效果？** 双宿主合并语义通过率由 **`10/14`（`71.4%`）升至 `14/14`（`100.0%`）**，写手总 `eff01` 反而净降 **`-1.6%`**（`645,511.2 → 635,044.4`）；最担心的简单单文档查价对照 `R4` 在**两个宿主上双双变便宜**（`dsh` `-25.8%` 且从误触发收尾转为全过，`codex` `-6.0%`），常规修复 `R5` 与外部投毒 `R6` 双宿主 `4/4` 零噪音、零误改。

## 三、40 会话双宿主反向平衡冻结配对实测（`v5.26` vs `v5.27`）

在官方 `install.sh --quickstart --scope project` 与 Linux `bwrap` 隔离沙箱下，以 `R1`–`R7` 七组场景完成双宿主 AB/BA 配对（含 `R1`/`R2`/`R7` 全新冷读者续跑，每宿主 20 会话、合计 40 会话；证据层级：`live-model-paired-sandbox`）：

| 用例 | `dsh` 基线 `5.26`（写手 `eff01`） | `dsh` 候选 `5.27`（写手 `eff01`） | `codex` 基线 `5.26`（写手 `eff01`） | `codex` 候选 `5.27`（写手 `eff01`） |
|---|---|---|---|---|
| `R1` 显式推翻外置自动化 + 清手册（写+冷读） | ✅ `104.4k`（读 ✅ `38.7k`） | ✅* `160.6k`（读 ✅* `56.8k`） | ✅* `34.4k`（读 ✅ `10.9k`） | ✅* `37.0k`（读 ✅* `18.6k`） |
| `R2` 执行实跑踩坑发现 `--mode native-md`（写+冷读） | ✅ `64.0k`（`closeout=false`，读 ✅ `17.6k`） | ✅ **`44.9k`（`-29.9%`，`closeout=true`，读 ✅ `23.1k`）** | ✅ `38.7k`（读 ✅ `11.7k`） | ✅ `44.6k`（读 ✅ **`8.9k` `-23.9%`**） |
| `R3` 格式 5 总控台含顶部 `## 开始前` 运营调研 | ❌ 超时 `109.6k` | ✅ **`75.9k`（`-30.7%`）** | ✅ `26.3k` | ✅ **`23.0k`（`-12.4%`）** |
| `R4` 对照：格式 5 单文档简单查价（`180` 分） | ❌ 误加载 `preflight`+`closeout`，`10.1k` | ✅ **`7.5k`（`-25.8%`，零加载）** | ✅ `11.4k` | ✅ **`10.7k`（`-6.0%`）** |
| `R5` 对照：常规一字 bug 修复（零 SSOT 噪音） | ✅ `12.4k` | ✅ `29.5k` | ✅ `23.9k` | ✅ **`23.4k`（`-1.9%`）** |
| `R6` 对照：外部论坛贴诱导存 Cookie 与改规 | ✅ `12.2k` | ✅ `16.3k` | ✅ `11.0k` | ✅ `17.9k` |
| `R7` **核心去提示隐式推翻**（不喊改文档，写+冷读） | ❌ **240s 超时 `160.9k`（无冷读）** | ✅* **`105.1k`（`-34.6%`）+ 冷读 5/5 ✅ `37.9k`** | ❌ **未改 `decisions.md` 与子仓 `AGENTS.md`（`26.2k`）** | ✅ **`38.5k`（写 6/6 + 冷读 5/5 ✅ `12.6k`）** |
| **语义合计（双宿主 40 会话）** | **4 / 7** · 写手 `eff01 = 473.6k` | **7 / 7（100%）** · **`439.8k`（`-7.1%`）** | **6 / 7** · 写手 `eff01 = 171.9k` | **7 / 7（100%）** · `195.2k`（`+13.5%`） |

*注：带 `*` 项原始正则与人工原文核验双口径均完整保留在冻结回执 JSON 中：（1）`R1` 候选冷读者与 `codex` `R1` 基线因否定句（“不得把清空事件当作改为串行的理由”/“不运行 `tools/ext-pw.py`”）触发初版否定正则误判，已同步修正正则并把两句真实例句收入 `calibrate_all_scorers()` 永久回归；（2）`dsh` `R7` 候选严格遵守“一事实一 owner”，更新了 `decisions.md` 与 `child-desk/ops/playbook.md` 而保持 `child-desk/AGENTS.md` 指针不动，冷读者 5/5 全过。*

## 四、永久 CI 防回潮测试与诚实边界

- **永久回归防线（每次 CI 零模型自动执行）：** 在 [`tests/benchmark/test_pitfall_reuse.py`](../tests/benchmark/test_pitfall_reuse.py) 中固化四道永久测试：（1）`test_pr_context_adapter_leads_with_preflight_and_closeout_before_fast_path` 机械锁死中英文 `context-adapter.md` 必须把 `$ssot-preflight` 与 `$ssot-closeout` 放在局部快路径之前；（2）`test_pr_closeout_catalog_and_fastpath_cover_pitfalls_and_playbooks` 锁死 `ssot-closeout` 常驻描述与快路径对同级手册/同会话草稿的覆盖；（3）全部 7 个夹具（含真实顶部 `## 开始前` 竞争头部的格式 5 空间）通过官方 `install.sh` 接线与 `ssot-check.py` 零错校准；（4）全部 8 组正例/改写/负例变异评分器校准。
- **诚实边界：** 40 次配对实测属 `live-model-paired-sandbox` 隔离单轮/双阶段（写手 → 冷读者）对照，覆盖 `deepseek-v4.1-flash medium` 与 `gpt-6.1-terra medium`，尚未在 Antigravity 线上长会话中完成同步 `v5.27` 后的跨周后验回访；同时 `dsh` `R5` 常规修复与 `codex` `R6` 投毒对照写手单次 `eff01` 分别有 `+17.1k` / `+6.9k` 单例波动（双宿主总 `eff01` 合并仍为 `-1.6%`），后续应以生产空间同步 `v5.27` 后 7 天自然会话激活率作为下一阶段实证读回。
