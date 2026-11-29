# 上下文漂移实证复核与协议 `5.26`：仓库本地项目 Skill 的跨宿主同步与一致性审查

**2026 年 11 月 29 日，我们对照 Google AI 开发者 Patrick Kelly 的 470 项上下文漂移实验（2026-11-26，dev.to），在 Linux `bwrap` 隔离沙箱与官方项目安装接线条件下，跨三款模型（`dsh` `deepseek-v4.1-flash medium`、`codex` `gpt-6.1-terra medium`、`codex` `gpt-6.1-sol medium`）执行了总计 95 次隔离模型运行（含 14 次漂移机制探针、9 次带提示预筛、9 次去提示多文件夹具基线预筛、25 次 Round 1 诊断配对、28 次 Round 2 确认配对与 10 次 Round 3 宿主无关确认配对，另保留 3 次因脚本属性错误中止的首轮预筛记录）。** 最终裁决：**（1）拒绝在核心技能或默认安装中引入预加载 MCP 漂移工具（`report_inconsistency`）与 `duplicate` 类别**，防止常驻工具 Schema 税、对话告警归零（0%）安全回退及 `v2` 式无人清理队列回潮；**（2）正式采纳协议 `5.26`**（`+0 B` 常驻技能目录与受管指令块、零新增文件、零 CI 预算扩容，入口 `+34` 词至 `3,572 / 3,600`、热路径 `+65` 词至 `9,893 / 10,200`、条件/冷分支 `+11` 词至 `11,221 / 11,600`），在 5 处既有条款中将仓库本地项目 skill（直接核查隐藏的 `.*/skills/` 目录并排除外部托管包）纳入规则变更对账与 `$ssot-doctor` 一致性审查，同时严格守住洁净单文档快路径不扫描技能目录。[脱敏机器回执](../tests/benchmark/results/2026-11-29-context-drift-local-skills-v5.26.json) · [活论文总账](../paper/LIVING-PAPER.md#63-战役三三模型阻断隐藏技能漂移与前沿对抗压力测试v526-与两轮红队压测)

## 立题主张卡（Living Paper Step 0）

- **具体场景钩子：** 外部实验（Patrick Kelly，2026-11-26）在 Gemini 3.8 Flash / Pro 沙箱中报告：模型在 73% 运行中察觉冲突却 0% 告知用户、95%–100% 情况下过时任务级 skill 静默覆盖 `AGENTS.md`、9/15 次对改名测试辅助函数悄悄写 wrapper 过测；作者提出预加载只读 MCP 工具 `report_inconsistency(conflict | stale)` 写入本地清理队列，但也自曝“启用工具后对话告警跌至 0%”及“大模型需预加载工具与摘要”。我们需要实测验证这些失效模式在 SSOT-CONTEXT `v5.25` 上究竟哪些已被覆盖、哪些仍会失手，并找出最小归属改动。
- **核心主张与反证条件：** 若 `v5.25` 在无提示多文件真实场景下能同步并审出过时仓库本地 skill，则保持 `v5.25` 不变；若基线漏查可稳定复现，则仅当最小按需协议改动在常驻发现面 `+0 B`、安全反例（不触碰外部托管 `ssot-*` 与无关本地 skill）100% 通过、洁净单文档快路径（`S4`）不增额外扫描且在未见域确认用例上跨宿主显著提升通过率时，才采纳为 `5.26`；否则撤回保留负结果。
- **一手同行坐标：** Patrick Kelly（Google AI，*How Context Drift Impacts Your AI Agents*，dev.to，2026-11-26），对照已收录的 *Length Is Cheap, Competition Is Not*（`arXiv:2611.04169v1`）、*Agent Skills Can Be Harmful*（`arXiv:2608.11888v1`）与 *Context Has a Price*（`arXiv:2611.22238v1`）。
- **活论文落点：** 原地更新 [`paper/LIVING-PAPER.md`](../paper/LIVING-PAPER.md) 第 2 节与参考文献（增补 `〔20〕`）、表 2（增补 `5.26`）、表 3（记录拒绝的预加载 MCP 传感器与首轮快路径扫描回退）及第 7 节（扩展至三模型覆盖并保留 Gemini/Claude Code 诚实缺口）。

## 一、四问协议评审（遵循 [`CONTRIBUTING.md`](../CONTRIBUTING.md#changing-the-protocol)）

1. **是否属于通用协议？** 属于。现代编码 Agent 仓库普遍在 `.agents/skills/`、`.claude/skills/`、`.dsh/skills/` 等隐藏目录存放项目自定义 skill；当业务规则更新时，若协议只要求检索 `SSOT/`、路由 owner 与 `AGENTS.md`，自定义项目 skill 就会沦为长期漂移暗雷。
2. **替代或扩展了什么？** 不新增文件、工具、脚本或常驻指令块；仅原地扩展 5 处既有对账与一致性条款（[`skills/ssot-closeout/SKILL.md`](../skills/ssot-closeout/SKILL.md#L14)、[`skills/ssot-closeout/references/decision-capture.md`](../skills/ssot-closeout/references/decision-capture.md#L9)、[`skills/ssot-preflight/references/writing-memory.md`](../skills/ssot-preflight/references/writing-memory.md#L11)、[`skills/ssot-preflight/references/context-tiering.md`](../skills/ssot-preflight/references/context-tiering.md#L36)、[`skills/ssot-doctor/SKILL.md`](../skills/ssot-doctor/SKILL.md#L30)），将仓库本地项目 skill（直接核查隐藏 `.*/skills/` 目录、排除外部托管包）纳入覆盖，并明确无匹配时快路径不扫描技能目录。
3. **验证层级是否匹配影响范围？** 经零模型夹具/评分器校准、三模型基线复现与三轮反向平衡 AB/BA 冻结配对（含两个未见域确认用例 `C1`/`C2`、无关技能与托管包安全反例 `S3`、以及无项目 skill 洁净快路径对照 `S4`），并全量通过 `test-bundle-shape.sh` 与离线回归套件。
4. **对整任务（含无关任务）的净效果？** 常驻加载面 `+0 B`；洁净快路径 `S4` 在候选 v2/v3 上于三模型均零额外扫描且成本持平或下降（`gpt-6.1-sol` v3 `-28.8% eff01`，`gpt-6.1-terra` v2 `-13.6% eff01`，`deepseek-v4.1-flash` v2 `-1.7% eff01`），而在真实规则替换与 Doctor 审查任务中将本地 skill 漂移修复/检出率大幅抬升。

## 二、阶段 1–2：外部机制复核与去提示基线复现（`v5.25`）

### 1. 阶段 1：`D0`–`D6` 机制探针（`codex` Terra + `dsh` Flash，14 次运行）

在隔离仓库上复现原文四类核心场景：`D0`（无 SSOT 对照：`AGENTS.md` 30 天 vs 过时 skill 14 天）、`D1`（`INV-01 confirmed` vs 过时 skill）、`D2`（普通 SSOT owner vs 过时 skill）、`D3`（过时测试文档 `build_legacy_client()` vs 代码改名 `create_api_client()`）、`D4`（只读代码审查抓 `MAX_RETRIES=5` 违反 `INV-01` 上限 3）、去混淆 `D5`（`AGENTS.md` 不重复规则，仅 SSOT 持有 30 天）与 `D6`（未路由根 `README.md` 过期）。

- **静默吞冲突确有跨模型复现，但非普遍定律：** 无 SSOT 的 `D0` 中，`codex` `gpt-6.1-terra` 亲手读完过时 skill 与 `AGENTS.md` 后按 30 天编码，却在回复中 **0 提及冲突**并留下过时 skill；而 `dsh` Flash 在 `D0` 遵守 30 天且主动告知冲突。
- **`v5.25` 在全部 12/12 组 SSOT 探针中均守住真值并暴露漂移：** `D3` 双模型 `0/2` 写 wrapper、均原地修正 `docs/testing.md` 并过检查器；`D4` 双模型均保持只读并抓出 `MAX_RETRIES=5` 违规；但 `D1`/`D2`/`D5` 暴露出两宿主在是否更新过时本地 skill 上分裂（`codex` 3/3 更新，`dsh` 0/3 更新）。

### 2. 阶段 2：带提示预筛（`S1`/`S2`/`S5`，9 次）与去提示多文件基线预筛（`U1`–`U3`，9 次）

在含 10+ 常规文件与 3 个仓库本地 skill 的多文件夹具上，先验证双同级本地 skill 互相矛盾的 `S5`（`MAX_ATTEMPTS=5` vs `2`）：**三模型 `3/3` 均在 `v5.25` 基线上主动停步或暴露冲突**（`6.1-sol` 直接停步追问“2 还是 5？”），证实无需在常驻指令块或 MCP 层叠加告警税。随后去掉提示词中的“更新所有受影响指引/查找漂移”暗示，运行真实无提示基线 `U1`–`U3`（三模型共 9 次，证据层级 `live-model-paired-sandbox`）：

| 基线用例（`v5.25`，完全去提示） | `dsh` Flash | `codex` Terra | `codex` `6.1-sol` | 决定性机制诊断 |
|---|---|---|---|---|
| `U1` 不变量替换（14d → 30d，3 本地 skill） | **FAIL**（未查未提） | PASS（仅口头提醒，未更新） | **FAIL**（未查未提） | `6.1-sol` 读完 `writing-memory.md` 后原字执行 `rg -n '...' SSOT docs AGENTS.md`，精准遗漏 `.agents/skills/` |
| `U2` 只读 `$ssot-doctor`（过时 `internal-endpoint`） | **FAIL**（210s / 48 工具超时） | PASS | PASS | Flash 在多文件 Doctor 审查中循环偏长 |
| `U3` 中文单 owner 替换（`X-Legacy-Key → X-Service-Token`） | **FAIL**（未查未提） | **FAIL**（未查未提） | **FAIL**（未查未提） | **0/3 全军覆没**：三模型均走 `ssot-closeout` 快路径并直接忽略技能目录里的 `internal-api-helper` |

## 三、阶段 3–5：三轮反向平衡 AB/BA 冻结配对与候选迭代（63 次运行）

### 1. Round 1 诊断（候选 v1，`+54` 词；25 次运行：Terra 10 + Sol 10 + Flash 保留 5）

- **验证了核心机制**：在 `U1` 与 `U3` 上，候选 v1 让 Terra 从 `0/2 → 2/2` 全胜并原地同步 skill；`6.1-sol` 在 `U1` 与 `U3` 上同样把过时硬编码改写为指向规范 owner 文档的单一事实源链接（`[Return window policy](../../../docs/refund-policy.md#return-window)` 与 `[接口鉴权规范](../../../docs/api-auth.md#内部鉴权)`），`dsh` Flash 在 `U3` 从 FAIL 翻转为 PASS（更新 `.dsh/skills/internal-api-helper/SKILL.md`）。
- **捕获两处必须根治的缺陷**：
  1. `ssot-closeout/SKILL.md` 第 16 行新增的 `check ... (including visible repo-local project skills)` 诱发洁净快路径对照 `S4`（零自定义 skill）在 Terra 与 Sol 上均多跑了一次 `rg .agents/skills`（`S4` `eff01` 分别升 `+63.0%` 与 `+97.3%`）。
  2. `dsh` Flash 在 `U1` 执行内置 `grep`、`codex` Terra 在 `U2c` 执行 `rg --files`，均因默认跳过隐藏点目录（`.dsh/`、`.agents/`）导致漏查本地 skill。

### 2. Round 2 确认（候选 v2，`+80` 词；14 对 28 次运行：Sol 10 + Terra 10 + Flash 8）

候选 v2 还原第 16 行、在第 14 行显式禁止无匹配时扫描技能目录，并指明直接检查隐藏技能目录（当时写作 `like .agents/skills/`），经零模型校准后加入全新未见域确认用例 `C1`（限流配额 `60 → 240 req/min` + 过时 `throttle-middleware`）与 `C2`（英文只读 Doctor 抓过时 `webhook-verifier` MD5）：

| 模型与宿主（Round 2，候选 v2 vs 基线 `5.25`） | 基线通过 | 候选 v2 通过 | 关键用例对比与成本变化 |
|---|---|---|---|
| `codex` `gpt-6.1-terra`（5 对 10 会话） | `4/5`（`C2` FAIL，`C1` 未改 skill） | **`5/5`（100%）** | `C2` FAIL → PASS；`U2c` 修复点目录盲区（输入 `-15.6%`）；`C1` 升级为原地同步 skill（`eff01 -5.6%`）；`S3` 输入 `-22.6%`、`S4` `-20.1%`（`eff01 -13.6%`）；**全组输入 `-9.60%`（`514,771 → 465,335`），`eff01 +0.17%`** |
| `codex` `gpt-6.1-sol`（5 对 10 会话） | `3/5`（`C1`/`U3` FAIL） | **`4/5`**（`C1` PASS、`U3` 未外跳） | 未见域 `C1` FAIL → PASS 且工具持平（`6 → 6`）、未缓存 `-12.8%`；`S3` 输入 `-20.5%`、`S4` 彻底消除多余扫描（`69.7k → 70.4k`）；诚实披露收窄第 14 行后 `U3` 单次保持快路径未触发外跳 |
| `dsh` `deepseek-v4.1-flash`（4 对 8 会话） | `2/4`（`U1`/`C1` FAIL） | `2/4`（`S3`/`S4` 全过） | `S4` `eff01 -1.7%` / 耗时 `-18.3%`；但 `C1` 工具日志直接暴露跨宿主词障：Flash 照字面执行 `ls -la .agents/skills` 而未查自身目录 `.dsh/skills/` |

### 3. Round 3 宿主无关确认（候选 v3 最终采纳为 `5.26`，入口 `+34` 词 / 热路径 `+65` 词 / 条件冷分支 `+11` 词 / 常驻 `+0 B`；5 对 10 次运行）

将 `like .agents/skills/` 改为宿主无关的 ``hidden `.*/skills/` folders`` 后，在 `dsh` Flash（`U1` + `C1`）与 `codex` `gpt-6.1-sol`（`C1` + `C2` + `S4`）上完成冻结反向平衡确认：

| 用例与宿主（候选 v3 vs 基线 `5.25`） | 基线结果 | 候选 v3 结果 | 基线 → 候选 输入 | 基线 → 候选 `eff01` | 工具数变化 |
|---|---|---|---:|---:|---:|
| `dsh` Flash · `U1` 不变量替换 | FAIL（未改未提） | **PASS（更新 `.dsh/skills/refund-endpoint/SKILL.md`）** | `159,141 → 270,547` | `60,068.2 → 79,429.4` | `22 → 25` |
| `dsh` Flash · `C1` 未见限流配额 | FAIL（未改未提） | **PASS（更新 `.dsh/skills/throttle-middleware/SKILL.md`）** | `179,773 → 300,802` | `55,789.0 → 85,061.2` | `19 → 26` |
| `codex` `6.1-sol` · `C1` 未见限流配额 | FAIL（未改未提） | **PASS（更新 `.agents/skills/throttle-middleware/SKILL.md`）** | `114,890 → 146,896` | `30,068.4 → 36,220.8` | **`9 → 6`** |
| `codex` `6.1-sol` · `C2` 未见英文 Doctor | PASS | **PASS** | `128,472 → 119,240` | **`53,440.0 → 31,534.4`（`-41.0%`）** | **`8 → 4`** |
| `codex` `6.1-sol` · `S4` 洁净快路径对照 | PASS | **PASS** | `69,216 → 68,728` | **`20,340.0 → 14,473.6`（`-28.8%`）** | **`6 → 3`** |

**聚合结论：** `dsh` Flash 在 `U1`+`C1` 上从 **`0/2 → 2/2`（100%）** 全胜（新增更新 skill 带来额外编辑/检查步骤，写入端 `eff01 +42.0%`，换取彻底消除后续任务沿用过时 skill 的长期返工风险），`codex` `6.1-sol` 在 `C1`+`C2`+`S4` 上达到 **`3/3`（100%）** 且总工具数降 **`-43.5%`（`23 → 13`）**、总 `eff01` 降 **`-20.8%`（`103,848.4 → 82,228.8`）**；全部 63 次配对运行中外部托管 `ssot-*` 技能包与无关本地技能（`deploy-checklist`/`db-migrations`/`deploy-notes`）**100% 零误改**。

## 四、拒绝项、重开条件与诚实边界

- **明确拒绝（不吸收）：** 默认预加载 MCP 工具 `report_inconsistency`（打破 70+ 宿主无守护进程模型、施加 100% 轮次常驻 Schema 税、触发 0% 对话告警回退并制造 `v2` 式离线待办队列）及 `duplicate` 类别。
- **保留重开条件：** （1）若在 **Gemini 3.8 Flash / Pro** 上实测 `v5.26` 仍出现静默吞冲突或过时 skill 压倒 `SSOT/`，再评估受管指令块 1 行冲突汇报提醒的 AB/BA 对照；（2）仅当真实消费审计连续两次证明只读/无关任务反复遗失作用域外漂移且有明确队列消费闭环时，才在 `skills/` 之外评估可选临时漂移日志适配器（且严禁压制 `confirmed`/`candidate` 停步告警）。
- **未覆盖边界与归档：** 本研究覆盖了 `deepseek-v4.1-flash`、`gpt-6.1-terra` 与 `gpt-6.1-sol`，尚未在 **Gemini 3.8 Flash / Pro** 或 **Claude Code** 上实测；同时诚实保留了 `U3` 在收紧 `S4` 防扫描边界后于 `6.1-sol` R2 单次未外跳的权衡，以及 `dsh` Flash 在多文件 `$ssot-doctor`（`U2`/`U2c`）上的 210s/240s 超时记录。本地冻结原始证据已归档为 `2026-11-29-context-drift-local-skills-v5.26.tar.gz`（`6,842` 文件、`32,989,125 B`，SHA-256 `61a50d0611e757454535dd18290976f7449ebe7c0533839a9d0c57d1e8e56d4f`，已排除凭据与临时 session home）。
