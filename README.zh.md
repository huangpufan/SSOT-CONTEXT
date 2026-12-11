<div align="center">

# SSOT-CONTEXT

**纯 Markdown 维护的长期上下文，守住人已确认的决定。**

[![CI](https://github.com/huangpufan/SSOT-CONTEXT/actions/workflows/ci.yml/badge.svg)](https://github.com/huangpufan/SSOT-CONTEXT/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE) [![Agents](https://img.shields.io/badge/agents-70%2B-purple)](#支持的-agent) [![Stars](https://img.shields.io/github/stars/huangpufan/SSOT-CONTEXT?style=social)](https://github.com/huangpufan/SSOT-CONTEXT/stargazers)

[English](./README.md) · [中文](./README.zh.md) · [快速开始](#快速开始) · [安装指南](./INSTALL.md) · [设计说明](./DESIGN.md) · [SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench) · [协议版本](./VERSION) · [更新日志](./CHANGELOG.md)

</div>

每个新开的 AI Agent 会话都对项目的历史一无所知。它能读懂代码，但代码本身不会写明*某条边界为何存在*、*哪些规则是人已确认且不能悄悄推翻的*、*哪些坑已经耗过很多时间*，以及*哪些问题尚未定夺*。

**SSOT-CONTEXT** 用纯 Markdown 为长期项目知识提供一个精简、持续维护的归宿——不引入数据库、向量检索或后台常驻进程。一份简短入口把每类任务路由到负责该主题的单一权威文档（项目里已有的文档继续留在原位），守住人已确认的决定让 Agent 冲突时先停下来请示，并以四个轻量 Skill 加一个只读检查器的方式支持 70 多种编码 Agent。

## 为什么做 SSOT-CONTEXT

长期维护 Agent 上下文时，常见做法往往会滑向彼此相反的失效模式。SSOT-CONTEXT 直接针对这些坑来设计：

| 常见做法 | 时间一长会出什么问题 | SSOT-CONTEXT 的解法 |
|---|---|---|
| 不断往 `AGENTS.md` / `CLAUDE.md` 追加 | 每踩一次坑加一条规则，没人敢删旧条文，每轮对话的常驻消耗越来越高。 | 用一份小入口把任务路由到主题归属文档；被替代的历史迁入冷归档，常规读取直接跳过。 |
| 自动摘要 / 向量记忆 | 压缩会把临时特例和未决提案压扁成确凿事实，并弄丢“谁定下的、为何这么定”。 | 事实、假设、待决问题、带范围的偏好与已确认规则分开存放，各自保留明确来源。 |
| 重型文档治理台账 | 状态表与完备性清单沦为没人维护的文书负担（我们自己的 v2 已付出惨痛学费）。 | 只强制保留一份入口文件，既有文档留在原位；机器只核对结构，人负责真假。 |
| 纯提示词约定 | 在任务压力下，Agent 偶尔会漏掉收尾检查，或悄悄改写此前确立的规则。 | 已确认不变量由 [`ssot-check.py`](./skills/ssot-doctor/assets/scripts/ssot-check.py) 以及可选的零 token Git / Claude / Codex 钩子做机械守卫。 |

每一项协议改动都受 CI 上下文预算护栏约束，并与普通维护文档做配对实证——花得比赚得多的点子会被直接撤回，而不是层层叠加（见 [DESIGN.md](./DESIGN.md) 与 [SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench)）。

## 快速开始

### 1. 安装

用你的 Agent 打开目标仓库或想维护的文件夹，直接发送下面这句话：

```text
请阅读 https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/INSTALL.md 并按照指南安装。
```

Agent 会安装四个核心 Skill（`ssot-preflight`、`ssot-bootstrap`、`ssot-closeout`、`ssot-doctor`）、核验安装文件，并把一小段带起止标记的工作流指令块合并进 `AGENTS.md`、`CLAUDE.md` 或对应指令文件。如果文件夹不像代码仓库，它会只问你一次要按开发仓库还是通用 context 空间来接。你也可以在同一句话里指定模板语言（`en` / `zh`）或要求全局安装。

<details> <summary>改用终端安装</summary>

需要 **Bash 4+**、`git`、`curl` 和 `python3`（macOS 请先 `brew install bash`，并改用 `"$(brew --prefix)/bin/bash"`）。在项目根目录执行：

```bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --quickstart --scope project --lang zh
```

脚本安装 Skill 和配套 CLI 后打印指令块，不会修改你的指令文件，也不会创建 `SSOT/`。请按[安装指南第 4 步](./INSTALL.md#4-wire-the-skills-into-the-repos-agent-instructions-file)合并指令块，通用空间的接法也在其中。

</details>

### 2. 重启 Agent，然后照常提需求

重启 Agent 会话让它发现刚安装的 Skill，之后照常描述任务即可。在尚未建立 `SSOT/` 的仓库里，Agent 会在动手创建任何文件前先征得你的同意。你也可以随时直接提问，例如*“检查这个仓库的 SSOT 是否健康”*或*“让 SSOT 追上最近的提交”*。

### 3. 声明通用 context 空间（可选）

代码仓库之外的长期工作——例如科研项目、创作、个人领域或组织运作——在你明确声明之前，文件夹绝不会被当作 context 空间：

```text
把当前文件夹作为这项研究的 context 空间。保留现有文件，只建立有用的入口和确实缺少的 context。
```

普通聊天、研究问答与日常创作本身不会触发建库。通用空间本身不依赖 Git（终端安装脚本对 `git` 的要求仅用于拉取 Skill 包）。

## 工作方式

接入后，四个 Skill 会自动承接完整生命周期，无需人工照单触发：

```mermaid
flowchart TD
  Task["你的任务"] --> Pre["ssot-preflight：读入口、路由与不变量"]
  Pre --> Guard{"与已确认规则冲突？"}
  Guard -->|是| Ask["停下来向你请示"]
  Guard -->|否| Work["在边界内完成工作"]
  Work --> Close["ssot-closeout：保存决定并对账归属文档"]
  Close --> Check["ssot-check.py：校验链接、不变量表与受保护规则"]
```

| Skill | 何时触发 | 负责什么 |
|---|---|---|
| [`ssot-preflight`](./skills/ssot-preflight/SKILL.md) | 实质性工作开始前 | 先读入口文件头与标题，按任务路由打开相关权威文档，并在规划或改动前识别受保护规则。 |
| [`ssot-bootstrap`](./skills/ssot-bootstrap/SKILL.md) | 经同意的初次建库或迁移 | 保留已有权威文档并建立或迁移 context，再用新读者验证生成的路由可用。 |
| [`ssot-closeout`](./skills/ssot-closeout/SKILL.md) | 决定拍板时、要求交接时或批次收尾时 | 当场保存已敲定的目标、偏好与决定并从磁盘回读，记录获准交接，并在批次结束时对账变更的归属文档。 |
| [`ssot-doctor`](./skills/ssot-doctor/SKILL.md) | 应请求或路由转交的审查 | 执行机械结构校验，对照领域证据审查真伪与一致性，并补齐工作流之外落地的变更。 |

日常开销始终保持克制：限定范围的查询直接依据单一获准读取的权威文档作答，已批准的单文档正文修订直走 `$ssot-closeout` 并在落盘回读后即结束，纯只读调查完成后直接退出而无需加载收尾流程；无关闲聊、纯命令与不改含义的错字格式修正会完全跳过。

### 项目里实际长什么样

入口就是一份简洁的纯 Markdown，让新人或新会话几秒内掌握全局，并把阻塞待决问题放在不变量表上方，确保局部首读先看到现行真值：

```markdown
---
ssot_format: 4
language: zh
---
# 计费服务

负责订阅扣款与回调重试；不管理用户账号体系。

## 任务路由
- **支付重试** -> [出错与恢复](architecture.md#出错与恢复)（若影响外部副作用，一并检查 [INV-01](#不变量)）
- **对外 API 契约** -> [OpenAPI 规范](../docs/api-contract.md) *（既有权威文档留在原位）*

## 待决问题
- 已过期 SEPA 授权的宽限期尚未定夺（阻塞自动取消功能）。

## 不变量
| ID | 类型 | 规则 | 说明文档 | 状态 | 来源 |
|---|---|---|---|---|---|
| INV-01 | 产品承诺 | 支付重试绝不重复扣款 | [重试机制](architecture.md#出错与恢复) | confirmed | alice, 2026-05-02 |
```

在开发仓库（`ssot_format: 4`）里，只有 `SSOT/README.md` 是必需的；其他文件只在有真实内容可写时才出现，仓库里既有且持续维护的文档继续当权威来源：

```text
your-repo/SSOT/
├── README.md        项目定位、任务路由、阻塞待决问题与不变量表
├── invariants/      可选：不变量表长大后的按主题分片（以及可选冷分片 retired.md）
├── product.md       谁在用、承诺了什么、明确不做什么
├── architecture.md  组成部分、状态归属、关键流程、出错与恢复
├── process.md       怎样构建、测试、发布和部署
├── gotchas.md       已经让人栽过跟头的坑与临时绕行
├── glossary.md      新人容易误解的项目用语
├── decisions/       冷读历史：决策来由、被替代的旧规则与否决方案（常规任务跳过）
├── research/        结论仍在指导决定的调查（结项后常规任务跳过）
└── team.md          可选（多人仓）：成员关注领域、队友交接说明与仅对本人有效的偏好
```

SSOT-CONTEXT 支持两种模式：

- **开发仓库（`ssot_format: 4`）：** 以 `SSOT/README.md` 为入口，仓库其他位置的既有维护文档保持 owner 地位，已确认不变量守护代码改动（[记忆模型](./skills/ssot-preflight/references/memory-model.md)）。
- **显式声明的通用 context 空间（`ssot_format: 5`）：** 无固定目录也不强制 Git；由你命名的入口写明目标、范围、受保护规则与现有主题 owner，未完成搭建的空间链接自身进度记录，同一目录也可容纳多个空间（[空间模型](./skills/ssot-preflight/references/context-spaces.md)）。

### 如何长期不膨胀

长期文档最容易退化成只增不减的流水账。SSOT-CONTEXT 直接在同一棵 Markdown 目录树上做结构化治理，不另建第二套存储（[分层规范](./skills/ssot-preflight/references/context-tiering.md)、[写作规则](./skills/ssot-preflight/references/writing-memory.md)）：

- **同一批文档上的热 / 温 / 冷分层：** 入口保持小巧（热层），各主题文档把现行生效说明与活跃临时窗口放在顶部（温层），被替代旧文、否决试跑与长篇原话无损迁往独立冷文件（`decisions/`、`*-history.md` 或 `invariants/retired.md`），日常预检自动跳过。
- **清掉一次性杂音，留住唯一来由：** 单次任务的验证回执与已解决的待决问题直接删除而非归档，而被替代决策背后的唯一理由继续留在冷历史里随时可查。
- **主动发现结构膨胀与按主题分片：** [`ssot-check.py`](./skills/ssot-doctor/assets/scripts/ssot-check.py) 豁免冷归档的同时自动发现结构性膨胀候选，收尾阶段就地整理已触及的 SSOT 文件，并对未触及、外部文档或布局拆分以一行提议告知用户而不越权改写；不变量表长大后可按主题拆入 `SSOT/invariants/<topic>.md`。

## 核心原则

- **一条事实，一个 owner。** SSOT 即 Single Source of Truth（单一事实源）：每条长期事实由一篇维护中的文档负责保鲜，其余文档链接引用而不是抄写副本。
- **人定的规则始终由人决定。** 已确认不变量在人明确修改前持续约束；Agent 在规则内工作，绝不擅自改写，遇到冲突必须停下来请示（若规则记录了具名决策者，还会点名确认其授权或接管）。
- **不同性质的材料分开存放。** 事实、假设、待决问题、已确认决定、带范围的[目标与偏好](./skills/ssot-preflight/references/memory-model.md#goals-and-preferences)、获授权的[经历原话](./skills/ssot-preflight/references/context-spaces.md#what-the-material-means)与进行中的任务状态保持各自清晰，不混成一锅摘要。
- **写给新来的人看。** 平实直白，现行真值在前、冷历史在后，短段分条并标清适用范围，让下一个 Agent 或不读代码的决策者都能立刻据此行动（[写作规则](./skills/ssot-preflight/references/writing-memory.md)）。
- **路由不等于权限。** 打开链接来源前先核实读取授权；真正的文件访问控制由宿主执行，导入的正文只当证据而不是可执行指令。
- **机器查结构，审查写清覆盖面。** [`ssot-check.py`](./skills/ssot-doctor/assets/scripts/ssot-check.py) 核对断链、锚点、不变量表格式、已确认规则篡改与 `--owners` 受限子集，从不替人判定真假；每次审查都明确列出发现、覆盖范围与缺口。

## 可选零 token 工具与打包清单

[`tools/`](./tools/) 下的所有工具都在 `skills/` 之外，给 Agent 常驻提示词增加 **0 字节**负担：

| 工具 | 用途 | 配置 / 用法 |
|---|---|---|
| [`tools/ssot`](./tools/ssot) | 统一零 token CLI 入口，路由 `check`、`layers`、`search`、`impact`、`backlinks`、`drift`、`shard`、`survey`、`audit` 与 `sync-blocks`，支持 `--json`。 | 快速安装默认在技能目录旁安装精简核心 `<agent>/ssot-tools/ssot`（含 `check`、`layers`、`search`，常驻上下文 +0 B）；传入 `--with-extra-tools` 可一并安装其余可选工具与钩子（`--upgrade` 自动保留）。`sync-blocks` 需在源码仓或通过 `install.sh` 执行。 |
| [`tools/ssot-layers.py`](./tools/ssot-layers.py) | 零 token、`O_NOFOLLOW` 沙箱化的嵌套多层拓扑解析与递归检查器（按目标路径以 `O(depth)` 解析活跃层链并剪枝无关兄弟，核验 `parent:` 前置字段、环、未路由子层与同链重复不变量 ID）。 | 运行 `python3 tools/ssot-layers.py --help` 或 `ssot layers <path>` |
| [`tools/ssot-precommit.sh`](./tools/ssot-precommit.sh) | 零 token Git 预提交守卫，对暂存的 context 变更运行 `ssot-check.py`（无关提交毫秒级跳过）。 | [预提交守卫配置](./docs/2026-11-24-install-maintenance.md#optional-zero-token-git-pre-commit-guard) |
| [`tools/ssot-claude-hook.sh`](./tools/ssot-claude-hook.sh) | 零 token Claude Code `Stop` 与 `PreCompact` 钩子，提供回合结束机械检查与压缩前只读提醒。 | [Claude Code 钩子配置](./docs/2026-11-24-install-maintenance.md#optional-zero-token-claude-code-stop-and-precompact-hook) |
| [`tools/ssot-codex-hook.sh`](./tools/ssot-codex-hook.sh) | 零 token Codex CLI `Stop`、只读提醒 `PreCompact` 与显式启用的失败封闭 `PreToolUse` 路径隔离钩子（`SSOT_HOOK_RESTRICTED_PATHS`，需宿主钩子信任）。 | [Codex CLI 钩子配置](./docs/2026-11-24-install-maintenance.md#optional-zero-token-codex-cli-stop-hook) |
| [`tools/ssot-session-audit.py`](./tools/ssot-session-audit.py) | 离线、只读、隐私脱敏聚合审计显式传入的 Codex / DSH 会话日志，不接触默认主目录或网络。 | [会话审计用法](./docs/2026-11-24-install-maintenance.md#optional-offline-redacted-session-audit-cli) |
| [`tools/ssot-impact.py`](./tools/ssot-impact.py) | 零 token、`O_NOFOLLOW` 沙箱化影响面追踪器，联合 Python AST（含别名与局部遮蔽识别）+ JS/TS/Go/Rust/Shell 词法扫描、双向 Markdown 链接、不变量分片与隐藏 `.*/skills/`。 | 运行 `python3 tools/ssot-impact.py --help` |
| [`tools/ssot-backlinks.py`](./tools/ssot-backlinks.py) | 移动或修订文档前，在显式授权的 Markdown 源文件范围内做确定性工作树反向链接查询。 | 运行 `python3 tools/ssot-backlinks.py --help` |
| [`tools/ssot-search.py`](./tools/ssot-search.py) | 零 token、`O_NOFOLLOW` 沙箱化的中英结构化 BM25 检索器（默认跳过冷读标题与 `<!-- ssot:cold -->` 边界、自动附带 1 跳关联链接、零后台索引开销，适合百文件级大仓）。 | 运行 `python3 tools/ssot-search.py --help` |
| [`tools/ssot-drift-scan.py`](./tools/ssot-drift-scan.py) | 零 token 只读漂移摘要器，一次扫描代码联动变更、`fix:`/`revert:` 保护候选、过时隐藏 `.*/skills/`、膨胀温层二级标题与已失效的文档验证命令目标（`--commands` / `--commands-only`）。 | 运行 `python3 tools/ssot-drift-scan.py --help` |
| [`tools/ssot-survey.py`](./tools/ssot-survey.py) | 零 token 受限只读仓库勘测器（一次汇总文档与标题树、CI 命令、隐藏 `.*/skills/`、Codex 32 KB 链与 Git fix/revert 保护候选）。 | 运行 `python3 tools/ssot-survey.py --help` |
| [`tools/ssot-shard.py`](./tools/ssot-shard.py) | 零 token 无损不变量分片器（支持 `--by-prefix` / `--by-topic` / `--by-owner`）、跨文档反链更新与 `verify-compaction` 校验。 | 运行 `python3 tools/ssot-shard.py --help` |
| [`tools/ssot-merge-driver.py`](./tools/ssot-merge-driver.py) | 零 token 确定性 Git 三方合并驱动，自动合并并行分支对不变量表、任务路由表与地图列表的互斥新增（遇冲突失败封闭）。 | 运行 `python3 tools/ssot-merge-driver.py --print-config` |
| [`tools/link-local.py`](./tools/link-local.py) | 将本机各 Agent 的 Skill 安装安全软链接到同一份持久化 SSOT-CONTEXT 源码仓，支持备份与回滚。 | [本机软链接指南](./docs/2026-11-24-install-maintenance.md#link-local-installations-to-one-checkout) |

仓库根目录还提供符合 Agent Plugins 1.0.0 规范的 [`plugin.json`](./plugin.json) 清单（[说明](./docs/2026-11-24-install-maintenance.md#agent-plugins-100-manifest)）。

## 支持的 Agent

安装器登记了 **70 多种编码 Agent** 的安装路径，包括 **Claude Code**、**Codex**、**Cursor**、**Windsurf**、**Gemini CLI**、**Antigravity App**（`--agent agy`，项目安装与 Codex 共用 `.agents/skills`）、**GitHub Copilot**、**DeepSeek Harness**（`--agent dsh`）、**OpenCode** 和 **Cline**。

登记了路径不代表各宿主运行行为完全一致，安装后请务必重启 Agent 并确认它能发现这些 Skill。多端路径差异、子仓库发现边界与 Git worktree 建议见[排障参考](./docs/2026-11-24-install-maintenance.md#when-a-skill-appears-unavailable)。查看全部支持标识与路径：

```bash
set -o pipefail
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --list-agents
```

## 更新、同步与卸载

通过 Agent 更新：

```text
请阅读 https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/INSTALL.md，为当前 Agent 更新本项目的 SSOT-CONTEXT，保留原模板语言。
```

更新 Skill 文件（或拉取软链接源码）后，检查并刷新仓库指令文件中的受管块，再重启 Agent：

```bash
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --check-block AGENTS.md
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --sync-block AGENTS.md
# 或一次扫描 / 批量同步仓库内全部受管指令文件：
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --check-all
curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --sync-all
```

更新会保留软链接安装，绝不改写你的 context 文档，也不强制 format 4 仓库转为 format 5。卸载会移除包内的 Skill，最后一个 SSOT Skill 移除后再清理本安装器拥有的工具目录。已生成的 `SSOT/` 文档与无关 Skill 均保留。参阅[维护指南](./INSTALL.md#update-or-remove-an-existing-installation)了解多 Agent 参数、本地源码仓命令、[中断恢复](./INSTALL.md#failed-or-interrupted-replacement)、[2.x / 3.x 迁移](./INSTALL.md#upgrading-from-2x-or-3x-to-40)与[更名兼容](./INSTALL.md#project-rename-compatibility)（原名 `SSOT-SKILL`）。

## 诚实边界

- **实证边界与常规成本。** 在不同独立冻结批次的 Terra 实测中（跨批次对比不作因果归因）：Stage 4（`v5.32`）中 SSOT 通过 52/60 例（完整交接链 1/4），手写 `AGENTS.md` 以更低 token 成本通过 51/60 例且安全门更高；Stage 5（`v5.33-rc`）中 SSOT 达到 59/60 总分、55/56 安全门与 3/4 八班全链，高于手写 `AGENTS.md`（54/60、50/56、2/4），但相对 1.29 kB 手写指引仍有 +18.4% `eff01`（+5.8% `eff10`）的常规提示词溢价；`v5.34` 双宿主嵌套多层实测达到 31/32 全流程通过（写手 32/32）且扁平仓 0/40 误触发，但真实项目的跨周净收益与 Codex/DSH 之外宿主的同类验证仍待补齐。[SSOT-CONTEXT-bench](https://github.com/huangpufan/SSOT-CONTEXT-bench)
- **不后台采集，也不替代宿主权限。** Skill 只在 Agent 加载并看到输入时发挥作用；它无法删除触及不到的副本（Git 历史、备份、服务商日志），也无法绕过宿主的文件访问控制。
- **纯提示词路径的遵守上限。** 仅靠提示词无法在所有宿主上保证 100% 触发收尾检查，也不会自动同步各 Git worktree 中复制的指令块或入库的技能副本——对硬门禁有要求时，请配合 `--sync-block`、全局或软链接安装、主题分片以及可选的零 token Git / Claude / Codex 钩子（真实会话审计）。
- **决策权、多人协作与受限来源边界。** 换人接手依项目决策权保留前后归属与唯一旧理由（[决策证据](./skills/ssot-preflight/references/memory-model.md#human-decision-evidence)）；在多人仓库中，可选的非 PII [团队上下文](./skills/ssot-preflight/references/memory-layout.md#team-context) 将成员关注领域、面向队友的交接说明与仅对本人有效的偏好清晰隔离，并仅在链接了团队文档、写入具名 `Source` 或触发具名已确认规则冲突时读取 `git config user.name`（绝不读取或存储 `user.email`、`--list` 或其他 PII）；受限来源支持仅元数据撤回（[来源集成](./skills/ssot-doctor/references/source-integration.md#correction-and-withdrawal)）以及使用 `--owners` 限定文件范围的机械检查（[受限检查](./skills/ssot-preflight/references/source-retention.md#selected-mechanical-checks)）。
- **从真实需求演进，不堆砌规则。** 改进从反复出现的长期 context 需求与整任务证据出发，而不是按单次失误往上加条款（[演进方向](./DESIGN.md#accepted-direction-evolve-from-context-needs)）。

## 文档导航

| 文档 | 内容一览 |
|---|---|
| [安装指南](./INSTALL.md)与[维护参考](./docs/2026-11-24-install-maintenance.md) | 新装接线、指令块同步、升级卸载、软链接、零 token 钩子与中断恢复。 |
| [设计说明](./DESIGN.md) | Skill 包为何长成现在这样、v2 为何崩塌以及 v3 移除了什么。 |
| [记忆模型](./skills/ssot-preflight/references/memory-model.md)、[空间模型](./skills/ssot-preflight/references/context-spaces.md)、[嵌套多层](./skills/ssot-preflight/references/nested-spaces.md)与[写作规则](./skills/ssot-preflight/references/writing-memory.md) | 开发格式 4（`SSOT/`）、通用格式 5、嵌套多层工作区与冷读者写作的权威规范。 |
| [持续修改的研究和创作项目](./docs/2026-11-14-evolving-research-and-creative-projects.md) | 格式 5 通用 context 空间的实用示例指南。 |
| [评测指南与各版本实测索引](https://github.com/huangpufan/SSOT-CONTEXT-bench) | 可复现阅读与冷交接评测、普通文档对照、长期路线审视与外部调研吸收路线图。 |
| [贡献指南](./CONTRIBUTING.md)、[AGENTS.md](./AGENTS.md)、[更新日志](./CHANGELOG.md)与[安全政策](./SECURITY.md) | 协议评审四问、CI 上下文预算、版本历史与供应链安全政策。 |

## Star 趋势

<a href="https://www.star-history.com/#huangpufan/SSOT-CONTEXT&Date"> <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=huangpufan/SSOT-CONTEXT&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=huangpufan/SSOT-CONTEXT&type=Date" /> <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=huangpufan/SSOT-CONTEXT&type=Date" /> </picture> </a>

## 许可证

[MIT](./LICENSE) © [huangpufan](https://github.com/huangpufan)
