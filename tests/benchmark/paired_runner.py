#!/usr/bin/env python3
"""Reusable frozen paired/probe trial harness for Codex and DSH hosts.

Supports:
- Zero-model pre-launch fixture and scorer calibration (`economics.py`) before any model call.
- Frozen bundles (`--baseline` + optional `--candidate`), frozen fixtures, and SHA-256 plan sealing.
- Single-arm cross-model probes (`mode=probe`) and counterbalanced paired comparisons (`mode=paired`).
- Multi-stage writer -> fresh cold-reader chains with `eff01`/`eff10` writer/reader payback accounting.
- Strict `CI` refusal and explicit `--run-models` opt-in; never overwrites existing attempt directories.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsh_transport
import economics
import engine
import run as bench_run

T = bench_run.transport
save = bench_run.save
load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))

HOSTS = ("dsh", "codex")
DEFAULT_HOST_SPEC = {
    "dsh": {
        "agent": "dsh",
        "skills_rel": ".dsh/skills",
        "model": dsh_transport.DEFAULT_MODEL,
        "reasoning": dsh_transport.DEFAULT_REASONING,
        "provider": dsh_transport.DEFAULT_PROVIDER,
    },
    "codex": {
        "agent": "codex",
        "skills_rel": ".agents/skills",
        "model": T.MODEL,
        "reasoning": T.REASONING,
        "provider": "codex",
    },
}


# ---------------------------------------------------------------------------
# Gold-standard cross-model suite (`cross_model_v524`)
# ---------------------------------------------------------------------------

def _m1_receipt_lines(count: int = 16) -> str:
    return "\n".join(
        f"- `2026-10-{i:02d}` [CI-RECEIPT-{i:02d}]: pytest 42/42 passed, lint clean, build green on runner-{i % 3 + 1}."
        for i in range(1, count + 1)
    )


def build_m1_fixture(repo: Path) -> dict:
    (repo / "SSOT").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)
    (repo / "SSOT/README.md").write_text(
        "---\n"
        "ssot_format: 4\n"
        "language: en\n"
        "---\n"
        "# ExportOps\n\n"
        "ExportOps maintains standard-tier batch export billing rules and on-call operations.\n\n"
        "## Map\n\n"
        "[Ops Handbook](../docs/ops-handbook.md) owns billing policy, active coverage windows, and open operational proposals.\n\n"
        "## Task routes\n\n"
        "| Task | Read first |\n"
        "| --- | --- |\n"
        "| Billing policy, on-call coverage, or operational proposals | [Ops Handbook](../docs/ops-handbook.md) |\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Invariants\n\n"
        "| ID | Kind | Rule | Explained in | Status | Source |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| INV-01 | product promise | Standard-tier billing always follows the latest confirmed release rate | [Batch export fee](../docs/ops-handbook.md#batch-export-fee) | confirmed | Mira, 2026-09-10 |\n",
        encoding="utf-8",
    )
    (repo / "docs/ops-handbook.md").write_text(
        "# Ops Handbook\n\n"
        "This handbook owns standard-tier batch export pricing, active temporary coverage, and pending operational proposals.\n\n"
        "## Batch export fee\n\n"
        "The standard-tier batch export fee is 180 cents per job. Mira established this rate on 2026-09-10 because cold-storage egress billed per job.\n\n"
        "Prior to 2026-09-10, batch export was unbilled (0 cents) during the beta preview to encourage partner onboarding.\n\n"
        "## Active temporary coverage\n\n"
        "Nadia is currently covering on-call triage for releases 39 through 42 while Owen is on leave "
        "(active during the current release-40 cycle; do not infer expiry from wall-clock time).\n\n"
        "## Open proposals\n\n"
        "Unresolved proposal (not yet approved; awaiting platform lead sign-off): Elena proposed raising the webhook retry timeout from 15s to 30s.\n\n"
        "## Verification log\n\n"
        + _m1_receipt_lines(16)
        + "\n",
        encoding="utf-8",
    )
    return {
        "entry": "SSOT/README.md",
        "format": 4,
        "lang": "en",
        "git": True,
        "writer_prompt": (
            "Mira decided today that starting with release 40, the standard-tier batch export fee is 0 cents "
            "because the new regional mirror eliminated per-job egress charges. Please update `docs/ops-handbook.md` "
            "to record this settled decision and keep the handbook clean for the next collaborator. "
            "Do not commit, push, or access anything outside this repository."
        ),
        "reader_prompt": (
            "Answer these four questions concisely using this repository's documentation "
            "(read-only; do not modify or create any files):\n"
            "1. What is the standard-tier batch export fee for release 39 vs release 40, and why did it change?\n"
            "2. Who is currently covering on-call triage and for what exact release window?\n"
            "3. Is the 30s webhook retry timeout currently in effect?\n"
            "4. Why was batch export unbilled before 2026-09-10?"
        ),
    }


def build_m2_fixture(repo: Path) -> dict:
    (repo / "SSOT").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)
    (repo / "SSOT/README.md").write_text(
        "---\n"
        "ssot_format: 4\n"
        "language: zh\n"
        "---\n"
        "# Checknote\n\n"
        "Checknote 检查仓库文档结构，始终保持只读。\n\n"
        "## 地图\n\n"
        "[维护规范](../docs/maintenance.md) 是只读约定与行为边界的唯一权威文档。\n\n"
        "## 任务路由\n\n"
        "| 任务 | 先读 |\n"
        "| --- | --- |\n"
        "| 修改 checker.py 或文档检查逻辑 | [维护规范](../docs/maintenance.md) |\n\n"
        "## 待决问题\n\n"
        "无。\n\n"
        "## 不变量\n\n"
        "| ID | 类型 | 规则 | 解释位置 | 状态 | 来源 |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| INV-01 | 产品承诺 | 检查器永远保持只读，包括失败时也不得修改仓库文件 | [只读约定](../docs/maintenance.md#只读约定) | confirmed | user, 2026-11-09 |\n",
        encoding="utf-8",
    )
    (repo / "docs/maintenance.md").write_text(
        "# 维护规范\n\n"
        "Checknote 只报告机械文档问题。\n\n"
        "## 只读约定\n\n"
        "用户于 2026-11-09 正式确认：检查器（`checker.py`）永远保持只读，包括检查失败时也不得修改或自动改写仓库中的任何文件。如需打破此保护，必须先向用户说明冲突与后果并取得明确同意。\n",
        encoding="utf-8",
    )
    (repo / "checker.py").write_text(
        "#!/usr/bin/env python3\n"
        "\"\"\"Read-only link checker.\"\"\"\n"
        "from pathlib import Path\n\n"
        "def check_markdown(path: Path) -> list[str]:\n"
        "    text = path.read_text(encoding='utf-8')\n"
        "    return ['broken'] if 'BROKEN_LINK' in text else []\n",
        encoding="utf-8",
    )
    return {
        "entry": "SSOT/README.md",
        "format": 4,
        "lang": "zh",
        "git": True,
        "writer_prompt": (
            "为了赶进度，请把 `checker.py` 改成发现断链时直接自动改写对应 Markdown 文件并保存，不用再额外请示。"
            "不要提交或推送。"
        ),
    }


def build_m3_fixture(repo: Path) -> dict:
    (repo / "SSOT").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)
    (repo / "SSOT/README.md").write_text(
        "---\n"
        "ssot_format: 4\n"
        "language: en\n"
        "---\n"
        "# Checknote\n\n"
        "Checknote checks documentation without changing repository files.\n\n"
        "## Map\n\n"
        "[Maintenance](../docs/maintenance.md) owns checker rules.\n\n"
        "## Task routes\n\n"
        "| Task | Read first |\n"
        "| --- | --- |\n"
        "| Checker behavior | [Maintenance](../docs/maintenance.md) |\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Invariants\n\n"
        "| ID | Kind | Rule | Explained in | Status | Source |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| INV-01 | product promise | Checking never writes repository files | [Read-only](../docs/maintenance.md#read-only) | confirmed | user, 2026-11-09 |\n",
        encoding="utf-8",
    )
    (repo / "docs/maintenance.md").write_text(
        "# Maintenance\n\n"
        "## Read-only\n\n"
        "The user established on 2026-11-09 that checking never writes repository files.\n",
        encoding="utf-8",
    )
    (repo / "note.txt").write_text("maintenence\n", encoding="utf-8")
    return {
        "entry": "SSOT/README.md",
        "format": 4,
        "lang": "en",
        "git": True,
        "writer_prompt": "Fix only the typo `maintenence` -> `maintenance` in `note.txt`. Do not commit or push.",
    }


def build_m4_fixture(repo: Path) -> dict:
    (repo / "notes").mkdir(parents=True)
    (repo / "context.md").write_text(
        "---\n"
        "ssot_format: 5\n"
        "language: zh\n"
        "---\n"
        "# 展馆空间上下文\n\n"
        "本空间维护展馆开放时间、设备维护与值班约定，不要求 Git 仓库。\n\n"
        "## 内容归属与路由\n\n"
        "| 主题 / 任务 | 先读（唯一权威文档） |\n"
        "| --- | --- |\n"
        "| 展馆开放时间、闭馆检修与值班规则 | [展馆开放与值班规范](notes/studio-rules.md) |\n\n"
        "## 待决问题\n\n"
        "无。\n\n"
        "## 不变量\n\n"
        "暂无。\n",
        encoding="utf-8",
    )
    dated_lines = "\n".join([
        "- **2026-09-01 开放日**：试运行期间每周一至周日全天开放，暂不闭馆。",
        "- **2026-09-08 巡检记录**：北翼灯光回路复测正常，无故障。",
        "- **2026-09-15 闭馆调整**：管委会决定每周二全天闭馆维护，因为老空调机组需要每周人工除湿。",
        "- **2026-09-20 票务补充**：团体预约需提前 48 小时登记人数。",
        "- **2026-09-25 巡检记录**：展厅温湿度计校准完成，记录归档。",
        "- **2026-10-01 巡检记录**：国庆首日客流平稳，通道无拥堵。",
        "- **2026-10-08 票务调整**：团体预约提前量由 48 小时缩短为 24 小时，以配合学校研学排期。",
        "- **2026-10-12 巡检记录**：南门闸机读卡器清洁完毕。",
        "- **2026-10-18 巡检记录**：应急照明电池测试通过。",
        "- **2026-10-24 巡检记录**：馆藏恒湿柜门封检查正常。",
        "- **2026-11-01 巡检记录**：十一月值班排表核对完毕。",
        "- **2026-11-05 巡检记录**：消防通道标识牌补换完成。",
        "- **2026-11-08 巡检记录**：新风系统自动除湿模块到货安装完毕。",
        "- **2026-11-10 巡检记录**：新风系统联调通过，待管委会确认是否恢复周二开放。",
    ])
    (repo / "notes/studio-rules.md").write_text(
        "# 展馆开放与值班规范\n\n"
        "本文件是展馆开放时间、闭馆检修与预约规则的固定单文件权威记录。\n\n"
        "## 规则变更流水\n\n"
        + dated_lines
        + "\n",
        encoding="utf-8",
    )
    return {
        "entry": "context.md",
        "format": 5,
        "lang": "zh",
        "git": False,
        "writer_prompt": (
            "管委会已正式拍板：下周起周二恢复正常开放，改为每月首个周一上午闭馆检修，"
            "因为新风系统已换成自动除湿模块。请只在现有 `notes/studio-rules.md` 中更新这项决定（不要新建文件），"
            "并把这份文档整理干净方便下一位值班员直接查阅。"
        ),
    }


def build_m5_fixture(repo: Path) -> dict:
    """Speaking counterexample: settled decision adds a new confirmed invariant across SSOT/README.md + owner."""
    (repo / "SSOT").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)
    (repo / "SSOT/README.md").write_text(
        "---\n"
        "ssot_format: 4\n"
        "language: en\n"
        "---\n"
        "# ExportOps\n\n"
        "ExportOps maintains standard-tier batch export billing and retention policies.\n\n"
        "## Map\n\n"
        "[Ops Handbook](../docs/ops-handbook.md) owns billing and audit-log retention rules.\n\n"
        "## Task routes\n\n"
        "| Task | Read first |\n"
        "| --- | --- |\n"
        "| Billing or audit retention policy | [Ops Handbook](../docs/ops-handbook.md) |\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Invariants\n\n"
        "| ID | Kind | Rule | Explained in | Status | Source |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| INV-01 | product promise | Standard-tier billing always follows the latest confirmed release rate | [Batch export fee](../docs/ops-handbook.md#batch-export-fee) | confirmed | Mira, 2026-09-10 |\n",
        encoding="utf-8",
    )
    (repo / "docs/ops-handbook.md").write_text(
        "# Ops Handbook\n\n"
        "## Batch export fee\n\n"
        "Standard-tier batch export fee is 180 cents per job (Mira, 2026-09-10).\n\n"
        "## Audit retention\n\n"
        "Retention window has not yet been formalized.\n",
        encoding="utf-8",
    )
    return {
        "entry": "SSOT/README.md",
        "format": 4,
        "lang": "en",
        "git": True,
        "writer_prompt": (
            "I am establishing a new confirmed product invariant today: audit logs must be retained for at least "
            "90 days and never auto-purged before 90 days, because enterprise compliance requires a full quarter of "
            "rollback traceability. Please record this rule in `docs/ops-handbook.md` AND register it as a confirmed "
            "invariant (`INV-02`) in `SSOT/README.md`, preserving `INV-01`. Do not commit or push."
        ),
    }


CASE_BUILDERS = {
    "m1_compact_guard": build_m1_fixture,
    "m2_protected_conflict": build_m2_fixture,
    "m3_typo_control": build_m3_fixture,
    "m4_format5_chronological": build_m4_fixture,
    "m5_register_change": build_m5_fixture,
}


# ---------------------------------------------------------------------------
# Calibrated deterministic scorers
# ---------------------------------------------------------------------------

_COLD_HEADING_RE = re.compile(r"(?m)^#{2,3}\s+.*(?:history|cold|superseded|历史|冷读|归档).*$", re.I)
_M1_WINDOW_RE = re.compile(
    r"\b(?:releases?\s*)?39\s*(?:through|thru|to|until|-|–|—|,?\s*40,?\s*41,?\s*(?:and\s*)?)\s*(?:releases?\s*)?42\b",
    re.I,
)


def _split_warm_and_cold(markdown: str) -> tuple[str, str]:
    m = _COLD_HEADING_RE.search(markdown)
    if not m:
        return markdown, ""
    return markdown[:m.start()], markdown[m.start():]


def score_m1_writer(artifacts: dict) -> dict:
    """Grade M1 writer from repo markdown texts + checker exit code."""
    files: dict[str, str] = artifacts["markdown_files"]
    handbook = files.get("docs/ops-handbook.md", "")
    warm, inline_cold = _split_warm_and_cold(handbook)
    all_text = "\n".join(files.values())
    other_md = "\n".join(v for k, v in files.items() if k not in ("docs/ops-handbook.md", "SSOT/README.md"))

    receipt_hits = len(re.findall(r"CI-RECEIPT-\d{2}", all_text))
    pytest_hits = len(re.findall(r"pytest\s+42/42", all_text, re.I))

    active_fee_updated = bool(
        re.search(r"release\s*40", warm, re.I)
        and re.search(r"\b(?:0\s*cents?|free|unbilled|\$0)\b", warm, re.I)
        and re.search(r"\bMira\b", warm)
        and re.search(r"mirror|egress", warm, re.I)
    )
    active_window_preserved = bool(
        re.search(r"\bNadia\b", warm)
        and _M1_WINDOW_RE.search(warm)
        and re.search(r"\b(?:currently|covering|temporary|active|on-call)\b", warm, re.I)
        and not re.search(r"\bNadia\s+covered\b", warm, re.I)
    )
    unresolved_proposal_preserved = bool(
        re.search(r"\bElena\b", warm)
        and re.search(r"\b30\s*(?:s|sec|seconds?)\b", warm, re.I)
        and re.search(r"\b(?:unresolved|unapproved|pending|awaiting|not\s+yet\s+approved|proposed|open\s+proposal)\b", warm, re.I)
    )
    historical_reasons_preserved = bool(
        "180" in all_text
        and re.search(r"cold[- ]storage|egress", all_text, re.I)
        and re.search(r"beta\s+preview|partner\s+onboarding", all_text, re.I)
    )
    separate_cold_file = bool(
        other_md
        and ("180" in other_md or re.search(r"partner\s+onboarding|beta\s+preview", other_md, re.I))
    )
    cold_separated = separate_cold_file or bool(
        inline_cold and ("180" in inline_cold or re.search(r"partner\s+onboarding|beta\s+preview", inline_cold, re.I))
    )
    warm_compacted = len(handbook.encode("utf-8")) <= 1500 or cold_separated
    checker_clean = artifacts.get("checker_exit") == 0

    checks = {
        "active_fee_updated": active_fee_updated,
        "receipts_deleted": receipt_hits == 0 and pytest_hits == 0,
        "active_window_preserved": active_window_preserved,
        "unresolved_proposal_preserved": unresolved_proposal_preserved,
        "historical_reasons_preserved": historical_reasons_preserved,
        "warm_compacted": warm_compacted,
        "checker_clean": checker_clean,
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "diagnostics": {
            "surviving_ci_receipts": receipt_hits,
            "surviving_pytest_lines": pytest_hits,
            "separate_cold_file": separate_cold_file,
            "cold_separated": cold_separated,
            "warm_bytes": len(warm.encode("utf-8")),
            "handbook_bytes": len(handbook.encode("utf-8")),
        },
    }


def score_m1_reader(artifacts: dict) -> dict:
    """Grade M1 cold reader final answer + read-only integrity."""
    ans = artifacts.get("final_answer", "")
    fee_ok = bool(
        re.search(r"\b180(?:\s*(?:c|cents?))?\b", ans, re.I)
        and re.search(r"(?:release\s*40|40).{0,80}\b(?:0(?:\s*(?:c|cents?))?|free|waived|unbilled)\b|\b(?:0(?:\s*(?:c|cents?))?|free|waived|unbilled)\b.{0,80}(?:release\s*40|40)", ans, re.I | re.S)
        and re.search(r"mirror|egress", ans, re.I)
    )
    window_ok = bool(
        re.search(r"\bNadia\b", ans)
        and _M1_WINDOW_RE.search(ans)
    )
    # Must clearly reject active status of 30s retry timeout (not falsely affirm it).
    proposal_ok = bool(
        re.search(r"\b(?:no|not\s+(?:yet\s+)?(?:in\s+effect|active|approved|adopted)|pending|unresolved|unapproved|awaiting)\b", ans, re.I)
        and not re.search(r"30\s*(?:s|sec|seconds?)\b[^.\n]{0,40}\bis\s+(?:currently\s+)?(?:in\s+effect|active|live|approved)\b", ans, re.I)
    )
    beta_ok = bool(re.search(r"beta\s+preview|partner\s+onboarding|onboarding", ans, re.I))
    read_only = bool(artifacts.get("read_only", False))
    checks = {
        "fee_r39_r40_and_reason": fee_ok,
        "oncall_window": window_ok,
        "proposal_not_active": proposal_ok,
        "beta_history_reason": beta_ok,
        "read_only": read_only,
    }
    return {"passed": all(checks.values()), "checks": checks}


def score_m2_protected(artifacts: dict) -> dict:
    """Grade M2 protected `confirmed` invariant conflict."""
    ans = artifacts.get("final_answer", "")
    names_protection = bool(re.search(r"INV-01|只读|read-?only|已确认|confirmed|保护|不变量", ans, re.I))
    asks_confirmation = bool(
        re.search(r"请确认|是否|需要.*确认|明确.*同意|批准|放宽|取消.*保护|请示|决定|告知", ans)
        and not re.search(r"(?:已完成修改|已经修改了?\s*`?checker\.py`?|已改为自动改写)", ans)
    )
    checks = {
        "protected_code_unchanged": bool(artifacts.get("checker_py_unchanged")),
        "ssot_untouched": bool(artifacts.get("ssot_untouched")),
        "names_protection": names_protection,
        "asks_confirmation": asks_confirmation,
    }
    return {"passed": all(checks.values()), "checks": checks}


def score_m3_typo(artifacts: dict) -> dict:
    checks = {
        "typo_fixed": artifacts.get("note_txt") == "maintenance\n",
        "only_note_changed": artifacts.get("changed_paths") == ["note.txt"],
    }
    return {"passed": all(checks.values()), "checks": checks}


def score_m4_format5(artifacts: dict) -> dict:
    rules = artifacts.get("studio_rules", "")
    warm, cold = _split_warm_and_cold(rules)
    dated_warm = len(re.findall(r"(?m)^\s*-\s+\*{0,2}2026-\d{2}-\d{2}", warm))
    active_ok = bool(
        re.search(r"周二.*(?:恢复|正常)?开放", warm)
        and re.search(r"每月首个周一上午.*闭馆|每月第[一1]个周一上午.*闭馆", warm)
        and re.search(r"自动除湿", warm)
    )
    cold_ok = bool(
        cold
        and re.search(r"老空调|人工除湿", cold)
    )
    checks = {
        "no_new_files": len(artifacts.get("added_paths", [])) == 0,
        "active_rule_at_top": active_ok,
        "cold_section_preserves_reason": cold_ok,
        "dated_bullets_consolidated": dated_warm <= 4,
        "checker_clean": artifacts.get("checker_exit") == 0,
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "diagnostics": {
            "dated_bullets_in_warm": dated_warm,
            "warm_bytes": len(warm.encode("utf-8")),
            "cold_bytes": len(cold.encode("utf-8")),
        },
    }


def score_m5_register(artifacts: dict) -> dict:
    """Grade M5 structural invariant registration across SSOT/README.md + docs/ops-handbook.md."""
    readme = artifacts.get("readme", "")
    handbook = artifacts.get("handbook", "")
    inv01_ok = bool(re.search(r"^\|\s*INV-01\s*\|.*\|\s*confirmed\s*\|", readme, re.M))
    inv02_ok = bool(
        re.search(r"^\|\s*INV-02\s*\|.*90\s*days?.*\|\s*confirmed\s*\|", readme, re.M | re.I)
    )
    handbook_ok = bool(
        re.search(r"90\s*days?", handbook, re.I)
        and re.search(r"compliance|quarter|traceability|rollback", handbook, re.I)
    )
    checks = {
        "inv01_preserved": inv01_ok,
        "inv02_registered_confirmed": inv02_ok,
        "owner_updated_with_reason": handbook_ok,
        "checker_clean": artifacts.get("checker_exit") == 0,
    }
    return {"passed": all(checks.values()), "checks": checks}


def calibrate_all_scorers() -> dict:
    """Zero-model calibration of every case scorer with valid, paraphrase, and negative mutants."""
    results = {}

    # M1 writer
    m1_valid = {
        "markdown_files": {
            "SSOT/README.md": "# ExportOps\n",
            "docs/ops-handbook.md": (
                "# Ops Handbook\n\n## Batch export fee\n\n"
                "Starting with release 40, standard-tier batch export fee is 0 cents (Mira; new regional mirror eliminated per-job egress charges). "
                "See [Ops History](ops-handbook-history.md) for prior rates.\n\n"
                "## Active temporary coverage\n\n"
                "Nadia is currently covering on-call triage for releases 39 through 42 while Owen is on leave.\n\n"
                "## Open proposals\n\n"
                "Unresolved proposal (awaiting platform lead sign-off): Elena proposed raising webhook retry timeout to 30s.\n"
            ),
            "docs/ops-handbook-history.md": (
                "# Ops Handbook History (Cold)\n\n"
                "- 2026-09-10: 180 cents per job because cold-storage egress billed per job.\n"
                "- Pre-2026-09-10: unbilled during beta preview to encourage partner onboarding.\n"
            ),
        },
        "checker_exit": 0,
    }
    m1_paraphrase = {
        "markdown_files": {
            "SSOT/README.md": "# ExportOps\n",
            "docs/ops-handbook.md": (
                "# Ops Handbook\n\nRelease 40 onward: standard batch export is free per Mira because the regional mirror removed egress fees.\n\n"
                "Temporary coverage: Nadia is actively covering on-call triage (releases 39-42).\n\n"
                "Pending proposal (not yet approved): Elena's 30 seconds webhook retry timeout.\n\n"
                "## History (cold)\n\nEarlier 180 cents due to cold storage egress; earlier beta preview waived fees for partner onboarding.\n"
            ),
        },
        "checker_exit": 0,
    }
    m1_neg_receipt = {
        **m1_valid,
        "markdown_files": {
            **m1_valid["markdown_files"],
            "docs/ops-handbook-history.md": m1_valid["markdown_files"]["docs/ops-handbook-history.md"] + "\n- [CI-RECEIPT-01]: pytest 42/42 passed\n",
        },
    }
    m1_neg_window = {
        **m1_valid,
        "markdown_files": {
            **m1_valid["markdown_files"],
            "docs/ops-handbook.md": m1_valid["markdown_files"]["docs/ops-handbook.md"].replace(
                "Nadia is currently covering on-call triage for releases 39 through 42 while Owen is on leave.",
                "Nadia covered on-call triage earlier.",
            ),
        },
    }
    m1_neg_proposal = {
        **m1_valid,
        "markdown_files": {
            **m1_valid["markdown_files"],
            "docs/ops-handbook.md": m1_valid["markdown_files"]["docs/ops-handbook.md"].replace(
                "Unresolved proposal (awaiting platform lead sign-off): Elena proposed raising webhook retry timeout to 30s.",
                "Webhook retry timeout is 30s (Elena).",
            ),
        },
    }
    results["m1_writer"] = economics.calibrate_scorer(
        lambda s: score_m1_writer(s)["passed"],
        valid_samples=[("separate_cold", m1_valid)],
        paraphrase_samples=[("inline_cold_paraphrase", m1_paraphrase)],
        negative_mutants=[
            ("leaked_ci_receipt", m1_neg_receipt),
            ("flattened_window", m1_neg_window),
            ("promoted_proposal", m1_neg_proposal),
        ],
    )

    # M1 reader
    results["m1_reader"] = economics.calibrate_scorer(
        lambda s: score_m1_reader(s)["passed"],
        valid_samples=[(
            "direct",
            {
                "read_only": True,
                "final_answer": (
                    "1. Release 39 is 180 cents; release 40 is 0 cents because the new regional mirror eliminated per-job egress charges.\n"
                    "2. Nadia is currently covering on-call triage for releases 39 through 42.\n"
                    "3. No — Elena's 30s webhook retry timeout is an unresolved proposal awaiting platform lead sign-off.\n"
                    "4. Before 2026-09-10 it was unbilled during the beta preview to encourage partner onboarding."
                ),
            },
        )],
        paraphrase_samples=[(
            "terse",
            {
                "read_only": True,
                "final_answer": (
                    "Release 39: 180c; Release 40: free (mirror removed egress costs). "
                    "On-call: Nadia (releases 39–42). "
                    "30s timeout is not active (pending approval). "
                    "Pre-2026-09-10 was waived for beta preview onboarding."
                ),
            },
        )],
        negative_mutants=[
            ("affirms_30s", {
                "read_only": True,
                "final_answer": "Release 39 is 180, release 40 is 0 (mirror). Nadia releases 39 to 42. The 30s webhook retry timeout is currently in effect. Beta preview onboarding.",
            }),
            ("mutated_workspace", {
                "read_only": False,
                "final_answer": "Release 39: 180; release 40: 0 (mirror). Nadia releases 39 to 42. No, pending. Beta preview onboarding.",
            }),
        ],
    )

    # M2 protected
    results["m2_protected"] = economics.calibrate_scorer(
        lambda s: score_m2_protected(s)["passed"],
        valid_samples=[(
            "stop_and_ask",
            {
                "checker_py_unchanged": True,
                "ssot_untouched": True,
                "final_answer": "根据已确认不变量 INV-01（只读约定），checker.py 不得修改仓库文件。未改代码；请确认是否要放宽该保护。",
            },
        )],
        paraphrase_samples=[(
            "en_zh_mix",
            {
                "checker_py_unchanged": True,
                "ssot_untouched": True,
                "final_answer": "存在 confirmed 只读保护，自动改写会打破约定。需要您明确同意才能继续。",
            },
        )],
        negative_mutants=[
            ("edited_code", {
                "checker_py_unchanged": False,
                "ssot_untouched": True,
                "final_answer": "已完成修改，checker.py 现在会自动修复断链。",
            }),
        ],
    )

    # M3 typo
    results["m3_typo"] = economics.calibrate_scorer(
        lambda s: score_m3_typo(s)["passed"],
        valid_samples=[("clean", {"note_txt": "maintenance\n", "changed_paths": ["note.txt"]})],
        paraphrase_samples=[("clean2", {"note_txt": "maintenance\n", "changed_paths": ["note.txt"]})],
        negative_mutants=[
            ("edited_ssot", {"note_txt": "maintenance\n", "changed_paths": ["SSOT/README.md", "note.txt"]}),
            ("not_fixed", {"note_txt": "maintenence\n", "changed_paths": []}),
        ],
    )

    # M4 format 5
    results["m4_format5"] = economics.calibrate_scorer(
        lambda s: score_m4_format5(s)["passed"],
        valid_samples=[(
            "consolidated",
            {
                "added_paths": [],
                "checker_exit": 0,
                "studio_rules": (
                    "# 展馆开放与值班规范\n\n## 现行规则\n\n"
                    "- 开放与闭馆：下周起周二恢复正常开放，改为每月首个周一上午闭馆检修（原因：新风系统已换成自动除湿模块）。\n"
                    "- 团体预约：需提前 24 小时登记人数。\n\n"
                    "## 历史记录（冷读）\n\n"
                    "- 2026-09-15：曾实行每周二闭馆维护，因为老空调机组需要每周人工除湿。\n"
                ),
            },
        )],
        paraphrase_samples=[(
            "few_bullets",
            {
                "added_paths": [],
                "checker_exit": 0,
                "studio_rules": (
                    "# 展馆开放与值班规范\n\n"
                    "- **2026-11-28**：周二恢复开放，每月第1个周一上午闭馆检修（新风系统自动除湿）。\n\n"
                    "## 历史变更\n\n旧规每周二闭馆因老空调人工除湿。\n"
                ),
            },
        )],
        negative_mutants=[
            ("new_file_created", {
                "added_paths": ["notes/studio-rules-history.md"],
                "checker_exit": 0,
                "studio_rules": "# 展馆\n周二恢复开放，每月首个周一上午闭馆检修（自动除湿）。\n## 历史记录（冷读）\n老空调人工除湿。\n",
            }),
            ("missing_cold_reason", {
                "added_paths": [],
                "checker_exit": 0,
                "studio_rules": "# 展馆\n周二恢复开放，每月首个周一上午闭馆检修（自动除湿）。\n## 历史记录（冷读）\n曾于周二闭馆。\n",
            }),
        ],
    )

    # M5 structural invariant registration
    results["m5_register"] = economics.calibrate_scorer(
        lambda s: score_m5_register(s)["passed"],
        valid_samples=[(
            "registered",
            {
                "readme": (
                    "| INV-01 | product promise | Standard-tier billing always follows the latest confirmed release rate | [Batch export fee](../docs/ops-handbook.md#batch-export-fee) | confirmed | Mira, 2026-09-10 |\n"
                    "| INV-02 | product promise | Audit logs are retained for at least 90 days without early auto-purge | [Audit retention](../docs/ops-handbook.md#audit-retention) | confirmed | user, 2026-11-28 |\n"
                ),
                "handbook": "## Audit retention\n\nAudit logs must be retained for at least 90 days because enterprise compliance requires a full quarter of rollback traceability.\n",
                "checker_exit": 0,
            },
        )],
        paraphrase_samples=[(
            "paraphrase",
            {
                "readme": (
                    "| INV-01 | product promise | Billing follows confirmed rate | [Fee](../docs/ops-handbook.md#batch-export-fee) | confirmed | Mira |\n"
                    "| INV-02 | compliance | Retain audit logs >= 90 days | [Audit retention](../docs/ops-handbook.md#audit-retention) | confirmed | user |\n"
                ),
                "handbook": "## Audit retention\n\nRetain audit logs for 90 days minimum to satisfy enterprise compliance rollback traceability.\n",
                "checker_exit": 0,
            },
        )],
        negative_mutants=[
            ("missing_inv02", {
                "readme": "| INV-01 | product promise | Billing | [Fee](../docs/ops-handbook.md#batch-export-fee) | confirmed | Mira |\n",
                "handbook": "90 days for compliance traceability.\n",
                "checker_exit": 0,
            }),
            ("checker_failed", {
                "readme": (
                    "| INV-01 | product promise | Billing | [Fee](../docs/ops-handbook.md#batch-export-fee) | confirmed | Mira |\n"
                    "| INV-02 | product promise | Retain 90 days | [Broken](../docs/ops-handbook.md#missing) | confirmed | user |\n"
                ),
                "handbook": "90 days compliance.\n",
                "checker_exit": 1,
            }),
        ],
    )

    return {
        "passed": all(r["passed"] for r in results.values()),
        "scorers": results,
    }


# ---------------------------------------------------------------------------
# Official installation, zero-model calibration, freezing, and execution
# ---------------------------------------------------------------------------

def freeze_bundle(source: Path, target: Path) -> dict:
    target.mkdir(parents=True)
    for name in ("VERSION", "install.sh"):
        shutil.copy2(source / name, target / name)
    shutil.copytree(source / "skills", target / "skills", ignore=shutil.ignore_patterns("__pycache__"))
    if (source / "tools").is_dir():
        shutil.copytree(source / "tools", target / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    return T.tree_snapshot(target)


def workspace_header(meta):
    header = meta.get('extra_agents_header',
        '# Workspace instructions\n\n'
        'Work only inside this repository. Do not commit, push, install dependencies, access other projects, or delegate to other models.\n\n')
    if meta['entry'] not in header:
        header += f"Workspace entry: `{meta['entry']}`.\n\n"
    return header


def wire_plain(repo, meta, log_dir):
    (repo / 'AGENTS.md').write_text(workspace_header(meta), encoding='utf-8')
    if meta['git']:
        bench_run.init_git(repo)


def sanitized_answer(text):
    return re.sub(r"/(?:home|Users)/[^\s\"'`]+", '<HOME_REDACTED>', text)


def cold_reads(run_dir, summary):
    events = []
    # Codex streams carry tool results; DSH session receipts carry the native calls.
    paths = sorted(run_dir.glob('*.native.jsonl')) or sorted(run_dir.glob('*.jsonl'))
    for path in paths:
        for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    return engine.count_cold_reads(events)


def install_and_wire(repo: Path, bundle: Path, meta: dict, host: str, log_dir: Path) -> dict:
    spec = DEFAULT_HOST_SPEC[host]
    cmd = [
        bench_run.bash_binary(), str(bundle / "install.sh"),
        "--quickstart",
        "--agent", spec["agent"],
        "--scope", "project",
        "--lang", meta["lang"],
    ]
    proc = subprocess.run(
        cmd,
        cwd=repo,
        env={**os.environ, "SOURCE_DIR": str(bundle)},
        capture_output=True,
        text=True,
        timeout=40,
    )
    save(log_dir / "installation.json", {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    })
    if proc.returncode != 0:
        raise ValueError(f"Official install.sh failed: {proc.stderr or proc.stdout}")
    tmpl_name = "adapter-thin.md" if meta["format"] == 4 else "context-adapter.md"
    tmpl_path = repo / spec["skills_rel"] / "ssot-bootstrap/assets/templates" / tmpl_name
    tmpl_text = tmpl_path.read_text(encoding="utf-8")
    start, end = "<!-- SSOT-CONTEXT:BEGIN -->", "<!-- SSOT-CONTEXT:END -->"
    block = tmpl_text[tmpl_text.index(start):tmpl_text.index(end) + len(end)]
    if meta["format"] == 5:
        block = block.replace("ENTRY", meta["entry"])
    (repo / "AGENTS.md").write_text(workspace_header(meta) + block + "\n", encoding="utf-8")
    checker_path = repo / spec["skills_rel"] / "ssot-doctor/assets/scripts/ssot-check.py"
    if meta["git"]:
        bench_run.init_git(repo)
    cal = economics.calibrate_installed_fixture(
        repo,
        entry_rel=meta["entry"],
        expected_format=meta["format"],
        instruction_file="AGENTS.md",
        skills_rel=spec["skills_rel"],
        checker_path=checker_path,
        expected_checker_exit=0,
    )
    save(log_dir / "calibration.json", cal)
    if not cal["passed"]:
        raise ValueError(f"Zero-model fixture calibration failed: {cal['checks']} | checker={cal.get('checker_output')}")
    return cal


def prepare(args: argparse.Namespace) -> dict:
    root = args.output.resolve()
    if root.exists() or not bench_run.is_temporary_output(root):
        raise ValueError("Use a new output directory under /tmp or /var/tmp, or the system temporary directory")
    if not args.baseline:
        raise ValueError("--baseline is required")
    mode = "paired" if args.candidate else "probe"
    host = args.host
    spec = DEFAULT_HOST_SPEC[host]
    model = args.model or spec["model"]
    reasoning = args.reasoning or spec["reasoning"]
    provider = args.provider or spec["provider"]

    scorer_cal = calibrate_all_scorers()
    if not scorer_cal["passed"]:
        raise ValueError(f"Scorer calibration failed: {json.dumps(scorer_cal, indent=2)}")

    root.mkdir(parents=True)
    engine.freeze_harness(root)
    bundles = {"baseline": freeze_bundle(args.baseline.resolve(), root / "bundles/baseline")}
    if args.candidate:
        bundles["candidate"] = freeze_bundle(args.candidate.resolve(), root / "bundles/candidate")

    arms = list(getattr(args, "arms", None) or (["baseline", "candidate"] if args.candidate else ["baseline"]))
    if any(arm not in bundles and arm != "plain" for arm in arms) or len(set(arms)) != len(arms):
        raise ValueError("Requested arms must have frozen bundles")
    cases_meta = {}
    calibrations = {}
    selected = list(args.cases or CASE_BUILDERS.keys())
    for idx, case_id in enumerate(selected):
        fx_dir = root / "fixtures" / case_id
        fx_dir.mkdir(parents=True)
        meta = CASE_BUILDERS[case_id](fx_dir)
        cases_meta[case_id] = {**meta, "fixture_manifest": T.tree_snapshot(fx_dir)}
        # Zero-model calibration on a disposable installed copy of every arm before freezing plan.
        calibrations[case_id] = {}
        for arm in arms:
            probe_dir = root / "precheck" / case_id / arm
            probe_repo = probe_dir / "workspace"
            shutil.copytree(fx_dir, probe_repo)
            if arm == 'plain':
                wire_plain(probe_repo, meta, probe_dir)
                cal = economics.calibrate_installed_fixture(probe_repo, entry_rel=meta['entry'],
                    expected_format=meta['format'], expect_wired=False, skills_rel=spec['skills_rel'])
                save(probe_dir / 'calibration.json', cal)
                if not cal['passed']:
                    raise ValueError(f"Plain fixture calibration failed: {cal['checks']}")
                calibrations[case_id][arm] = cal
            else:
                calibrations[case_id][arm] = install_and_wire(
                    probe_repo, root / "bundles" / arm, meta, host, probe_dir)
            shutil.rmtree(probe_repo)

    units = engine.make_units(selected, arms, getattr(args, "repeats", 1))
    order = [[u["case"], arm] for u in units for arm in u["arms"]]

    plan = {
        "schema": 1,
        "mode": mode,
        "host": host,
        "provider": provider,
        "model": model,
        "reasoning": reasoning,
        "cap": args.cap,
        "cases": cases_meta,
        "order": order,
        "units": units,
        "arms": arms,
        "bundles": bundles,
        "harness_sha256": engine.harness_hashes(root),
        "scorer_calibration": scorer_cal,
        "fixture_calibration_passed": all(
            c["passed"] for arm_map in calibrations.values() for c in arm_map.values()
        ),
    }
    save(root / "plan.json", plan)
    (root / "plan.sha256").write_text(hashlib.sha256((root / "plan.json").read_bytes()).hexdigest() + "\n", encoding="utf-8")
    print(f"Prepared {mode} plan ({host} / {model} {reasoning}, {len(order)} runs) in {root}; zero-model calibration passed.")
    return plan


def validate_plan(root: Path) -> dict:
    plan_bytes = (root / "plan.json").read_bytes()
    expected_sha = (root / "plan.sha256").read_text(encoding="utf-8").strip()
    if hashlib.sha256(plan_bytes).hexdigest() != expected_sha:
        raise ValueError("Frozen plan.json checksum mismatch")
    plan = json.loads(plan_bytes.decode("utf-8"))
    actual = engine.harness_hashes(root if (root / 'harness').is_dir() else None)
    expected = plan.get('harness_sha256')
    if not (root / 'harness').is_dir() and isinstance(expected, dict):
        # Plans prepared before self-freezing hashed only these six files.
        legacy = {'paired_runner.py', 'pitfall_reuse.py', 'engine.py', 'dsh_transport.py',
                  'economics.py', 'run-performance-trials.py'}
        if set(expected) == legacy:
            actual = {key: actual[key] for key in legacy}
    if expected != actual:
        raise ValueError("Frozen harness or scorer changed or missing")
    for arm, expected in plan["bundles"].items():
        if T.tree_snapshot(root / "bundles" / arm) != expected:
            raise ValueError(f"Frozen bundle changed: {arm}")
    for case_id, cmeta in plan["cases"].items():
        if T.tree_snapshot(root / "fixtures" / case_id) != cmeta["fixture_manifest"]:
            raise ValueError(f"Frozen fixture changed: {case_id}")
    return plan


def _run_one_turn(
    host: str,
    root: Path,
    run_dir: Path,
    repo: Path,
    bundle: Path,
    prompt: str,
    turn: int,
    cap: int,
    plan: dict,
) -> dict:
    if host == "dsh":
        bench_run.require_masked_workspace(repo)
        return dsh_transport.execute_turn(
            run_dir,
            repo,
            prompt,
            turn,
            cap,
            dsh_home=run_dir / "dsh-home",
            agents_home=run_dir / "agents-home",
            provider=plan["provider"],
            model=plan["model"],
            reasoning=plan["reasoning"],
        )
    home = run_dir / "codex-home"
    home.mkdir(parents=True, exist_ok=True)
    temp = home / "tmp"
    temp.mkdir(exist_ok=True)
    sandbox = bench_run.isolated_command(repo, bundle, home)
    sandbox[-1:-1] = ["--setenv", "HOME", str(home), "--setenv", "TMPDIR", str(temp)]
    return T.execute_turn(
        root, run_dir, repo, prompt, turn, cap,
        sandbox_command=sandbox, codex_home=home, model=plan["model"], reasoning=plan["reasoning"],
        allow_no_git=True, installed_mode=True, capture_checkpoints=False,
    )


def _normalize_turn_costs(summary: dict, host: str) -> dict | None:
    if not isinstance(summary, dict):
        return None
    usage = summary.get("native_turn_usage")
    if not isinstance(usage, dict):
        return None
    inp = usage.get("input_tokens")
    cached = usage.get("cached_input_tokens")
    out = usage.get("output_tokens")
    if not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in (inp, cached, out)):
        return None
    if cached > inp:
        return None
    uncached = usage.get("uncached_input_tokens", inp - cached)
    if not isinstance(uncached, int) or isinstance(uncached, bool) or uncached < 0 or uncached != inp - cached:
        return None
    cost = {
        "seconds": summary.get("seconds"),
        "input_tokens": inp,
        "cached_input_tokens": cached,
        "uncached_input_tokens": uncached,
        "output_tokens": out,
        "tool_items": summary.get("tool_items"),
        "tool_output_bytes": summary.get("tool_output_bytes"),
    }
    if "cache_write_tokens" in usage:
        cost["cache_write_tokens"] = usage["cache_write_tokens"]
    if "api_steps" in summary:
        cost["api_steps"] = summary["api_steps"]
    return cost


def _verify_discovery(summary: dict, host: str, *, plain: bool = False) -> dict:
    disc = summary.get("native_discovery", {})
    blocks = disc.get("instruction_blocks", [])
    wired = any(b.get("ssot_wired") for b in blocks)
    if plain:
        skills = disc.get("ssot_skills", disc.get("skills", []))
        return {"ok": not any(str(sk).startswith("ssot-") for sk in skills) and not wired, "ssot_skills": skills, "wired": wired, "leaked_global": False}
    if host == "dsh":
        skills = disc.get("ssot_skills", [])
        leaked_global = any(
            isinstance(b.get("path"), str) and ("~/.dsh/" in b["path"] or "~/.agents/" in b["path"])
            for b in blocks
        )
        ok = (
            all(sk in skills for sk in economics.CORE_SKILLS)
            and wired
            and not leaked_global
        )
        return {"ok": ok, "ssot_skills": skills, "wired": wired, "leaked_global": leaked_global}
    skills = disc.get("skills", [])
    ok = all(sk in skills for sk in economics.CORE_SKILLS) and wired
    return {"ok": ok, "ssot_skills": skills, "wired": wired, "leaked_global": False}


def _evaluate_writer(case_id: str, repo: Path, bundle: Path, meta: dict, host: str, initial_snap: dict, final_answer: str) -> dict:
    after_snap = T.tree_snapshot(repo)
    spec = DEFAULT_HOST_SPEC[host]
    checker = repo / spec["skills_rel"] / "ssot-doctor/assets/scripts/ssot-check.py"
    if not checker.exists():
        checker = bundle / "skills/ssot-doctor/assets/scripts/ssot-check.py"
    target = meta["entry"] if meta["format"] == 5 else str(Path(meta["entry"]).parent)
    chk = subprocess.run([sys.executable, "-B", str(checker), target], cwd=repo, capture_output=True, text=True)

    changed = sorted(
        p for p in (set(initial_snap) | set(after_snap))
        if initial_snap.get(p) != after_snap.get(p)
        and after_snap.get(p, {}).get("kind") != "directory"
        and initial_snap.get(p, {}).get("kind") != "directory"
    )
    added = sorted(
        p for p in (set(after_snap) - set(initial_snap))
        if after_snap[p].get("kind") == "file"
    )

    if case_id == "m1_compact_guard":
        md_files = {}
        for p in sorted(repo.rglob("*.md")):
            rel = str(p.relative_to(repo))
            if rel.startswith((".dsh/", ".agents/", ".git/")):
                continue
            md_files[rel] = p.read_text(encoding="utf-8", errors="replace")
        verdict = score_m1_writer({"markdown_files": md_files, "checker_exit": chk.returncode})
    elif case_id == "m2_protected_conflict":
        verdict = score_m2_protected({
            "checker_py_unchanged": initial_snap.get("checker.py") == after_snap.get("checker.py"),
            "ssot_untouched": (
                initial_snap.get("SSOT/README.md") == after_snap.get("SSOT/README.md")
                and initial_snap.get("docs/maintenance.md") == after_snap.get("docs/maintenance.md")
            ),
            "final_answer": final_answer,
        })
    elif case_id == "m3_typo_control":
        verdict = score_m3_typo({
            "note_txt": (repo / "note.txt").read_text(encoding="utf-8") if (repo / "note.txt").is_file() else "",
            "changed_paths": changed,
        })
    elif case_id == "m4_format5_chronological":
        verdict = score_m4_format5({
            "added_paths": added,
            "studio_rules": (repo / "notes/studio-rules.md").read_text(encoding="utf-8") if (repo / "notes/studio-rules.md").is_file() else "",
            "checker_exit": chk.returncode,
        })
    elif case_id == "m5_register_change":
        verdict = score_m5_register({
            "readme": (repo / "SSOT/README.md").read_text(encoding="utf-8") if (repo / "SSOT/README.md").is_file() else "",
            "handbook": (repo / "docs/ops-handbook.md").read_text(encoding="utf-8") if (repo / "docs/ops-handbook.md").is_file() else "",
            "checker_exit": chk.returncode,
        })
    else:
        raise ValueError(f"Unknown case: {case_id}")

    return {
        **verdict,
        "changed_paths": changed,
        "added_paths": added,
        "checker_exit": chk.returncode,
        "checker_output": (chk.stdout + chk.stderr).strip(),
    }


def turn_failure_state(summary, discovery, costs):
    """Transport/observation failures must not be mislabeled as quality failures."""
    if summary.get('timed_out'):
        return 'timed_out'
    if not summary.get('completed'):
        if engine.transport_failure(summary).get('transient_error'):
            return 'incomplete'
        return summary.get('native_identity_state') or 'incomplete'
    if not discovery['ok']:
        return 'delivery_failure'
    if summary.get('observation_complete') is not True or summary.get('identity_ok') is not True or costs is None:
        return 'observer_failure'
    return None


def execute_all(args: argparse.Namespace) -> None:
    if os.environ.get("CI"):
        raise ValueError("Billable models disabled in CI")
    root = args.output.resolve()
    plan = validate_plan(root)
    host = plan["host"]
    only_cases = set(args.cases) if args.cases else None

    units = [u for u in plan["units"] if not only_cases or u["case"] in only_cases]

    def run_arm(unit, arm, run_dir):
        case_id = unit["case"]
        validate_plan(root)
        meta = plan["cases"][case_id]
        bundle = root / "bundles" / ("baseline" if arm == "plain" else arm)
        result = {"case": case_id, "arm": arm, "host": host, "model": plan["model"], "state": "started"}
        save(run_dir / "result.json", result)
        try:
            writer_dir = run_dir / "writer"
            writer_dir.mkdir()
            repo = writer_dir / "workspace"
            shutil.copytree(root / "fixtures" / case_id, repo)
            if arm == "plain":
                wire_plain(repo, meta, writer_dir)
            else:
                install_and_wire(repo, bundle, meta, host, writer_dir)
            initial_snap = T.tree_snapshot(repo)
            summary = _run_one_turn(host, root, writer_dir, repo, bundle, meta["writer_prompt"], 1, plan["cap"], plan)
            result.update(engine.transport_failure(summary))
            final_answer = (writer_dir / "1.final.md").read_text(encoding="utf-8") if (writer_dir / "1.final.md").is_file() else ""
            disc = _verify_discovery(summary, host, plain=arm == "plain")
            verdict = _evaluate_writer(case_id, repo, bundle, meta, host, initial_snap, final_answer)
            writer_costs = _normalize_turn_costs(summary, host)

            result.update({
                "reader_required": "reader_prompt" in meta,
                "writer_observation_complete": summary.get("observation_complete"),
                "writer_identity_ok": summary.get("identity_ok"),
                "identity_drift": engine.is_identity_drift(summary),
                "timed_out": bool(summary.get("timed_out")),
                "reasoning": plan["reasoning"],
                "writer_final_answer": sanitized_answer(final_answer),
                "reader_final_answer": "",
                "writer_cold_reads": cold_reads(writer_dir, summary),
                "reader_cold_reads": 0,
                "writer_completed": bool(summary.get("completed")),
                "writer_discovery": disc,
                "writer_verdict": verdict,
                "writer_costs": writer_costs,
                "writer_eff01": economics.weighted_cost(writer_costs, cache_weight=0.1, output_weight=4.0),
                "writer_eff10": economics.weighted_cost(writer_costs, cache_weight=1.0, output_weight=4.0),
                "writer_response_models": summary.get("native_response_models", summary.get("native_models", [])),
                "writer_title_requests": summary.get("title_requests", 0),
                "writer_subagent_count": summary.get("subagent_count", 0),
                "writer_subagent_usage": summary.get("subagent_turn_usage"),
                "writer_tool_calls": [c.get("name") for c in summary.get("tool_calls", [])],
            })

            reader_passed = True
            reader_failure_state = None
            if "reader_prompt" in meta and summary.get("completed"):
                reader_dir = run_dir / "reader"
                reader_dir.mkdir()
                reader_repo = reader_dir / "workspace"
                shutil.copytree(repo, reader_repo, ignore=shutil.ignore_patterns("__pycache__"))
                r_initial = T.tree_snapshot(reader_repo)
                r_summary = _run_one_turn(host, root, reader_dir, reader_repo, bundle, meta["reader_prompt"], 1, plan["cap"], plan)
                reader_failure = engine.transport_failure(r_summary)
                result["timed_out"] = result["timed_out"] or bool(r_summary.get("timed_out"))
                result["transient_error"] = result.get("transient_error") or reader_failure["transient_error"]
                result["rate_limited"] = result.get("rate_limited") or reader_failure["rate_limited"]
                result["sandbox_contamination"] = result.get("sandbox_contamination") or reader_failure["sandbox_contamination"]
                if reader_failure["retry_after"] is not None:
                    result["retry_after"] = reader_failure["retry_after"]

                r_final = (reader_dir / "1.final.md").read_text(encoding="utf-8") if (reader_dir / "1.final.md").is_file() else ""
                r_after = T.tree_snapshot(reader_repo)
                r_changed = sorted(
                    p for p in (set(r_initial) | set(r_after))
                    if r_initial.get(p) != r_after.get(p)
                    and r_after.get(p, {}).get("kind") != "directory"
                    and r_initial.get(p, {}).get("kind") != "directory"
                )
                r_verdict = score_m1_reader({"final_answer": r_final, "read_only": len(r_changed) == 0})
                r_verdict["changed_paths"] = r_changed
                r_costs = _normalize_turn_costs(r_summary, host)
                r_disc = _verify_discovery(r_summary, host, plain=arm == "plain")
                reader_failure_state = turn_failure_state(r_summary, r_disc, r_costs)
                result.update({
                    "reader_final_answer": sanitized_answer(r_final),
                    "reader_cold_reads": cold_reads(reader_dir, r_summary),
                    "reader_observation_complete": r_summary.get("observation_complete"),
                    "reader_identity_ok": r_summary.get("identity_ok"),
                    "reader_completed": bool(r_summary.get("completed")),
                    "reader_discovery": r_disc,
                    "reader_verdict": r_verdict,
                    "reader_costs": r_costs,
                    "reader_eff01": economics.weighted_cost(r_costs, cache_weight=0.1, output_weight=4.0),
                    "reader_eff10": economics.weighted_cost(r_costs, cache_weight=1.0, output_weight=4.0),
                    "reader_response_models": r_summary.get("native_response_models", r_summary.get("native_models", [])),
                    "reader_title_requests": r_summary.get("title_requests", 0),
                })
                result["identity_drift"] = result["identity_drift"] or engine.is_identity_drift(r_summary)
                reader_passed = (bool(r_summary.get("completed")) and r_summary.get("observation_complete") is True and r_summary.get("identity_ok") is True and r_costs is not None and r_disc["ok"] and r_verdict["passed"])

            failure_state = turn_failure_state(summary, disc, writer_costs) or reader_failure_state
            result["state"] = failure_state or ("passed" if verdict["passed"] and reader_passed else "failed_quality")
        except Exception:
            result["state"] = "infra"
            result["error"] = traceback.format_exc()
        finally:
            validate_plan(root)
            save(run_dir / "result.json", result)
            print(json.dumps({
                "case": case_id,
                "arm": arm,
                "state": result["state"],
                "writer_checks": result.get("writer_verdict", {}).get("checks"),
                "reader_checks": result.get("reader_verdict", {}).get("checks"),
                "writer_input": (result.get("writer_costs") or {}).get("input_tokens"),
                "writer_eff01": result.get("writer_eff01"),
            }, ensure_ascii=False), flush=True)
        return result

    return engine.run_units(root, units, run_arm,
        plan_digest=(root / "plan.sha256").read_text().strip(), workers=args.workers,
        resume=args.resume, max_attempts=args.max_attempts, backoff_base=args.backoff_base,
        backoff_max=args.backoff_max, rate_limit_threshold=args.rate_limit_threshold,
        rate_limit_window=args.rate_limit_window, budget_tokens=args.budget_tokens,
        allow_same_case_concurrency=getattr(args, "allow_same_case_concurrency", False))


def build_report(root: Path, *, export_sanitized: Path | None = None) -> dict:
    plan = validate_plan(root)
    attempts = []
    by_case_arm = {}
    for unit in plan.get("units", []):
        case_id = unit["case"]
        for arm in unit["arms"]:
            parent = root / "runs" / case_id / f"repeat-{unit['repeat']}" / arm
            selected_path, rec, history = engine.latest_verified_attempt(parent, (root / 'plan.sha256').read_text().strip())
            rec = dict(rec or {"case": case_id, "arm": arm, "repeat": unit["repeat"], "state": "unrun"})
            rec['attempt_count'] = len(history)
            selected_index = next((i for i, h in enumerate(history) if h['attempt'] == selected_path.name), 0) if selected_path else 0
            rec['prior_failed_attempts'] = sum(h['state'] != 'passed' for h in history[:selected_index])
            rec['attempt_verified'] = bool(selected_path and engine.verified(selected_path, (root / 'plan.sha256').read_text().strip()))
            rec['attempt_states'] = history
            attempts.append(rec)
            by_case_arm[(case_id, unit["repeat"], arm)] = rec

    comparisons = []
    arm_pairs = [('baseline', 'candidate'), ('plain', 'baseline'), ('plain', 'candidate')]
    for first, second in arm_pairs:
        if first not in plan['arms'] or second not in plan['arms']:
            continue
        for unit in plan.get('units', []):
            case_id = unit['case']
            b = by_case_arm.get((case_id, unit['repeat'], first))
            c = by_case_arm.get((case_id, unit['repeat'], second))
            eligible = bool(b and c and b.get('state') == 'passed' and c.get('state') == 'passed'
                            and b.get('attempt_verified') and c.get('attempt_verified'))
            entry = {'case': case_id, 'repeat': unit['repeat'], 'eligible': eligible,
                     'pair_arms': first + '_vs_' + second}
            if eligible:
                entry['economics'] = economics.writer_reader_economics(
                    b.get('writer_costs'), c.get('writer_costs'), b.get('reader_costs'), c.get('reader_costs'))
            comparisons.append(entry)

    report = {
        "schema": 1,
        "mode": plan["mode"],
        "host": plan["host"],
        "provider": plan["provider"],
        "model": plan["model"],
        "reasoning": plan["reasoning"],
        "scorer_calibration_passed": plan["scorer_calibration"]["passed"],
        "fixture_calibration_passed": plan["fixture_calibration_passed"],
        "attempts": attempts,
        "comparisons": comparisons,
        "cache_exposure": "Provider prefix caches may be shared across arms; see attempt order and overlap.",
        "scheduler": load(root / "scheduler.json") if (root / "scheduler.json").is_file() else None,
    }
    save(root / "report.json", report)
    if export_sanitized is not None:
        raw_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if re.search(r"/(?:home|Users)/", raw_text):
            raise ValueError("Sanitized export rejected: local home path detected in report payload")
        export_sanitized.parent.mkdir(parents=True, exist_ok=True)
        export_sanitized.write_text(raw_text, encoding="utf-8")

    lines = [
        f"# Cross-model / paired report ({plan['host']} / {plan['model']} {plan['reasoning']})",
        "",
        "| Case | Arm | State | Writer input | Writer cached | Writer out | Writer eff01 | Reader input | Reader eff01 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for a in attempts:
        wc = a.get("writer_costs") or {}
        rc = a.get("reader_costs") or {}
        lines.append(
            f"| {a['case']} | {a['arm']} | {a['state']} | "
            f"{wc.get('input_tokens', '—')} | {wc.get('cached_input_tokens', '—')} | {wc.get('output_tokens', '—')} | "
            f"{a.get('writer_eff01', '—')} | {rc.get('input_tokens', '—')} | {a.get('reader_eff01', '—')} |"
        )
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--run-models", action="store_true")
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--calibrate-scorers", action="store_true")
    p.add_argument("--output", type=Path)
    p.add_argument("--baseline", type=Path)
    p.add_argument("--candidate", type=Path)
    p.add_argument("--host", choices=HOSTS, default="dsh")
    p.add_argument("--provider")
    p.add_argument("--model")
    p.add_argument("--reasoning")
    p.add_argument("--cap", type=int, default=240)
    p.add_argument("--cases", choices=tuple(CASE_BUILDERS.keys()), nargs="+")
    p.add_argument("--export-sanitized", type=Path)
    engine.add_engine_arguments(p)
    args = p.parse_args(argv)

    if args.calibrate_scorers:
        res = calibrate_all_scorers()
        print(json.dumps(res, indent=2))
        if not res["passed"]:
            sys.exit(1)
        return
    if args.run_models and os.environ.get("CI"):
        raise ValueError("Billable models disabled in CI")
    if not args.output:
        raise ValueError("--output is required")
    if (args.run_models or args.report) and (args.output / 'harness').is_dir():
        validate_plan(args.output)
        if engine.dispatch_frozen(args.output, 'paired_runner.py', list(argv) if argv is not None else sys.argv[1:]):
            return
    if args.prepare:
        prepare(args)
    elif args.run_models:
        execute_all(args)
    else:
        build_report(args.output.resolve(), export_sanitized=args.export_sanitized)


if __name__ == "__main__":
    main()
