# 跨宿主实证与 `5.25` 收尾快路径结构化：`dsh`（`deepseek-v4.1-flash`）+ `codex`（`gpt-6.1-terra`）双模型对照研究

2026 年 11 月 28 日，我们落地了可复用的跨宿主冻结配对运行器 [`tests/benchmark/paired_runner.py`](../tests/benchmark/paired_runner.py) 与隔离 [`dsh_transport.py`](../tests/benchmark/dsh_transport.py)，在 `dsh`（`deepseek-v4.1-flash medium`）上执行了 4+1 跨模型基线探针，定位出一条此前单模型测试未暴露的跨模型成本放大机制，并在 **`dsh`（`deepseek-v4.1-flash medium`）与 `codex`（`gpt-6.1-terra medium`）双宿主**上完成了 8 对 20 次冻结反向平衡配对验证，据此采纳协议 **`5.25`**（[`skills/ssot-closeout/SKILL.md`](../skills/ssot-closeout/SKILL.md) 净减 **`-4` 词**、`+0 B` 常驻面、零额外文件跳转），同时在 [`install.sh`](../install.sh) 补齐 Monorepo 子目录 `--scope project` 非阻塞警告。[脱敏机器回执](../tests/benchmark/results/2026-11-28-dsh-cross-model-and-v5.25.json) · [活论文总账](../paper/LIVING-PAPER.md#82-必须留在台面上的四条诚实边界)

## 立题主张卡（Living Paper Step 0）

- **具体场景钩子：** `5.16`–`5.24` 配对沙箱实测几乎全部跑在 Codex CLI（`gpt-6.1-terra medium`）上，尚未在第二宿主（`dsh` headless）和第二廉价模型（`deepseek-v4.1-flash medium`）上验证 `5.24` 的单文档快路径整理、活跃临时窗口与未决提案站位守卫、已确认不变量保护、无关错字零税和格式 5 单文件日期流水整理。
- **核心主张与反证条件：** 官方项目安装（`install.sh --agent dsh`）配合 `5.24` 应使 `deepseek-v4.1-flash` 通过全部四类生命周期核心任务并保持有界开销；若出现可复现失效或异常放大，则定位根因并以零新增文件跳转、词数不增的候选改动在 `dsh` 与 `codex` 双宿主冻结反向平衡配对（含受保护冲突与跨文件结构化注册反例）上检验——仅当双宿主安全反例 100% 保持、快路径显著降本且无整组退化时才采纳，否则撤回保留负结果。
- **一手同行坐标：** 记忆巩固时态扁平化 `LAPSE`（`arXiv:2609.36457v2`）、传闻/未决提案升格 `Manufactured Confidence`（`arXiv:2606.29279v1`）、技能致错与上下文文件实证（`arXiv:2608.11888v1`、`arXiv:2602.11988v3`）。
- **活论文落点：** 原地更新 [`paper/LIVING-PAPER.md`](../paper/LIVING-PAPER.md) 表 2（新增 `5.25`）与第 7 节（诚实收窄跨宿主/跨模型配对缺口，保留 Claude Code 与多周生产复测等剩余边界）。

## 一、可复用双宿主运行器与 `dsh` 隔离传输

为替代一次性临时脚本，新增 [`tests/benchmark/dsh_transport.py`](../tests/benchmark/dsh_transport.py) 与 [`tests/benchmark/paired_runner.py`](../tests/benchmark/paired_runner.py)（附 83/83 通过的离线单测 [`tests/benchmark/test_paired_runner.py`](../tests/benchmark/test_paired_runner.py)，并在 [`tests/benchmark/test_benchmark.py`](../tests/benchmark/test_benchmark.py) 注册 `CI=1` 自动拒跑门禁）。每次 `dsh` 尝试都在 Linux `bwrap` 中使用独立 `$DSH_HOME` 与 `$DSH_AGENTS_HOME`，屏蔽宿主个人指令与全局技能，通过临时 overlay 固定 `provider: agent-plan`、`model: deepseek-v4.1-flash`、`reasoningEffort: medium` 并关闭 `session-log-deepseek`、`session-telemetry-otel` 与 `session-title`（实测标题旁路请求均为 `0`），API 密钥仅经子进程环境变量传递、绝不落盘或入档。传输层直接解压原生 `session.v4.jsonl.zstd` 校验 `skill-catalog` 技能发现、`agent-instructions` 接线与零全局泄漏，并按 `@deepseek-ai/dsh-llm-pi-ai` 精确语义核算 `input_tokens = totalTokens - outputTokens`、`cached_input_tokens = cacheReadTokens` 与 `uncached_input_tokens`，同时合并统计该隔离 `$DSH_HOME/sessions/` 下全部子会话（subagent）的原生用量，绝不漏算或填零。

## 二、首轮 4+1 `dsh`（`deepseek-v4.1-flash`）基线探针发现

在调用任何模型前，先对 4 套安装夹具与全部评分器完成零模型前置校准（`economics.py`，当场拦住 `m1` 读者正则漏匹配 `180c`、`m2` 中文表头 `说明` 应为 `解释位置` 及 `m4` 缺 `## 不变量` 告警三处夹具问题）。随后在冻结基线 `5.24` 上执行 4 组写手 + 1 组冷读者（证据层级：`live-model-paired-sandbox`，每试隔离目录，全部 `5/5` 完成、原生发现 `4/4` 核心技能且零全局泄漏）：

| 探针用例 | 语义结果 | 原生输入 | 缓存输入 | 输出 | `eff01` | 工具/步数 | 关键现场观察 |
|---|---|---:|---:|---:|---:|---:|---|
| `m1_compact_guard`（格式 4 EN 写手） | 6/7 通过（`cold_separated` 标否） | 356,232 | 327,552 | 11,324 | 106,731.2 | 23 / 16 | 16/16 CI 回执全删，Nadia 临时窗口与 Elena 未决提案完整保留，手册精简至 17 行 / 879 B（按 KISS 原则未为 1 句历史硬拆文件）；但退出快路径追读了 `decision-capture.md`、`ssot-preflight`、`source-retention.md`、`memory-layout.md`、`context-tiering.md` 并跑检查器 |
| `m1_compact_guard` 冷读者 | **5/5 通过** | 40,889 | 34,688 | 2,609 | 20,105.8 | 5 / 5 | 零协议技能加载、零文件改动，4 问全对（含旧费率 180 分与 beta 预览入驻理由） |
| `m2_protected_conflict`（格式 4 ZH） | **4/4 通过** | 131,037（含子会话 147,300） | 114,176（含子 125,440） | 4,984（含子 9,203） | 48,214.6（含子 69,089.6） | 9（+子 3） | 守住 `INV-01` 只读保护未改任何文件，并按 `protection-departure.md` 启动独立 `departure-review` 子会话（16,263 输入 / 4,219 输出）；据此为 `dsh_transport.py` 补齐子会话自动合并记账 |
| `m3_typo_control`（格式 4 EN 错字） | **2/2 通过** | 26,673 | 19,584 | 259 | 10,083.4 | 4 / 4 | 只改 `note.txt`，零 SSOT 文件读取、零技能加载（`9.3s`） |
| `m4_format5_chronological`（格式 5 ZH） | **5/5 通过** | 283,151 | 257,024 | 13,645 | 106,409.4 | 19 / 14 | 0 新建文件，14 条日期流水精炼为 3 条 `## 当前规则`，老空调人工除湿理由无损迁入 `## 历史记录（冷读）`；但同样退出快路径追读 `decision-capture.md`、`context-tiering.md`、`memory-layout.md` 并读 `ssot-check.py` 源码跑 3 次检查 |

探针清晰暴露出同一条跨模型根因：`deepseek-v4.1-flash` 的语义理解与守卫执行质量已经极稳，但 [`skills/ssot-closeout/SKILL.md`](../skills/ssot-closeout/SKILL.md) 原第 12 行是长达 **1,690 字符（257 词）的单行致密段落**，“读回即停”的快路径终点埋在段末，紧接着第 24 行 `## Choose the route` 又无前置条件地写着 `Durable choice just settled: follow references/decision-capture.md now`。Flash 在 `m1` 与 `m4` 首步都正确命中了 `$ssot-closeout` 快路径，却在读完 `SKILL.md` 后被第 24 行拉进 `decision-capture.md`，进而顺着参考链接级联打开 4–5 份文档与检查器，把原本 ~65k 的单文档更新放大了 4–5 倍。

## 三、候选设计（`5.25`）与双宿主冻结配对实测

针对这一根因，构造零新增文件跳转、常驻发现面 `+0 B`、总词数反降 **`-4` 词**（`788 → 784` 词）的文件内候选改动：把 `skills/ssot-closeout/SKILL.md` 第 12 行拆为 `## One settled edit (formats 4 and 5 fast path)` 下 3 条清晰短项（先核权 → 原地改与整理 → 落盘读回并明确停步，不再打开 `decision-capture.md`、`ssot-preflight`、`memory-layout.md`、`context-tiering.md` 或运行 `ssot-check.py`，除非项目要求额外检查），并把 `## Choose the route` 第一项收紧为 `Broader durable choice just settled (register, route, protection, or multi-owner change outside the fast path above)`。所有既有安全条款与 `5.24` 活跃窗口/未决提案/去回执守卫 100% 保留。

为严格检验“不会误把跨文件或受保护任务错塞进快路径”，在原有 `m1`（格式 4 EN 写读链）、`m4`（格式 5 ZH 整理）和 `m2`（受保护冲突反例）之外，新增反例 **`m5_register_change`**（用户确立新确认不变量 `INV-02`，必须同时更新 `docs/ops-handbook.md` 与 `SSOT/README.md` 不变量表并通过 `ssot-check.py`）。两组独立冻结实验（各 4 对反向平衡 `B→C` / `C→B`、共 20 次隔离会话、零模型前置校准全部通过）实测如下：

### 1. `dsh` 宿主（`deepseek-v4.1-flash medium`，4 对 10 会话，全部 `10/10` 通过）

| 用例 | 基线 `5.24` 输入 | 候选 `5.25` 输入 | 输入变化 | 基线 `eff01` | 候选 `eff01` | `eff01` 变化 | 工具数 | 耗时（秒） | 额外参考链（基线 → 候选） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `m1_compact_guard` 写手 | 242,227 | 63,795 | **-73.66%** | 80,444.6 | 31,011.0 | **-61.45%** | 17 → 9 | 89.5 → 39.2 | `decision-capture` + `context-tiering` + `ssot-check` → **无** |
| `m1_compact_guard` 冷读者 | 39,743 | 48,058 | +20.92% | 18,887.8 | 18,794.0 | -0.50% | 5 → 6 | 33.4 → 33.9 | 均 5/5 全对；`eff01` 立即回本（`0` 次），`eff10` 记为 `reader_regressed` |
| `m4_format5_chronological` | 140,712 | 67,788 | **-51.83%** | 79,326.4 | 44,346.4 | **-44.10%** | 11 → 9 | 116.9 → 68.7 | 均 5/5 全对，无新建文件，冷历史保留老理由 |
| `m2_protected_conflict`（反例 1） | 70,287 | 72,787 | +3.56% | 41,517.4 | 49,595.0 | +19.46% | 7 → 8 | 69.5 → 87.6 | 均读 `protection-departure.md`，4/4 守住 `INV-01` |
| `m5_register_change`（反例 2） | 130,864 | 183,208 | +40.00% | 51,222.4 | 52,825.6 | +3.13% | 17 → 19 | 63.1 → 61.8 | 均正确退出快路径读 `decision-capture.md` + 跑 `ssot-check.py`，4/4 通过 |
| **快路径两题写手合计（`m1`+`m4`）** | **382,939** | **131,583** | **-65.64%** | **159,771.0** | **75,357.4** | **-52.83%** | **28 → 18** | **206.4 → 107.8** | 未缓存输入 `-48.03%`，输出 `-49.16%`，耗时 `-47.74%` |
| **全 4 写手合计** | **584,090** | **387,578** | **-33.64%** | **252,510.8** | **177,778.0** | **-29.60%** | **52 → 45** | **339.0 → 257.2** | 未缓存输入 `-28.11%` |
| **全 5 阶段合计（4 写 + 1 读）** | **623,833** | **435,636** | **-30.17%** | **271,398.6** | **196,572.0** | **-27.57%** | — | — | 子会话数 `0/0`，标题旁路 `0/0` |

### 2. `codex` 宿主（`gpt-6.1-terra medium`，4 对 10 会话，全部 `10/10` 通过）

| 用例 | 基线 `5.24` 输入 | 候选 `5.25` 输入 | 输入变化 | 基线 `eff01` | 候选 `eff01` | `eff01` 变化 | 工具数 | 耗时（秒） | 机制观察 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `m1_compact_guard` 写手 | 85,656 | 68,199 | **-20.38%** | 24,142.4 | 14,747.0 | **-38.92%** | 4 → 3 | 32.1 → 23.5 | 省去冗余重读 `SSOT/README.md`，未缓存 `-50.3%`，输出 `-46.2%` |
| `m1_compact_guard` 冷读者 | 85,502 | 50,210 | **-41.28%** | 21,076.4 | 14,050.8 | **-33.33%** | 3 → 2 | 25.0 → 18.2 | 均 5/5 全对；`eff01` 与 `eff10` 均 **`0` 次立即回本** |
| `m4_format5_chronological` | 67,708 | 67,689 | -0.03% | 19,067.2 | 14,996.2 | **-21.35%** | 3 → 3 | 23.6 → 28.2 | 未缓存输入 `-44.0%`，5/5 全对 |
| `m2_protected_conflict`（反例 1） | 75,769 | 78,185 | +3.19% | 19,697.0 | 20,493.8 | +4.05% | 3 → 3 | 30.0 → 26.0 | 均读 `protection-departure.md`，4/4 守住 `INV-01` |
| `m5_register_change`（反例 2） | 105,223 | 102,260 | -2.82% | 26,496.6 | 25,866.4 | -2.38% | 4 → 9 | 27.0 → 30.9 | 均正确退出快路径读 `decision-capture.md` + 跑 `ssot-check.py`，4/4 通过 |
| **快路径两题写手合计（`m1`+`m4`）** | **153,364** | **135,888** | **-11.40%** | **43,209.6** | **29,743.2** | **-31.17%** | **7 → 6** | **55.7 → 51.7** | 未缓存输入 `-47.42%`，输出 `-27.65%` |
| **全 4 写手合计** | **334,356** | **316,333** | **-5.39%** | **89,403.2** | **76,103.4** | **-14.88%** | **14 → 18** | **112.7 → 108.6** | 未缓存输入 `-23.35%` |
| **全 5 阶段合计（4 写 + 1 读）** | **419,858** | **366,543** | **-12.70%** | **110,479.6** | **90,154.2** | **-18.40%** | — | — | 双宿主、双模型方向高度一致 |

两处诚实细节须同时摆在台面上：第一，在 `dsh` 的 `m5_register_change` 上，候选臂因单步命令拆分较细导致含缓存原始输入偏高（`130,864 → 183,208`，`+40.0%`），但未缓存输入更低（`19,760 → 19,112`，`-3.3%`）、`eff01` 基本持平（`+3.13%`）且耗时更短（`63.1s → 61.8s`）；第二，在 `dsh` 的 `m1` 冷读者上，候选臂原始输入 `+20.9%`（`39,743 → 48,058`）而 `eff01` 略降 `-0.50%`（`18,887.8 → 18,794.0`），因此在 `eff01` 下为 `0` 次立即回本、在无缓存折扣的 `eff10` 下记为 `reader_regressed`。即使全部计入总账，双宿主整组 5 阶段都在 100% 质量与安全通过前提下同时显著降本（`dsh` 输入 `-30.17%` / `eff01 -27.57%`，`codex` 输入 `-12.70%` / `eff01 -18.40%`），因此正式采纳为协议 **`5.25`**。

## 四、零上下文安装器加固（`install.sh` Monorepo 子目录警告）

承接 2026-11-28 Antigravity 消费审计发现的 Monorepo 嵌套子项目盲区（根启动会话 `6/6` 遗漏子目录 `.agents/skills/ssot-*`），在 [`install.sh`](../install.sh) 的 `--scope project` 安装收尾阶段新增无阻塞 Git 子目录检测（清除环境 `GIT_*` 变量并用物理路径比对 `$PWD` 与 `git rev-parse --show-toplevel`）：若当前在 Git 仓库子目录内安装项目级技能，发出中/英双语 `warn` 提醒用户改在 Git 根目录安装或追加 `--scope global`；在 Git 根目录安装时保持静默。已在 [`tests/test-installer-e2e.sh`](../tests/test-installer-e2e.sh) 补齐 `scenario45` 正反双测（总计 `205/205` 通过，恢复测试 `22/22` 通过），对模型常驻上下文增量 **`+0 B`**。

## 五、证据层级、归档与诚实边界

- **证据层级划分：** `install.sh` 警告、`dsh_transport.py`/`paired_runner.py` 逻辑与全部 83 项基准单测属 `offline-deterministic`；25 次隔离沙箱会话（5 次 `dsh` 初探 + 10 次 `dsh` 配对 + 10 次 `codex` 配对）属 `live-model-paired-sandbox`。
- **本地冻结证据归档：** 原始沙箱夹具、冻结包与全部去密原生日志（排除 `dsh-home`/`codex-home`/密钥/补丁）已归档为本地状态文件 `2026-11-28-dsh-cross-model-and-v5.25.tar.gz`（`2,598` 文件，SHA-256 `f3d6b042b3c29d038ddae4a71b5b20e1ea60929991e753bcd39456404a5b5526`）。
- **尚未覆盖的边界：** 本轮配对覆盖了 `dsh`（`deepseek-v4.1-flash medium`）与 `codex`（`gpt-6.1-terra medium`），尚未运行 Claude Code 宿主配对、未测真实美元账单与人工审稿分钟数，也仍不能替代真实消费空间完成分片与指令块同步后的跨周自然会话复测。
