#!/usr/bin/env bash
set -euo pipefail

# macOS ships bash 3.2; this installer uses bash 4 features (associative arrays, ${var,,}).
if (( ${BASH_VERSINFO[0]:-0} < 4 )); then
  echo "Error: bash 4+ required (you have ${BASH_VERSION})." >&2
  echo "On macOS install a newer bash: brew install bash" >&2
  echo "Then re-run with: /opt/homebrew/bin/bash install.sh   (or /usr/local/bin/bash on Intel Macs)" >&2
  exit 1
fi

# SSOT-CONTEXT bundle installer.

# Capture script path at top level: empty when piped from stdin (`curl | bash`).
SCRIPT_FILE="${BASH_SOURCE[0]:-}"

REPO_OVERRIDE="${SSOT_CONTEXT_REPO_URL:-${SSOT_SKILL_REPO_URL:-}}"
# Branch or tag to install from (--ref / SSOT_REF). Tags pin a protocol
# generation, e.g. --ref v2-final keeps the v2 protocol after main moved on.
REPO_REF="main"
PRIMARY_SKILL="ssot-preflight"
CORE_SKILLS=(
  "ssot-preflight"
  "ssot-bootstrap"
  "ssot-closeout"
  "ssot-doctor"
)
# Compatibility names that route elsewhere; omitted on fresh installs unless
# --with-legacy-shims is passed, preserved automatically when already installed.
SHIM_SKILLS=("ssot-audit" "ssot-skill")
BUNDLE_SKILLS=(
  "${CORE_SKILLS[@]}"
  "${SHIM_SKILLS[@]}"
)
# Protocol-wired core toolkit installed by default beside skills (+0 B resident).
CORE_TOOLS=(
  "ssot"
  "_ssot_common.py"
  "ssot-layers.py"
  "ssot-search.py"
)
# Optional extra tools and hooks; omitted on fresh installs unless
# --with-extra-tools is passed, preserved automatically on upgrade.
EXTRA_TOOLS=(
  "ssot-backlinks.py"
  "ssot-impact.py"
  "ssot-drift-scan.py"
  "ssot-shard.py"
  "ssot-survey.py"
  "ssot-merge-driver.py"
  "ssot-session-audit.py"
  "ssot-precommit.sh"
  "ssot-claude-hook.sh"
  "ssot-codex-hook.sh"
  "ssot-hook-common.sh"
)
# Bundle-level companion files, installed only when the source ships them.
# Since 3.0 the bundle ships none (SKILL_STYLE.md moved into CONTRIBUTING.md);
# older sources installed with --ref still do. An installed companion the
# source no longer ships is removed if this installer owns it.
BUNDLE_ROOT_FILES=(
  "SKILL_STYLE.md"
)
# Keep legacy ownership and transaction names so old installs remain recoverable.
BUNDLE_COMPANION_MARKER='<!-- SSOT-SKILL bundle companion; owned by install.sh -->'

BOLD='\033[1m'
DIM='\033[2m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m'
CHECK="${GREEN}✓${NC}"
ARROW="${CYAN}›${NC}"

# -----------------------------------------------------------------------------
# Globals populated by argument parsing
# -----------------------------------------------------------------------------
MODE="install"          # install | uninstall | upgrade | list-agents | check-block | sync-block | check-all | sync-all
ARG_AGENT=""
ARG_SCOPE=""
ARG_LANG=""
ARG_YES=0
ARG_NONINTERACTIVE=0
ARG_UI_LANG=""
ARG_REF=""
ARG_ALLOW_MIRROR=0
ARG_LEGACY_SHIMS=0
ARG_NO_TOOLS=0
ARG_EXTRA_TOOLS=0
ARG_RECURSIVE=0
ARG_BLOCK_FILE=""
ARG_ENTRY=""
SOURCE_DIR="${SOURCE_DIR:-}"
FETCHED_SOURCE_DIR=""
INSTALL_STAGE=""
INSTALL_BASE=""
TOOLS_DIR=""
BLOCK_SYNC_TMP=""
BLOCK_PAYLOAD_TMP=""
BLOCK_OFFLINE_ONLY=0
BLOCK_NEWER_MATCH_VER=""
BLOCK_NEWER_MATCH_BASE=""
LOCAL_BLOCK_SKEW_MSG=""
LOCAL_BLOCK_BASE=""
LOCAL_BLOCK_TPL=""
LOCAL_BLOCK_VER=""
LOCAL_BLOCK_ALT_TPLS=()
LOCAL_BLOCK_ALT_BASES=()
LOCAL_BLOCK_ALT_VERS=()
BLOCK_INSTRUCTION_FILES=(
  "AGENTS.md"
  "CLAUDE.md"
  "GEMINI.md"
  ".cursor/rules/ssot.mdc"
  ".cursorrules"
  ".windsurf/rules/ssot.md"
  ".windsurfrules"
  ".github/copilot-instructions.md"
)
INSTALL_LOCK=""
INSTALL_REPLACING=0
INSTALL_ENTRIES=()
UPGRADE_ROWS=()
UPGRADE_SKIPPED_LINKS=()

# Will be filled by detect_agents
DETECTED_AGENTS=()
ARG_QUICKSTART=0

# Read VERSION as early as possible (best-effort; may be refreshed after ensure_source)
read_version_file() {
  local candidate
  if [[ -n "${SOURCE_DIR:-}" && -f "$SOURCE_DIR/VERSION" ]]; then
    candidate="$SOURCE_DIR/VERSION"
  elif [[ -n "$SCRIPT_FILE" && -f "$SCRIPT_FILE" && -f "$(dirname "$SCRIPT_FILE")/VERSION" ]]; then
    candidate="$(dirname "$SCRIPT_FILE")/VERSION"
  else
    echo "unknown"
    return
  fi
  tr -d '[:space:]' < "$candidate" || echo "unknown"
}
VERSION="$(read_version_file)"
[[ -z "$VERSION" ]] && VERSION="unknown"

# -----------------------------------------------------------------------------
# One cleanup owner for fetched source, staged copies, and the terminal cursor.
# -----------------------------------------------------------------------------
cleanup() {
  # Finish compensation without a second INT/TERM interrupting its bookkeeping.
  # SIGKILL cannot be trapped; the journal and backups then remain for recovery.
  trap '' INT TERM
  local keep_stage=0
  if [[ "$INSTALL_REPLACING" -eq 1 && -f "$INSTALL_STAGE/.ssot-transaction" ]]; then
    if ! rollback_install; then
      keep_stage=1
      err "rollback incomplete; preserve recovery files at $INSTALL_STAGE"
    elif ! rm -f -- "$INSTALL_STAGE/.ssot-transaction"; then
      keep_stage=1
      err "rollback completed but its recovery marker could not be cleared at $INSTALL_STAGE"
    fi
  fi
  if [[ -n "$INSTALL_STAGE" && "$keep_stage" -eq 0 ]]; then
    rm -rf -- "$INSTALL_STAGE" || err "could not remove staging files at $INSTALL_STAGE"
  fi
  [[ -z "$INSTALL_LOCK" ]] || release_install_lock || err "could not release installation lock at $INSTALL_LOCK"
  [[ -z "$FETCHED_SOURCE_DIR" ]] || rm -rf -- "$FETCHED_SOURCE_DIR"
  [[ -z "$BLOCK_SYNC_TMP" ]] || rm -f -- "$BLOCK_SYNC_TMP"
  [[ -z "$BLOCK_PAYLOAD_TMP" ]] || rm -f -- "$BLOCK_PAYLOAD_TMP"
  tput cnorm 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# -----------------------------------------------------------------------------
# Prompt FD setup (handles `curl | bash`)
# -----------------------------------------------------------------------------
PROMPT_FD=0
if [[ ! -t 0 && -t 1 ]]; then
  if { exec 3</dev/tty; } 2>/dev/null; then
    PROMPT_FD=3
  fi
fi

# -----------------------------------------------------------------------------
# UI language detection + string table
# -----------------------------------------------------------------------------
detect_ui_lang() {
  if [[ -n "$ARG_UI_LANG" ]]; then
    SSOT_UI_LANG="$ARG_UI_LANG"
  elif [[ -n "${SSOT_UI_LANG:-}" ]]; then
    : # already exported
  else
    case "${LANG:-}" in
      zh_CN*|zh_TW*|zh_HK*|zh_SG*) SSOT_UI_LANG="zh" ;;
      *) SSOT_UI_LANG="en" ;;
    esac
  fi
  case "$SSOT_UI_LANG" in
    en|zh) ;;
    *) SSOT_UI_LANG="en" ;;
  esac
}

t() {
  local key="$1"
  if [[ "${SSOT_UI_LANG:-en}" == "zh" ]]; then
    case "$key" in
      INSTALL_WHERE) echo "安装到哪里？" ;;
      GLOBAL_SCOPE) echo "全局安装（所有项目）" ;;
      PROJECT_SCOPE) echo "项目安装（当前项目）" ;;
      SELECT_AGENTS) echo "将 bundle 安装到哪些 Agent？" ;;
      SPACE_TOGGLE) echo "（空格切换，回车确认）" ;;
      WILL_INSTALL) echo "将安装以下 skill 作为一个 bundle:" ;;
      TARGETS) echo "目标:" ;;
      CONFIRM_INSTALL) echo "确认安装？" ;;
      YES_INSTALL) echo "是，安装" ;;
      YES_UNINSTALL) echo "是，卸载" ;;
      NO_CANCEL) echo "否，取消" ;;
      CANCELLED) echo "已取消" ;;
      FETCHING) echo "正在拉取最新 SSOT-CONTEXT bundle..." ;;
      FETCHED) echo "拉取完成" ;;
      INSTALLED) echo "SSOT-CONTEXT bundle 已安装" ;;
      RESTART_TIP) echo "合并下方项目指令后，重启 Agent 会话以加载 Skill 和指令。" ;;
      PREFLIGHT_TIP) echo "之后照常提需求；Agent 会在实质性工作前自动使用 \$ssot-preflight。" ;;
      CLOSEOUT_TIP) echo "Agent 会在实质性变更批次的最终回复或提交前自动使用 \$ssot-closeout。" ;;
      UPGRADE_V3_NOTE) echo "这里原来装的是 SSOT-CONTEXT 2.x，现在换成 3.x：使用 v2 SSOT 的仓库在迁移前对 Agent 只读，调用 ssot-lint.sh 的脚本会失效。迁移方法见 https://github.com/huangpufan/SSOT-CONTEXT/blob/main/INSTALL.md#upgrading-from-2x-or-3x-to-40 ；想留在 v2，请带 --ref v2-final 重新运行。" ;;
      UPGRADE_V4_NOTE) echo "SSOT-CONTEXT 2.x / 3.x 现在替换为当前 bundle：旧 v2 / v3 SSOT 在经用户同意迁移前对 Agent 只读。安装技能不迁移项目文档；保留知识、规则状态与原有路径，迁移到开发 format 4 前将全部写入端升级为支持它的版本（4.0+）。已有开发 format 4 不需要转换为 5。迁移说明：https://github.com/huangpufan/SSOT-CONTEXT/blob/main/INSTALL.md#upgrading-from-2x-or-3x-to-40 。" ;;
      PROJECT_NOTE) echo "项目级安装仅在 Agent 在该项目根启动时生效。" ;;
      NESTED_PROJECT_WARN) echo "当前在 Git 仓库子目录执行 --scope project 安装：从仓库根目录启动的会话不会发现该子目录的项目级技能。建议在 Git 根目录安装，或改用 --scope global。" ;;
      PARENT_NESTED_GIT_WARN) echo "检测到当前目录下存在嵌套子 Git 仓库：直接从子仓库根目录启动的会话不会继承本目录的项目级技能。建议使用 --scope global，或在已授权的子仓库根也执行安装。" ;;
      ALSO_GLOBAL_HINT) echo "如需同时全局安装，重新跑命令并追加 --scope global。" ;;
      WIRE_HEADER) echo "下一步：让 Agent 将这段触发指令合并到本仓库的指令文件" ;;
      WIRE_TARGET_HINT) echo "目标文件：AGENTS.md / CLAUDE.md / .cursor/rules/ssot.mdc / .cursorrules / GEMINI.md / 等（按你用的 Agent 选）" ;;
      WIRE_GENERAL_HINT) echo "这段只适用于开发仓库。登记处、笔记、研究、创作等非代码空间改用已安装的 context-adapter.md；不确定时由 Agent 按安装指南第 4 步判断，必要时问你。" ;;
      WIRE_SEE_README) echo "由 Agent 合并指令并验证安装：https://github.com/huangpufan/SSOT-CONTEXT/blob/main/INSTALL.md#4-wire-the-skills-into-the-repos-agent-instructions-file" ;;
      WIRE_SYNC_HINT) echo "已有受管标记块可用 --check-block <文件> 核验，或 --sync-block <文件> 仅同步标记块内正文。" ;;
      NO_AGENT_DETECTED) echo "未检测到已安装的 Agent" ;;
      SHOWING_ALL) echo "显示所有支持的目标" ;;
      NO_AGENT_SELECTED) echo "未选择任何 Agent" ;;
      LANG_PROMPT) echo "选择模板语言（写入消费仓库的 SSOT 模板）：" ;;
      LANG_EN) echo "English" ;;
      LANG_ZH) echo "中文" ;;
      UNINSTALL_HEADER) echo "将卸载下列目录:" ;;
      CONFIRM_UNINSTALL) echo "确认卸载？" ;;
      UNINSTALLED) echo "已卸载" ;;
      UPGRADE_SCANNING) echo "正在扫描已安装位置..." ;;
      UPGRADE_NONE_FOUND) echo "未找到 SSOT-CONTEXT 安装位置；请改用 install" ;;
      UPGRADE_TARGETS) echo "升级目标:" ;;
    esac
  else
    case "$key" in
      INSTALL_WHERE) echo "Install where?" ;;
      GLOBAL_SCOPE) echo "Global install (all projects)" ;;
      PROJECT_SCOPE) echo "Project install (current project)" ;;
      SELECT_AGENTS) echo "Install bundle to which Agents?" ;;
      SPACE_TOGGLE) echo "(space toggles, Enter confirms)" ;;
      WILL_INSTALL) echo "Will install these skills as one bundle:" ;;
      TARGETS) echo "Targets:" ;;
      CONFIRM_INSTALL) echo "Confirm install?" ;;
      YES_INSTALL) echo "Yes, install" ;;
      YES_UNINSTALL) echo "Yes, uninstall" ;;
      NO_CANCEL) echo "No, cancel" ;;
      CANCELLED) echo "Cancelled" ;;
      FETCHING) echo "Fetching latest SSOT-CONTEXT bundle..." ;;
      FETCHED) echo "Fetched source" ;;
      INSTALLED) echo "SSOT-CONTEXT bundle installed" ;;
      RESTART_TIP) echo "Merge the project instructions below, then restart the Agent session to load skills and instructions." ;;
      PREFLIGHT_TIP) echo "Then describe tasks normally; the Agent uses \$ssot-preflight automatically before substantive work." ;;
      CLOSEOUT_TIP) echo "The Agent uses \$ssot-closeout automatically before a substantive batch's final response or commit." ;;
      UPGRADE_V3_NOTE) echo "SSOT-CONTEXT 2.x was installed here and is now replaced by 3.x: repositories with a v2 SSOT are read-only for agents until migrated, and scripts that call ssot-lint.sh stop working. Migration: https://github.com/huangpufan/SSOT-CONTEXT/blob/main/INSTALL.md#upgrading-from-2x-or-3x-to-40 . To stay on v2, re-run with --ref v2-final." ;;
      UPGRADE_V4_NOTE) echo "SSOT-CONTEXT 2.x / 3.x is now replaced by the current bundle: repositories with a v2 or v3 SSOT are read-only for agents until migrated with user agreement. Installing skills does not migrate documents; preserve knowledge, rule statuses and owner paths. Before migration to development format 4, upgrade writers to a supporting bundle (4.0+). Existing development format 4 needs no conversion to 5. Migration: https://github.com/huangpufan/SSOT-CONTEXT/blob/main/INSTALL.md#upgrading-from-2x-or-3x-to-40 ." ;;
      PROJECT_NOTE) echo "Project installs apply only when the Agent starts in this project root." ;;
      NESTED_PROJECT_WARN) echo "Installing --scope project in a Git subdirectory: sessions launched from the repository root will miss these project skills. Prefer installing at the Git root or with --scope global." ;;
      PARENT_NESTED_GIT_WARN) echo "Detected nested child Git repo(s) below this directory: sessions launched directly inside a child repo will not discover project skills installed only here. Use --scope global or install in each authorized child root." ;;
      ALSO_GLOBAL_HINT) echo "To also install globally, re-run with --scope global appended." ;;
      WIRE_HEADER) echo "Next: ask your Agent to merge this trigger block into this repo's instructions" ;;
      WIRE_TARGET_HINT) echo "Target file: AGENTS.md / CLAUDE.md / .cursor/rules/ssot.mdc / .cursorrules / GEMINI.md / etc. (whichever your agent uses)" ;;
      WIRE_GENERAL_HINT) echo "This block is for development repositories. Registries, notes, research, creative work and other non-code spaces use the installed context-adapter.md instead; when unsure, the agent decides under install guide step 4 and asks you if needed." ;;
      WIRE_SEE_README) echo "Ask your agent to merge the instructions and verify setup: https://github.com/huangpufan/SSOT-CONTEXT/blob/main/INSTALL.md#4-wire-the-skills-into-the-repos-agent-instructions-file" ;;
      WIRE_SYNC_HINT) echo "To check or refresh an existing marked block in place, run --check-block <file> or --sync-block <file>." ;;
      NO_AGENT_DETECTED) echo "No installed Agent detected" ;;
      SHOWING_ALL) echo "Showing all supported targets" ;;
      NO_AGENT_SELECTED) echo "No Agent selected" ;;
      LANG_PROMPT) echo "Select template language (written into consumer repos):" ;;
      LANG_EN) echo "English" ;;
      LANG_ZH) echo "Chinese (中文)" ;;
      UNINSTALL_HEADER) echo "Will remove these directories:" ;;
      CONFIRM_UNINSTALL) echo "Confirm uninstall?" ;;
      UNINSTALLED) echo "Uninstalled" ;;
      UPGRADE_SCANNING) echo "Scanning installed locations..." ;;
      UPGRADE_NONE_FOUND) echo "No SSOT-CONTEXT installation found; use install instead" ;;
      UPGRADE_TARGETS) echo "Upgrade targets:" ;;
    esac
  fi
}

# -----------------------------------------------------------------------------
# Output helpers
# -----------------------------------------------------------------------------
banner() {
  local title="SSOT-CONTEXT Installer v${VERSION}"
  local sub="split lifecycle skill bundle"
  local title_len=${#title}
  local sub_len=${#sub}
  local inner=$title_len
  (( sub_len > inner )) && inner=$sub_len
  inner=$((inner + 4)) # padding on each side
  local line=""
  local i
  for ((i = 0; i < inner; i++)); do line+="─"; done

  local title_pad=$(((inner - title_len) / 2))
  local title_rpad=$((inner - title_len - title_pad))
  local sub_pad=$(((inner - sub_len) / 2))
  local sub_rpad=$((inner - sub_len - sub_pad))

  echo ""
  echo -e "  ${BOLD}┌${line}┐${NC}"
  printf "  ${BOLD}│%*s%s%*s│${NC}\n" "$title_pad" "" "$title" "$title_rpad" ""
  printf "  ${BOLD}│%*s%s%*s│${NC}\n" "$sub_pad" "" "$sub" "$sub_rpad" ""
  echo -e "  ${BOLD}└${line}┘${NC}"
  echo ""
}

info() { echo -e "  ${ARROW} $*"; }
ok()   { echo -e "  ${CHECK} $*"; }
warn() { echo -e "  ${YELLOW}!${NC} $*"; }
err()  { echo -e "  ${RED}✗${NC} $*" >&2; }
die()  { err "$@"; exit 1; }

require_tty() {
  local hint="$1"
  if [[ ! -t 1 || ( "$PROMPT_FD" -eq 0 && ! -t 0 ) ]]; then
    die "no tty available for interactive picker. $hint"
  fi
}

# Print the trigger-directive block agents should merge into the repo's
# agent-instructions file. Switches on $1 = lang (en|zh).
print_wire_block() {
  local lang="${1:-en}"
  local block
  block="$(read_wire_block "$lang")" || return 1
  echo ""
  echo -e "  ${BOLD}${YELLOW}━━━ $(t WIRE_HEADER) ━━━${NC}"
  echo -e "  ${DIM}$(t WIRE_TARGET_HINT)${NC}"
  echo -e "  ${DIM}$(t WIRE_GENERAL_HINT)${NC}"
  echo ""
  printf '%s\n' "$block"
  echo ""
  echo -e "  ${DIM}$(t WIRE_SEE_README)${NC}"
  echo -e "  ${DIM}$(t WIRE_SYNC_HINT)${NC}"
}

# -----------------------------------------------------------------------------
# Interactive widgets
# -----------------------------------------------------------------------------
read_key() {
  local __var="$1"
  local __count="${2:-1}"
  local __value=""
  if ! IFS= read -rsn "$__count" -u "$PROMPT_FD" __value; then
    printf -v "$__var" '%s' ""
    return 1
  fi
  printf -v "$__var" '%s' "$__value"
}

select_one() {
  local prompt="$1"
  shift
  local options=("$@")
  local count=${#options[@]}
  local cur=0
  local key

  echo -e "\n  ${BOLD}${prompt}${NC}\n"
  tput civis 2>/dev/null || true
  while true; do
    local i
    for i in "${!options[@]}"; do
      if [[ $i -eq $cur ]]; then
        echo -e "    ${CYAN}❯ ${options[$i]}${NC}"
      else
        echo -e "    ${DIM}  ${options[$i]}${NC}"
      fi
    done
    if ! read_key key 1; then
      tput cnorm 2>/dev/null || true
      die "input closed before selection was confirmed"
    fi
    if [[ "$key" == $'\x1b' ]]; then
      read_key key 2 || key=""
      case "$key" in
        '[A') ((cur > 0)) && cur=$((cur - 1)) ;;
        '[B') ((cur < count - 1)) && cur=$((cur + 1)) ;;
      esac
    elif [[ -z "$key" ]]; then
      break
    fi
    echo -en "\033[${count}A\r"
  done
  tput cnorm 2>/dev/null || true
  SELECTED_INDEX=$cur
}

select_agents() {
  # Dedicated agent picker. Preselects only DETECTED agents and starts in
  # "detected only" view. Press [t] to toggle to the full 70+ agent registry.
  #
  # Inputs (positional):
  #   $1  prompt header
  #   $2  scope ("global"|"project") — used to render the install path column
  #   $3+ agent keys (in registry order)
  # Outputs:
  #   SELECTED_AGENT_KEYS — array of chosen agent keys
  #
  # Keys: ↑/↓ move · space toggle · Enter confirm · / search · Esc clear search
  #       t toggle detected/all · a toggle visible · q clear all · PgUp/PgDn jump
  local prompt="$1" scope="$2"
  shift 2
  local agents=("$@")
  local count=${#agents[@]}
  local -a selected=() detected_mask=()
  local i key key2 key3 d
  # Build detection mask + initial selection (detected = preselected)
  for ((i = 0; i < count; i++)); do
    detected_mask+=("0"); selected+=("0")
    for d in "${DETECTED_AGENTS[@]}"; do
      if [[ "$d" == "${agents[$i]}" ]]; then
        detected_mask[i]="1"; selected[i]="1"; break
      fi
    done
  done

  # Mode: "detected" filters list to detected agents; "all" shows everything.
  # Default to detected if any detected; else all (with nothing preselected).
  local mode="detected"
  local any_detected=0
  for ((i = 0; i < count; i++)); do
    [[ "${detected_mask[$i]}" == "1" ]] && any_detected=1 && break
  done
  [[ $any_detected -eq 0 ]] && mode="all"

  # Viewport sizing
  local term_lines viewport
  term_lines="$(tput lines 2>/dev/null || echo 24)"
  viewport=$((term_lines - 10))
  (( viewport < 5 )) && viewport=5

  # Pre-format each row's right-hand path column for dim display
  local -a paths=()
  for ((i = 0; i < count; i++)); do
    local base
    base="$(agent_base_for "${agents[$i]}" "$scope")"
    if [[ -z "$base" ]]; then
      paths+=("(no ${scope} location)")
    elif [[ "$scope" == "global" && "$base" == "$HOME"* ]]; then
      paths+=("~${base#"$HOME"}")
    else
      paths+=("$base")
    fi
  done

  local cur=0 vstart=0
  local search_query=""
  local -a visible=()
  local drawn_lines=0

  rebuild_visible() {
    visible=()
    local lc_q=""
    [[ -n "$search_query" ]] && lc_q="$(printf '%s' "$search_query" | tr '[:upper:]' '[:lower:]')"
    for ((i = 0; i < count; i++)); do
      [[ "$mode" == "detected" && "${detected_mask[$i]}" != "1" ]] && continue
      if [[ -n "$lc_q" ]]; then
        local hay
        hay="$(printf '%s %s' "${agents[$i]}" "${AGENT_LABELS[${agents[$i]}]}" \
              | tr '[:upper:]' '[:lower:]')"
        [[ "$hay" != *"$lc_q"* ]] && continue
      fi
      visible+=("$i")
    done
    (( cur >= ${#visible[@]} )) && cur=$(( ${#visible[@]} - 1 ))
    (( cur < 0 )) && cur=0
    (( cur < vstart )) && vstart=$cur
    (( cur >= vstart + viewport )) && vstart=$(( cur - viewport + 1 ))
    (( vstart < 0 )) && vstart=0
    return 0
  }

  render() {
    if (( drawn_lines > 0 )); then
      printf '\033[%dA\r' "$drawn_lines"
      local _n
      for ((_n = 0; _n < drawn_lines; _n++)); do printf '\033[2K\n'; done
      printf '\033[%dA\r' "$drawn_lines"
    fi
    drawn_lines=0

    local vis_count=${#visible[@]}
    local sel_count=0
    for ((i = 0; i < count; i++)); do
      [[ "${selected[$i]}" == "1" ]] && sel_count=$((sel_count + 1))
    done
    local end=$(( vstart + viewport ))
    (( end > vis_count )) && end=$vis_count

    local row idx marker dot label path_col line_color
    for ((row = vstart; row < end; row++)); do
      idx=${visible[$row]}
      if [[ "${selected[$idx]}" == "1" ]]; then
        marker="${GREEN}◼${NC}"
      else
        marker="◻"
      fi
      if [[ "${detected_mask[$idx]}" == "1" ]]; then
        dot="${GREEN}●${NC}"
      else
        dot=" "
      fi
      label="${AGENT_LABELS[${agents[$idx]}]}"
      path_col="${paths[$idx]}"
      if [[ $row -eq $cur ]]; then
        printf "    ${CYAN}❯${NC} %b %b %-26s ${DIM}%s${NC}\n" \
          "$marker" "$dot" "$label" "$path_col"
      else
        printf "      %b %b %-26s ${DIM}%s${NC}\n" \
          "$marker" "$dot" "$label" "$path_col"
      fi
      drawn_lines=$((drawn_lines + 1))
    done

    if [[ $vis_count -eq 0 ]]; then
      echo -e "      ${DIM}(no agents match — press / to search, t to show all)${NC}"
      drawn_lines=$((drawn_lines + 1))
    fi

    local mode_label
    if [[ "$mode" == "detected" ]]; then
      mode_label="detected only"
    else
      mode_label="all ${count}"
    fi
    local status_q=""
    [[ -n "$search_query" ]] && status_q=" · filter:'${search_query}'"
    echo -e "  ${DIM}── ${sel_count} selected · ${mode_label} (${vis_count})${status_q} ──${NC}"
    drawn_lines=$((drawn_lines + 1))
  }

  prompt_search() {
    printf '\033[1A\r\033[2K  /'
    local query=""
    IFS= read -r -u "$PROMPT_FD" query || query=""
    search_query="$query"
    cur=0; vstart=0
    rebuild_visible
  }

  echo -e "\n  ${BOLD}${prompt}${NC}"
  echo -e "  ${DIM}space=toggle  enter=confirm  t=detected/all  /=search  a=toggle visible  q=clear${NC}\n"
  tput civis 2>/dev/null || true
  rebuild_visible

  while true; do
    render
    if ! read_key key 1; then
      tput cnorm 2>/dev/null || true
      die "input closed before selection was confirmed"
    fi
    if [[ "$key" == $'\x1b' ]]; then
      IFS= read -rsn 1 -u "$PROMPT_FD" -t 0.1 key2 || key2=""
      if [[ -z "$key2" ]]; then
        search_query=""
        rebuild_visible
        continue
      fi
      if [[ "$key2" == "[" ]]; then
        IFS= read -rsn 1 -u "$PROMPT_FD" key3 || key3=""
        if [[ ${#visible[@]} -gt 0 ]]; then
          case "$key3" in
            'A') (( cur > 0 )) && cur=$((cur - 1)) ;;
            'B') (( cur < ${#visible[@]} - 1 )) && cur=$((cur + 1)) ;;
            '5') IFS= read -rsn 1 -u "$PROMPT_FD" key3 || true
                 cur=$((cur - viewport))
                 (( cur < 0 )) && cur=0 ;;
            '6') IFS= read -rsn 1 -u "$PROMPT_FD" key3 || true
                 cur=$((cur + viewport))
                 (( cur >= ${#visible[@]} )) && cur=$(( ${#visible[@]} - 1 )) ;;
            'H') cur=0 ;;
            'F') cur=$(( ${#visible[@]} - 1 )) ;;
          esac
          (( cur < vstart )) && vstart=$cur
          (( cur >= vstart + viewport )) && vstart=$(( cur - viewport + 1 ))
        else
          case "$key3" in
            '5'|'6') IFS= read -rsn 1 -u "$PROMPT_FD" key3 || true ;;
          esac
          cur=0
          vstart=0
        fi
      fi
    elif [[ "$key" == " " ]]; then
      [[ ${#visible[@]} -gt 0 ]] || continue
      local idx="${visible[$cur]}"
      if [[ "${selected[$idx]}" == "1" ]]; then
        selected[idx]="0"
      else
        selected[idx]="1"
      fi
    elif [[ "$key" == "t" || "$key" == "T" ]]; then
      if [[ "$mode" == "detected" ]]; then mode="all"; else mode="detected"; fi
      cur=0; vstart=0
      rebuild_visible
    elif [[ "$key" == "/" ]]; then
      tput cnorm 2>/dev/null || true
      prompt_search
      tput civis 2>/dev/null || true
    elif [[ "$key" == "a" ]]; then
      local end=$(( vstart + viewport ))
      (( end > ${#visible[@]} )) && end=${#visible[@]}
      local row idx any_unsel=0
      for ((row = vstart; row < end; row++)); do
        idx=${visible[$row]}
        [[ "${selected[$idx]}" != "1" ]] && any_unsel=1 && break
      done
      local target="1"
      [[ $any_unsel -eq 0 ]] && target="0"
      for ((row = vstart; row < end; row++)); do
        idx=${visible[$row]}
        selected[idx]="$target"
      done
    elif [[ "$key" == "q" ]]; then
      for ((i = 0; i < count; i++)); do selected[i]="0"; done
    elif [[ -z "$key" ]]; then
      break
    fi
  done
  tput cnorm 2>/dev/null || true

  SELECTED_AGENT_KEYS=()
  for ((i = 0; i < count; i++)); do
    if [[ "${selected[$i]}" == "1" ]]; then
      SELECTED_AGENT_KEYS+=("${agents[$i]}")
    fi
  done
  return 0
}

# -----------------------------------------------------------------------------
# Agent registry — data-driven, aligned with vercel-labs/skills (skills.sh)
# -----------------------------------------------------------------------------
# AGENT_REGISTRY_RAW is a tab-separated table; one agent per line.
# Columns: KEY<TAB>LABEL<TAB>PROJECT_DIR<TAB>GLOBAL_SPEC<TAB>DETECT_EXPR
#
# Path placeholders (resolved by resolve_path_spec):
#   $HOME                       - user home
#   $XDG                        - ${XDG_CONFIG_HOME:-$HOME/.config}
#   $ENV:VARNAME                - value of env var VARNAME (empty if unset)
#   GLOBAL_SPEC may use ';alt:<path>' chains; the first alternative that
#   resolves to a non-empty path wins. Use 'none' for agents that have no
#   global install location (project-only).
#
# Detection expressions (DETECT_EXPR, semicolon-separated, OR-combined):
#   dir:<path>    directory exists
#   cmd:<name>    command available on PATH
#   env:<VAR>     env var is non-empty
#   file:<path>   file exists
#
# DO NOT REINDENT THE BLOCK BELOW — entries are split on real TAB characters.
declare -A AGENT_LABELS
declare -A AGENT_GLOBAL_BASES
declare -A AGENT_PROJECT_BASES
declare -A AGENT_DETECT
ALL_AGENTS=()

# Legacy / shorthand aliases. Users who typed --agent claude pre-2.20 still work.
declare -A AGENT_ALIASES=(
  [claude]=claude-code
  [codeium]=windsurf
  [copilot]=github-copilot
  [gemini]=gemini-cli
  [aider]=aider-desk
  [tabnine]=tabnine-cli
  [iflow]=iflow-cli
  [kimi]=kimi-code-cli
  [kiro]=kiro-cli
  [autohand]=autohand-code
  [hermes]=hermes-agent
  [codearts]=codearts-agent
  [antigravity-c]=antigravity-cli
  [agy]=antigravity-app
)

# REGISTRY-START — tabs only between fields; do not reformat
# shellcheck disable=SC2016  # $HOME/$XDG/$ENV are placeholders resolved at runtime
AGENT_REGISTRY_RAW='aider-desk	AiderDesk	.aider-desk/skills	$HOME/.aider-desk/skills	dir:$HOME/.aider-desk
amp	Amp	.agents/skills	$XDG/agents/skills	dir:$XDG/amp
antigravity	Antigravity IDE	.agents/skills	$HOME/.gemini/antigravity/skills	dir:$HOME/.gemini/antigravity
antigravity-app	Antigravity App	.agents/skills	$HOME/.gemini/config/skills	dir:$HOME/.gemini/config;cmd:agy
antigravity-cli	Antigravity CLI	.agents/skills	$HOME/.gemini/antigravity-cli/skills	dir:$HOME/.gemini/antigravity-cli
astrbot	AstrBot	data/skills	$HOME/.astrbot/data/skills	dir:$HOME/.astrbot;dir:./data/skills
autohand-code	Autohand Code CLI	.autohand/skills	$ENV:AUTOHAND_HOME/skills;alt:$HOME/.autohand/skills	env:AUTOHAND_HOME;dir:$HOME/.autohand
augment	Augment	.augment/skills	$HOME/.augment/skills	dir:$HOME/.augment
bob	IBM Bob	.bob/skills	$HOME/.bob/skills	dir:$HOME/.bob
claude-code	Claude Code	.claude/skills	$ENV:CLAUDE_CONFIG_DIR/skills;alt:$HOME/.claude/skills	dir:$HOME/.claude;cmd:claude;env:CLAUDE_CONFIG_DIR
cline	Cline	.agents/skills	$HOME/.agents/skills	dir:$HOME/.cline
codearts-agent	CodeArts Agent	.codeartsdoer/skills	$HOME/.codeartsdoer/skills	dir:$HOME/.codeartsdoer
codebuddy	CodeBuddy	.codebuddy/skills	$HOME/.codebuddy/skills	dir:$HOME/.codebuddy;dir:./.codebuddy
codemaker	Codemaker	.codemaker/skills	$HOME/.codemaker/skills	dir:$HOME/.codemaker
codestudio	Code Studio	.codestudio/skills	$HOME/.codestudio/skills	dir:$HOME/.codestudio
codex	Codex	.agents/skills	$ENV:CODEX_HOME/skills;alt:$HOME/.codex/skills	dir:$HOME/.codex;cmd:codex;env:CODEX_HOME
command-code	Command Code	.commandcode/skills	$HOME/.commandcode/skills	dir:$HOME/.commandcode
continue	Continue	.continue/skills	$HOME/.continue/skills	dir:$HOME/.continue;dir:./.continue
cortex	Cortex Code	.cortex/skills	$HOME/.snowflake/cortex/skills	dir:$HOME/.snowflake/cortex
crush	Crush	.crush/skills	$HOME/.config/crush/skills	dir:$HOME/.config/crush
cursor	Cursor	.agents/skills	$HOME/.cursor/skills	dir:$HOME/.cursor;cmd:cursor
deepagents	Deep Agents	.agents/skills	$HOME/.deepagents/agent/skills	dir:$HOME/.deepagents
devin	Devin for Terminal	.devin/skills	$XDG/devin/skills	dir:$XDG/devin
dexto	Dexto	.agents/skills	$HOME/.agents/skills	dir:$HOME/.dexto
droid	Droid	.factory/skills	$HOME/.factory/skills	dir:$HOME/.factory
dsh	DeepSeek Harness (dsh)	.dsh/skills	$ENV:DSH_HOME/skills;alt:$HOME/.dsh/skills	env:DSH_HOME;dir:$HOME/.dsh;cmd:dsh
firebender	Firebender	.agents/skills	$HOME/.firebender/skills	dir:$HOME/.firebender
forgecode	ForgeCode	.forge/skills	$HOME/.forge/skills	dir:$HOME/.forge
gemini-cli	Gemini CLI	.agents/skills	$HOME/.gemini/skills	dir:$HOME/.gemini/skills;cmd:gemini;file:$HOME/.gemini/settings.json
github-copilot	GitHub Copilot	.agents/skills	$HOME/.copilot/skills	dir:$HOME/.copilot
goose	Goose	.goose/skills	$XDG/goose/skills	dir:$XDG/goose
hermes-agent	Hermes Agent	.hermes/skills	$ENV:HERMES_HOME/skills;alt:$HOME/.hermes/skills	env:HERMES_HOME;dir:$HOME/.hermes
iflow-cli	iFlow CLI	.iflow/skills	$HOME/.iflow/skills	dir:$HOME/.iflow
inference-sh	inference.sh	.inferencesh/skills	$HOME/.inferencesh/skills	dir:$HOME/.inferencesh
jazz	Jazz	.jazz/skills	$HOME/.jazz/skills	dir:$HOME/.jazz;dir:./.jazz
junie	Junie	.junie/skills	$HOME/.junie/skills	dir:$HOME/.junie
kilo	Kilo Code	.kilocode/skills	$HOME/.kilocode/skills	dir:$HOME/.kilocode
kimi-code-cli	Kimi Code CLI	.agents/skills	$HOME/.agents/skills	dir:$HOME/.kimi-code;dir:$HOME/.kimi
kiro-cli	Kiro CLI	.kiro/skills	$HOME/.kiro/skills	dir:$HOME/.kiro
kode	Kode	.kode/skills	$HOME/.kode/skills	dir:$HOME/.kode
lingma	Lingma	.lingma/skills	$HOME/.lingma/skills	dir:$HOME/.lingma
loaf	Loaf	.agents/skills	$HOME/.agents/skills	dir:$HOME/.loaf
mcpjam	MCPJam	.mcpjam/skills	$HOME/.mcpjam/skills	dir:$HOME/.mcpjam
mistral-vibe	Mistral Vibe	.vibe/skills	$ENV:VIBE_HOME/skills;alt:$HOME/.vibe/skills	env:VIBE_HOME;dir:$HOME/.vibe
moxby	Moxby	.moxby/skills	$HOME/.moxby/skills	dir:$HOME/.moxby
mux	Mux	.mux/skills	$HOME/.mux/skills	dir:$HOME/.mux
neovate	Neovate	.neovate/skills	$HOME/.neovate/skills	dir:$HOME/.neovate
opencode	OpenCode	.agents/skills	$XDG/opencode/skills	dir:$XDG/opencode
openclaw	OpenClaw	.openclaw/skills	$HOME/.openclaw/skills;alt:$HOME/.clawdbot/skills;alt:$HOME/.moltbot/skills	dir:$HOME/.openclaw;dir:$HOME/.clawdbot;dir:$HOME/.moltbot
openhands	OpenHands	.openhands/skills	$HOME/.openhands/skills	dir:$HOME/.openhands
ona	Ona	.ona/skills	$HOME/.ona/skills	dir:$HOME/.ona
pi	Pi	.pi/skills	$HOME/.pi/agent/skills	dir:$HOME/.pi/agent
pochi	Pochi	.pochi/skills	$HOME/.pochi/skills	dir:$HOME/.pochi
promptscript	PromptScript	.agents/skills	none	dir:./.promptscript;file:./promptscript.yaml
qoder	Qoder	.qoder/skills	$HOME/.qoder/skills	dir:$HOME/.qoder
qoder-cn	Qoder CN	.qoder/skills	$HOME/.qoder-cn/skills	dir:$HOME/.qoder-cn
qwen-code	Qwen Code	.qwen/skills	$HOME/.qwen/skills	dir:$HOME/.qwen
reasonix	Reasonix	.reasonix/skills	$HOME/.reasonix/skills	dir:$HOME/.reasonix
replit	Replit	.agents/skills	$XDG/agents/skills	dir:./.replit
roo	Roo Code	.roo/skills	$HOME/.roo/skills	dir:$HOME/.roo
rovodev	Rovo Dev	.rovodev/skills	$HOME/.rovodev/skills	dir:$HOME/.rovodev
tabnine-cli	Tabnine CLI	.tabnine/agent/skills	$HOME/.tabnine/agent/skills	dir:$HOME/.tabnine
terramind	Terramind	.terramind/skills	$HOME/.terramind/skills	dir:$HOME/.terramind
tinycloud	Tinycloud	.tinycloud/skills	$HOME/.tinycloud/skills	dir:$HOME/.tinycloud
trae	Trae	.trae/skills	$HOME/.trae/skills	dir:$HOME/.trae
trae-cn	Trae CN	.trae/skills	$HOME/.trae-cn/skills	dir:$HOME/.trae-cn
warp	Warp	.agents/skills	$HOME/.agents/skills	dir:$HOME/.warp
windsurf	Windsurf	.windsurf/skills	$HOME/.codeium/windsurf/skills	dir:$HOME/.codeium;cmd:windsurf
zed	Zed	.agents/skills	$XDG/zed/skills	dir:$XDG/zed;dir:$ENV:APPDATA/Zed;dir:$ENV:FLATPAK_XDG_CONFIG_HOME/zed
zencoder	Zencoder	.zencoder/skills	$HOME/.zencoder/skills	dir:$HOME/.zencoder
zenflow	Zenflow	.zencoder/skills	$HOME/.zencoder/skills	dir:$HOME/.zencoder
adal	AdaL	.adal/skills	$HOME/.adal/skills	dir:$HOME/.adal'
# REGISTRY-END

# Resolve $HOME / $XDG / $ENV:VARNAME placeholders in a single path string.
# Returns empty string if the chosen alternative cannot resolve (env unset).
expand_path_one() {
  local spec="$1"
  local xdg="${XDG_CONFIG_HOME:-$HOME/.config}"
  # $ENV:VARNAME — entire $ENV:NAME token is replaced by value, or "" if unset
  while [[ "$spec" =~ \$ENV:([A-Z_][A-Z0-9_]*) ]]; do
    local v="${BASH_REMATCH[1]}"
    local val="${!v:-}"
    [[ -z "$val" ]] && { echo ""; return; }
    spec="${spec//\$ENV:${v}/${val}}"
  done
  spec="${spec//\$XDG/${xdg}}"
  spec="${spec//\$HOME/${HOME}}"
  echo "$spec"
}

# Resolve a GLOBAL_SPEC of the form "$HOME/...[;alt:$ENV:.../...[;alt:...]]"
# Tries each alternative left-to-right; returns the first non-empty resolution.
# Returns empty string for the literal spec "none".
resolve_path_spec() {
  local spec="$1"
  [[ "$spec" == "none" ]] && { echo ""; return; }
  local IFS=';'
  local -a parts
  read -ra parts <<< "$spec"
  IFS=$' \t\n'
  local p first stripped resolved
  first=1
  for p in "${parts[@]}"; do
    if [[ $first -eq 1 ]]; then
      stripped="$p"
      first=0
    else
      stripped="${p#alt:}"
    fi
    resolved="$(expand_path_one "$stripped")"
    if [[ -n "$resolved" ]]; then
      echo "$resolved"
      return
    fi
  done
  echo ""
}

# Evaluate a DETECT_EXPR; returns 0 if any alternative matches.
detect_one_agent() {
  local expr="$1"
  [[ -z "$expr" ]] && return 1
  local IFS=';'
  local -a parts
  read -ra parts <<< "$expr"
  IFS=$' \t\n'
  local p kind value
  for p in "${parts[@]}"; do
    kind="${p%%:*}"
    value="${p#*:}"
    value="$(expand_path_one "$value")"
    case "$kind" in
      dir)  [[ -n "$value" && -d "$value" ]] && return 0 ;;
      cmd)  command -v "$value" >/dev/null 2>&1 && return 0 ;;
      env)  [[ -n "${!value:-}" ]] && return 0 ;;
      file) [[ -n "$value" && -f "$value" ]] && return 0 ;;
    esac
  done
  return 1
}

# Populate AGENT_LABELS / AGENT_PROJECT_BASES / AGENT_GLOBAL_BASES / AGENT_DETECT
# / ALL_AGENTS from AGENT_REGISTRY_RAW. Called once during main().
parse_agent_registry() {
  local line key label proj glob_spec detect_expr glob_resolved
  while IFS=$'\t' read -r key label proj glob_spec detect_expr; do
    [[ -z "$key" || "$key" == \#* ]] && continue
    glob_resolved="$(resolve_path_spec "$glob_spec")"
    AGENT_LABELS[$key]="$label"
    AGENT_PROJECT_BASES[$key]="$proj"
    AGENT_GLOBAL_BASES[$key]="$glob_resolved"  # may be "" for promptscript or unresolved env
    AGENT_DETECT[$key]="$detect_expr"
    ALL_AGENTS+=("$key")
  done <<< "$AGENT_REGISTRY_RAW"
}

# Sanity check after parsing — fail fast if the embedded table is malformed.
validate_registry() {
  local key missing=0
  [[ ${#ALL_AGENTS[@]} -lt 4 ]] && die "agent registry parsed too few entries (${#ALL_AGENTS[@]})"
  for key in "${ALL_AGENTS[@]}"; do
    [[ -z "${AGENT_LABELS[$key]:-}" ]] && { err "registry: missing label for $key"; missing=1; }
    [[ -z "${AGENT_PROJECT_BASES[$key]:-}" ]] && { err "registry: missing project_dir for $key"; missing=1; }
    # global may legitimately be "" (promptscript: none) — do not enforce
  done
  [[ $missing -eq 0 ]] || die "agent registry validation failed"
}

# Translate a user-provided agent token through AGENT_ALIASES.
# Unknown tokens are returned unchanged (caller validates with is_known_agent).
resolve_agent_key() {
  local input="$1"
  if [[ -n "${AGENT_ALIASES[$input]+x}" ]]; then
    echo "${AGENT_ALIASES[$input]}"
  else
    echo "$input"
  fi
}

detect_agents() {
  DETECTED_AGENTS=()
  local key
  for key in "${ALL_AGENTS[@]}"; do
    if detect_one_agent "${AGENT_DETECT[$key]}"; then
      DETECTED_AGENTS+=("$key")
    fi
  done
}

# Quickstart helper: pick a single canonical agent key.
# Priority: active session env vars → persistent config env vars → one detected agent;
# ambiguous detection fails.
autodetect_agent() {
  # (i) skip — caller already merged $SSOT_AGENT into ARG_AGENT earlier.
  # (ii) active session signature env detection (canonical keys, not aliases)
  if [[ -n "${CLAUDECODE:-}" ]]; then echo "claude-code"; return; fi
  local v
  for v in $(compgen -e | grep -E '^CLAUDE_CODE_' || true); do
    [[ -n "${!v:-}" ]] && { echo "claude-code"; return; }
  done
  if [[ -n "${CURSOR_TRACE_ID:-}" || "${TERM_PROGRAM:-}" == "cursor" ]]; then echo "cursor"; return; fi
  for v in $(compgen -e | grep -E '^WINDSURF_' || true); do
    [[ -n "${!v:-}" ]] && { echo "windsurf"; return; }
  done
  for v in $(compgen -e | grep -E '^GEMINI_CLI_' || true); do
    [[ -n "${!v:-}" ]] && { echo "gemini-cli"; return; }
  done
  for v in $(compgen -e | grep -E '^GITHUB_COPILOT_' || true); do
    [[ -n "${!v:-}" ]] && { echo "github-copilot"; return; }
  done
  for v in $(compgen -e | grep -E '^AIDER_' || true); do
    [[ -n "${!v:-}" ]] && { echo "aider-desk"; return; }
  done
  for v in $(compgen -e | grep -E '^CODEX_' || true); do
    [[ "$v" == "CODEX_HOME" ]] && continue
    [[ -n "${!v:-}" ]] && { echo "codex"; return; }
  done
  if [[ -n "${ANTIGRAVITY_AGENT:-}" || -n "${ANTIGRAVITY_CONVERSATION_ID:-}" ]]; then
    echo "antigravity-app"; return
  fi
  # (ii-b) persistent config-directory env vars (lower precedence than active sessions)
  local -a env_agents=()
  [[ -n "${CLAUDE_CONFIG_DIR:-}" ]] && env_agents+=("claude-code")
  [[ -n "${CODEX_HOME:-}" ]] && env_agents+=("codex")
  [[ -n "${DSH_HOME:-}" ]] && env_agents+=("dsh")
  if [[ ${#env_agents[@]} -eq 1 ]]; then
    echo "${env_agents[0]}"
    return
  fi
  if [[ ${#env_agents[@]} -gt 1 ]]; then
    err "multiple agents configured via environment (${env_agents[*]}): re-run with --agent <key>; see --list-agents"
    return 1
  fi
  # (iii) fs-based fallback via existing detect_agents
  if [[ ${#DETECTED_AGENTS[@]} -eq 1 ]]; then
    echo "${DETECTED_AGENTS[0]}"
    return
  fi
  if [[ ${#DETECTED_AGENTS[@]} -gt 1 ]]; then
    err "multiple agents detected (${DETECTED_AGENTS[*]}): re-run with --agent <key>; see --list-agents"
    return 1
  fi
  # (iv) empty → caller decides to die
  echo ""
}

agent_base_for() {
  # echo the base path for agent+scope; may be "" for project-only agents at global scope
  local agent="$1" scope="$2"
  if [[ "$scope" == "global" ]]; then
    echo "${AGENT_GLOBAL_BASES[$agent]}"
  else
    echo "${AGENT_PROJECT_BASES[$agent]}"
  fi
}

is_known_agent() {
  local candidate
  candidate="$(resolve_agent_key "$1")"
  local a
  for a in "${ALL_AGENTS[@]}"; do
    [[ "$a" == "$candidate" ]] && return 0
  done
  return 1
}

# Canonicalize a target directory path (resolving symlinks on existing prefixes)
# so symlinked or differently spelled paths to the same physical directory deduplicate.
canonicalize_target_path() {
  local p="$1" cur tail="" real_cur
  [[ "$p" == /* ]] || p="$PWD/$p"
  while [[ "$p" != "/" && "$p" == */ ]]; do
    p="${p%/}"
  done
  cur="$p"
  while [[ ! -d "$cur" && "$cur" != "/" && "$cur" != "." ]]; do
    tail="/$(basename "$cur")${tail}"
    cur="$(dirname "$cur")"
  done
  if [[ -d "$cur" ]]; then
    real_cur="$(cd "$cur" 2>/dev/null && pwd -P)" || real_cur="$cur"
    if [[ "$real_cur" == "/" ]]; then
      printf '/%s\n' "${tail#/}"
    else
      printf '%s%s\n' "$real_cur" "$tail"
    fi
  else
    printf '%s\n' "$p"
  fi
}

# Remove duplicate (canonical resolved base) entries from RESOLVED_AGENTS, warning when
# multiple agents share the same physical install path (e.g. cline/dexto/loaf
# all writing to ~/.agents/skills, or symlinked skill roots). Keeps the first occurrence.
dedup_targets() {
  local scope="$1"
  local -A seen=()
  local -a unique=()
  local agent base canon
  for agent in "${RESOLVED_AGENTS[@]}"; do
    base="$(agent_base_for "$agent" "$scope")"
    if [[ -z "$base" ]]; then
      warn "${AGENT_LABELS[$agent]} has no ${scope} install location — skipped"
      continue
    fi
    canon="$(canonicalize_target_path "$base")"
    if [[ -z "${seen[$canon]+x}" ]]; then
      seen[$canon]="$agent"
      unique+=("$agent")
    else
      warn "skipping ${AGENT_LABELS[$agent]} — same target as ${AGENT_LABELS[${seen[$canon]}]} (${base})"
    fi
  done
  RESOLVED_AGENTS=("${unique[@]}")
}

# Print agent keys and resolved project/global paths; used by --list-agents.
# Assumes parse_agent_registry has already been called by main().
print_agent_list() {
  detect_agents
  printf "  %-20s %-26s %-7s %-28s %s\n" "KEY" "NAME" "DETECT" "PROJECT PATH" "GLOBAL PATH"
  printf "  %-20s %-26s %-7s %-28s %s\n" "----" "----" "------" "------------" "-----------"
  local key detected
  for key in "${ALL_AGENTS[@]}"; do
    detected=" "
    local d
    for d in "${DETECTED_AGENTS[@]}"; do
      [[ "$d" == "$key" ]] && detected="${GREEN}✓${NC}" && break
    done
    local g="${AGENT_GLOBAL_BASES[$key]}"
    [[ -z "$g" ]] && g="${DIM}(project-only)${NC}"
    # shellcheck disable=SC2059
    printf "  %-20s %-26s   %b    %-28s %b\n" "$key" "${AGENT_LABELS[$key]}" "$detected" "${AGENT_PROJECT_BASES[$key]}" "$g"
  done
  echo ""
  echo "  Total: ${#ALL_AGENTS[@]} agents (${#DETECTED_AGENTS[@]} detected on this system)"
}

# -----------------------------------------------------------------------------
# Source acquisition
# -----------------------------------------------------------------------------
clone_source() {
  # GNU timeout is optional: macOS ships neither timeout nor gtimeout.
  local -a limiter=()
  if command -v timeout >/dev/null 2>&1; then
    limiter=(timeout 15)
  elif command -v gtimeout >/dev/null 2>&1; then
    limiter=(gtimeout 15)
  fi
  GIT_TERMINAL_PROMPT=0 "${limiter[@]}" git -c http.lowSpeedLimit=1 -c http.lowSpeedTime=15 \
    clone --depth 1 --branch "$REPO_REF" "$1" "$SOURCE_DIR"
}

ensure_source() {
  # An explicit --ref must be fetched; a local checkout would silently install
  # whatever happens to be checked out instead.
  if [[ -n "$ARG_REF" && -n "${SOURCE_DIR:-}" ]]; then
    die "--ref cannot be combined with SOURCE_DIR; check out the ref in SOURCE_DIR instead"
  fi
  if [[ -n "${SOURCE_DIR:-}" ]]; then
    [[ -d "$SOURCE_DIR" ]] || die "SOURCE_DIR does not exist: $SOURCE_DIR"
    [[ -f "$SOURCE_DIR/skills/$PRIMARY_SKILL/SKILL.md" ]] ||
      die "invalid SOURCE_DIR (missing skills/$PRIMARY_SKILL/SKILL.md): $SOURCE_DIR"
    return 0
  fi

  local script_dir=""
  if [[ -n "$SCRIPT_FILE" && -f "$SCRIPT_FILE" ]]; then
    script_dir="$(cd "$(dirname "$SCRIPT_FILE")" && pwd)"
  fi
  if [[ -z "$ARG_REF" && -n "$script_dir" && -f "$script_dir/skills/$PRIMARY_SKILL/SKILL.md" ]]; then
    SOURCE_DIR="$script_dir"
    # refresh VERSION from local source if available
    if [[ -f "$SOURCE_DIR/VERSION" ]]; then
      VERSION="$(tr -d '[:space:]' < "$SOURCE_DIR/VERSION")"
      [[ -z "$VERSION" ]] && VERSION="unknown"
    fi
    return 0
  fi

  info "$(t FETCHING)"
  SOURCE_DIR="$(mktemp -d)"
  FETCHED_SOURCE_DIR="$SOURCE_DIR"

  local -a mirrors=()
  if [[ -n "${REPO_OVERRIDE:-}" ]]; then
    mirrors=("$REPO_OVERRIDE")
  else
    mirrors=("https://github.com/huangpufan/SSOT-CONTEXT.git")
    if [[ "$ARG_ALLOW_MIRROR" -eq 1 ]]; then
      mirrors+=("https://gh-proxy.com/https://github.com/huangpufan/SSOT-CONTEXT.git")
    fi
  fi

  local url ok_clone=0 first=1 last_tried=""
  for url in "${mirrors[@]}"; do
    if [[ $first -eq 0 ]]; then
      warn "primary clone failed, retrying via $url" >&2
    fi
    first=0
    last_tried="$url"
    if clone_source "$url" >/dev/null 2>&1; then
      ok_clone=1
      break
    fi
    # clone leaves a partial dir on failure
    rm -rf "$SOURCE_DIR"
    SOURCE_DIR="$(mktemp -d)"
    FETCHED_SOURCE_DIR="$SOURCE_DIR"
  done

  if [[ $ok_clone -eq 0 && -z "${REPO_OVERRIDE:-}" ]]; then
    # tar.gz fallbacks
    local -a tars=("https://github.com/huangpufan/SSOT-CONTEXT/archive/${REPO_REF}.tar.gz")
    if [[ "$ARG_ALLOW_MIRROR" -eq 1 ]]; then
      tars+=("https://gh-proxy.com/https://github.com/huangpufan/SSOT-CONTEXT/archive/${REPO_REF}.tar.gz")
    fi
    local tar_url
    for tar_url in "${tars[@]}"; do
      warn "git clone failed for all mirrors, retrying via $tar_url" >&2
      last_tried="$tar_url"
      rm -rf "$SOURCE_DIR"
      SOURCE_DIR="$(mktemp -d)"
      FETCHED_SOURCE_DIR="$SOURCE_DIR"
      if curl -fsSL --max-time 30 "$tar_url" | tar -xz -C "$SOURCE_DIR" --strip-components=1 2>/dev/null; then
        ok_clone=1
        break
      fi
    done
  fi

  if [[ $ok_clone -ne 1 ]]; then
    if [[ "$ARG_ALLOW_MIRROR" -eq 0 && -z "${REPO_OVERRIDE:-}" ]]; then
      die "failed to fetch ref '$REPO_REF' from GitHub (last tried: $last_tried). Pass --allow-mirror (or SSOT_ALLOW_MIRROR=1) to opt in to the third-party gh-proxy.com mirror, or set SOURCE_DIR to a local checkout."
    fi
    die "failed to fetch ref '$REPO_REF' from all mirrors (last tried: $last_tried)"
  fi

  if [[ -f "$SOURCE_DIR/VERSION" ]]; then
    VERSION="$(tr -d '[:space:]' < "$SOURCE_DIR/VERSION")"
    [[ -z "$VERSION" ]] && VERSION="unknown"
  fi
  ok "$(t FETCHED)"
}

validate_bundle_source() {
  local skill source companion
  for skill in "${BUNDLE_SKILLS[@]}"; do
    source="$SOURCE_DIR/skills/$skill"
    [[ -f "$source/SKILL.md" ]] || die "missing bundled skill: $source"
    [[ -f "$source/agents/openai.yaml" ]] || die "missing Agent metadata: $source/agents/openai.yaml"
  done
  for companion in "${BUNDLE_ROOT_FILES[@]}"; do
    [[ -f "$SOURCE_DIR/skills/$companion" ]] || continue
    head -n 1 "$SOURCE_DIR/skills/$companion" | grep -qF "$BUNDLE_COMPANION_MARKER" ||
      die "bundle companion lacks ownership marker: $SOURCE_DIR/skills/$companion"
  done
}

bundle_companion_is_owned() {
  local path="$1"
  [[ -f "$path" ]] && head -n 1 "$path" | grep -qF "$BUNDLE_COMPANION_MARKER"
}

bundle_companion_is_legacy_owned() {
  local base="$1" path="$2" skill
  [[ "$(basename "$path")" == "SKILL_STYLE.md" ]] || return 1
  [[ -f "$path" ]] || return 1
  [[ "$(head -n 1 "$path")" == "# SKILL.md Style — the grill-me distillation" ]] || return 1
  grep -qF 'This file is the acceptance standard for the *prose body* of every `SKILL.md`' "$path" || return 1
  grep -qF 'in this bundle.' "$path" || return 1
  for skill in "${BUNDLE_SKILLS[@]}"; do
    [[ -f "$base/$skill/SKILL.md" ]] || return 1
  done
}

guard_bundle_root_files() {
  local base="$1" companion target
  for companion in "${BUNDLE_ROOT_FILES[@]}"; do
    [[ -f "$SOURCE_DIR/skills/$companion" ]] || continue
    target="$base/$companion"
    if [[ -e "$target" || -L "$target" ]] && ! bundle_companion_is_owned "$target"; then
      if bundle_companion_is_legacy_owned "$base" "$target"; then
        warn "migrating legacy bundle companion ownership: $target"
      else
        die "refusing to overwrite unowned bundle companion: $target"
      fi
    fi
  done
}

# Resolve template language source directory. Echoes selected dir, or empty if
# falling back to flat layout. Exits non-zero on error.
resolve_template_lang_dir() {
  local lang="$1"
  local templates_root="$SOURCE_DIR/skills/ssot-bootstrap/assets/templates"
  local lang_dir="$templates_root/$lang"

  if [[ -d "$templates_root/en" || -d "$templates_root/zh" ]]; then
    [[ -d "$lang_dir" ]] || die "template language directory missing: $lang_dir"
    # ensure non-empty
    if ! find "$lang_dir" -mindepth 1 -maxdepth 1 -print -quit | grep -q .; then
      die "template language directory is empty: $lang_dir"
    fi
    echo "$lang_dir"
    return
  fi

  # Fallback: flat layout (backwards compatible)
  if compgen -G "$templates_root/*.md" >/dev/null; then
    echo ""
    return
  fi
  die "no templates found under $templates_root"
}

# Validate and extract the managed instruction block from a single template file.
read_wire_block_from_file() {
  local template="$1" block skill
  [[ -f "$template" ]] || { err "missing SSOT instruction template: $template"; return 1; }
  block="$(awk '
    { sub(/\r$/, "") }
    $0 ~ /^<!-- SSOT-(CONTEXT|SKILL):BEGIN -->$/ { starts++; active = 1; closing = $0; sub(/:BEGIN/, ":END", closing) }
    active { block = block $0 ORS }
    $0 ~ /^<!-- SSOT-(CONTEXT|SKILL):END -->$/ { ends++; if ($0 != closing) mismatch = 1; active = 0 }
    END {
      if (starts != 1 || ends != 1 || active || mismatch) exit 1
      printf "%s", block
    }
  ' "$template")" || { err "invalid SSOT instruction block: $template"; return 1; }
  for skill in "${BUNDLE_SKILLS[@]}"; do
    [[ " ${SHIM_SKILLS[*]} " == *" $skill "* ]] && continue # Compatibility names are not lifecycle routes.
    [[ "$block" == *"\$$skill"* ]] || { err "missing $skill route in SSOT instruction block: $template"; return 1; }
  done
  printf '%s\n' "$block"
}

# The marked template section is shared by installation and bootstrap.
# Validate before installing so a broken source cannot silently omit wiring.
read_wire_block() {
  local lang="$1" template_name="${2:-adapter-thin.md}" template_dir template
  template_dir="$(resolve_template_lang_dir "$lang")" || return 1
  template="${template_dir:-$SOURCE_DIR/skills/ssot-bootstrap/assets/templates}/$template_name"
  read_wire_block_from_file "$template"
}

# Resolve symlinks on an instruction file so syncing updates the canonical target
# without replacing a symlink (e.g. CLAUDE.md -> AGENTS.md) with a regular copy.
resolve_block_target() {
  local path="$1" hops=0 dir link
  [[ -e "$path" ]] || die "instruction file not found: $path"
  while [[ -L "$path" ]]; do
    hops=$((hops + 1))
    (( hops <= 20 )) || die "symlink loop while resolving instruction file: $1"
    link="$(readlink "$path")" || die "could not read symlink: $path"
    if [[ "$link" == /* ]]; then
      path="$link"
    else
      dir="$(cd "$(dirname "$path")" && pwd -P)" || die "could not resolve parent of $path"
      path="$dir/$link"
    fi
  done
  [[ -f "$path" ]] || die "instruction target is not a regular file: $1"
  dir="$(cd "$(dirname "$path")" && pwd -P)" || die "could not resolve directory for $path"
  printf '%s/%s\n' "$dir" "$(basename "$path")"
}

# Extract the single ordered managed block (BEGIN through END) from an instruction file.
extract_file_block() {
  local file="$1"
  awk '
    { sub(/\r$/, ""); if ($0 ~ /SSOT-(CONTEXT|SKILL):/) markers++ }
    $0 ~ /^<!-- SSOT-(CONTEXT|SKILL):BEGIN -->$/ {
      starts++
      if (starts == 1) {
        active = 1
        closing = $0
        sub(/:BEGIN/, ":END", closing)
      }
    }
    active { block = block $0 ORS }
    $0 ~ /^<!-- SSOT-(CONTEXT|SKILL):END -->$/ {
      ends++
      if (active) {
        if ($0 != closing) mismatch = 1
        active = 0
      } else {
        order_err = 1
      }
    }
    END {
      if (markers != 2 || starts != 1 || ends != 1 || active || mismatch || order_err) exit 1
      printf "%s", block
    }
  ' "$file"
}

detect_block_lang() {
  local block="$1" probe="$1" entry=""
  if [[ "$block" == *"ssot_format: 5"* ]]; then
    entry="$(extract_format5_entry "$block" 2>/dev/null || true)"
    [[ -n "$entry" ]] && probe="${probe//"$entry"/}"
  fi
  if [[ "$probe" == *"工作流"* || "$probe" == *"长期 context"* || "$probe" == *"保护规则"* || "$probe" == *"回读"* || "$probe" == *"本空间"* || "$probe" == *"建库"* ]]; then
    echo "zh"
  else
    echo "en"
  fi
}

# Extract ENTRY from format-5 adapter blocks (5.0-5.13 and 5.14+ EN/ZH wordings).
extract_format5_entry() {
  local block="$1"
  printf '%s\n' "$block" | awk '
    BEGIN { found = 0 }
    function trim(s) {
      sub(/^[ \t]+/, "", s)
      sub(/[ \t]+$/, "", s)
      return s
    }
    function between(line, pre, suf,    p, rest, q) {
      p = index(line, pre)
      if (p == 0) return ""
      rest = substr(line, p + length(pre))
      q = index(rest, suf)
      if (q == 0) return ""
      return trim(substr(rest, 1, q - 1))
    }
    /ssot_format: 5/ {
      line = $0
      sub(/\r$/, "", line)
      if ((s = between(line, "through ", "(`ssot_format: 5`)")) != "" ||
          (s = between(line, "through ", "（`ssot_format: 5`）")) != "" ||
          (s = between(line, "本空间通过", "（`ssot_format: 5`）")) != "" ||
          (s = between(line, "本空间通过", "(`ssot_format: 5`)")) != "" ||
          (s = between(line, "本空间的入口为", "（`ssot_format: 5`）")) != "" ||
          (s = between(line, "本空间的入口为", "(`ssot_format: 5`)")) != "") {
        print s; found = 1; exit 0
      }
      if (index(line, " defines this space (`ssot_format: 5`)") > 0) {
        s = trim(substr(line, 1, index(line, " defines this space (`ssot_format: 5`)") - 1))
        if (s != "") { print s; found = 1; exit 0 }
      }
    }
    END { if (!found) exit 1 }
  '
}

# Replace every literal occurrence of ENTRY in one forward pass without regex/escape interpretation.
substitute_entry_literal() {
  local block="$1" entry="$2"
  SSOT_ENTRY_VALUE="$entry" awk '
    BEGIN { count = 0; entry = ENVIRON["SSOT_ENTRY_VALUE"] }
    {
      rest = $0
      out = ""
      while ((pos = index(rest, "ENTRY")) > 0) {
        out = out substr(rest, 1, pos - 1) entry
        rest = substr(rest, pos + 5)
        count++
      }
      print out rest
    }
    END { if (count == 0) exit 1 }
  ' <<< "$block"
}

# Return 0 iff version $1 is strictly greater than version $2 (dot-separated integers).
version_gt() {
  local a="$1" b="$2"
  [[ "$a" =~ ^[0-9]+(\.[0-9]+)*$ && "$b" =~ ^[0-9]+(\.[0-9]+)*$ ]] || return 1
  local -a pa pb
  local IFS='.'
  read -ra pa <<< "$a"
  read -ra pb <<< "$b"
  IFS=$' \t\n'
  local i max=${#pa[@]}
  (( ${#pb[@]} > max )) && max=${#pb[@]}
  for ((i = 0; i < max; i++)); do
    local va=$((10#${pa[i]:-0})) vb=$((10#${pb[i]:-0}))
    if (( va > vb )); then return 0; fi
    if (( va < vb )); then return 1; fi
  done
  return 1
}

# Infer the project root containing an instruction file (handles .cursor/rules/*, .windsurf/rules/*, .github/*).
infer_instruction_root() {
  local path="$1" dir
  dir="$(dirname "$path")"
  case "$path" in
    */.cursor/rules/*|*/.windsurf/rules/*)
      dirname "$(dirname "$dir")" ;;
    */.github/copilot-instructions.md)
      dirname "$dir" ;;
    *)
      printf '%s\n' "$dir" ;;
  esac
}

# Populate LOCAL_BLOCK_TPL, LOCAL_BLOCK_BASE, LOCAL_BLOCK_VER, LOCAL_BLOCK_SKEW_MSG,
# and LOCAL_BLOCK_ALT_TPLS/BASES/VERS without network access.
# Honors explicit --agent / --scope, uses file-to-agent affinity before generic fallback,
# detects version skew across installed agents, and avoids stale-copy downgrades.
find_local_installed_template() {
  local target_file="$1" requested_file="$2" lang="$3" template_name="$4"
  LOCAL_BLOCK_TPL=""
  LOCAL_BLOCK_BASE=""
  LOCAL_BLOCK_VER=""
  LOCAL_BLOCK_SKEW_MSG=""
  LOCAL_BLOCK_ALT_TPLS=()
  LOCAL_BLOCK_ALT_BASES=()
  LOCAL_BLOCK_ALT_VERS=()

  local repo_root target_git_root="" pr agent base proj glob tpl_root cand block_probe
  repo_root="$(infer_instruction_root "$target_file")"
  local -a proj_roots=("$repo_root")
  if command -v git >/dev/null 2>&1; then
    target_git_root="$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE \
      -u GIT_OBJECT_DIRECTORY -u GIT_ALTERNATE_OBJECT_DIRECTORIES -u GIT_SHALLOW_FILE \
      -u GIT_PREFIX -u GIT_IMPLICIT_WORK_TREE \
      git -C "$repo_root" rev-parse --show-toplevel 2>/dev/null || true)"
    if [[ -n "$target_git_root" && -d "$target_git_root" ]]; then
      target_git_root="$(cd "$target_git_root" 2>/dev/null && pwd -P)" || target_git_root=""
    fi
  fi
  if [[ -n "$target_git_root" && "$target_git_root" != "$repo_root" ]]; then
    proj_roots+=("$target_git_root")
  fi

  # Determine file-to-agent affinity from requested filename first, then canonical target.
  local -a aff_proj=() aff_agents=()
  local probe_name
  for probe_name in "$requested_file" "$target_file"; do
    case "$probe_name" in
      CLAUDE.md|*/CLAUDE.md)
        aff_proj+=(".claude/skills")
        aff_agents+=("claude-code")
        break ;;
      GEMINI.md|*/GEMINI.md)
        aff_proj+=(".gemini/skills" ".agents/skills")
        aff_agents+=("gemini-cli" "antigravity-app")
        break ;;
      .cursor/rules/*|*/.cursor/rules/*|.cursorrules|*/.cursorrules)
        aff_proj+=(".cursor/skills" ".agents/skills")
        aff_agents+=("cursor")
        break ;;
      .windsurf/rules/*|*/.windsurf/rules/*|.windsurfrules|*/.windsurfrules)
        aff_proj+=(".windsurf/skills")
        aff_agents+=("windsurf")
        break ;;
      .github/copilot-instructions.md|*/.github/copilot-instructions.md)
        aff_proj+=(".github/skills" ".agents/skills")
        aff_agents+=("github-copilot")
        break ;;
    esac
  done
  if [[ ${#aff_agents[@]} -eq 0 ]]; then
    aff_proj+=(".agents/skills" ".claude/skills" ".windsurf/skills" ".dsh/skills")
    aff_agents+=("codex" "claude-code" "antigravity-app" "cursor" "gemini-cli" "github-copilot" "windsurf" "dsh")
  fi

  local -a scoped_proj=() scoped_glob=() all_proj=() all_glob=()
  if [[ -n "$ARG_AGENT" && "$ARG_AGENT" != "all" ]]; then
    resolve_agent_list
    for agent in "${RESOLVED_AGENTS[@]}"; do
      proj="${AGENT_PROJECT_BASES[$agent]:-}"
      glob="${AGENT_GLOBAL_BASES[$agent]:-}"
      if [[ -n "$proj" && "$ARG_SCOPE" != "global" ]]; then
        for pr in "${proj_roots[@]}"; do scoped_proj+=("$pr/$proj"); done
      fi
      if [[ -n "$glob" && "$ARG_SCOPE" != "project" ]]; then
        scoped_glob+=("$glob")
      fi
    done
  else
    if [[ "$ARG_SCOPE" != "global" ]]; then
      for proj in "${aff_proj[@]}"; do
        for pr in "${proj_roots[@]}"; do scoped_proj+=("$pr/$proj"); done
      done
      for pr in "${proj_roots[@]}"; do
        scoped_proj+=("$pr/.agents/skills" "$pr/.claude/skills" "$pr/.windsurf/skills" "$pr/.dsh/skills")
      done
      for agent in "${ALL_AGENTS[@]}"; do
        proj="${AGENT_PROJECT_BASES[$agent]:-}"
        if [[ -n "$proj" ]]; then
          for pr in "${proj_roots[@]}"; do scoped_proj+=("$pr/$proj"); done
        fi
      done
    fi
    if [[ "$ARG_SCOPE" != "project" ]]; then
      for agent in "${aff_agents[@]}"; do
        glob="${AGENT_GLOBAL_BASES[$agent]:-}"
        [[ -n "$glob" ]] && scoped_glob+=("$glob")
      done
      for agent in "${ALL_AGENTS[@]}"; do
        glob="${AGENT_GLOBAL_BASES[$agent]:-}"
        [[ -n "$glob" ]] && scoped_glob+=("$glob")
      done
    fi
  fi

  # Also scan all project/global installations for version-skew detection and anti-downgrade.
  # Keep project lookups strictly scoped to target_file's repository (never unrelated $PWD).
  for proj in "${aff_proj[@]}" ".agents/skills" ".claude/skills" ".windsurf/skills" ".dsh/skills"; do
    for pr in "${proj_roots[@]}"; do all_proj+=("$pr/$proj"); done
  done
  for agent in "${ALL_AGENTS[@]}"; do
    proj="${AGENT_PROJECT_BASES[$agent]:-}"
    glob="${AGENT_GLOBAL_BASES[$agent]:-}"
    if [[ -n "$proj" ]]; then
      for pr in "${proj_roots[@]}"; do all_proj+=("$pr/$proj"); done
    fi
    [[ -n "$glob" ]] && all_glob+=("$glob")
  done

  local -A seen_scoped=() seen_all=()
  local -a hit_tpl=() hit_base=() hit_ver=() hit_tier=() hit_scoped=()

  _probe_base() {
    local b="$1" tier="$2" is_scoped="$3" real_b found_tpl ver
    [[ -d "$b/ssot-bootstrap/assets/templates" && -f "$b/$PRIMARY_SKILL/SKILL.md" ]] || return 0
    real_b="$(cd "$b" 2>/dev/null && pwd -P)" || return 0
    if [[ "$is_scoped" -eq 1 ]]; then
      [[ -z "${seen_scoped[$real_b]+x}" ]] || return 0
      seen_scoped[$real_b]=1
    fi
    if [[ -n "${seen_all[$real_b]+x}" ]]; then
      return 0
    fi
    seen_all[$real_b]=1
    tpl_root="$b/ssot-bootstrap/assets/templates"
    found_tpl=""
    if [[ -f "$tpl_root/$lang/$template_name" ]]; then
      found_tpl="$tpl_root/$lang/$template_name"
    else
      cand="$tpl_root/$template_name"
      if [[ -f "$cand" ]]; then
        block_probe="$(extract_file_block "$cand" 2>/dev/null || true)"
        if [[ -n "$block_probe" && "$(detect_block_lang "$block_probe")" == "$lang" ]]; then
          found_tpl="$cand"
        fi
      fi
    fi
    [[ -n "$found_tpl" ]] || return 0
    ver="$(skill_protocol_version "$b/$PRIMARY_SKILL/SKILL.md")"
    hit_tpl+=("$found_tpl")
    hit_base+=("$b")
    hit_ver+=("${ver:-unknown}")
    hit_tier+=("$tier")
    hit_scoped+=("$is_scoped")
  }

  for base in "${scoped_proj[@]+"${scoped_proj[@]}"}"; do _probe_base "$base" 0 1; done
  for base in "${scoped_glob[@]+"${scoped_glob[@]}"}"; do _probe_base "$base" 1 1; done
  for base in "${all_proj[@]+"${all_proj[@]}"}"; do _probe_base "$base" 0 0; done
  for base in "${all_glob[@]+"${all_glob[@]}"}"; do _probe_base "$base" 1 0; done

  local n=${#hit_tpl[@]} i
  [[ $n -gt 0 ]] || return 1

  # Detect version skew across discovered local installations.
  local -A distinct_vers=()
  local skew_parts=""
  for ((i = 0; i < n; i++)); do
    distinct_vers["${hit_ver[$i]}"]=1
    [[ -n "$skew_parts" ]] && skew_parts+=", "
    skew_parts+="${hit_base[$i]}=v${hit_ver[$i]}"
  done
  if (( ${#distinct_vers[@]} > 1 )); then
    LOCAL_BLOCK_SKEW_MSG="version skew across installed SSOT-CONTEXT copies (${skew_parts})"
  fi

  # Pick the best scoped hit: prefer project tier over global tier (unless only global hits exist);
  # within the chosen tier, prefer the highest protocol_version, breaking ties by affinity order.
  local best_idx=-1 has_scoped_proj=0
  for ((i = 0; i < n; i++)); do
    if [[ "${hit_scoped[$i]}" -eq 1 && "${hit_tier[$i]}" -eq 0 ]]; then
      has_scoped_proj=1
      break
    fi
  done
  for ((i = 0; i < n; i++)); do
    [[ "${hit_scoped[$i]}" -eq 1 ]] || continue
    if [[ "$has_scoped_proj" -eq 1 && "${hit_tier[$i]}" -ne 0 ]]; then
      continue
    fi
    if [[ "$best_idx" -lt 0 ]]; then
      best_idx=$i
    elif version_gt "${hit_ver[$i]}" "${hit_ver[$best_idx]}"; then
      best_idx=$i
    fi
  done

  [[ "$best_idx" -ge 0 ]] || return 1

  LOCAL_BLOCK_TPL="${hit_tpl[$best_idx]}"
  LOCAL_BLOCK_BASE="${hit_base[$best_idx]}"
  LOCAL_BLOCK_VER="${hit_ver[$best_idx]}"
  for ((i = 0; i < n; i++)); do
    if [[ "$i" -ne "$best_idx" ]] && version_gt "${hit_ver[$i]}" "$LOCAL_BLOCK_VER"; then
      LOCAL_BLOCK_ALT_TPLS+=("${hit_tpl[$i]}")
      LOCAL_BLOCK_ALT_BASES+=("${hit_base[$i]}")
      LOCAL_BLOCK_ALT_VERS+=("${hit_ver[$i]}")
    fi
  done
  return 0
}

# Validate UTF-8 without tripping macOS Citrus iconv's 1024-byte multibyte chunk boundary bug.
is_valid_utf8() {
  local file="$1"
  if command -v python3 >/dev/null 2>&1; then
    python3 -c 'import sys; open(sys.argv[1], "rb").read().decode("utf-8")' "$file" 2>/dev/null
  else
    iconv -f UTF-8 -t UTF-8 "$file" >/dev/null 2>&1
  fi
}

# Populate BLOCK_REAL_TARGET, BLOCK_CURRENT, BLOCK_EXPECTED, BLOCK_FMT, BLOCK_LANG, BLOCK_LEGACY.
prepare_block_check() {
  [[ -n "$ARG_BLOCK_FILE" ]] || die "missing instruction file path"
  if [[ -n "$ARG_ENTRY" && "$ARG_ENTRY" == *$'\n'* ]]; then
    die "--entry must be a single line"
  fi
  BLOCK_NEWER_MATCH_VER=""
  BLOCK_NEWER_MATCH_BASE=""
  LOCAL_BLOCK_SKEW_MSG=""
  LOCAL_BLOCK_BASE=""
  LOCAL_BLOCK_TPL=""
  LOCAL_BLOCK_VER=""
  LOCAL_BLOCK_ALT_TPLS=()
  LOCAL_BLOCK_ALT_BASES=()
  LOCAL_BLOCK_ALT_VERS=()
  BLOCK_REAL_TARGET="$(resolve_block_target "$ARG_BLOCK_FILE")"

  if ! is_valid_utf8 "$BLOCK_REAL_TARGET"; then
    err "instruction file is not valid UTF-8: $ARG_BLOCK_FILE"
    return 1
  fi
  if ! BLOCK_CURRENT="$(extract_file_block "$BLOCK_REAL_TARGET")"; then
    err "invalid or missing SSOT managed markers in $ARG_BLOCK_FILE (expected one ordered <!-- SSOT-CONTEXT:BEGIN --> ... <!-- SSOT-CONTEXT:END --> pair)"
    return 1
  fi

  BLOCK_LEGACY=0
  [[ "$BLOCK_CURRENT" == *"<!-- SSOT-SKILL:BEGIN -->"* ]] && BLOCK_LEGACY=1

  if [[ -n "$ARG_LANG" ]]; then
    BLOCK_LANG="$ARG_LANG"
  else
    BLOCK_LANG="$(detect_block_lang "$BLOCK_CURRENT")"
  fi

  local template_name="adapter-thin.md" entry=""
  if [[ -n "$ARG_ENTRY" || "$BLOCK_CURRENT" == *"ssot_format: 5"* ]]; then
    BLOCK_FMT="5"
    template_name="context-adapter.md"
    if [[ -n "$ARG_ENTRY" ]]; then
      entry="$ARG_ENTRY"
    else
      if ! entry="$(extract_format5_entry "$BLOCK_CURRENT")" || [[ -z "$entry" ]]; then
        err "could not extract format-5 ENTRY path from $ARG_BLOCK_FILE; pass --entry <path>"
        return 1
      fi
    fi
  else
    BLOCK_FMT="4"
  fi

  local expected_raw="" script_dir=""
  if [[ -n "$SCRIPT_FILE" && -f "$SCRIPT_FILE" ]]; then
    script_dir="$(cd "$(dirname "$SCRIPT_FILE")" && pwd)"
  fi
  if [[ -z "$ARG_REF" && -z "${SOURCE_DIR:-}" && ( -z "$script_dir" || ! -f "$script_dir/skills/$PRIMARY_SKILL/SKILL.md" ) ]]; then
    if find_local_installed_template "$BLOCK_REAL_TARGET" "$ARG_BLOCK_FILE" "$BLOCK_LANG" "$template_name"; then
      expected_raw="$(read_wire_block_from_file "$LOCAL_BLOCK_TPL")" || return 1
      [[ -n "$LOCAL_BLOCK_VER" && "$LOCAL_BLOCK_VER" != "unknown" ]] && VERSION="$LOCAL_BLOCK_VER"
    fi
  fi
  if [[ -z "$expected_raw" ]]; then
    if [[ "$BLOCK_OFFLINE_ONLY" -eq 1 && -z "${SOURCE_DIR:-}" && ( -z "$script_dir" || ! -f "$script_dir/skills/$PRIMARY_SKILL/SKILL.md" ) ]]; then
      return 1
    fi
    ensure_source
    if [[ -f "$SOURCE_DIR/VERSION" ]]; then
      local src_ver
      src_ver="$(tr -d '[:space:]' < "$SOURCE_DIR/VERSION")"
      [[ -n "$src_ver" ]] && VERSION="$src_ver"
    fi
    expected_raw="$(read_wire_block "$BLOCK_LANG" "$template_name")" || return 1
  fi

  if [[ "$BLOCK_FMT" == "5" ]]; then
    BLOCK_EXPECTED="$(substitute_entry_literal "$expected_raw" "$entry")" || {
      err "failed to substitute ENTRY in format-5 template"
      return 1
    }
  else
    BLOCK_EXPECTED="$expected_raw"
  fi

  # Guard against silent downgrades: if BLOCK_CURRENT already matches a newer installed copy
  # while a stale agent copy was selected, record the newer match so callers never downgrade it.
  if [[ "$BLOCK_CURRENT" != "$BLOCK_EXPECTED" && ${#LOCAL_BLOCK_ALT_TPLS[@]} -gt 0 ]]; then
    local alt_i alt_raw alt_exp
    for ((alt_i = 0; alt_i < ${#LOCAL_BLOCK_ALT_TPLS[@]}; alt_i++)); do
      alt_raw="$(read_wire_block_from_file "${LOCAL_BLOCK_ALT_TPLS[$alt_i]}" 2>/dev/null || true)"
      [[ -n "$alt_raw" ]] || continue
      if [[ "$BLOCK_FMT" == "5" ]]; then
        alt_exp="$(substitute_entry_literal "$alt_raw" "$entry" 2>/dev/null || true)"
      else
        alt_exp="$alt_raw"
      fi
      if [[ -n "$alt_exp" && "$BLOCK_CURRENT" == "$alt_exp" ]]; then
        if [[ -z "$BLOCK_NEWER_MATCH_VER" ]] || version_gt "${LOCAL_BLOCK_ALT_VERS[$alt_i]}" "$BLOCK_NEWER_MATCH_VER"; then
          BLOCK_NEWER_MATCH_VER="${LOCAL_BLOCK_ALT_VERS[$alt_i]}"
          BLOCK_NEWER_MATCH_BASE="${LOCAL_BLOCK_ALT_BASES[$alt_i]}"
        fi
      fi
    done
  fi
  return 0
}

# Read-only drift summary after a project-scope upgrade; never edits instruction files.
report_project_block_drift() {
  local fname real note
  local saved_file="$ARG_BLOCK_FILE" saved_entry="$ARG_ENTRY" saved_lang="$ARG_LANG" saved_ref="$ARG_REF"
  local saved_agent="$ARG_AGENT" saved_scope="$ARG_SCOPE" saved_offline="$BLOCK_OFFLINE_ONLY"
  local -A seen=()
  # Reuse SOURCE_DIR or live local templates offline; never trigger a network fetch for a read-only hint.
  ARG_REF=""
  ARG_AGENT=""
  ARG_SCOPE=""
  BLOCK_OFFLINE_ONLY=1
  for fname in "${BLOCK_INSTRUCTION_FILES[@]}"; do
    [[ -f "$PWD/$fname" ]] || continue
    real="$(resolve_block_target "$PWD/$fname" 2>/dev/null)" || continue
    [[ -z "${seen[$real]+x}" ]] || continue
    seen[$real]=1
    extract_file_block "$real" >/dev/null 2>&1 || continue
    ARG_BLOCK_FILE="$PWD/$fname"
    ARG_ENTRY=""
    ARG_LANG=""
    if prepare_block_check >/dev/null 2>&1 && [[ -z "$BLOCK_NEWER_MATCH_VER" && "$BLOCK_CURRENT" != "$BLOCK_EXPECTED" ]]; then
      note=""
      [[ "$BLOCK_LEGACY" -eq 1 ]] && note=" (uses legacy SSOT-SKILL markers)"
      warn "managed block outdated: $fname (format ${BLOCK_FMT}, lang=${BLOCK_LANG}; expected v${VERSION})${note}"
      info "Run with --sync-block \"$fname\" to update only the marked block."
    fi
  done
  ARG_BLOCK_FILE="$saved_file"
  ARG_ENTRY="$saved_entry"
  ARG_LANG="$saved_lang"
  ARG_REF="$saved_ref"
  ARG_AGENT="$saved_agent"
  ARG_SCOPE="$saved_scope"
  BLOCK_OFFLINE_ONLY="$saved_offline"
}

run_check_block() {
  prepare_block_check || return 1
  [[ -n "$LOCAL_BLOCK_SKEW_MSG" ]] && warn "$LOCAL_BLOCK_SKEW_MSG"
  if [[ -n "$BLOCK_NEWER_MATCH_VER" ]]; then
    warn "managed block already matches newer installed v${BLOCK_NEWER_MATCH_VER} (${BLOCK_NEWER_MATCH_BASE}); selected ${LOCAL_BLOCK_BASE} is older v${VERSION} — upgrade the stale agent instead of downgrading $ARG_BLOCK_FILE"
    return 0
  fi
  if [[ "$BLOCK_CURRENT" == "$BLOCK_EXPECTED" ]]; then
    ok "managed block up-to-date: $ARG_BLOCK_FILE (format ${BLOCK_FMT}, lang=${BLOCK_LANG}, v${VERSION})"
    return 0
  fi
  local note=""
  [[ "$BLOCK_LEGACY" -eq 1 ]] && note=" (uses legacy SSOT-SKILL markers)"
  warn "managed block outdated: $ARG_BLOCK_FILE (format ${BLOCK_FMT}, lang=${BLOCK_LANG}; expected v${VERSION})${note}"
  if [[ "$MODE" == "check-all" ]]; then
    print_batch_fix --sync-all
  else
    info "Run with --sync-block \"$ARG_BLOCK_FILE\" to update only the marked block."
  fi
  return 1
}

run_sync_block() {
  prepare_block_check || return 1
  [[ -n "$LOCAL_BLOCK_SKEW_MSG" ]] && warn "$LOCAL_BLOCK_SKEW_MSG"
  if [[ -n "$BLOCK_NEWER_MATCH_VER" ]]; then
    err "refusing to downgrade $ARG_BLOCK_FILE from v${BLOCK_NEWER_MATCH_VER} (${BLOCK_NEWER_MATCH_BASE}) to older v${VERSION} (${LOCAL_BLOCK_BASE}); upgrade the stale installation or pass --ref / SOURCE_DIR explicitly"
    return 1
  fi
  if [[ "$BLOCK_CURRENT" == "$BLOCK_EXPECTED" ]]; then
    ok "managed block already up-to-date: $ARG_BLOCK_FILE (format ${BLOCK_FMT}, lang=${BLOCK_LANG}, v${VERSION})"
    return 0
  fi

  local target_dir
  target_dir="$(dirname "$BLOCK_REAL_TARGET")"
  BLOCK_PAYLOAD_TMP="$(mktemp "${target_dir}/.ssot-block-payload.XXXXXX")"
  BLOCK_SYNC_TMP="$(mktemp "${target_dir}/.ssot-block-sync.XXXXXX")"
  cp -p "$BLOCK_REAL_TARGET" "$BLOCK_SYNC_TMP"
  printf '%s\n' "$BLOCK_EXPECTED" > "$BLOCK_PAYLOAD_TMP"

  local last_line final_newline
  last_line="$(awk 'END {print NR + 0}' "$BLOCK_REAL_TARGET")"
  final_newline="$(tail -c 1 "$BLOCK_REAL_TARGET" | wc -l | tr -d '[:space:]')"
  SSOT_BLOCK_PAYLOAD="$BLOCK_PAYLOAD_TMP" awk -v last="$last_line" -v final="$final_newline" '
    BEGIN {
      payload = ENVIRON["SSOT_BLOCK_PAYLOAD"]
      last += 0
      final += 0
    }
    {
      clean = $0
      sub(/\r$/, "", clean)
    }
    clean ~ /^<!-- SSOT-(CONTEXT|SKILL):BEGIN -->$/ {
      in_block = 1
      replaced = 1
      eol = ($0 ~ /\r$/) ? "\r" : ""
      while ((getline pline < payload) > 0) {
        if (have) print pending eol
        pending = pline
        have = 1
      }
      close(payload)
      next
    }
    in_block {
      if (clean ~ /^<!-- SSOT-(CONTEXT|SKILL):END -->$/) {
        printf "%s%s%s", pending, ($0 ~ /\r$/) ? "\r" : "", (NR == last && !final) ? "" : ORS
        in_block = 0
      }
      next
    }
    { printf "%s%s", $0, (NR == last && !final) ? "" : ORS }
    END { if (!replaced || in_block) exit 1 }
  ' "$BLOCK_REAL_TARGET" > "$BLOCK_SYNC_TMP" || die "failed to assemble synced instruction file for $ARG_BLOCK_FILE"

  local verify_tmp
  verify_tmp="$(extract_file_block "$BLOCK_SYNC_TMP")" || die "synced output failed marker verification; original file untouched"
  [[ "$verify_tmp" == "$BLOCK_EXPECTED" ]] || die "synced output did not match expected template; original file untouched"

  mv -f "$BLOCK_SYNC_TMP" "$BLOCK_REAL_TARGET"
  BLOCK_SYNC_TMP=""
  rm -f -- "$BLOCK_PAYLOAD_TMP"
  BLOCK_PAYLOAD_TMP=""

  local verify_final
  verify_final="$(extract_file_block "$BLOCK_REAL_TARGET")" || die "post-write readback failed on $ARG_BLOCK_FILE"
  [[ "$verify_final" == "$BLOCK_EXPECTED" ]] || die "post-write readback mismatch on $ARG_BLOCK_FILE"
  ok "synced managed block: $ARG_BLOCK_FILE (format ${BLOCK_FMT}, lang=${BLOCK_LANG}, v${VERSION})"
  return 0
}

# Print a replayable command for the same bundle, including a pinned source.
print_batch_fix() {
  printf '  Fix: '
  if [[ ! -f "$SCRIPT_FILE" ]]; then
    printf 'curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | '
  fi
  if [[ -n "$batch_source" ]]; then printf 'SOURCE_DIR=%q ' "$batch_source"; fi
  if [[ -f "$SCRIPT_FILE" ]]; then
    printf 'bash %q' "$SCRIPT_FILE"
  else
    printf 'bash -s --'
  fi
  printf ' %q' "$@"
  if [[ -n "$batch_ref" ]]; then printf ' --ref %q' "$batch_ref"; fi
  printf '\n'
}

check_project_skills() {
  local agent base skill version linked failed=0
  local -a installed mismatched
  for agent in codex claude-code dsh windsurf; do
    base="${AGENT_PROJECT_BASES[$agent]}"
    if [[ ! -d "$base" ]]; then
      info "$base: directory absent"
      continue
    fi
    installed=()
    mismatched=()
    linked=0
    for skill in "${BUNDLE_SKILLS[@]}"; do
      if [[ -e "$base/$skill" || -L "$base/$skill" ]]; then
        installed+=("$skill")
        [[ ! -L "$base/$skill" ]] || linked=1
        if ! cmp -s "$base/$skill/SKILL.md" "$SOURCE_DIR/skills/$skill/SKILL.md"; then
          mismatched+=("$skill")
        fi
      elif [[ " ${CORE_SKILLS[*]} " == *" $skill "* ]]; then
        mismatched+=("$skill")
      fi
    done
    if (( ${#installed[@]} == 0 )); then
      info "$base: no SSOT skills installed"
      continue
    fi
    version="$(skill_protocol_version "$base/$PRIMARY_SKILL/SKILL.md")"
    info "$base: v${version:-unknown} (bundle v$VERSION), installed: ${installed[*]}"
    if [[ "$version" != "$VERSION" ]] || (( ${#mismatched[@]} )); then
      warn "$base: skill drift (missing or different SKILL.md: ${mismatched[*]:-none})"
      if [[ -d "$base/$PRIMARY_SKILL" && "$linked" == 0 ]]; then
        print_batch_fix --upgrade --agent "$agent" --scope project --lang "$(detect_installed_lang "$base")"
      else
        [[ "$linked" == 0 ]] || info "Update the linked checkout, or convert these links to copies with:"
        print_batch_fix --quickstart --agent "$agent" --scope project --lang "$(detect_installed_lang "$base")"
      fi
      failed=1
    else
      ok "$base: current"
    fi
  done
  return "$failed"
}

run_project_blocks() {
  local batch_source="$SOURCE_DIR" batch_ref="$ARG_REF"
  [[ -z "$ARG_ENTRY" ]] || die "use --entry with a single --check-block or --sync-block target"
  ensure_source
  VERSION="$(read_version_file)"
  # Resolve --ref once, then reuse the same checkout for every file
  local ARG_REF="" ARG_LANG="" ARG_BLOCK_FILE
  local failed=0 count=0 file target project_root
  project_root="$(pwd -P)"
  if [[ "$MODE" == "check-all" ]]; then check_project_skills || failed=1; fi

  local -A seen=()
  local -a candidates=() skipped_nested=()
  for file in "${BLOCK_INSTRUCTION_FILES[@]}" * .[!.]* ..?* .cursor/rules/*.mdc .windsurf/rules/*.md; do
    [[ -f "$file" && -z "${seen[$file]+x}" ]] || continue
    seen[$file]=1
    candidates+=("$file")
  done
  if command -v python3 >/dev/null 2>&1; then
    local entry_rec kind rel_p
    while IFS= read -r -d '' entry_rec; do
      kind="${entry_rec%%:*}"
      rel_p="${entry_rec#*:}"
      if [[ "$kind" == "N" ]]; then
        skipped_nested+=("$rel_p")
      elif [[ -f "$rel_p" && -z "${seen[$rel_p]+x}" ]]; then
        seen[$rel_p]=1
        candidates+=("$rel_p")
      fi
    done < <(python3 -B - "$project_root" "$ARG_RECURSIVE" <<'PY'
import os, re, sys

root, rec = sys.argv[1], sys.argv[2] == "1"
skip = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".ssot-work", "restricted", ".ssh", ".aws", ".gnupg"}
cold_dirs = {"decisions", "archive", "archives", "history", "历史记录"}
cold_zh = ("决策历史", "历史记录", "历史归档")
names_top = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".windsurfrules"}
mark_re = re.compile(rb"^<!-- SSOT-(?:CONTEXT|SKILL):BEGIN -->\r?$", re.M)

def is_cold(d):
    low = d.lower()
    return low in cold_dirs or low.endswith("归档") or any(t in low for t in cold_zh)

def has_marker(path):
    try:
        with open(path, "rb") as fh:
            return bool(mark_re.search(fh.read(262144)))
    except OSError:
        return False

def emit(prefix, rel):
    sys.stdout.buffer.write(f"{prefix}:{rel}\0".encode("utf-8", "surrogateescape"))

for cur, subs, files in os.walk(root):
    rel_dir = os.path.relpath(cur, root)
    if rel_dir != ".":
        rel_posix = rel_dir.replace(os.sep, "/")
        is_nested_git = os.path.lexists(os.path.join(cur, ".git"))
        if is_nested_git and not rec:
            subs[:] = []
            for nm in sorted(names_top):
                p = os.path.join(cur, nm)
                if nm in files and not os.path.islink(p) and has_marker(p):
                    emit("N", f"{rel_posix}/{nm}")
                    break
            continue
        for nm in sorted(files):
            if nm in names_top:
                p = os.path.join(cur, nm)
                if not os.path.islink(p):
                    emit("F", f"{rel_posix}/{nm}")
        for sub_rel, ext in ((".cursor/rules", ".mdc"), (".windsurf/rules", ".md")):
            rdir = os.path.join(cur, sub_rel)
            if os.path.isdir(rdir) and not os.path.islink(rdir):
                try:
                    for nm in sorted(os.listdir(rdir)):
                        p = os.path.join(rdir, nm)
                        if nm.endswith(ext) and os.path.isfile(p) and not os.path.islink(p):
                            emit("F", f"{rel_posix}/{sub_rel}/{nm}")
                except OSError:
                    pass
        gh = os.path.join(cur, ".github", "copilot-instructions.md")
        if os.path.isfile(gh) and not os.path.islink(gh):
            emit("F", f"{rel_posix}/.github/copilot-instructions.md")
    kept = []
    for s in sorted(subs):
        if s in skip or is_cold(s) or s.startswith("."):
            continue
        sp = os.path.join(cur, s)
        if os.path.islink(sp):
            continue
        kept.append(s)
    subs[:] = kept
PY
    )
  fi
  for file in "${candidates[@]+"${candidates[@]}"}"; do
    ARG_BLOCK_FILE="./$file"
    if LC_ALL=C grep -IEq $'^<!-- SSOT-(CONTEXT|SKILL):BEGIN -->\r?$' "$ARG_BLOCK_FILE"; then
      count=$((count + 1))
    elif [[ $? -eq 1 ]]; then
      continue
    else
      return 1
    fi
    if [[ "$MODE" == "check-all" ]]; then
      run_check_block || failed=1
    else
      target="$(resolve_block_target "$ARG_BLOCK_FILE")"
      [[ "$target" == "${project_root%/}/"* ]] || die "batch sync target is outside the project: $file -> $target"
      run_sync_block
    fi
  done
  if (( ${#skipped_nested[@]} > 0 )); then
    info "skipped ${#skipped_nested[@]} nested Git repo(s) with SSOT blocks (${skipped_nested[*]:0:3}); pass --recursive or run inside each authorized child repo"
  fi
  info "$count marked instruction file(s) found in $project_root"
  return "$failed"
}

# Print the protocol_version a SKILL.md declares, or nothing if it has none.
skill_protocol_version() {
  [[ -f "$1" ]] || return 0
  sed -nE 's/^[[:space:]]*protocol_version:[[:space:]]*"?([0-9.]+).*/\1/p' "$1" | head -1 || true
}

# -----------------------------------------------------------------------------
# Install / copy
# -----------------------------------------------------------------------------
begin_install_stage() {
  mkdir -p "$1"
  INSTALL_BASE="$(cd "$1" && pwd -P)"
  TOOLS_DIR="$(dirname "$INSTALL_BASE")/ssot-tools"
  INSTALL_STAGE="$(mktemp -d "$INSTALL_BASE/.ssot-skill-install.XXXXXX")"
  INSTALL_REPLACING=0
  INSTALL_ENTRIES=()
  mkdir "$INSTALL_STAGE/.backup" "$INSTALL_STAGE/.had-old" "$INSTALL_STAGE/.touched"
  printf 'Installer PID: %s\n%s\n' "$$" "$INSTALL_STAGE" > "$INSTALL_STAGE/.lock-owner"
}

release_install_lock() {
  # The lock is a hard link to our prepared token. Its content stays readable
  # after staging is removed, and another install's token is never removed.
  local owner
  if [[ -f "$INSTALL_LOCK" && ! -L "$INSTALL_LOCK" ]]; then
    owner="$(sed '1d' "$INSTALL_LOCK")" || return $?
    if [[ "$owner" == "$INSTALL_STAGE" ]]; then
      rm -f -- "$INSTALL_LOCK" || return $?
    fi
  fi
  INSTALL_LOCK=""
}

lock_install_stage() {
  INSTALL_LOCK="$INSTALL_BASE/.ssot-skill-lock"
  local owner journal
  # ln fails atomically for another installer's regular lock file. A preexisting
  # directory must be rejected explicitly, since ln would otherwise link into it.
  if [[ -d "$INSTALL_LOCK" ]] || ! ln "$INSTALL_STAGE/.lock-owner" "$INSTALL_LOCK" 2>/dev/null; then
    [[ -e "$INSTALL_LOCK" || -L "$INSTALL_LOCK" ]] || die "cannot create installation lock at $INSTALL_LOCK"
    owner="$(sed '1d' "$INSTALL_LOCK" 2>/dev/null || true)"
    [[ "$owner" == "$INSTALL_BASE"/.ssot-skill-install.* ]] || owner="unknown; inspect the lock"
    die "installation locked at $INSTALL_LOCK (transaction: $owner); wait for the active installer or recover the interrupted installation"
  fi
  for journal in "$INSTALL_BASE"/.ssot-skill-install.*/.ssot-transaction; do
    [[ -f "$journal" && "$journal" != "$INSTALL_STAGE/.ssot-transaction" ]] || continue
    die "unfinished installation; preserve and recover ${journal%/.ssot-transaction} before retrying"
  done
}

tools_dir_is_owned() {
  local dir="$1" marker="$1/.ssot-tools-owner"
  [[ -d "$dir" && ! -L "$dir" && -f "$marker" && ! -L "$marker" ]] &&
    [[ "$(head -n 1 "$marker")" == "SSOT-CONTEXT" ]]
}

tools_dir_has_extras() {
  local dir="$1" file
  tools_dir_is_owned "$dir" || return 1
  for file in "${EXTRA_TOOLS[@]}"; do
    [[ ! -e "$dir/$file" ]] || return 0
  done
  return 1
}

stage_tools() {
  local include_extra="${1:-0}"
  local source="$SOURCE_DIR/tools" dest="$INSTALL_STAGE/ssot-tools" file
  mkdir "$dest"
  for file in "${CORE_TOOLS[@]}"; do
    cp "$source/$file" "$dest/"
  done
  if [[ "$include_extra" -eq 1 ]]; then
    for file in "${EXTRA_TOOLS[@]}"; do
      [[ ! -f "$source/$file" ]] || cp "$source/$file" "$dest/"
    done
  fi
  chmod +x "$dest/ssot"
  printf 'SSOT-CONTEXT\n%s\n' "$VERSION" > "$dest/.ssot-tools-owner"
}

install_entry_target() {
  if [[ "$1" == ssot-tools ]]; then
    printf '%s\n' "$TOOLS_DIR"
  else
    printf '%s/%s\n' "$INSTALL_BASE" "$1"
  fi
}

move_install_entry() {
  if [[ "$1" == ssot-tools ]]; then
    # A skills root may be a mount point. Never let mv fall back to a
    # partial recursive copy across devices during promotion or recovery.
    python3 -I -c 'import os, sys; os.rename(sys.argv[1], sys.argv[2])' "$2" "$3"
  else
    mv -- "$2" "$3"
  fi
}

replace_install_entry() {
  local name="$1" target
  target="$(install_entry_target "$name")"
  # Record prior presence before the first rename. If a signal arrives between
  # rename and the next shell statement, the backup itself proves what moved.
  if [[ -e "$target" || -L "$target" ]]; then
    : > "$INSTALL_STAGE/.had-old/$name"
  fi
  : > "$INSTALL_STAGE/.touched/$name"
  INSTALL_ENTRIES+=("$name")
  if [[ -f "$INSTALL_STAGE/.had-old/$name" ]]; then
    move_install_entry "$name" "$target" "$INSTALL_STAGE/.backup/$name"
  fi
  if [[ -e "$INSTALL_STAGE/$name" || -L "$INSTALL_STAGE/$name" ]]; then
    move_install_entry "$name" "$INSTALL_STAGE/$name" "$target"
  fi
}

rollback_install() {
  local index name target failed=0
  for ((index=${#INSTALL_ENTRIES[@]}-1; index>=0; index--)); do
    name="${INSTALL_ENTRIES[$index]}"
    target="$(install_entry_target "$name")"
    if [[ -e "$INSTALL_STAGE/.backup/$name" || -L "$INSTALL_STAGE/.backup/$name" ]]; then
      if ! { rm -rf -- "$target" && move_install_entry "$name" "$INSTALL_STAGE/.backup/$name" "$target"; }; then
        err "could not restore $name from $INSTALL_STAGE/.backup/$name"
        failed=1
      fi
    elif [[ ! -f "$INSTALL_STAGE/.had-old/$name" ]]; then
      rm -rf -- "$target" || failed=1
    fi
  done
  return "$failed"
}

finish_install_stage() {
  # The transaction marker has already been removed at the commit point, so
  # a cleanup error here must never roll back the now-complete new bundle.
  local status
  if rm -rf -- "$INSTALL_STAGE"; then :; else
    status=$?
    err "installation changes completed; staging cleanup failed at $INSTALL_STAGE"
    return "$status"
  fi
  if release_install_lock; then :; else
    status=$?
    err "installation changes completed; lock cleanup failed at $INSTALL_LOCK"
    return "$status"
  fi
  INSTALL_STAGE=""
  INSTALL_BASE=""
  INSTALL_ENTRIES=()
}

is_dangling_ssot_skill_link() {
  local target="$1" skill="$2" link_dest
  [[ -L "$target" && ! -e "$target" ]] || return 1
  link_dest="$(readlink "$target" 2>/dev/null || true)"
  [[ "$link_dest" == */skills/"$skill" || "$link_dest" == "skills/$skill" ]]
}

# Verify an existing skill directory either is empty or belongs to the named SSOT skill
# (prevents silently overwriting an unrelated third-party skill or non-empty folder).
skill_dir_is_owned() {
  local dir="$1" expected="$2"
  [[ -d "$dir" ]] || return 1
  if [[ -f "$dir/SKILL.md" ]]; then
    awk -v expected="$expected" '
      NR == 1 {
        sub(/\r$/, "")
        if ($0 != "---") { no_fm = 1; exit 0 }
        in_fm = 1
        next
      }
      in_fm {
        sub(/\r$/, "")
        if ($0 == "---") exit (has_name ? (ok ? 0 : 1) : 0)
        if ($0 ~ /^[ \t]*name:[ \t]*/) {
          has_name = 1
          val = $0
          sub(/^[ \t]*name:[ \t]*/, "", val)
          gsub(/^["'\'']|["'\'']$/, "", val)
          sub(/[ \t]+$/, "", val)
          if (val == expected) ok = 1
        }
      }
      END {
        if (no_fm) exit 0
        if (has_name && !ok) exit 1
        exit 0
      }
    ' "$dir/SKILL.md"
    return $?
  fi
  # Allow replacing an empty directory; refuse non-empty directories without SKILL.md.
  local -a entries=()
  shopt -s dotglob nullglob
  entries=("$dir"/*)
  shopt -u dotglob nullglob
  [[ ${#entries[@]} -eq 0 ]]
}

# Warn (read-only) if another agent/scope location already holds a distinct SSOT-CONTEXT
# installation that could cause duplicate skill discovery or version shadowing.
warn_duplicate_installations() {
  local -a installed_canons=("$@")
  local -A skip_canon=()
  local c source_skills=""
  for c in "${installed_canons[@]+"${installed_canons[@]}"}"; do
    [[ -n "$c" ]] && skip_canon["$c"]=1
  done
  if [[ -n "${SOURCE_DIR:-}" && -d "$SOURCE_DIR/skills" ]]; then
    source_skills="$(canonicalize_target_path "$SOURCE_DIR/skills")"
    skip_canon["$source_skills"]=1
  fi
  local -A warned_canon=()
  local other_scope other_agent other_base other_canon other_ver
  for other_scope in project global; do
    for other_agent in "${ALL_AGENTS[@]}"; do
      other_base="$(agent_base_for "$other_agent" "$other_scope")"
      [[ -n "$other_base" ]] || continue
      [[ "$other_scope" != "project" ]] || other_base="$PWD/$other_base"
      [[ -d "$other_base" ]] || continue
      bundle_location_exists "$other_base" || continue
      other_canon="$(canonicalize_target_path "$other_base")"
      [[ -z "${skip_canon[$other_canon]+x}" && -z "${warned_canon[$other_canon]+x}" ]] || continue
      warned_canon["$other_canon"]=1
      other_ver="$(skill_protocol_version "$other_base/$PRIMARY_SKILL/SKILL.md")"
      [[ -n "$other_ver" ]] && other_ver=" (v${other_ver})"
      warn "another SSOT-CONTEXT installation already exists at ${other_base}${other_ver}; duplicate copies can shadow updates or trigger double skill discovery (remove unused copies with --uninstall or unify with tools/link-local.py)"
    done
  done
}

copy_bundle() {
  local base="$1"
  local lang="$2"
  local stage
  validate_bundle_source
  read_wire_block "$lang" >/dev/null
  begin_install_stage "$base"
  stage="$INSTALL_STAGE"

  local -a install_skills=("${CORE_SKILLS[@]}")
  local new_ver_src shim
  new_ver_src="$(skill_protocol_version "$SOURCE_DIR/skills/$PRIMARY_SKILL/SKILL.md")"
  for shim in "${SHIM_SKILLS[@]}"; do
    if [[ "$ARG_LEGACY_SHIMS" -eq 1 || "$new_ver_src" == 2.* || -e "$INSTALL_BASE/$shim" || -L "$INSTALL_BASE/$shim" ]]; then
      install_skills+=("$shim")
    fi
  done

  local skill source companion
  for skill in "${install_skills[@]}"; do
    source="$SOURCE_DIR/skills/$skill"
    cp -R "$source" "$stage/$skill"
  done
  for companion in "${BUNDLE_ROOT_FILES[@]}"; do
    [[ -f "$SOURCE_DIR/skills/$companion" ]] || continue
    cp "$SOURCE_DIR/skills/$companion" "$stage/$companion"
  done

  local install_tools=0 include_extra_tools=0
  if [[ "$ARG_NO_TOOLS" -eq 0 && -f "$SOURCE_DIR/tools/ssot" ]]; then
    if [[ "$ARG_EXTRA_TOOLS" -eq 1 ]] || tools_dir_has_extras "$TOOLS_DIR"; then
      include_extra_tools=1
    fi
    stage_tools "$include_extra_tools"
    install_tools=1
  fi

  # Apply template language selection to ssot-bootstrap staged copy
  local lang_dir
  lang_dir="$(resolve_template_lang_dir "$lang")"
  if [[ -n "$lang_dir" ]]; then
    local stage_templates="$stage/ssot-bootstrap/assets/templates"
    rm -rf "$stage_templates"
    mkdir -p "$stage_templates"
    # Flatten: copy contents of $lang_dir/* into $stage_templates/
    local item
    shopt -s dotglob nullglob
    for item in "$lang_dir"/*; do
      cp -R "$item" "$stage_templates/"
    done
    shopt -u dotglob nullglob
  fi

  # Generated caches are machine-local junk, never bundle content
  find "$stage" -type d -name "__pycache__" -prune -exec rm -rf {} +
  find "$stage" -type f \( -name "*.pyc" -o -name ".DS_Store" \) -delete

  lock_install_stage
  guard_bundle_root_files "$INSTALL_BASE"
  if [[ "$install_tools" -eq 1 && ( -e "$TOOLS_DIR" || -L "$TOOLS_DIR" ) ]]; then
    tools_dir_is_owned "$TOOLS_DIR" || die "refusing to replace unowned $TOOLS_DIR (use --no-tools for skills only)"
  fi
  for skill in "${install_skills[@]}"; do
    if [[ -e "$INSTALL_BASE/$skill" || -L "$INSTALL_BASE/$skill" ]]; then
      if [[ ! -d "$INSTALL_BASE/$skill" ]]; then
        if ! is_dangling_ssot_skill_link "$INSTALL_BASE/$skill" "$skill"; then
          die "refusing to replace non-directory skill path: $INSTALL_BASE/$skill"
        fi
      elif [[ ! -L "$INSTALL_BASE/$skill" ]] && ! skill_dir_is_owned "$INSTALL_BASE/$skill" "$skill"; then
        die "refusing to replace unrelated non-empty directory at $INSTALL_BASE/$skill (expected SKILL.md with name: $skill)"
      fi
    fi
  done

  # Cross-format replacements change how agents treat existing SSOT folders.
  local old_version="" new_version=""
  old_version="$(skill_protocol_version "$base/$PRIMARY_SKILL/SKILL.md")"
  new_version="$(skill_protocol_version "$stage/$PRIMARY_SKILL/SKILL.md")"
  local new_major="${new_version%%.*}"
  if [[ ( "$old_version" == 2.* || "$old_version" == 3.* ) && "$new_major" =~ ^[0-9]+$ ]] && ((10#$new_major >= 4)); then
    warn "$(t UPGRADE_V4_NOTE)"
  elif [[ "$old_version" == 2.* && "$new_version" == 3.* ]]; then
    warn "$(t UPGRADE_V3_NOTE)"
  fi

  # Decide ownership of retired companions before the new skills land: the
  # legacy signature requires the *previous* bundle to be present.
  local -a retired=()
  for companion in "${BUNDLE_ROOT_FILES[@]}"; do
    [[ -f "$stage/$companion" ]] && continue
    if bundle_companion_is_owned "$base/$companion" || bundle_companion_is_legacy_owned "$base" "$base/$companion"; then
      retired+=("$companion")
    fi
  done

  {
    printf 'SSOT-CONTEXT installation transaction\nLocation: %s\nInstaller PID: %s\n' "$INSTALL_BASE" "$$"
    printf 'Old entries are in .backup; .had-old records prior presence; .touched records attempted slots.\n'
    printf 'Preserve this directory if rollback fails or the process is killed.\n'
    if [[ "$install_tools" -eq 1 ]]; then printf 'ssot-tools target: %s\n' "$TOOLS_DIR"; fi
    printf 'Planned skill slots: %s\n' "${install_skills[*]}"
  } > "$stage/.ssot-transaction"
  INSTALL_REPLACING=1
  for skill in "${install_skills[@]}"; do
    replace_install_entry "$skill"
  done
  for companion in "${BUNDLE_ROOT_FILES[@]}"; do
    [[ ! -f "$stage/$companion" ]] || replace_install_entry "$companion"
  done
  local path
  for path in "${retired[@]+"${retired[@]}"}"; do  # empty-array safe under set -u on bash < 4.4
    replace_install_entry "$path" # no new file: retire it by keeping its backup until commit
  done

  if [[ "$install_tools" -eq 1 ]]; then replace_install_entry ssot-tools; fi

  rm -f -- "$stage/.ssot-transaction" # commit only after every replacement succeeds
  INSTALL_REPLACING=0
  finish_install_stage
  if [[ "$install_tools" -eq 1 ]]; then printf '  CLI: %q --help\n' "$TOOLS_DIR/ssot"; fi
}

install_to() {
  local label="$1" base="$2" lang="$3"
  copy_bundle "$base" "$lang"
  ok "${BOLD}${label}${NC} → ${DIM}${base}${NC}"
}

# -----------------------------------------------------------------------------
# Uninstall
# -----------------------------------------------------------------------------
remove_bundle() {
  local base="$1"
  [[ -d "$base" ]] || return 0
  begin_install_stage "$base"
  lock_install_stage
  local skill target companion
  local -a to_remove=()
  for skill in "${BUNDLE_SKILLS[@]}"; do
    target="$INSTALL_BASE/$skill"
    [[ -e "$target" || -L "$target" ]] && to_remove+=("$skill")
  done
  for companion in "${BUNDLE_ROOT_FILES[@]}"; do
    if bundle_companion_is_owned "$INSTALL_BASE/$companion"; then
      to_remove+=("$companion")
    elif [[ -e "$INSTALL_BASE/$companion" || -L "$INSTALL_BASE/$companion" ]]; then
      warn "preserving unowned bundle companion: $INSTALL_BASE/$companion"
    fi
  done
  if tools_dir_is_owned "$TOOLS_DIR"; then
    # Unknown SSOT skills may still depend on this shared toolkit.
    local remaining=0
    for target in "$INSTALL_BASE"/ssot-*/; do
      [[ -d "$target" ]] || continue
      target="${target%/}"
      for skill in "${BUNDLE_SKILLS[@]}"; do
        [[ "${target##*/}" != "$skill" ]] || continue 2
      done
      remaining=1
    done
    if [[ "$remaining" -eq 0 ]]; then to_remove+=(ssot-tools); fi
  elif [[ -e "$TOOLS_DIR" || -L "$TOOLS_DIR" ]]; then
    warn "preserving unowned $TOOLS_DIR"
  fi
  if [[ ${#to_remove[@]} -gt 0 ]]; then
    {
      printf 'SSOT-CONTEXT uninstall transaction\nLocation: %s\nInstaller PID: %s\n' "$INSTALL_BASE" "$$"
      printf 'Old entries are in .backup; .had-old records prior presence; .touched records attempted slots.\n'
      printf 'Preserve this directory if rollback fails or the process is killed.\n'
      printf 'ssot-tools target: %s\n' "$TOOLS_DIR"
      printf 'Planned removal slots: %s\n' "${to_remove[*]}"
    } > "$INSTALL_STAGE/.ssot-transaction"
    INSTALL_REPLACING=1
    for skill in "${to_remove[@]}"; do
      replace_install_entry "$skill"
    done
    rm -f -- "$INSTALL_STAGE/.ssot-transaction" # commit only after every removal is staged in .backup
    INSTALL_REPLACING=0
  fi
  finish_install_stage
}

# -----------------------------------------------------------------------------
# Upgrade helpers
# -----------------------------------------------------------------------------
bundle_location_exists() {
  local base="$1" journal
  [[ ! -d "$base/$PRIMARY_SKILL" && ! -L "$base/$PRIMARY_SKILL" && ! -e "$base/.ssot-skill-lock" && ! -L "$base/.ssot-skill-lock" ]] || return 0
  if [[ -d "$base" ]] && tools_dir_is_owned "$base/../ssot-tools"; then return 0; fi
  # Quote the literal directory prefix: project names may contain glob tokens.
  for journal in "$base"/.ssot-skill-install.*/.ssot-transaction; do
    [[ ! -f "$journal" ]] || return 0
  done
  return 1
}

detect_installed_lang() {
  local base="$1"
  local probe
  for probe in "$base/ssot-bootstrap/assets/templates/ssot-readme.md" \
               "$base/ssot-bootstrap/assets/templates/architecture-readme.md"; do
    if [[ -f "$probe" ]]; then
      if LC_ALL=C grep -q $'[\xe4-\xe9][\x80-\xbf][\x80-\xbf]' "$probe"; then
        echo "zh"
        return
      else
        echo "en"
        return
      fi
    fi
  done
  echo "en"
}

scan_upgrade_targets() {
  # Emits lines: "agent|scope|base|label" in UPGRADE_ROWS and skipped symlinked
  # skill installations ("agent|scope|base|label|live|target" or "dangling") in
  # UPGRADE_SKIPPED_LINKS so --upgrade never silently converts linked checkouts
  # back to copies. Skips bases that resolve to SOURCE_DIR/skills.
  UPGRADE_ROWS=()
  UPGRADE_SKIPPED_LINKS=()
  local agent base scope
  local -A seen=()
  local -a agents=("${ALL_AGENTS[@]}")
  if [[ -n "$ARG_AGENT" && "$ARG_AGENT" != "all" ]]; then
    resolve_agent_list
    agents=("${RESOLVED_AGENTS[@]}")
  fi
  local source_skills=""
  if [[ -n "${SOURCE_DIR:-}" && -d "$SOURCE_DIR/skills" ]]; then
    source_skills="$(cd "$SOURCE_DIR/skills" && pwd -P)"
  fi
  local probe link_target link_state sk linked_skill linked_count copy_count any_dangling
  for agent in "${agents[@]}"; do
    for scope in global project; do
      [[ -z "$ARG_SCOPE" || "$ARG_SCOPE" == "$scope" ]] || continue
      base="$(agent_base_for "$agent" "$scope")"
      [[ -n "$base" ]] || continue
      [[ "$scope" != "project" ]] || base="$PWD/$base"
      bundle_location_exists "$base" || continue
      [[ -d "$base" ]] || continue
      probe="$(cd "$base" && pwd -P)"
      [[ "$probe" != "$source_skills" && -z "${seen[$probe]+x}" ]] || continue
      seen[$probe]=1
      linked_skill=""
      linked_count=0
      copy_count=0
      any_dangling=0
      for sk in "${BUNDLE_SKILLS[@]}"; do
        if [[ -L "$base/$sk" ]]; then
          linked_count=$((linked_count + 1))
          [[ -z "$linked_skill" ]] && linked_skill="$sk"
          if [[ ! -d "$base/$sk" ]]; then
            any_dangling=1
            linked_skill="$sk"
          fi
        elif [[ -d "$base/$sk" ]]; then
          copy_count=$((copy_count + 1))
        fi
      done
      if [[ "$linked_count" -gt 0 ]]; then
        link_target="$(readlink "$base/$linked_skill" 2>/dev/null || true)"
        if [[ "$any_dangling" -eq 1 ]]; then
          link_state="dangling"
        elif [[ "$copy_count" -gt 0 ]]; then
          link_state="partial"
        else
          link_state="live"
        fi
        UPGRADE_SKIPPED_LINKS+=("${agent}|${scope}|${base}|${AGENT_LABELS[$agent]}|${link_state}|${linked_skill} -> ${link_target}")
        continue
      fi
      UPGRADE_ROWS+=("${agent}|${scope}|${base}|${AGENT_LABELS[$agent]}")
    done
  done
}

# -----------------------------------------------------------------------------
# Argument parsing
# -----------------------------------------------------------------------------
usage() {
  cat <<'EOF'
SSOT-CONTEXT installer

USAGE:
  install.sh [OPTIONS]
  install.sh --uninstall [OPTIONS]
  install.sh --upgrade [--agent <list>] [--scope <global|project>]
  install.sh --check-block <file> [--agent <key>] [--scope <global|project>] [--lang <en|zh>] [--entry <path>]
  install.sh --sync-block <file> [--agent <key>] [--scope <global|project>] [--lang <en|zh>] [--entry <path>]
  install.sh --check-all | --sync-all
  install.sh --list-agents

OPTIONS:
  --agent <list>            Comma-separated agent list, or 'all'.
                            Legacy short keys still work: claude, codeium,
                            copilot, gemini, aider, tabnine, iflow, kimi,
                            kiro, autohand, hermes, codearts, antigravity-c,
                            agy.
                            Full canonical list: --list-agents
  --scope <global|project>  Install/uninstall scope; optional upgrade filter
  --lang <en|zh>            Template language (default: en)
  --ref <branch|tag>        Install from this branch or tag (default: main).
                            --ref v2-final keeps the frozen v2 protocol.
  --allow-mirror            Allow fallback to the third-party gh-proxy.com mirror
                            if GitHub is unreachable (disabled by default)
  --no-tools                Install or upgrade skills only, leaving any existing toolkit in place
  --with-extra-tools        Also install optional extra tools and hook scripts into ssot-tools/
                            (omitted on fresh installs; preserved automatically on upgrade)
  --with-legacy-shims       Also install ssot-audit and ssot-skill compatibility shims
                            (omitted on fresh installs; preserved automatically on upgrade)
  --yes, -y                 Skip confirmation
  --non-interactive         Fail instead of prompting when args are missing
  --quickstart              Non-interactive project-local install with autodetect
  --uninstall               Remove installed bundle (requires --agent, --scope)
  --upgrade                 Re-install detected locations; respects --agent/--scope
  --check-block <file>      Check whether the SSOT-CONTEXT marked block in <file> is current (read-only)
  --sync-block <file>       Update only the SSOT-CONTEXT marked block in <file>; leave other lines intact
  --check-all               Check project host skill versions and marked instruction files (including nested subdirectories)
  --sync-all                Refresh those blocks in place, preserving each file's format, entry and language
  --recursive               With --check-all or --sync-all, also traverse into nested Git repositories under cwd
  --entry <path>            Explicit format-5 entry path for --check-block / --sync-block
  --list-agents             Print supported agents (KEY / NAME / DETECT / PATH)
  --ui-lang <en|zh>         Installer UI language (default: auto from $LANG)
  --version                 Print bundle version and exit
  --help, -h                Show this help

ENVIRONMENT:
  SSOT_AGENT, SSOT_SCOPE, SSOT_LANG, SSOT_UI_LANG, SSOT_REF
  SSOT_YES=1, SSOT_NONINTERACTIVE=1, SSOT_LEGACY_SHIMS=1, SSOT_EXTRA_TOOLS=1, SSOT_ALLOW_MIRROR=1
  SOURCE_DIR                Local source checkout (skip git clone)
  SSOT_CONTEXT_REPO_URL     Source repository override
  SSOT_SKILL_REPO_URL       Legacy fallback for SSOT_CONTEXT_REPO_URL

EXAMPLES:
  # Quickstart (recommended for agents) — project-local, autodetected:
  curl -fsSL https://raw.githubusercontent.com/huangpufan/SSOT-CONTEXT/main/install.sh | bash -s -- --quickstart

  # Interactive (recommended): pick scope, agents, and language with arrow keys
  curl -fsSL <url>/install.sh | bash
  bash install.sh

  # Non-interactive (CI / scripted setups)
  bash install.sh --non-interactive --agent claude-code --scope project --lang en --yes
  bash install.sh --non-interactive --agent all --scope global --lang en --yes

  # Stay on the frozen v2 protocol instead of the current one:
  curl -fsSL <url>/install.sh | bash -s -- --quickstart --ref v2-final

  # Maintenance
  bash install.sh --upgrade --agent codex --scope project
  bash install.sh --upgrade
  bash install.sh --check-block AGENTS.md
  bash install.sh --sync-block AGENTS.md
  bash install.sh --uninstall --agent claude-code --scope project --yes
  bash install.sh --list-agents
EOF
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --agent)
        [[ $# -ge 2 ]] || die "--agent requires a value"
        ARG_AGENT="$2"; shift 2 ;;
      --agent=*)
        ARG_AGENT="${1#*=}"; shift ;;
      --scope)
        [[ $# -ge 2 ]] || die "--scope requires a value"
        ARG_SCOPE="$2"; shift 2 ;;
      --scope=*)
        ARG_SCOPE="${1#*=}"; shift ;;
      --lang)
        [[ $# -ge 2 ]] || die "--lang requires a value"
        ARG_LANG="$2"; shift 2 ;;
      --lang=*)
        ARG_LANG="${1#*=}"; shift ;;
      --ref)
        [[ $# -ge 2 ]] || die "--ref requires a value"
        ARG_REF="$2"; shift 2 ;;
      --ref=*)
        ARG_REF="${1#*=}"; shift ;;
      --allow-mirror)
        ARG_ALLOW_MIRROR=1; shift ;;
      --no-tools)
        ARG_NO_TOOLS=1; shift ;;
      --with-extra-tools)
        ARG_EXTRA_TOOLS=1; shift ;;
      --with-legacy-shims)
        ARG_LEGACY_SHIMS=1; shift ;;
      --ui-lang)
        [[ $# -ge 2 ]] || die "--ui-lang requires a value"
        ARG_UI_LANG="$2"; shift 2 ;;
      --ui-lang=*)
        ARG_UI_LANG="${1#*=}"; shift ;;
      --yes|-y)
        ARG_YES=1; shift ;;
      --non-interactive)
        ARG_NONINTERACTIVE=1; shift ;;
      --quickstart)
        ARG_QUICKSTART=1
        ARG_NONINTERACTIVE=1
        ARG_YES=1
        shift ;;
      --uninstall)
        MODE="uninstall"; shift ;;
      --upgrade)
        MODE="upgrade"; shift ;;
      --check-all|--sync-all)
        MODE="${1#--}"; shift ;;
      --recursive)
        ARG_RECURSIVE=1; shift ;;
      --check-block)
        [[ $# -ge 2 ]] || die "--check-block requires a file path"
        MODE="check-block"; ARG_BLOCK_FILE="$2"; shift 2 ;;
      --check-block=*)
        MODE="check-block"; ARG_BLOCK_FILE="${1#*=}"; shift ;;
      --sync-block)
        [[ $# -ge 2 ]] || die "--sync-block requires a file path"
        MODE="sync-block"; ARG_BLOCK_FILE="$2"; shift 2 ;;
      --sync-block=*)
        MODE="sync-block"; ARG_BLOCK_FILE="${1#*=}"; shift ;;
      --entry)
        [[ $# -ge 2 ]] || die "--entry requires a path"
        ARG_ENTRY="$2"; shift 2 ;;
      --entry=*)
        ARG_ENTRY="${1#*=}"; shift ;;
      --list-agents)
        MODE="list-agents"; shift ;;
      --version)
        echo "$VERSION"; exit 0 ;;
      --help|-h)
        usage; exit 0 ;;
      *)
        die "unknown argument: $1 (try --help)" ;;
    esac
  done

  # Merge env vars (CLI flags win)
  [[ -z "$ARG_AGENT" && -n "${SSOT_AGENT:-}" ]] && ARG_AGENT="$SSOT_AGENT"
  [[ -z "$ARG_SCOPE" && -n "${SSOT_SCOPE:-}" ]] && ARG_SCOPE="$SSOT_SCOPE"
  [[ -z "$ARG_LANG"  && -n "${SSOT_LANG:-}"  ]] && ARG_LANG="$SSOT_LANG"
  [[ -z "$ARG_UI_LANG" && -n "${SSOT_UI_LANG:-}" ]] && ARG_UI_LANG="$SSOT_UI_LANG"
  [[ -z "$ARG_REF" && -n "${SSOT_REF:-}" ]] && ARG_REF="$SSOT_REF"
  if [[ -n "$ARG_REF" ]]; then
    # The ref is spliced into a URL and a git argument: allow ordinary
    # branch and tag names only. Commit SHAs are not accepted by clone --branch.
    [[ "$ARG_REF" =~ ^[A-Za-z0-9._][A-Za-z0-9._/-]*$ && "$ARG_REF" != *..* ]] ||
      die "invalid --ref '$ARG_REF': use a branch or tag name"
    REPO_REF="$ARG_REF"
  fi
  [[ "${SSOT_YES:-0}" == "1" ]] && ARG_YES=1
  [[ "${SSOT_NONINTERACTIVE:-0}" == "1" ]] && ARG_NONINTERACTIVE=1
  [[ "${SSOT_LEGACY_SHIMS:-0}" == "1" ]] && ARG_LEGACY_SHIMS=1
  [[ "${SSOT_EXTRA_TOOLS:-0}" == "1" ]] && ARG_EXTRA_TOOLS=1
  [[ "${SSOT_ALLOW_MIRROR:-0}" == "1" ]] && ARG_ALLOW_MIRROR=1

  # Quickstart: fill defaults for fields the user did not pass.
  # Must run AFTER env merge so SSOT_* env values take precedence over autodetect.
  if [[ "$ARG_QUICKSTART" -eq 1 ]]; then
    [[ -z "$ARG_SCOPE" ]] && ARG_SCOPE="project"
    # Lang autodetect: respect LANG env when --lang not given
    if [[ -z "$ARG_LANG" ]]; then
      case "${LANG:-}" in
        zh_CN*|zh_TW*|zh_HK*|zh_SG*) ARG_LANG="zh" ;;
        *) ARG_LANG="en" ;;
      esac
    fi
    # ARG_AGENT autodetect runs later in run_install (after parse_agent_registry).
  fi

  # Upgrade implies non-interactive + yes
  if [[ "$MODE" == "upgrade" ]]; then
    ARG_NONINTERACTIVE=1
    ARG_YES=1
  fi

  if [[ "$ARG_NO_TOOLS" -eq 1 && "$ARG_EXTRA_TOOLS" -eq 1 ]]; then
    die "--no-tools and --with-extra-tools cannot be combined"
  fi
  if [[ "$ARG_RECURSIVE" -eq 1 && "$MODE" != "check-all" && "$MODE" != "sync-all" ]]; then
    die "--recursive is only valid with --check-all or --sync-all"
  fi
  # Validate scope / lang values if present
  if [[ -n "$ARG_SCOPE" ]]; then
    case "$ARG_SCOPE" in
      global|project) ;;
      *) die "--scope must be 'global' or 'project' (got: $ARG_SCOPE)" ;;
    esac
  fi
  if [[ -n "$ARG_LANG" ]]; then
    case "$ARG_LANG" in
      en|zh) ;;
      *) die "--lang must be 'en' or 'zh' (got: $ARG_LANG)" ;;
    esac
  fi
}

# -----------------------------------------------------------------------------
# Agent list resolution
# -----------------------------------------------------------------------------
resolve_agent_list() {
  # Sets RESOLVED_AGENTS array based on ARG_AGENT (or interactive selection)
  RESOLVED_AGENTS=()
  local input="$ARG_AGENT"

  if [[ -z "$input" ]]; then
    return  # caller will go interactive
  fi

  if [[ "$input" == "all" ]]; then
    if [[ ${#DETECTED_AGENTS[@]} -gt 0 ]]; then
      RESOLVED_AGENTS=("${DETECTED_AGENTS[@]}")
    else
      RESOLVED_AGENTS=("${ALL_AGENTS[@]}")
    fi
    return
  fi

  local IFS=','
  local raw
  read -ra raw <<< "$input"
  IFS=$' \t\n'
  local a trimmed canonical
  for a in "${raw[@]}"; do
    trimmed="${a// /}"
    [[ -z "$trimmed" ]] && continue
    canonical="$(resolve_agent_key "$trimmed")"
    is_known_agent "$canonical" || die "unknown agent: $trimmed (run --list-agents for full list)"
    RESOLVED_AGENTS+=("$canonical")
  done
  [[ ${#RESOLVED_AGENTS[@]} -gt 0 ]] || die "$(t NO_AGENT_SELECTED)"
}

# -----------------------------------------------------------------------------
# Modes
# -----------------------------------------------------------------------------
run_install() {
  detect_agents

  # Quickstart: autodetect agent if user gave no --agent and none came via env.
  if [[ "$ARG_QUICKSTART" -eq 1 && -z "$ARG_AGENT" ]]; then
    local autodetected
    autodetected="$(autodetect_agent)"
    [[ -z "$autodetected" ]] && die "agent autodetect failed: re-run with --agent <key>; see --list-agents"
    ARG_AGENT="$autodetected"
    info "autodetected agent: ${autodetected}"
  fi

  # Resolve scope
  local scope="$ARG_SCOPE"
  if [[ -z "$scope" ]]; then
    if [[ "$ARG_NONINTERACTIVE" -eq 1 ]]; then
      die "--scope required in non-interactive mode"
    fi
    require_tty "Re-run with --quickstart, or pass --non-interactive --scope <global|project> --agent <key> --yes"
    # Project-first ordering — most users running `curl | bash` want the
    # bundle in the current repo, not their global skills dir.
    local scope_options=("$(t PROJECT_SCOPE)" "$(t GLOBAL_SCOPE)")
    select_one "$(t INSTALL_WHERE)" "${scope_options[@]}"
    [[ $SELECTED_INDEX -eq 0 ]] && scope="project" || scope="global"
  fi

  # Resolve template language
  local lang="$ARG_LANG"
  if [[ -z "$lang" ]]; then
    if [[ "$ARG_NONINTERACTIVE" -eq 1 ]]; then
      lang="en"
    else
      require_tty "Re-run with --quickstart, or pass --non-interactive --scope <global|project> --agent <key> --yes"
      local lang_options=("$(t LANG_EN)" "$(t LANG_ZH)")
      select_one "$(t LANG_PROMPT)" "${lang_options[@]}"
      [[ $SELECTED_INDEX -eq 0 ]] && lang="en" || lang="zh"
    fi
  fi

  # Resolve agents
  resolve_agent_list
  if [[ ${#RESOLVED_AGENTS[@]} -eq 0 ]]; then
    if [[ "$ARG_NONINTERACTIVE" -eq 1 ]]; then
      die "--agent required in non-interactive mode"
    fi
    if [[ ${#DETECTED_AGENTS[@]} -eq 0 ]]; then
      warn "$(t NO_AGENT_DETECTED)"
      info "$(t SHOWING_ALL)"
    fi
    require_tty "Re-run with --quickstart, or pass --non-interactive --scope <global|project> --agent <key> --yes"
    select_agents "$(t SELECT_AGENTS)" "$scope" "${ALL_AGENTS[@]}"
    [[ ${#SELECTED_AGENT_KEYS[@]} -gt 0 ]] || die "$(t NO_AGENT_SELECTED)"
    RESOLVED_AGENTS=("${SELECTED_AGENT_KEYS[@]}")
  fi

  # Dedup agents that share the same physical install path under this scope
  dedup_targets "$scope"

  # Build target list, filtering out empty bases (e.g. promptscript at global scope)
  local -a targets=()
  local agent base
  for agent in "${RESOLVED_AGENTS[@]}"; do
    base="$(agent_base_for "$agent" "$scope")"
    if [[ -z "$base" ]]; then
      warn "${AGENT_LABELS[$agent]} has no ${scope} install location — skipped"
      continue
    fi
    targets+=("${AGENT_LABELS[$agent]}|$base")
  done

  if [[ ${#targets[@]} -eq 0 ]]; then
    die "no installable targets (all selected agents lack a ${scope} location)"
  fi

  echo ""
  info "$(t WILL_INSTALL)"
  local -a preview_skills=("${CORE_SKILLS[@]}")
  [[ "$ARG_LEGACY_SHIMS" -eq 1 || "$REPO_REF" == "v2-final" ]] && preview_skills=("${BUNDLE_SKILLS[@]}")
  local skill
  for skill in "${preview_skills[@]}"; do
    echo -e "      ${DIM}${skill}${NC}"
  done
  echo ""
  info "$(t TARGETS)"
  local entry label
  for entry in "${targets[@]}"; do
    IFS='|' read -r label base <<< "$entry"
    echo -e "      ${label} → ${DIM}${base}${NC}"
  done

  # Confirm
  if [[ "$ARG_YES" -ne 1 ]]; then
    if [[ "$ARG_NONINTERACTIVE" -eq 1 ]]; then
      die "non-interactive without --yes: refusing to proceed"
    fi
    require_tty "Re-run with --yes (or --quickstart) to confirm non-interactively"
    echo ""
    select_one "$(t CONFIRM_INSTALL)" "$(t YES_INSTALL)" "$(t NO_CANCEL)"
    if [[ $SELECTED_INDEX -eq 1 ]]; then
      info "$(t CANCELLED)"
      exit 0
    fi
  fi

  echo ""
  ensure_source
  echo ""

  local -a installed_canons=()
  for entry in "${targets[@]}"; do
    IFS='|' read -r label base <<< "$entry"
    install_to "$label" "$base" "$lang"
    installed_canons+=("$(canonicalize_target_path "$base")")
  done

  echo ""
  echo -e "  ${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "  ${CHECK} ${BOLD}$(t INSTALLED)${NC}  ${DIM}v${VERSION}${NC}"
  echo -e "  ${DIM}  $(t RESTART_TIP)${NC}"
  echo -e "  ${DIM}  $(t PREFLIGHT_TIP)${NC}"
  echo -e "  ${DIM}  $(t CLOSEOUT_TIP)${NC}"
  if [[ "$scope" == "project" ]]; then
    echo -e "  ${DIM}  $(t PROJECT_NOTE)${NC}"
    echo -e "  ${DIM}  $(t ALSO_GLOBAL_HINT)${NC}"
  fi
  echo -e "  ${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  warn_duplicate_installations "${installed_canons[@]+"${installed_canons[@]}"}"
  if [[ "$scope" == "project" ]] && command -v git >/dev/null 2>&1; then
    local git_top="" top_phys="" pwd_phys=""
    git_top="$(env -u GIT_DIR -u GIT_WORK_TREE -u GIT_COMMON_DIR -u GIT_INDEX_FILE \
      -u GIT_OBJECT_DIRECTORY -u GIT_ALTERNATE_OBJECT_DIRECTORIES \
      git -C "$PWD" rev-parse --show-toplevel 2>/dev/null || true)"
    if [[ -n "$git_top" ]]; then
      pwd_phys="$(pwd -P)"
      top_phys="$(cd "$git_top" 2>/dev/null && pwd -P || true)"
      if [[ -n "$top_phys" && "$top_phys" != "$pwd_phys" ]]; then
        echo ""
        warn "$(t NESTED_PROJECT_WARN) (git root: ${top_phys})"
      fi
    fi
  fi
  if [[ "$scope" == "project" ]] && command -v python3 >/dev/null 2>&1; then
    local nested_kids=""
    nested_kids="$(python3 -B - "$PWD" <<'PY'
import os, sys
root = os.path.realpath(sys.argv[1])
skip = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".ssot-work", "restricted"}
found = []
for cur, subs, files in os.walk(root):
    rel = os.path.relpath(cur, root)
    depth = 0 if rel == "." else rel.count(os.sep) + 1
    if rel != "." and os.path.lexists(os.path.join(cur, ".git")):
        if os.path.isdir(os.path.join(cur, "SSOT")) or "AGENTS.md" in files or "CLAUDE.md" in files:
            found.append(rel.replace(os.sep, "/"))
        subs[:] = []
        continue
    if depth >= 3:
        subs[:] = []
        continue
    subs[:] = [s for s in sorted(subs) if s not in skip and not s.startswith(".") and not os.path.islink(os.path.join(cur, s))]
if found:
    print(", ".join(found[:3]) + (f", +{len(found)-3} more" if len(found) > 3 else ""))
PY
    )"
    if [[ -n "$nested_kids" ]]; then
      echo ""
      warn "$(t PARENT_NESTED_GIT_WARN) (${nested_kids})"
    fi
  fi
  print_wire_block "$lang"
  echo ""
}

run_uninstall() {
  # Required: --agent, --scope
  [[ -n "$ARG_AGENT" ]] || die "--uninstall requires --agent"
  [[ -n "$ARG_SCOPE" ]] || die "--uninstall requires --scope"

  local -a bases=()
  local agent base
  if [[ "$ARG_AGENT" == "all" ]]; then
    local -A seen=()
    local source_skills="" probe skill has_any
    if [[ -n "${SOURCE_DIR:-}" && -d "$SOURCE_DIR/skills" ]]; then
      source_skills="$(cd "$SOURCE_DIR/skills" && pwd -P)"
    fi
    for agent in "${ALL_AGENTS[@]}"; do
      base="$(agent_base_for "$agent" "$ARG_SCOPE")"
      [[ -n "$base" ]] || continue
      [[ "$ARG_SCOPE" != "project" ]] || base="$PWD/$base"
      has_any=0
      if bundle_location_exists "$base"; then
        has_any=1
      else
        for skill in "${BUNDLE_SKILLS[@]}"; do
          if [[ -e "$base/$skill" || -L "$base/$skill" ]]; then
            has_any=1
            break
          fi
        done
      fi
      [[ "$has_any" -eq 1 && -d "$base" ]] || continue
      probe="$(cd "$base" && pwd -P)"
      [[ "$probe" != "$source_skills" && -z "${seen[$probe]+x}" ]] || continue
      seen[$probe]=1
      bases+=("$base")
    done
    [[ ${#bases[@]} -gt 0 ]] || die "no installed SSOT-CONTEXT bundles found for scope: $ARG_SCOPE"
  else
    detect_agents
    resolve_agent_list
    dedup_targets "$ARG_SCOPE"
    [[ ${#RESOLVED_AGENTS[@]} -gt 0 ]] || die "no uninstallable targets for scope: $ARG_SCOPE"
    local skill has_any
    for agent in "${RESOLVED_AGENTS[@]}"; do
      base="$(agent_base_for "$agent" "$ARG_SCOPE")"
      [[ "$ARG_SCOPE" != "project" ]] || base="$PWD/$base"
      has_any=0
      if bundle_location_exists "$base"; then
        has_any=1
      else
        for skill in "${BUNDLE_SKILLS[@]}"; do
          if [[ -e "$base/$skill" || -L "$base/$skill" ]]; then
            has_any=1
            break
          fi
        done
      fi
      if [[ "$has_any" -eq 0 ]]; then
        for skill in "${BUNDLE_ROOT_FILES[@]}"; do
          if bundle_companion_is_owned "$base/$skill"; then
            has_any=1
            break
          fi
        done
      fi
      [[ "$has_any" -eq 1 && -d "$base" ]] || continue
      bases+=("$base")
    done
    [[ ${#bases[@]} -gt 0 ]] || die "no installed SSOT-CONTEXT bundles found for agent(s) '${ARG_AGENT}' in scope: $ARG_SCOPE"
  fi

  echo ""
  info "$(t UNINSTALL_HEADER)"
  local skill b
  for b in "${bases[@]}"; do
    for skill in "${BUNDLE_SKILLS[@]}"; do
      [[ -e "$b/$skill" || -L "$b/$skill" ]] && echo -e "      ${DIM}${b}/${skill}${NC}"
    done
  done

  if [[ "$ARG_YES" -ne 1 ]]; then
    if [[ "$ARG_NONINTERACTIVE" -eq 1 ]]; then
      die "non-interactive without --yes: refusing to proceed"
    fi
    require_tty "Re-run with --yes to confirm uninstall non-interactively"
    echo ""
    select_one "$(t CONFIRM_UNINSTALL)" "$(t YES_UNINSTALL)" "$(t NO_CANCEL)"
    if [[ $SELECTED_INDEX -eq 1 ]]; then
      info "$(t CANCELLED)"
      exit 0
    fi
  fi

  echo ""
  for b in "${bases[@]}"; do
    remove_bundle "$b"
    ok "${DIM}${b}${NC}"
  done

  echo ""
  echo -e "  ${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "  ${CHECK} ${BOLD}$(t UNINSTALLED)${NC}"
  echo -e "  ${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo ""
}

run_upgrade() {
  info "$(t UPGRADE_SCANNING)"
  scan_upgrade_targets

  local srow sagent sscope sbase slabel sstate starget skipped_project=0
  for srow in "${UPGRADE_SKIPPED_LINKS[@]+"${UPGRADE_SKIPPED_LINKS[@]}"}"; do
    IFS='|' read -r sagent sscope sbase slabel sstate starget <<< "$srow"
    [[ "$sscope" == "project" ]] && skipped_project=1
    if [[ "$sstate" == "dangling" ]]; then
      warn "skipping dangling symlink installation: ${slabel} [${sscope}] → ${sbase} (${starget})"
      info "Repoint a moved checkout with: python3 tools/link-local.py --base \"${sbase}\" --apply --backup-root <dir> (or run 'install.sh --agent ${sagent} --scope ${sscope}' to replace dangling SSOT symlinks with copies)."
    elif [[ "$sstate" == "partial" ]]; then
      warn "skipping partially symlink-linked installation: ${slabel} [${sscope}] → ${sbase} (${starget})"
      info "Complete linking with tools/link-local.py, or run 'install.sh --agent ${sagent} --scope ${sscope}' to convert back to copies."
    else
      warn "skipping symlink-linked installation: ${slabel} [${sscope}] → ${sbase} (${starget})"
      info "Update that checkout with 'git pull', repoint with tools/link-local.py, or run 'install.sh --agent ${sagent} --scope ${sscope}' to convert back to copies."
    fi
  done

  if [[ ${#UPGRADE_ROWS[@]} -eq 0 ]]; then
    if [[ ${#UPGRADE_SKIPPED_LINKS[@]} -gt 0 ]]; then
      ok "all discovered SSOT-CONTEXT installations (${#UPGRADE_SKIPPED_LINKS[@]}) are symlink-linked and were left untouched; nothing to copy-upgrade"
      if [[ "$skipped_project" -eq 1 ]]; then
        report_project_block_drift
      fi
      return 0
    fi
    die "$(t UPGRADE_NONE_FOUND)"
  fi

  echo ""
  info "$(t UPGRADE_TARGETS)"
  local row agent scope base label
  for row in "${UPGRADE_ROWS[@]}"; do
    IFS='|' read -r agent scope base label <<< "$row"
    echo -e "      ${label} [${scope}] → ${DIM}${base}${NC}"
  done

  ensure_source
  echo ""

  local lang upgraded_project=0
  for row in "${UPGRADE_ROWS[@]}"; do
    IFS='|' read -r agent scope base label <<< "$row"
    [[ "$scope" == "project" ]] && upgraded_project=1
    if [[ -n "$ARG_LANG" ]]; then
      lang="$ARG_LANG"
    else
      lang="$(detect_installed_lang "$base")"
    fi
    install_to "$label [${scope}, lang=${lang}]" "$base" "$lang"
  done

  echo ""
  echo -e "  ${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "  ${CHECK} ${BOLD}$(t INSTALLED)${NC}  ${DIM}v${VERSION}${NC}"
  echo -e "  ${DIM}  $(t RESTART_TIP)${NC}"
  echo -e "  ${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  print_wire_block "${lang:-en}"
  if [[ "$upgraded_project" -eq 1 || "$skipped_project" -eq 1 ]]; then
    report_project_block_drift
  fi
  echo ""
}

# -----------------------------------------------------------------------------
# Entrypoint
# -----------------------------------------------------------------------------
main() {
  parse_args "$@"
  detect_ui_lang
  parse_agent_registry
  validate_registry
  if [[ "$MODE" == "list-agents" ]]; then
    banner
    print_agent_list
    exit 0
  fi
  if [[ "$MODE" == "check-all" || "$MODE" == "sync-all" ]]; then
    run_project_blocks
    exit $?
  fi
  if [[ "$MODE" == "check-block" ]]; then
    run_check_block
    exit $?
  fi
  if [[ "$MODE" == "sync-block" ]]; then
    run_sync_block
    exit $?
  fi
  banner
  case "$MODE" in
    install)   run_install ;;
    uninstall) run_uninstall ;;
    upgrade)   run_upgrade ;;
    *) die "unknown mode: $MODE" ;;
  esac
}

main "$@"
