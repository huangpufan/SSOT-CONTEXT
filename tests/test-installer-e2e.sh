#!/usr/bin/env bash
# tests/test-installer-e2e.sh — end-to-end installer test
# Builds a fake $HOME, runs install.sh non-interactively, asserts artifacts.
set -uo pipefail

if [[ -n "${TMPDIR+x}" && ! -d "$TMPDIR" ]]; then
  echo "failed to create temporary directory" >&2
  exit 1
fi

if [[ "${SSOT_E2E_SUBTEST:-}" == 1 ]]; then
  echo "installer probe unexpectedly reached scenario setup" >&2
  exit 1
fi
export BASH_BIN="$BASH"

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INSTALLER="$PROJECT_ROOT/install.sh"
PASS=0
FAIL=0
if ! WORK_ROOT="$(mktemp -d)" || [[ -z "$WORK_ROOT" || ! -d "$WORK_ROOT" ]]; then
  echo "failed to create temporary directory" >&2
  exit 1
fi
cleanup_fixtures() {
  local status=$?
  trap - EXIT
  find "$WORK_ROOT" -type d -exec chmod u+rwx {} + 2>/dev/null || true
  rm -rf -- "$WORK_ROOT" || true
  exit "$status"
}
trap cleanup_fixtures EXIT

pass() { echo "  ok   : $1"; PASS=$((PASS+1)); }
fail() { echo "  FAIL : $1"; FAIL=$((FAIL+1)); }
assert_file() { [[ -f "$2" ]] && pass "$1" || fail "$1 (missing: $2)"; }
assert_no_file() { [[ ! -f "$2" ]] && pass "$1" || fail "$1 (should not exist: $2)"; }
assert_dir() { [[ -d "$2" ]] && pass "$1" || fail "$1 (missing: $2)"; }
assert_no_dir() { [[ ! -d "$2" ]] && pass "$1" || fail "$1 (should not exist: $2)"; }
assert_grep() { grep -q "$3" "$2" 2>/dev/null && pass "$1" || fail "$1 (grep '$3' failed in $2)"; }
assert_no_grep() { ! grep -q "$3" "$2" 2>/dev/null && pass "$1" || fail "$1 (unexpected match '$3' in $2)"; }

echo "=== test-installer-e2e ==="

# Scenario 1: global install, en lang, all agents
SCENARIO1="$WORK_ROOT/scenario1"
mkdir -p "$SCENARIO1"
HOME="$SCENARIO1" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario1 install exit code"

CLAUDE_BASE="$SCENARIO1/.claude/skills"
assert_dir "scenario1: claude base created" "$CLAUDE_BASE"
assert_no_file "scenario1: no bundle-level companion since 3.0" "$CLAUDE_BASE/SKILL_STYLE.md"
for skill in ssot-preflight ssot-bootstrap ssot-closeout ssot-doctor; do
  assert_file "scenario1: $skill SKILL.md" "$CLAUDE_BASE/$skill/SKILL.md"
  assert_file "scenario1: $skill openai.yaml" "$CLAUDE_BASE/$skill/agents/openai.yaml"
done
for shim in ssot-audit ssot-skill; do
  assert_no_dir "scenario1: $shim omitted on default fresh install" "$CLAUDE_BASE/$shim"
done
assert_dir "scenario1: templates dir flattened" "$CLAUDE_BASE/ssot-bootstrap/assets/templates"
assert_no_dir "scenario1: no en/ subdir in installed templates" "$CLAUDE_BASE/ssot-bootstrap/assets/templates/en"
assert_no_dir "scenario1: no zh/ subdir in installed templates" "$CLAUDE_BASE/ssot-bootstrap/assets/templates/zh"
assert_file "scenario1: root README template present" "$CLAUDE_BASE/ssot-bootstrap/assets/templates/ssot-readme.md"
assert_file "scenario1: memory model reference installed" "$CLAUDE_BASE/ssot-preflight/references/memory-model.md"
for reference in memory-layout writing-memory protection-departure; do
  if cmp -s "$PROJECT_ROOT/skills/ssot-preflight/references/$reference.md" "$CLAUDE_BASE/ssot-preflight/references/$reference.md"; then
    pass "scenario1: $reference reference installed intact"
  else
    fail "scenario1: $reference reference missing or changed"
  fi
done
for reference in bootstrap mining area-mining migration; do
  assert_file "scenario1: $reference reference installed" "$CLAUDE_BASE/ssot-bootstrap/references/$reference.md"
done
# English-content check: should NOT contain CJK characters (python3 — macOS grep lacks -P)
if python3 -c "import sys,re; sys.exit(0 if re.search(r'[一-龥]', open(sys.argv[1], encoding='utf-8').read()) else 1)" "$CLAUDE_BASE/ssot-bootstrap/assets/templates/architecture.md" 2>/dev/null; then
  fail "scenario1: en templates should not contain Chinese"
else
  pass "scenario1: en templates have no Chinese"
fi
assert_file "scenario1: ssot-check.py installed" "$CLAUDE_BASE/ssot-doctor/assets/scripts/ssot-check.py"

# Scenario 2: project install, zh lang, claude only
SCENARIO2="$WORK_ROOT/scenario2"
mkdir -p "$SCENARIO2/project"
HOME="$SCENARIO2" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO2/project' && \"\$BASH\" '$INSTALLER' --non-interactive --agent claude --scope project --lang zh --yes" \
  >/dev/null 2>&1 || fail "scenario2 install exit code"
PROJ_BASE="$SCENARIO2/project/.claude/skills"
assert_dir "scenario2: project skills dir" "$PROJ_BASE"
assert_no_file "scenario2: no bundle-level companion since 3.0" "$PROJ_BASE/SKILL_STYLE.md"
assert_file "scenario2: ssot-preflight installed at project" "$PROJ_BASE/ssot-preflight/SKILL.md"
# zh templates: should contain CJK (use python3 — macOS grep lacks -P)
if python3 -c "import sys,re; sys.exit(0 if re.search(r'[一-龥]', open(sys.argv[1], encoding='utf-8').read()) else 1)" "$PROJ_BASE/ssot-bootstrap/assets/templates/architecture.md" 2>/dev/null; then
  pass "scenario2: zh templates contain Chinese"
else
  fail "scenario2: zh templates expected Chinese content"
fi
# The installed checker must accept an SSOT/README.md built from the installed
# (flattened, translated) template once its placeholders are filled.
mkdir -p "$SCENARIO2/project/SSOT"
sed -e 's/<初建时考察的提交>//' "$PROJ_BASE/ssot-bootstrap/assets/templates/ssot-readme.md" \
  > "$SCENARIO2/project/SSOT/README.md"
assert_grep "scenario2: installed README uses format 4" "$SCENARIO2/project/SSOT/README.md" '^ssot_format: 4$'
for doc in product architecture process gotchas glossary; do
  cp "$PROJ_BASE/ssot-bootstrap/assets/templates/$doc.md" "$SCENARIO2/project/SSOT/$doc.md"
done
mkdir -p "$SCENARIO2/project/SSOT/decisions"
if python3 "$PROJ_BASE/ssot-doctor/assets/scripts/ssot-check.py" "$SCENARIO2/project/SSOT" >"$SCENARIO2/check.log" 2>&1; then
  pass "scenario2: installed checker accepts an SSOT built from installed zh templates"
else
  fail "scenario2: installed checker rejects installed zh templates"
  cat "$SCENARIO2/check.log"
fi

# Scenario 3: multiple agents
SCENARIO3="$WORK_ROOT/scenario3"
mkdir -p "$SCENARIO3"
HOME="$SCENARIO3" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude,codex --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario3 multi-agent install exit code"
assert_file "scenario3: claude installed" "$SCENARIO3/.claude/skills/ssot-preflight/SKILL.md"
assert_file "scenario3: codex installed" "$SCENARIO3/.codex/skills/ssot-preflight/SKILL.md"

# Scenario 4: upgrade scans and re-installs
SCENARIO4="$WORK_ROOT/scenario4"
mkdir -p "$SCENARIO4"
HOME="$SCENARIO4" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes >/dev/null 2>&1
# Touch a sentinel to ensure overwrite happens, and leave the companion file an
# older (pre-3.0) bundle installed, which this bundle no longer ships.
echo "OLD" > "$SCENARIO4/.claude/skills/ssot-preflight/SENTINEL"
printf '%s\n# old style guide\n' '<!-- SSOT-SKILL bundle companion; owned by install.sh -->' \
  > "$SCENARIO4/.claude/skills/SKILL_STYLE.md"
HOME="$SCENARIO4" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO4' && \"\$BASH\" '$INSTALLER' --upgrade" >/dev/null 2>&1 || fail "scenario4 upgrade exit code"
# SKILL.md should still exist after upgrade
assert_file "scenario4: SKILL.md after upgrade" "$SCENARIO4/.claude/skills/ssot-preflight/SKILL.md"
assert_no_file "scenario4: sentinel replaced by upgrade" "$SCENARIO4/.claude/skills/ssot-preflight/SENTINEL"
assert_no_file "scenario4: retired owned companion removed by upgrade" "$SCENARIO4/.claude/skills/SKILL_STYLE.md"

# Scenario 5: uninstall
SCENARIO5="$WORK_ROOT/scenario5"
mkdir -p "$SCENARIO5"
HOME="$SCENARIO5" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes >/dev/null 2>&1
assert_file "scenario5: pre-uninstall SKILL.md exists" "$SCENARIO5/.claude/skills/ssot-preflight/SKILL.md"
HOME="$SCENARIO5" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --uninstall --agent claude --scope global --yes >/dev/null 2>&1 || fail "scenario5 uninstall exit code"
assert_no_dir "scenario5: ssot-preflight removed" "$SCENARIO5/.claude/skills/ssot-preflight"
assert_no_dir "scenario5: ssot-skill removed" "$SCENARIO5/.claude/skills/ssot-skill"
assert_no_file "scenario5: owned companion removed" "$SCENARIO5/.claude/skills/SKILL_STYLE.md"
assert_dir "scenario5: base skills dir preserved" "$SCENARIO5/.claude/skills"

# Scenario 5b: install never touches an unowned shared-root file
SCENARIO5B="$WORK_ROOT/scenario5b"
mkdir -p "$SCENARIO5B/.claude/skills"
printf 'FOREIGN COMPANION\n' > "$SCENARIO5B/.claude/skills/SKILL_STYLE.md"
HOME="$SCENARIO5B" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario5b install exit code"
assert_grep "scenario5b: foreign companion preserved" "$SCENARIO5B/.claude/skills/SKILL_STYLE.md" "FOREIGN COMPANION"
assert_file "scenario5b: install proceeds beside a foreign file" "$SCENARIO5B/.claude/skills/ssot-preflight/SKILL.md"

# Keep the historical ownership signature independent of today's companion
# wording; deriving this fixture from the candidate tests the wrong version.
write_legacy_companion() {
  cat <<'LEGACY_COMPANION'
# SKILL.md Style — the grill-me distillation

This file is the acceptance standard for the *prose body* of every `SKILL.md`
in this bundle.
LEGACY_COMPANION
}

# Scenario 5bb: a pre-marker companion from an old bundle is retired on upgrade
SCENARIO5BB="$WORK_ROOT/scenario5bb"
mkdir -p "$SCENARIO5BB/.claude/skills"
for skill in ssot-preflight ssot-bootstrap ssot-closeout ssot-audit ssot-doctor ssot-skill; do
  mkdir -p "$SCENARIO5BB/.claude/skills/$skill"
  printf '%s\n' "# legacy $skill" > "$SCENARIO5BB/.claude/skills/$skill/SKILL.md"
done
write_legacy_companion > "$SCENARIO5BB/.claude/skills/SKILL_STYLE.md"
HOME="$SCENARIO5BB" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario5bb legacy companion migration exit code"
assert_no_file "scenario5bb: legacy companion retired" "$SCENARIO5BB/.claude/skills/SKILL_STYLE.md"
assert_grep "scenario5bb: legacy skill bundle is upgraded" \
  "$SCENARIO5BB/.claude/skills/ssot-preflight/SKILL.md" \
  "protocol_version: \"$(cat "$PROJECT_ROOT/VERSION" | tr -d '[:space:]')\""

# Scenario 5bc: the legacy title alone never authorizes takeover
SCENARIO5BC="$WORK_ROOT/scenario5bc"
mkdir -p "$SCENARIO5BC/.claude/skills"
write_legacy_companion > "$SCENARIO5BC/.claude/skills/SKILL_STYLE.md"
HOME="$SCENARIO5BC" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario5bc install exit code"
assert_grep "scenario5bc: legacy-looking file without the old bundle is not claimed" \
  "$SCENARIO5BC/.claude/skills/SKILL_STYLE.md" "the grill-me distillation"

# Scenario 5c: uninstall preserves a companion replaced by another owner
SCENARIO5C="$WORK_ROOT/scenario5c"
mkdir -p "$SCENARIO5C"
HOME="$SCENARIO5C" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes >/dev/null 2>&1
printf 'FOREIGN AFTER INSTALL\n' > "$SCENARIO5C/.claude/skills/SKILL_STYLE.md"
HOME="$SCENARIO5C" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --uninstall --agent claude --scope global --yes >/dev/null 2>&1 || fail "scenario5c uninstall exit code"
assert_grep "scenario5c: uninstall preserves foreign companion" "$SCENARIO5C/.claude/skills/SKILL_STYLE.md" "FOREIGN AFTER INSTALL"

# Scenario 6: --version
VERSION_OUTPUT="$("$BASH" "$INSTALLER" --version 2>&1)"
EXPECTED_VERSION="$(cat "$PROJECT_ROOT/VERSION" 2>/dev/null | tr -d '[:space:]')"
if [[ -n "$EXPECTED_VERSION" && "$VERSION_OUTPUT" == *"$EXPECTED_VERSION"* ]]; then
  pass "scenario6: --version prints $EXPECTED_VERSION"
else
  fail "scenario6: --version output ('$VERSION_OUTPUT')"
fi

# Scenario 7: --help
HELP_OUTPUT="$("$BASH" "$INSTALLER" --help 2>&1)"
if [[ "$HELP_OUTPUT" == *"USAGE"* || "$HELP_OUTPUT" == *"usage"* ]]; then
  pass "scenario7: --help has USAGE section"
else
  fail "scenario7: --help missing USAGE"
fi

# Scenario 8: non-interactive missing args should fail
SCENARIO8_OUT="$(SSOT_NONINTERACTIVE=1 "$BASH" "$INSTALLER" 2>&1)"
SCENARIO8_RC=$?
if [[ $SCENARIO8_RC -ne 0 ]]; then
  pass "scenario8: non-interactive without args exits non-zero"
else
  fail "scenario8: non-interactive should fail without args"
fi

# Scenario 9: legacy alias --agent claude resolves to claude-code
SCENARIO9="$WORK_ROOT/scenario9"
mkdir -p "$SCENARIO9/project"
HOME="$SCENARIO9" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO9/project' && \"\$BASH\" '$INSTALLER' --non-interactive --agent claude --scope project --lang en --yes" \
  >/dev/null 2>&1 || fail "scenario9 alias install exit code"
assert_file "scenario9: alias claude resolved to claude-code → .claude/skills" "$SCENARIO9/project/.claude/skills/ssot-preflight/SKILL.md"

# Scenario 10: install new Vercel-aligned agent (gemini-cli → .agents/skills)
SCENARIO10="$WORK_ROOT/scenario10"
mkdir -p "$SCENARIO10/project"
HOME="$SCENARIO10" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO10/project' && \"\$BASH\" '$INSTALLER' --non-interactive --agent gemini-cli --scope project --lang en --yes" \
  >/dev/null 2>&1 || fail "scenario10 gemini-cli install exit code"
assert_file "scenario10: gemini-cli project install at .agents/skills" "$SCENARIO10/project/.agents/skills/ssot-preflight/SKILL.md"

# Scenario 11: dedup for agents sharing the same install path
SCENARIO11="$WORK_ROOT/scenario11"
mkdir -p "$SCENARIO11/project"
SCEN11_LOG="$(HOME="$SCENARIO11" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO11/project' && \"\$BASH\" '$INSTALLER' --non-interactive --agent cline,dexto,loaf --scope project --lang en --yes" 2>&1)"
assert_file "scenario11: dedup installs once at shared path" "$SCENARIO11/project/.agents/skills/ssot-preflight/SKILL.md"
if echo "$SCEN11_LOG" | grep -qi "skipping"; then
  pass "scenario11: dedup warning emitted"
else
  fail "scenario11: expected 'skipping' dedup warning"
fi

# Scenario 12: --list-agents prints 65+ agents including claude-code and gemini-cli
LIST_OUTPUT="$("$BASH" "$INSTALLER" --list-agents 2>&1)"
LIST_COUNT="$(echo "$LIST_OUTPUT" | grep -cE '^  [a-z][a-z0-9_-]+ +' || echo 0)"
if [[ "$LIST_COUNT" -ge 60 ]]; then
  pass "scenario12: --list-agents prints $LIST_COUNT agents (>=60)"
else
  fail "scenario12: --list-agents printed $LIST_COUNT agents (expected >=60)"
fi
if echo "$LIST_OUTPUT" | grep -qE '^  claude-code '; then
  pass "scenario12: --list-agents includes claude-code"
else
  fail "scenario12: --list-agents missing claude-code"
fi
if echo "$LIST_OUTPUT" | grep -qE '^  gemini-cli '; then
  pass "scenario12: --list-agents includes gemini-cli"
else
  fail "scenario12: --list-agents missing gemini-cli"
fi

# Scenario 13: promptscript has no global install location — must fail loudly
SCENARIO13="$WORK_ROOT/scenario13"
mkdir -p "$SCENARIO13"
HOME="$SCENARIO13" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent promptscript --scope global --lang en --yes \
  >/dev/null 2>&1
SCEN13_RC=$?
if [[ $SCEN13_RC -ne 0 ]]; then
  pass "scenario13: promptscript global install exits non-zero"
else
  fail "scenario13: promptscript global install should fail"
fi

# Scenario 14: --quickstart with SSOT_AGENT env autodetect → project install
SCENARIO14="$WORK_ROOT/scenario14"
mkdir -p "$SCENARIO14/project"
SCEN14_LOG="$(HOME="$SCENARIO14" SOURCE_DIR="$PROJECT_ROOT" SSOT_AGENT=claude-code \
  "$BASH" -c "cd '$SCENARIO14/project' && \"\$BASH\" '$INSTALLER' --quickstart" 2>&1)"
SCEN14_RC=$?
if [[ $SCEN14_RC -eq 0 ]]; then
  pass "scenario14: --quickstart with SSOT_AGENT=claude-code exits 0"
else
  fail "scenario14: --quickstart exit code ($SCEN14_RC); log: $SCEN14_LOG"
fi
assert_file "scenario14: project install landed at .claude/skills" "$SCENARIO14/project/.claude/skills/ssot-preflight/SKILL.md"
assert_no_dir "scenario14: legacy ssot-skill shim omitted on fresh quickstart" "$SCENARIO14/project/.claude/skills/ssot-skill"
if echo "$SCEN14_LOG" | grep -q "also install globally"; then
  pass "scenario14: post-install prints global install hint"
else
  fail "scenario14: missing 'also install globally' hint"
fi

# Scenario 15: --quickstart with CLAUDECODE=1 signature env (no SSOT_AGENT)
SCENARIO15="$WORK_ROOT/scenario15"
mkdir -p "$SCENARIO15/project"
SCEN15_LOG="$(HOME="$SCENARIO15" SOURCE_DIR="$PROJECT_ROOT" CLAUDECODE=1 \
  "$BASH" -c "unset SSOT_AGENT; cd '$SCENARIO15/project' && \"\$BASH\" '$INSTALLER' --quickstart" 2>&1)"
SCEN15_RC=$?
if [[ $SCEN15_RC -eq 0 ]]; then
  pass "scenario15: --quickstart with CLAUDECODE=1 exits 0"
else
  fail "scenario15: --quickstart exit code ($SCEN15_RC); log: $SCEN15_LOG"
fi
assert_file "scenario15: project install landed at .claude/skills via CLAUDECODE=1" "$SCENARIO15/project/.claude/skills/ssot-preflight/SKILL.md"

# Scenario 16: --quickstart --scope global → global install, no project hint
SCENARIO16="$WORK_ROOT/scenario16"
mkdir -p "$SCENARIO16"
SCEN16_LOG="$(HOME="$SCENARIO16" SOURCE_DIR="$PROJECT_ROOT" SSOT_AGENT=claude-code \
  "$BASH" "$INSTALLER" --quickstart --scope global 2>&1)"
SCEN16_RC=$?
if [[ $SCEN16_RC -eq 0 ]]; then
  pass "scenario16: --quickstart --scope global exits 0"
else
  fail "scenario16: --quickstart --scope global exit code ($SCEN16_RC); log: $SCEN16_LOG"
fi
assert_file "scenario16: global install landed at \$HOME/.claude/skills" "$SCENARIO16/.claude/skills/ssot-preflight/SKILL.md"
if echo "$SCEN16_LOG" | grep -q "also install globally"; then
  fail "scenario16: global scope should NOT print 'also install globally' hint"
else
  pass "scenario16: global scope omits project-only hint"
fi

# Scenario 17: no tty + no flag → actionable die message
SCENARIO17="$WORK_ROOT/scenario17"
mkdir -p "$SCENARIO17/project"
# Closing stdin (< /dev/null) AND running outside a tty simulates curl|bash without /dev/tty.
SCEN17_LOG="$(HOME="$SCENARIO17" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO17/project' && \"\$BASH\" '$INSTALLER' < /dev/null" 2>&1)"
SCEN17_RC=$?
if [[ $SCEN17_RC -ne 0 ]]; then
  pass "scenario17: no-tty no-flag invocation exits non-zero"
else
  fail "scenario17: should fail without flags + no tty"
fi
if echo "$SCEN17_LOG" | grep -q "no tty available"; then
  pass "scenario17: error mentions 'no tty available'"
else
  fail "scenario17: missing 'no tty available' in error; log: $SCEN17_LOG"
fi
if echo "$SCEN17_LOG" | grep -q -- "--quickstart"; then
  pass "scenario17: error suggests --quickstart"
else
  fail "scenario17: missing --quickstart suggestion; log: $SCEN17_LOG"
fi
if echo "$SCEN17_LOG" | grep -q -- "--agent"; then
  pass "scenario17: error suggests --agent"
else
  fail "scenario17: missing --agent suggestion; log: $SCEN17_LOG"
fi

# Scenario 18: generated caches in source are never copied into installs
SCENARIO18="$WORK_ROOT/scenario18"
FAKE_SRC="$WORK_ROOT/fake-src"
mkdir -p "$SCENARIO18" "$FAKE_SRC"
cp -R "$PROJECT_ROOT/skills" "$FAKE_SRC/skills"
cp "$PROJECT_ROOT/VERSION" "$FAKE_SRC/VERSION"
mkdir -p "$FAKE_SRC/skills/ssot-doctor/assets/scripts/__pycache__"
printf 'junk\n' > "$FAKE_SRC/skills/ssot-doctor/assets/scripts/__pycache__/x.cpython-312.pyc"
printf 'junk\n' > "$FAKE_SRC/skills/ssot-preflight/.DS_Store"
HOME="$SCENARIO18" SOURCE_DIR="$FAKE_SRC" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario18 install exit code"
assert_file "scenario18: install from fake source works" "$SCENARIO18/.claude/skills/ssot-preflight/SKILL.md"
if find "$SCENARIO18/.claude/skills" \( -name "__pycache__" -o -name "*.pyc" -o -name ".DS_Store" \) | grep -q .; then
  fail "scenario18: generated cache files leaked into install"
else
  pass "scenario18: __pycache__/.DS_Store excluded from install"
fi

# Scenario 19: upgrade selection is read-only here, with isolated registry paths.
# In particular, --scope project must never select a global installation.
SCENARIO19="$WORK_ROOT/scenario19"
mkdir -p "$SCENARIO19"
if SSOT_TEST_INSTALLER="$INSTALLER" SSOT_TEST_ROOT="$SCENARIO19" "$BASH" <<'SH' >"$SCENARIO19/check.log" 2>&1
source <(sed '/^main "\$@"$/d' "$SSOT_TEST_INSTALLER")
cd "$SSOT_TEST_ROOT"
ALL_AGENTS=(claude-code codex cursor)
AGENT_LABELS=([claude-code]=Claude [codex]=Codex [cursor]=Cursor)
AGENT_PROJECT_BASES=([claude-code]=.claude/skills [codex]=.agents/skills [cursor]=.agents/skills)
AGENT_GLOBAL_BASES=([claude-code]="$PWD/global/claude" [codex]="$PWD/global/shared" [cursor]="$PWD/global/shared")
for base in .claude/skills .agents/skills global/claude global/shared; do
  mkdir -p "$base/ssot-preflight"
done
ARG_AGENT=codex
ARG_SCOPE=project
scan_upgrade_targets
[[ ${#UPGRADE_ROWS[@]} -eq 1 && "${UPGRADE_ROWS[0]}" == codex\|project\|* ]]
ARG_AGENT=claude
ARG_SCOPE=global
scan_upgrade_targets
[[ ${#UPGRADE_ROWS[@]} -eq 1 && "${UPGRADE_ROWS[0]}" == claude-code\|global\|* ]]
ARG_AGENT=""
ARG_SCOPE=""
scan_upgrade_targets
[[ ${#UPGRADE_ROWS[@]} -eq 4 ]]
# A directory symlink is also one physical installation.
ln -s .agents .cursor-alias
AGENT_PROJECT_BASES[cursor]=.cursor-alias/skills
ARG_SCOPE=project
scan_upgrade_targets
[[ ${#UPGRADE_ROWS[@]} -eq 2 ]]
SH
then
  pass "scenario19: upgrade honors scope/agent/alias and visits shared paths once"
else
  fail "scenario19: upgrade selection or physical-path deduplication is wrong"
fi

# Scenario 20: multiple detected agents are not evidence of the active agent.
SCENARIO20="$WORK_ROOT/scenario20"
mkdir -p "$SCENARIO20"
if env -i PATH="$PATH" SSOT_TEST_INSTALLER="$INSTALLER" "$BASH" <<'SH' >"$SCENARIO20/check.log" 2>&1
source <(sed '/^main "\$@"$/d' "$SSOT_TEST_INSTALLER")
DETECTED_AGENTS=(claude-code codex)
if autodetect_agent; then exit 1; fi
DETECTED_AGENTS=(codex)
[[ "$(autodetect_agent)" == codex ]]
DETECTED_AGENTS=(claude-code codex)
CLAUDECODE=1
[[ "$(autodetect_agent)" == claude-code ]]
SH
then
  pass "scenario20: ambiguous detection fails; unique and active-agent detection work"
else
  fail "scenario20: quickstart silently chooses among multiple detected agents"
fi

# Scenario 21: a downloaded installer can clone without GNU timeout (macOS),
# and removes its fetched source and staging directories after success/failure.
SCENARIO21="$WORK_ROOT/scenario21"
mkdir -p "$SCENARIO21/bin" "$SCENARIO21/tmp" "$SCENARIO21/project" "$SCENARIO21/source"
cp "$INSTALLER" "$SCENARIO21/install.sh"
# Clone a snapshot of the working tree, not HEAD: the downloaded installer and
# its source bundle must describe the same candidate before it is committed.
cp -R "$PROJECT_ROOT/skills" "$SCENARIO21/source/skills"
cp -R "$PROJECT_ROOT/tools" "$SCENARIO21/source/tools"
cp "$PROJECT_ROOT/VERSION" "$SCENARIO21/source/VERSION"
git -C "$SCENARIO21/source" init -q
git -C "$SCENARIO21/source" symbolic-ref HEAD refs/heads/main
git -C "$SCENARIO21/source" add skills tools VERSION
git -C "$SCENARIO21/source" -c core.hooksPath=/dev/null -c commit.gpgsign=false \
  -c user.name=SSOT-test -c user.email=ssot-test@example.invalid commit -qm 'installer source fixture'
ln -s "$BASH" "$SCENARIO21/bin/bash"
for utility in git dirname mkdir mktemp rm tr cp mv ln cat tput head grep awk sed find basename tar curl chmod python3; do
  ln -s "$(command -v "$utility")" "$SCENARIO21/bin/$utility"
done
if (cd "$SCENARIO21/project" && env -u SOURCE_DIR PATH="$SCENARIO21/bin" TMPDIR="$SCENARIO21/tmp" \
  SSOT_CONTEXT_REPO_URL="$SCENARIO21/source" SSOT_SKILL_REPO_URL="$SCENARIO21/must-not-be-used" "$BASH" "$SCENARIO21/install.sh" \
  --quickstart --agent claude-code --scope project --lang en) >"$SCENARIO21/check.log" 2>&1; then
  pass "scenario21: new source override wins over legacy override without GNU timeout"
else
  fail "scenario21: fetched-source installation failed without GNU timeout"
  cat "$SCENARIO21/check.log"
fi
assert_file "scenario21: fetched bundle installed" "$SCENARIO21/project/.claude/skills/ssot-preflight/SKILL.md"
if [[ -z "$(find "$SCENARIO21/tmp" -mindepth 1 -print -quit)" ]]; then
  pass "scenario21: fetched source is cleaned up"
else
  fail "scenario21: fetched source leaked after installation"
fi
if [[ -f "$SCENARIO21/project/.claude/skills/ssot-preflight/SKILL.md" ]]; then
  cp "$SCENARIO21/project/.claude/skills/ssot-preflight/SKILL.md" "$SCENARIO21/before.md"
  # Fail while staging a replacement, before any installed skill is removed.
  rm "$SCENARIO21/bin/cp"
  printf '#!/bin/sh\nexit 73\n' > "$SCENARIO21/bin/cp"
  chmod +x "$SCENARIO21/bin/cp"
  if (cd "$SCENARIO21/project" && env -u SOURCE_DIR PATH="$SCENARIO21/bin" TMPDIR="$SCENARIO21/tmp" \
    SSOT_SKILL_REPO_URL="$SCENARIO21/source" "$BASH" "$SCENARIO21/install.sh" \
    --quickstart --agent claude-code --scope project --lang en) >"$SCENARIO21/failure.log" 2>&1; then
    fail "scenario21: failed staging must not report success"
  else
    pass "scenario21: staging failure is reported"
  fi
  if cmp -s "$SCENARIO21/before.md" "$SCENARIO21/project/.claude/skills/ssot-preflight/SKILL.md" &&
     [[ -z "$(find "$SCENARIO21/tmp" -mindepth 1 -print -quit)" ]] &&
     [[ -z "$(find "$SCENARIO21/project" -name '.ssot-skill-install.*' -print -quit)" ]]; then
    pass "scenario21: staging failure preserves installed content and cleans temporary files"
  else
    fail "scenario21: staging failure damaged content or leaked temporary files"
  fi
fi

# Scenario 22: exercise the real scoped update/removal commands. All selected
# writable locations are temporary; no user-global installation may be touched.
SCENARIO22="$WORK_ROOT/scenario22"
mkdir -p "$SCENARIO22/project/SSOT" "$SCENARIO22/project/.agents/skills/ssot-preflight" \
  "$SCENARIO22/global/skills/ssot-preflight" "$SCENARIO22/project/.claude/skills/other-skill"
printf 'project documentation\n' > "$SCENARIO22/project/SSOT/README.md"
printf 'user instructions\n' > "$SCENARIO22/project/AGENTS.md"
printf 'other agent\n' > "$SCENARIO22/project/.agents/skills/ssot-preflight/SKILL.md"
printf 'global install\n' > "$SCENARIO22/global/skills/ssot-preflight/SKILL.md"
printf 'other skill\n' > "$SCENARIO22/project/.claude/skills/other-skill/SKILL.md"
if (cd "$SCENARIO22/project" && SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --quickstart --agent claude-code --scope project --lang zh) >"$SCENARIO22/install.log" 2>&1; then
  printf 'old bundle\n' > "$SCENARIO22/project/.claude/skills/ssot-preflight/SENTINEL"
  if (cd "$SCENARIO22/project" && SOURCE_DIR="$PROJECT_ROOT" CLAUDE_CONFIG_DIR="$SCENARIO22/global" \
    "$BASH" "$INSTALLER" --upgrade --agent claude --scope project) >"$SCENARIO22/upgrade.log" 2>&1; then
    pass "scenario22: scoped upgrade succeeds with an agent alias"
  else
    fail "scenario22: scoped upgrade failed"
    cat "$SCENARIO22/upgrade.log"
  fi
  assert_no_file "scenario22: selected bundle refreshed" "$SCENARIO22/project/.claude/skills/ssot-preflight/SENTINEL"
  if cmp -s "$PROJECT_ROOT/skills/ssot-bootstrap/assets/templates/zh/ssot-readme.md" \
    "$SCENARIO22/project/.claude/skills/ssot-bootstrap/assets/templates/ssot-readme.md"; then
    pass "scenario22: upgrade preserves installed template language"
  else
    fail "scenario22: upgrade changed template language"
  fi
  assert_grep "scenario22: global install untouched" "$SCENARIO22/global/skills/ssot-preflight/SKILL.md" '^global install$'
  assert_grep "scenario22: other agent untouched" "$SCENARIO22/project/.agents/skills/ssot-preflight/SKILL.md" '^other agent$'
  if (cd "$SCENARIO22/project" && "$BASH" "$INSTALLER" --uninstall --agent claude --scope project --yes) \
    >"$SCENARIO22/uninstall.log" 2>&1; then
    pass "scenario22: scoped uninstall succeeds"
  else
    fail "scenario22: scoped uninstall failed"
  fi
  assert_no_dir "scenario22: selected bundle removed" "$SCENARIO22/project/.claude/skills/ssot-preflight"
  assert_grep "scenario22: project documentation preserved" "$SCENARIO22/project/SSOT/README.md" '^project documentation$'
  assert_grep "scenario22: user instructions preserved" "$SCENARIO22/project/AGENTS.md" '^user instructions$'
  assert_grep "scenario22: unrelated skill preserved" "$SCENARIO22/project/.claude/skills/other-skill/SKILL.md" '^other skill$'
else
  fail "scenario22: setup install failed"
  cat "$SCENARIO22/install.log"
fi
if "$BASH" "$INSTALLER" --uninstall --agent promptscript --scope global --yes >"$SCENARIO22/unsupported.log" 2>&1; then
  fail "scenario22: unsupported global removal must fail without a target"
else
  pass "scenario22: unsupported global removal is rejected"
fi
if (cd "$SCENARIO22/project" && "$BASH" "$INSTALLER" --upgrade --agent nonexistent-agent --scope project) \
  >"$SCENARIO22/invalid.log" 2>&1; then
  fail "scenario22: invalid upgrade agent must fail"
else
  pass "scenario22: invalid upgrade agent is rejected"
fi
"$BASH" "$INSTALLER" --list-agents >"$SCENARIO22/agents.log" 2>&1
assert_grep "scenario22: agent listing includes project paths" "$SCENARIO22/agents.log" 'PROJECT PATH'

# Scenario 23: installation and bootstrap must deliver the same instructions.
# These are output/packaging checks; prompt behavior is reviewed separately.
SCENARIO23="$WORK_ROOT/scenario23"
mkdir -p "$SCENARIO23"
if python3 - "$PROJECT_ROOT" "$SCENARIO23" <<'PY'
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

root, work = map(Path, sys.argv[1:])
begin, end = '<!-- SSOT-CONTEXT:BEGIN -->', '<!-- SSOT-CONTEXT:END -->'
source = work / 'source'
shutil.copytree(root / 'skills', source / 'skills')
shutil.copy2(root / 'VERSION', source / 'VERSION')
templates = source / 'skills/ssot-bootstrap/assets/templates'

def block(text):
    assert text.count(begin) == text.count(end) == 1
    return text[text.index(begin):text.index(end) + len(end)]

def run(project, label, *args):
    result = subprocess.run(
        [os.environ['BASH_BIN'], str(root / 'install.sh'), *args, '--agent', 'codex', '--scope', 'project'],
        cwd=project, env=dict(os.environ, SOURCE_DIR=str(source)),
        text=True, capture_output=True, timeout=30,
    )
    (work / (label + '.log')).write_text(result.stdout + result.stderr)
    return result

def snapshot(directory):
    return {
        str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in directory.rglob('*') if path.is_file()
    }

for lang in ('en', 'zh'):
    project = work / lang
    project.mkdir()
    (project / 'AGENTS.md').write_text('# Existing instructions\nKeep the project rules.\n')
    (project / 'CLAUDE.md').symlink_to('AGENTS.md')
    original_instructions = (project / 'AGENTS.md').read_bytes()
    template = templates / lang / 'adapter-thin.md'
    expected = block(template.read_text())
    assert len(template.read_text().splitlines()) <= 50
    for route in ('preflight', 'bootstrap', 'closeout', 'doctor'):
        assert ('$ssot-' + route) in expected, route
    assert 'SSOT-generated' not in expected and '<project-name>' not in expected and '<项目名>' not in expected
    for action in ('install', 'upgrade'):
        args = ('--quickstart', '--lang', lang) if action == 'install' else ('--upgrade',)
        result = run(project, lang + '-' + action, *args)
        assert result.returncode == 0, result.stdout + result.stderr
        assert block(result.stdout) == expected, (lang, action, 'printed instructions differ')
        installed = project / '.agents/skills/ssot-bootstrap/assets/templates/adapter-thin.md'
        assert block(installed.read_text()) == expected, (lang, action, 'bootstrap instructions differ')
        assert (project / 'AGENTS.md').read_bytes() == original_instructions
        assert (project / 'CLAUDE.md').is_symlink()
        assert not (project / 'SSOT').exists()
    print('  verified: ' + lang + ' install/upgrade output equals bootstrap instructions; existing entry files preserved')

# Invalid instructions must fail before replacing any installed file.
project = work / 'en'
installed_before = snapshot(project / '.agents/skills')
template = templates / 'en/adapter-thin.md'
original = template.read_text()
invalid = {
    'missing-block': original.replace(block(original), ''),
    'unclosed-block': original.replace(end, ''),
    'duplicate-block': original + '\n' + block(original),
    'empty-block': original.replace(block(original), begin + '\n' + end),
    'missing-route': original.replace('$ssot-closeout', 'removed-route'),
}
for label, content in invalid.items():
    template.write_text(content)
    result = run(project, label, '--upgrade')
    assert result.returncode != 0, label + ' should fail'
    assert 'instruction block' in result.stderr, result.stderr
    assert snapshot(project / '.agents/skills') == installed_before, label + ' changed existing installation'
    assert not list((project / '.agents/skills').glob('.ssot-skill-install.*'))
    print('  verified: ' + label + ' rejects upgrade and preserves installed files')
template.write_text(original)

# Flat sources (such as an installed bundle) use the same extraction path.
flat = work / 'flat-templates'
shutil.copytree(templates / 'en', flat)
shutil.rmtree(templates)
shutil.move(str(flat), str(templates))
result = run(project, 'flat-source', '--upgrade')
assert result.returncode == 0, result.stdout + result.stderr
assert block(result.stdout) == block(original)
print('  verified: flat template source retains the shared instructions')
PY
then
  pass "scenario23: shared instructions survive install/upgrade and reject malformed sources safely"
else
  fail "scenario23: instruction output, template parity, or failure preservation is wrong"
fi

# Scenario 24: --ref installs a tagged generation instead of main. The fixture
# repository has an older tagged bundle (different protocol version, still
# shipping the pre-3.0 companion file) and the current bundle on main.
SCENARIO24="$WORK_ROOT/scenario24"
REF_SRC="$SCENARIO24/source"
mkdir -p "$REF_SRC" "$SCENARIO24/home"
cp -R "$PROJECT_ROOT/skills" "$REF_SRC/skills"
cp "$PROJECT_ROOT/VERSION" "$REF_SRC/VERSION"
for lang in en zh; do
  sed -i.bak 's/SSOT-CONTEXT:/SSOT-SKILL:/g' "$REF_SRC/skills/ssot-bootstrap/assets/templates/$lang/adapter-thin.md"
  rm -f "$REF_SRC/skills/ssot-bootstrap/assets/templates/$lang/adapter-thin.md.bak"
done
sed -i.bak 's/protocol_version: "[^"]*"/protocol_version: "2.99-fixture"/' "$REF_SRC/skills/ssot-preflight/SKILL.md"
rm -f "$REF_SRC/skills/ssot-preflight/SKILL.md.bak"
printf '%s\n# old style guide\n' '<!-- SSOT-SKILL bundle companion; owned by install.sh -->' > "$REF_SRC/skills/SKILL_STYLE.md"
git -C "$REF_SRC" init -q
git -C "$REF_SRC" symbolic-ref HEAD refs/heads/main
REF_GIT=(git -C "$REF_SRC" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=SSOT-test -c user.email=ssot-test@example.invalid)
"${REF_GIT[@]}" add -A && "${REF_GIT[@]}" commit -qm 'old generation' && "${REF_GIT[@]}" tag old-gen
sed -i.bak 's/protocol_version: "[^"]*"/protocol_version: "3.99-fixture"/' "$REF_SRC/skills/ssot-preflight/SKILL.md"
rm -f "$REF_SRC/skills/ssot-preflight/SKILL.md.bak"
"${REF_GIT[@]}" add -A && "${REF_GIT[@]}" commit -qm 'v3 generation' && "${REF_GIT[@]}" tag v3-gen
sed -i.bak 's/protocol_version: "[^"]*"/protocol_version: "4.99-fixture"/' "$REF_SRC/skills/ssot-preflight/SKILL.md"
rm -f "$REF_SRC/skills/ssot-preflight/SKILL.md.bak"
"${REF_GIT[@]}" add skills/ssot-preflight/SKILL.md && "${REF_GIT[@]}" commit -qm 'v4 generation' && "${REF_GIT[@]}" tag v4-gen
rm -rf "$REF_SRC/skills" && cp -R "$PROJECT_ROOT/skills" "$REF_SRC/skills"
"${REF_GIT[@]}" add -A && "${REF_GIT[@]}" commit -qm 'current generation'
CURRENT_VERSION="$(tr -d '[:space:]' < "$PROJECT_ROOT/VERSION")"

ref_install() { # $1=project dir, rest=extra args
  local project="$1"; shift
  mkdir -p "$project"
  (cd "$project" && env -u SOURCE_DIR HOME="$SCENARIO24/home" SSOT_SKILL_REPO_URL="$REF_SRC" \
    "$BASH" "$INSTALLER" --non-interactive --agent claude-code --scope project --lang en --yes "$@")
}
if ref_install "$SCENARIO24/tagged" --ref old-gen >"$SCENARIO24/tagged.log" 2>&1; then
  pass "scenario24: --ref <tag> install succeeds"
else
  fail "scenario24: --ref <tag> install failed"; cat "$SCENARIO24/tagged.log"
fi
assert_grep "scenario24: --ref installs the tagged protocol" \
  "$SCENARIO24/tagged/.claude/skills/ssot-preflight/SKILL.md" 'protocol_version: "2.99-fixture"'
assert_grep "scenario24: a tagged bundle's companion is still installed" \
  "$SCENARIO24/tagged/.claude/skills/SKILL_STYLE.md" "owned by install.sh"
ref_install "$SCENARIO24/default" >"$SCENARIO24/default.log" 2>&1 || fail "scenario24: default install failed"
assert_grep "scenario24: without --ref, main is installed" \
  "$SCENARIO24/default/.claude/skills/ssot-preflight/SKILL.md" "protocol_version: \"$CURRENT_VERSION\""
ref_install "$SCENARIO24/tagged" --ref main >"$SCENARIO24/back.log" 2>&1 || fail "scenario24: moving back to main failed"
assert_grep "scenario24: replacing 2.x with current format prints the upgrade note" "$SCENARIO24/back.log" "read-only for agents until migrated"
assert_no_file "scenario24: moving from the tag to main retires the companion" \
  "$SCENARIO24/tagged/.claude/skills/SKILL_STYLE.md"
ref_install "$SCENARIO24/legacy-chain" --ref old-gen >"$SCENARIO24/chain-old.log" 2>&1 || fail "scenario24: chain setup failed"
ref_install "$SCENARIO24/legacy-chain" --ref v3-gen >"$SCENARIO24/chain-v3.log" 2>&1 || fail "scenario24: legacy 2-to-3 upgrade failed"
assert_grep "scenario24: legacy 2-to-3 warning preserved" "$SCENARIO24/chain-v3.log" "read-only for agents until migrated"
ref_install "$SCENARIO24/legacy-chain" --ref main >"$SCENARIO24/chain-v4.log" 2>&1 || fail "scenario24: 3-to-4 upgrade failed"
assert_grep "scenario24: legacy-to-current warns about old memory" "$SCENARIO24/chain-v4.log" "v2 or v3 SSOT are read-only"
ref_install "$SCENARIO24/development-v4" --ref v4-gen >"$SCENARIO24/chain-dev4.log" 2>&1 || fail "scenario24: development v4 setup failed"
ref_install "$SCENARIO24/development-v4" --ref main >"$SCENARIO24/chain-dev-current.log" 2>&1 || fail "scenario24: development v4 upgrade failed"
if grep -q "read-only for agents until migrated" "$SCENARIO24/chain-dev-current.log"; then
  fail "scenario24: existing development format 4 must not receive a migration requirement"
else
  pass "scenario24: development format 4 keeps normal upkeep without migration"
fi
ref_install "$SCENARIO24/legacy-chain" --ref main >"$SCENARIO24/chain-same.log" 2>&1 || fail "scenario24: same-major reinstall failed"
if grep -q 'read-only for agents until migrated' "$SCENARIO24/chain-same.log"; then
  fail "scenario24: same-major reinstall emits a migration warning"
else
  pass "scenario24: same-major reinstall omits the migration warning"
fi
if ref_install "$SCENARIO24/bad" --ref 'old-gen;rm -rf /' >"$SCENARIO24/bad.log" 2>&1; then
  fail "scenario24: an invalid --ref must be rejected"
else
  assert_grep "scenario24: invalid --ref is explained" "$SCENARIO24/bad.log" "invalid --ref"
fi
assert_no_dir "scenario24: rejected --ref installs nothing" "$SCENARIO24/bad/.claude/skills/ssot-preflight"
if (cd "$SCENARIO24" && SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --non-interactive --agent claude-code \
  --scope project --lang en --yes --ref old-gen) >"$SCENARIO24/conflict.log" 2>&1; then
  fail "scenario24: --ref with SOURCE_DIR must be rejected"
else
  assert_grep "scenario24: --ref/SOURCE_DIR conflict is explained" "$SCENARIO24/conflict.log" "cannot be combined"
fi
# Run from a local checkout: an explicit --ref must not fall back to it.
mkdir -p "$SCENARIO24/checkout"
cp "$INSTALLER" "$SCENARIO24/checkout/install.sh"
cp -R "$PROJECT_ROOT/skills" "$SCENARIO24/checkout/skills"
mkdir -p "$SCENARIO24/from-checkout"
if (cd "$SCENARIO24/from-checkout" && env -u SOURCE_DIR HOME="$SCENARIO24/home" SSOT_SKILL_REPO_URL="$REF_SRC" \
  "$BASH" "$SCENARIO24/checkout/install.sh" --non-interactive --agent claude-code --scope project --lang en --yes \
  --ref old-gen) >"$SCENARIO24/checkout.log" 2>&1; then
  assert_grep "scenario24: --ref from a local checkout still fetches the ref" \
    "$SCENARIO24/from-checkout/.claude/skills/ssot-preflight/SKILL.md" 'protocol_version: "2.99-fixture"'
else
  fail "scenario24: --ref from a local checkout failed"; cat "$SCENARIO24/checkout.log"
fi

# Scenario 25: upgrading skills never migrates consumer knowledge or rewrites
# integration callers, even when the old bundle's executable disappears.
SCENARIO25="$WORK_ROOT/scenario25"
ref_install "$SCENARIO25" --ref v3-gen >"$SCENARIO24/preservation-setup.log" 2>&1 || fail "scenario25: old bundle setup failed"
if python3 - "$SCENARIO25" "$INSTALLER" "$REF_SRC" "$SCENARIO24/home" <<'PY'
import hashlib
import os
from pathlib import Path
import subprocess
import sys

project, installer, source, home = map(Path, sys.argv[1:])
files = {
    'SSOT/README.md': '---\nssot_format: 3\nlanguage: zh-CN\n---\n# 旧项目\n\n已确认约束与候选规则必须保留。\n',
    'SSOT/decisions/original.md': '# 决定\n\n用户原话、范围、拒绝理由与后续部分更正。\n',
    'SSOT/BOOTSTRAP.md': '# 迁移进行中\n\n保留当前进度，升级技能不代表迁移完成。\n',
    'AGENTS.md': '# Project rules\n\nKeep unrelated rules.\n\n<!-- SSOT-SKILL:BEGIN -->\nOld workflow\n<!-- SSOT-SKILL:END -->\n',
    'read-memory.sh': '#!/bin/sh\npython3 .claude/skills/ssot-preflight/assets/scripts/read-context.py SSOT/README.md\n',
}
for name, text in files.items():
    path = project / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
(project / 'CLAUDE.md').symlink_to('AGENTS.md')
retired = project / '.claude/skills/ssot-preflight/assets/scripts/read-context.py'
retired.parent.mkdir(parents=True, exist_ok=True)
retired.write_text('# old reader integration\n')
before = {name: hashlib.sha256((project / name).read_bytes()).hexdigest() for name in files}
env = dict(os.environ, HOME=str(home), SSOT_SKILL_REPO_URL=str(source))
env.pop('SOURCE_DIR', None)
result = subprocess.run([os.environ['BASH_BIN'], str(installer), '--upgrade', '--agent', 'claude-code',
                         '--scope', 'project', '--ref', 'main'], cwd=project, env=env,
                        capture_output=True, text=True)
assert result.returncode == 0, result.stdout + result.stderr
assert before == {name: hashlib.sha256((project / name).read_bytes()).hexdigest() for name in files}
assert (project / 'CLAUDE.md').is_symlink() and os.readlink(project / 'CLAUDE.md') == 'AGENTS.md'
assert not retired.exists(), 'a retired executable must not survive inside a replaced skill'
assert 'ssot_format: 3' in (project / 'SSOT/README.md').read_text()
print('  verified: upgrade preserves memory, progress, shared wiring and integration callers')
PY
then
  pass "scenario25: bundle upgrade preserves consumer state and removes retired tool files"
else
  fail "scenario25: upgrade rewrote consumer state or retained a retired tool"
fi

echo
# Scenario 26: Antigravity App and Codex share one symlinked project owner.
SCENARIO26="$WORK_ROOT/scenario26"
mkdir -p "$SCENARIO26/project/.codex/skills/unrelated" "$SCENARIO26/project/.agents"
ln -s ../.codex/skills "$SCENARIO26/project/.agents/skills"
printf 'preserve unrelated skill\n' > "$SCENARIO26/project/.codex/skills/unrelated/SKILL.md"
HOME="$SCENARIO26" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO26/project' && \"\$BASH\" '$INSTALLER' --non-interactive --agent agy --scope project --lang zh --yes" \
  >/dev/null 2>&1 || fail "scenario26 project install exit code"
assert_file "scenario26: App alias reaches shared physical owner" "$SCENARIO26/project/.codex/skills/ssot-preflight/references/context-tiering.md"
[[ -L "$SCENARIO26/project/.agents/skills" ]] && pass "scenario26: shared symlink preserved" || fail "scenario26: shared symlink replaced"
assert_grep "scenario26: unrelated skill preserved" "$SCENARIO26/project/.codex/skills/unrelated/SKILL.md" 'preserve unrelated'
HOME="$SCENARIO26" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO26/project' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex,agy --scope project" \
  >/dev/null 2>&1 || fail "scenario26 shared upgrade exit code"
assert_file "scenario26: shared upgrade remains readable" "$SCENARIO26/project/.agents/skills/ssot-closeout/SKILL.md"

# Scenario 27: App defaults and supported legacy surfaces remain separate targets.
SCENARIO27="$WORK_ROOT/scenario27"
mkdir -p "$SCENARIO27"
HOME="$SCENARIO27" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent agy --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario27 App global install exit code"
assert_file "scenario27: App uses shared config discovery" "$SCENARIO27/.gemini/config/skills/ssot-preflight/SKILL.md"
assert_no_dir "scenario27: no legacy App copy" "$SCENARIO27/.gemini/antigravity/skills"
HOME="$SCENARIO27" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent antigravity,antigravity-cli --scope global --lang en --yes \
  >/dev/null 2>&1 || fail "scenario27 legacy global install exit code"
assert_file "scenario27: IDE legacy key remains addressable" "$SCENARIO27/.gemini/antigravity/skills/ssot-preflight/SKILL.md"
assert_file "scenario27: CLI legacy key remains addressable" "$SCENARIO27/.gemini/antigravity-cli/skills/ssot-preflight/SKILL.md"
HOME="$SCENARIO27" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --uninstall --agent agy --scope global --yes \
  >/dev/null 2>&1 || fail "scenario27 scoped uninstall exit code"
assert_no_file "scenario27: scoped App uninstall removed its bundle" "$SCENARIO27/.gemini/config/skills/ssot-preflight/SKILL.md"
assert_file "scenario27: scoped uninstall preserves legacy IDE" "$SCENARIO27/.gemini/antigravity/skills/ssot-preflight/SKILL.md"
assert_file "scenario27: scoped uninstall preserves legacy CLI" "$SCENARIO27/.gemini/antigravity-cli/skills/ssot-preflight/SKILL.md"

# Scenario 28: no-tty confirmation safety, dangling symlink uninstall, and help aliases
SCENARIO28="$WORK_ROOT/scenario28"
mkdir -p "$SCENARIO28/project"
if echo "$HELP_OUTPUT" | grep -q 'agy'; then
  pass "scenario28: --help documents agy alias"
else
  fail "scenario28: --help missing agy alias"
fi
SCEN28_INST="$(HOME="$SCENARIO28" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO28/project' && \"\$BASH\" '$INSTALLER' --agent codex --scope project --lang en < /dev/null" 2>&1)"
SCEN28_INST_RC=$?
if [[ $SCEN28_INST_RC -ne 0 ]] && [[ ! -d "$SCENARIO28/project/.agents/skills/ssot-preflight" ]]; then
  pass "scenario28: install without --yes refuses on no-tty and installs nothing"
else
  fail "scenario28: install without --yes should refuse on no-tty (rc=$SCEN28_INST_RC, log=$SCEN28_INST)"
fi
HOME="$SCENARIO28" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO28/project' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario28: setup install failed"
SCEN28_UNINST="$(HOME="$SCENARIO28" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO28/project' && \"\$BASH\" '$INSTALLER' --uninstall --agent codex --scope project < /dev/null" 2>&1)"
SCEN28_UNINST_RC=$?
if [[ $SCEN28_UNINST_RC -ne 0 ]] && [[ -f "$SCENARIO28/project/.agents/skills/ssot-preflight/SKILL.md" ]]; then
  pass "scenario28: uninstall without --yes refuses on no-tty and preserves skills"
else
  fail "scenario28: uninstall without --yes should refuse on no-tty (rc=$SCEN28_UNINST_RC, log=$SCEN28_UNINST)"
fi
# Replace installed skill with a dangling symlink (e.g., moved local checkout) and uninstall.
rm -rf "$SCENARIO28/project/.agents/skills/ssot-preflight"
ln -s "$SCENARIO28/missing-checkout/skills/ssot-preflight" "$SCENARIO28/project/.agents/skills/ssot-preflight"
HOME="$SCENARIO28" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO28/project' && \"\$BASH\" '$INSTALLER' --uninstall --agent codex --scope project --yes" >/dev/null 2>&1 \
  || fail "scenario28: uninstall with dangling symlink failed"
if [[ ! -L "$SCENARIO28/project/.agents/skills/ssot-preflight" && ! -e "$SCENARIO28/project/.agents/skills/ssot-preflight" ]]; then
  pass "scenario28: uninstall removes dangling skill symlinks"
else
  fail "scenario28: dangling skill symlink survived uninstall"
fi

# Scenario 29: --check-block and --sync-block inspect and update only marked blocks
# across format 4, format 5 (preserving ENTRY), legacy markers, symlinks, and malformed inputs.
SCENARIO29="$WORK_ROOT/scenario29"
mkdir -p "$SCENARIO29"
cat > "$SCENARIO29/AGENTS-en.md" <<'EOF'
# Custom Header

Keep this custom intro untouched.

<!-- SSOT-SKILL:BEGIN -->
## SSOT workflow

Old stale block from 5.0.
<!-- SSOT-SKILL:END -->

## Project rules

Keep this footer verbatim ($100 & \n literal).
EOF
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO29/AGENTS-en.md" >/dev/null 2>&1; then
  fail "scenario29: --check-block should report outdated on stale EN block"
else
  pass "scenario29: --check-block detects outdated stale EN block"
fi
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/AGENTS-en.md" >/dev/null 2>&1; then
  pass "scenario29: --sync-block updates stale EN legacy block"
else
  fail "scenario29: --sync-block failed on stale EN legacy block"
fi
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO29/AGENTS-en.md" >/dev/null 2>&1; then
  pass "scenario29: --check-block passes after EN sync"
else
  fail "scenario29: --check-block failed after EN sync"
fi
assert_grep "scenario29: EN sync upgraded legacy markers" "$SCENARIO29/AGENTS-en.md" '^<!-- SSOT-CONTEXT:BEGIN -->$'
assert_no_grep "scenario29: EN sync removed legacy SSOT-SKILL marker" "$SCENARIO29/AGENTS-en.md" 'SSOT-SKILL:BEGIN'
assert_grep "scenario29: EN sync preserved custom header" "$SCENARIO29/AGENTS-en.md" 'Keep this custom intro untouched.'
assert_grep "scenario29: EN sync preserved custom footer literally" "$SCENARIO29/AGENTS-en.md" 'Keep this footer verbatim (\$100 & \\n literal).'

# Symlinked CLAUDE.md -> AGENTS-zh.md should preserve the symlink and update target in place.
cat > "$SCENARIO29/AGENTS-zh.md" <<'EOF'
# 中文项目说明

<!-- SSOT-CONTEXT:BEGIN -->
## SSOT 工作流

旧版保护规则说明。
<!-- SSOT-CONTEXT:END -->

保留底部自定义规则。
EOF
ln -s AGENTS-zh.md "$SCENARIO29/CLAUDE.md"
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/CLAUDE.md" >/dev/null 2>&1; then
  pass "scenario29: --sync-block auto-detects ZH through symlink"
else
  fail "scenario29: --sync-block failed on ZH symlink"
fi
if [[ -L "$SCENARIO29/CLAUDE.md" ]] && SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO29/CLAUDE.md" >/dev/null 2>&1; then
  pass "scenario29: symlink preserved and ZH block is up-to-date"
else
  fail "scenario29: symlink broken or ZH block mismatch"
fi
assert_grep "scenario29: ZH sync preserved custom footer" "$SCENARIO29/AGENTS-zh.md" '保留底部自定义规则。'

# Format 5 (old 5.0-5.13 ZH wording + custom ENTRY path) auto-extracts and preserves ENTRY.
cat > "$SCENARIO29/SPACE-zh.md" <<'EOF'
顶部自定义说明。

<!-- SSOT-CONTEXT:BEGIN -->
## 长期 context

本空间通过 `docs/space-home.md`（`ssot_format: 5`）路由长期 context。写入要求 SSOT-CONTEXT 5.0+。
<!-- SSOT-CONTEXT:END -->

底部自定义说明。
EOF
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/SPACE-zh.md" >/dev/null 2>&1; then
  pass "scenario29: --sync-block updates old format-5 ZH block"
else
  fail "scenario29: --sync-block failed on format-5 ZH block"
fi
assert_grep "scenario29: format-5 ZH preserved custom ENTRY" "$SCENARIO29/SPACE-zh.md" '本空间的入口为 `docs/space-home.md`（`ssot_format: 5`）'
assert_no_grep "scenario29: format-5 ZH leaves no unreplaced ENTRY placeholder" "$SCENARIO29/SPACE-zh.md" 'ENTRY'
assert_grep "scenario29: format-5 ZH preserved outside prose" "$SCENARIO29/SPACE-zh.md" '顶部自定义说明。'
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO29/SPACE-zh.md" >/dev/null 2>&1; then
  pass "scenario29: --check-block passes on synced format-5 ZH block"
else
  fail "scenario29: --check-block failed on synced format-5 ZH block"
fi

# Format 5 EN with special characters in explicit --entry (& and /).
cat > "$SCENARIO29/SPACE-en.md" <<'EOF'
<!-- SSOT-CONTEXT:BEGIN -->
## Maintained context

This bounded space routes maintained context through docs/a&b/README.md (`ssot_format: 5`).
<!-- SSOT-CONTEXT:END -->
EOF
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/SPACE-en.md" >/dev/null 2>&1; then
  pass "scenario29: --sync-block handles format-5 EN ENTRY with & and /"
else
  fail "scenario29: --sync-block failed on format-5 EN ENTRY with & and /"
fi
assert_grep "scenario29: format-5 EN preserved & and / literally" "$SCENARIO29/SPACE-en.md" 'docs/a&b/README.md defines this space'
assert_no_grep "scenario29: format-5 EN leaves no unreplaced ENTRY placeholder" "$SCENARIO29/SPACE-en.md" 'ENTRY'
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/SPACE-en.md" --entry 'docs/ENTRY.md' >/dev/null 2>&1 &&
   grep -q 'read docs/ENTRY.md in the same step' "$SCENARIO29/SPACE-en.md"; then
  pass "scenario29: --entry containing literal ENTRY replaces every placeholder in one pass"
else
  fail "scenario29: --entry containing literal ENTRY failed"
fi

# Malformed markers (missing / reversed) must be refused with zero bytes changed.
printf 'No markers here.\n' > "$SCENARIO29/NO-MARKERS.md"
cp "$SCENARIO29/NO-MARKERS.md" "$SCENARIO29/NO-MARKERS.before"
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/NO-MARKERS.md" >/dev/null 2>&1; then
  fail "scenario29: --sync-block should refuse file without markers"
elif cmp -s "$SCENARIO29/NO-MARKERS.md" "$SCENARIO29/NO-MARKERS.before"; then
  pass "scenario29: --sync-block refuses missing markers and leaves file untouched"
else
  fail "scenario29: --sync-block modified file without markers"
fi
printf '<!-- SSOT-CONTEXT:END -->\n<!-- SSOT-CONTEXT:BEGIN -->\n' > "$SCENARIO29/REVERSED.md"
cp "$SCENARIO29/REVERSED.md" "$SCENARIO29/REVERSED.before"
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO29/REVERSED.md" >/dev/null 2>&1; then
  fail "scenario29: --sync-block should refuse reversed markers"
elif cmp -s "$SCENARIO29/REVERSED.md" "$SCENARIO29/REVERSED.before"; then
  pass "scenario29: --sync-block refuses reversed markers and leaves file untouched"
else
  fail "scenario29: --sync-block modified file with reversed markers"
fi

# Scenario 30: offline local-template resolution for --check-block / --sync-block
# and read-only managed block drift hint during project-scope --upgrade.
SCENARIO30="$WORK_ROOT/scenario30"
mkdir -p "$SCENARIO30/project" "$SCENARIO30/standalone"
cp "$INSTALLER" "$SCENARIO30/standalone/install.sh"
HOME="$SCENARIO30" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO30/project' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario30: initial project install failed"
cat > "$SCENARIO30/project/AGENTS.md" <<'EOF'
# Project instructions

<!-- SSOT-CONTEXT:BEGIN -->
## SSOT workflow

Outdated 5.0 wording.
<!-- SSOT-CONTEXT:END -->
EOF
cp "$SCENARIO30/project/AGENTS.md" "$SCENARIO30/project/AGENTS.before"
# Upgrade reports stale managed block read-only and never edits AGENTS.md.
UPG30_OUT="$(HOME="$SCENARIO30" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO30/project' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" 2>&1)"
UPG30_RC=$?
if [[ $UPG30_RC -eq 0 ]] && grep -q 'managed block outdated: AGENTS.md' <<< "$UPG30_OUT" && cmp -s "$SCENARIO30/project/AGENTS.md" "$SCENARIO30/project/AGENTS.before"; then
  pass "scenario30: --upgrade warns on stale AGENTS.md without editing it"
else
  fail "scenario30: --upgrade drift hint failed (rc=$UPG30_RC, out=$UPG30_OUT)"
fi
# Standalone install.sh without SOURCE_DIR resolves local installed templates with unreachable remote.
if HOME="$SCENARIO30" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO30/project' && \"\$BASH\" '$SCENARIO30/standalone/install.sh' --check-block AGENTS.md" >/dev/null 2>&1; then
  fail "scenario30: offline --check-block should report stale AGENTS.md"
else
  pass "scenario30: offline --check-block detects stale AGENTS.md without cloning"
fi
if HOME="$SCENARIO30" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO30/project' && \"\$BASH\" '$SCENARIO30/standalone/install.sh' --sync-block AGENTS.md" >/dev/null 2>&1 &&
   HOME="$SCENARIO30" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO30/project' && \"\$BASH\" '$SCENARIO30/standalone/install.sh' --check-block AGENTS.md" >/dev/null 2>&1; then
  pass "scenario30: offline --sync-block and --check-block succeed using local installed templates"
else
  fail "scenario30: offline --sync-block failed using local installed templates"
fi
# After sync, --upgrade prints no stale block warning.
UPG30_CLEAN="$(HOME="$SCENARIO30" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO30/project' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" 2>&1)"
if [[ $? -eq 0 ]] && ! grep -q 'managed block outdated' <<< "$UPG30_CLEAN"; then
  pass "scenario30: --upgrade stays clean after syncing managed block"
else
  fail "scenario30: --upgrade still warned after sync (out=$UPG30_CLEAN)"
fi

# Scenario 31: legacy compatibility shims (ssot-audit, ssot-skill) are opt-in on fresh
# installs, preserved automatically on upgrade when present, and cleaned up on uninstall.
SCENARIO31="$WORK_ROOT/scenario31"
mkdir -p "$SCENARIO31/fresh" "$SCENARIO31/legacy"
HOME="$SCENARIO31" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO31/fresh' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario31: fresh 4-skill install failed"
assert_no_dir "scenario31: fresh install omits ssot-audit" "$SCENARIO31/fresh/.agents/skills/ssot-audit"
assert_no_dir "scenario31: fresh install omits ssot-skill" "$SCENARIO31/fresh/.agents/skills/ssot-skill"
HOME="$SCENARIO31" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO31/fresh' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" >/dev/null 2>&1 \
  || fail "scenario31: upgrade of 4-skill install failed"
assert_no_dir "scenario31: upgrade of 4-skill install does not inject ssot-audit" "$SCENARIO31/fresh/.agents/skills/ssot-audit"
assert_no_dir "scenario31: upgrade of 4-skill install does not inject ssot-skill" "$SCENARIO31/fresh/.agents/skills/ssot-skill"

HOME="$SCENARIO31" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO31/legacy' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en --with-legacy-shims" >/dev/null 2>&1 \
  || fail "scenario31: --with-legacy-shims install failed"
assert_file "scenario31: --with-legacy-shims installs ssot-audit" "$SCENARIO31/legacy/.agents/skills/ssot-audit/SKILL.md"
assert_file "scenario31: --with-legacy-shims installs ssot-skill" "$SCENARIO31/legacy/.agents/skills/ssot-skill/SKILL.md"
echo "OLD" > "$SCENARIO31/legacy/.agents/skills/ssot-skill/SENTINEL"
HOME="$SCENARIO31" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO31/legacy' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" >/dev/null 2>&1 \
  || fail "scenario31: upgrade preserving existing shims failed"
assert_file "scenario31: upgrade preserves existing ssot-audit" "$SCENARIO31/legacy/.agents/skills/ssot-audit/SKILL.md"
assert_file "scenario31: upgrade preserves and refreshes existing ssot-skill" "$SCENARIO31/legacy/.agents/skills/ssot-skill/SKILL.md"
assert_no_file "scenario31: upgrade refreshed existing ssot-skill contents" "$SCENARIO31/legacy/.agents/skills/ssot-skill/SENTINEL"
HOME="$SCENARIO31" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO31/legacy' && \"\$BASH\" '$INSTALLER' --uninstall --agent codex --scope project --yes" >/dev/null 2>&1 \
  || fail "scenario31: uninstall of 6-skill install failed"
assert_no_dir "scenario31: uninstall removes ssot-audit" "$SCENARIO31/legacy/.agents/skills/ssot-audit"
assert_no_dir "scenario31: uninstall removes ssot-skill" "$SCENARIO31/legacy/.agents/skills/ssot-skill"

# SSOT_LEGACY_SHIMS=1 env var and --ref v2-final both install all 6 skills.
mkdir -p "$SCENARIO31/env-shims" "$SCENARIO31/v2ref-src" "$SCENARIO31/v2ref-proj"
HOME="$SCENARIO31" SOURCE_DIR="$PROJECT_ROOT" SSOT_LEGACY_SHIMS=1 \
  "$BASH" -c "cd '$SCENARIO31/env-shims' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario31: SSOT_LEGACY_SHIMS=1 install failed"
assert_file "scenario31: SSOT_LEGACY_SHIMS=1 installs ssot-audit" "$SCENARIO31/env-shims/.agents/skills/ssot-audit/SKILL.md"
assert_file "scenario31: SSOT_LEGACY_SHIMS=1 installs ssot-skill" "$SCENARIO31/env-shims/.agents/skills/ssot-skill/SKILL.md"
cp -R "$PROJECT_ROOT/skills" "$SCENARIO31/v2ref-src/skills"
cp "$PROJECT_ROOT/VERSION" "$SCENARIO31/v2ref-src/VERSION"
sed -i.bak 's/protocol_version: "[^"]*"/protocol_version: "2.86-fixture"/' "$SCENARIO31/v2ref-src/skills/ssot-preflight/SKILL.md"
rm -f "$SCENARIO31/v2ref-src/skills/ssot-preflight/SKILL.md.bak"
git -C "$SCENARIO31/v2ref-src" init -q
git -C "$SCENARIO31/v2ref-src" symbolic-ref HEAD refs/heads/main
git -C "$SCENARIO31/v2ref-src" add -A
git -C "$SCENARIO31/v2ref-src" -c core.hooksPath=/dev/null -c commit.gpgsign=false \
  -c user.name=SSOT-test -c user.email=ssot-test@example.invalid commit -qm 'v2-final fixture'
git -C "$SCENARIO31/v2ref-src" tag v2-final
V2REF_OUT="$(env -u SOURCE_DIR HOME="$SCENARIO31" SSOT_CONTEXT_REPO_URL="$SCENARIO31/v2ref-src" \
  "$BASH" -c "cd '$SCENARIO31/v2ref-proj' && \"\$BASH\" '$INSTALLER' --non-interactive --agent codex --scope project --lang en --yes --ref v2-final" 2>&1)"
V2REF_RC=$?
if [[ $V2REF_RC -eq 0 ]] && grep -q 'ssot-audit' <<< "$V2REF_OUT"; then
  pass "scenario31: --ref v2-final succeeds and previews legacy shims"
else
  fail "scenario31: --ref v2-final failed (rc=$V2REF_RC, out=$V2REF_OUT)"
fi
assert_file "scenario31: --ref v2-final installs ssot-audit without --with-legacy-shims" "$SCENARIO31/v2ref-proj/.agents/skills/ssot-audit/SKILL.md"
assert_file "scenario31: --ref v2-final installs ssot-skill without --with-legacy-shims" "$SCENARIO31/v2ref-proj/.agents/skills/ssot-skill/SKILL.md"

# Scenario 32: CRLF + ZH ASCII-paren format-5 block sync, and offline global template lookup
SCENARIO32="$WORK_ROOT/scenario32"
mkdir -p "$SCENARIO32/project" "$SCENARIO32/standalone" "$SCENARIO32/userhome"
cp "$INSTALLER" "$SCENARIO32/standalone/install.sh"
printf '# Header\r\n\r\n<!-- SSOT-CONTEXT:BEGIN -->\r\n## SSOT workflow\r\nStale block.\r\n<!-- SSOT-CONTEXT:END -->\r\n\r\nFooter line.\r\n' \
  > "$SCENARIO32/project/AGENTS-crlf.md"
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO32/project/AGENTS-crlf.md" >/dev/null 2>&1; then
  fail "scenario32: --check-block should detect stale CRLF block"
else
  pass "scenario32: --check-block recognizes stale CRLF block"
fi
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO32/project/AGENTS-crlf.md" >/dev/null 2>&1 &&
   SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO32/project/AGENTS-crlf.md" >/dev/null 2>&1; then
  pass "scenario32: --sync-block and --check-block handle CRLF files"
else
  fail "scenario32: --sync-block failed on CRLF file"
fi
if python3 - "$SCENARIO32/project/AGENTS-crlf.md" <<'PY'
import sys
data = open(sys.argv[1], "rb").read()
assert b"\r\n<!-- SSOT-CONTEXT:BEGIN -->\r\n" in data
assert b"<!-- SSOT-CONTEXT:END -->\r\n\r\nFooter line.\r\n" in data
assert data.count(b"\r\n") == data.count(b"\n"), "mixed line endings after CRLF sync"
PY
then
  pass "scenario32: CRLF sync preserves CRLF line endings consistently"
else
  fail "scenario32: CRLF sync lost or mixed line endings"
fi

cat > "$SCENARIO32/project/SPACE-zh-ascii.md" <<'EOF'
<!-- SSOT-CONTEXT:BEGIN -->
## 长期 context

本空间通过 INDEX.md(`ssot_format: 5`) 管理。
<!-- SSOT-CONTEXT:END -->
EOF
if SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO32/project/SPACE-zh-ascii.md" >/dev/null 2>&1 &&
   SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO32/project/SPACE-zh-ascii.md" >/dev/null 2>&1; then
  pass "scenario32: ZH ASCII-paren format-5 block extracts ENTRY and syncs cleanly"
else
  fail "scenario32: ZH ASCII-paren format-5 block failed"
fi
assert_grep "scenario32: ZH ASCII-paren format-5 preserved INDEX.md" "$SCENARIO32/project/SPACE-zh-ascii.md" '本空间的入口为 INDEX.md（`ssot_format: 5`）'

# Offline standalone --check-block / --sync-block discovers global ~/.codex/skills templates.
HOME="$SCENARIO32/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent codex --scope global --lang en --yes >/dev/null 2>&1 \
  || fail "scenario32: global codex setup failed"
cat > "$SCENARIO32/project/AGENTS.md" <<'EOF'
<!-- SSOT-CONTEXT:BEGIN -->
## SSOT workflow
Old global-install repo block.
<!-- SSOT-CONTEXT:END -->
EOF
if HOME="$SCENARIO32/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO32/project' && \"\$BASH\" '$SCENARIO32/standalone/install.sh' --sync-block AGENTS.md" >/dev/null 2>&1 &&
   HOME="$SCENARIO32/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO32/project' && \"\$BASH\" '$SCENARIO32/standalone/install.sh' --check-block AGENTS.md" >/dev/null 2>&1; then
  pass "scenario32: offline --check-block/--sync-block resolves global ~/.codex/skills templates"
else
  fail "scenario32: offline --check-block/--sync-block failed with global ~/.codex/skills"
fi

# Scenario 33: --upgrade preserves tools/link-local.py symlinks (en & zh), exits 0 when all
# installs are linked, upgrades sibling copies, and warns on dangling skill symlinks.
SCENARIO33="$WORK_ROOT/scenario33"
mkdir -p "$SCENARIO33/userhome" "$SCENARIO33/linked-zh/.agents/skills" "$SCENARIO33/mixed/.agents/skills" "$SCENARIO33/dangling/.agents/skills"
for skill in ssot-preflight ssot-bootstrap ssot-closeout ssot-doctor; do
  ln -s "$PROJECT_ROOT/skills/$skill" "$SCENARIO33/linked-zh/.agents/skills/$skill"
  ln -s "$PROJECT_ROOT/skills/$skill" "$SCENARIO33/mixed/.agents/skills/$skill"
done
UPG33_ONLY="$(HOME="$SCENARIO33/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO33/linked-zh' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" 2>&1)"
UPG33_ONLY_RC=$?
if [[ $UPG33_ONLY_RC -eq 0 ]] && [[ -L "$SCENARIO33/linked-zh/.agents/skills/ssot-preflight" ]] &&
   [[ -d "$SCENARIO33/linked-zh/.agents/skills/ssot-bootstrap/assets/templates/zh" ]] &&
   grep -q 'skipping symlink-linked installation' <<< "$UPG33_ONLY" &&
   grep -q 'tools/link-local.py' <<< "$UPG33_ONLY"; then
  pass "scenario33: --upgrade skips all-linked zh install, preserves symlinks, and exits 0"
else
  fail "scenario33: --upgrade failed on all-linked install (rc=$UPG33_ONLY_RC, out=$UPG33_ONLY)"
fi
# Mixed: linked codex + copied claude-code -> skips linked codex, upgrades copied claude-code.
HOME="$SCENARIO33/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO33/mixed' && \"\$BASH\" '$INSTALLER' --quickstart --agent claude-code --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario33: mixed claude setup failed"
echo "OLD" > "$SCENARIO33/mixed/.claude/skills/ssot-preflight/SENTINEL"
UPG33_MIX="$(HOME="$SCENARIO33/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO33/mixed' && \"\$BASH\" '$INSTALLER' --upgrade --scope project" 2>&1)"
UPG33_MIX_RC=$?
if [[ $UPG33_MIX_RC -eq 0 ]] && [[ -L "$SCENARIO33/mixed/.agents/skills/ssot-preflight" ]] &&
   [[ ! -f "$SCENARIO33/mixed/.claude/skills/ssot-preflight/SENTINEL" ]] &&
   grep -q 'skipping symlink-linked installation' <<< "$UPG33_MIX"; then
  pass "scenario33: --upgrade preserves linked codex while upgrading copied claude-code"
else
  fail "scenario33: mixed upgrade failed (rc=$UPG33_MIX_RC, out=$UPG33_MIX)"
fi
# Dangling symlink (moved checkout) -> warns with repoint recovery hint and exits 0.
ln -s "$SCENARIO33/moved-checkout/skills/ssot-preflight" "$SCENARIO33/dangling/.agents/skills/ssot-preflight"
UPG33_DANG="$(HOME="$SCENARIO33/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO33/dangling' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" 2>&1)"
UPG33_DANG_RC=$?
if [[ $UPG33_DANG_RC -eq 0 ]] && [[ -L "$SCENARIO33/dangling/.agents/skills/ssot-preflight" ]] &&
   grep -q 'skipping dangling symlink installation' <<< "$UPG33_DANG" &&
   grep -q 'tools/link-local.py' <<< "$UPG33_DANG"; then
  pass "scenario33: --upgrade detects dangling skill symlink and prints recovery hint"
else
  fail "scenario33: dangling symlink upgrade handling failed (rc=$UPG33_DANG_RC, out=$UPG33_DANG)"
fi

# Scenario 34: --uninstall --agent all removes undetected installs; tightened zed & gemini-cli detection
SCENARIO34="$WORK_ROOT/scenario34"
mkdir -p "$SCENARIO34/userhome/.claude" "$SCENARIO34/project" "$SCENARIO34/bin" "$SCENARIO34/fake-appdata" "$SCENARIO34/userhome-agy/.gemini/config"
ln -s "$BASH" "$SCENARIO34/bin/bash"
for utility in dirname mkdir mktemp rm tr cp mv ln cat tput head grep awk sed find basename readlink chmod python3; do
  if command -v "$utility" >/dev/null 2>&1; then
    ln -s "$(command -v "$utility")" "$SCENARIO34/bin/$utility"
  fi
done
HOME="$SCENARIO34/userhome" PATH="$SCENARIO34/bin" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO34/project' && \"\$BASH\" '$INSTALLER' --non-interactive --agent claude-code,windsurf --scope project --lang en --yes" >/dev/null 2>&1 \
  || fail "scenario34: multi-agent project setup failed"
HOME="$SCENARIO34/userhome" PATH="$SCENARIO34/bin" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO34/project' && \"\$BASH\" '$INSTALLER' --uninstall --agent all --scope project --yes" >/dev/null 2>&1 \
  || fail "scenario34: --uninstall --agent all failed"
assert_no_dir "scenario34: --uninstall --agent all removes detected claude-code" "$SCENARIO34/project/.claude/skills/ssot-preflight"
assert_no_dir "scenario34: --uninstall --agent all also removes undetected windsurf" "$SCENARIO34/project/.windsurf/skills/ssot-preflight"

LIST34_WIN="$(HOME="$SCENARIO34/userhome" PATH="$SCENARIO34/bin" APPDATA="$SCENARIO34/fake-appdata" \
  "$BASH" "$INSTALLER" --list-agents 2>&1)"
if grep -E '^  zed ' <<< "$LIST34_WIN" | grep -q '✓'; then
  fail "scenario34: APPDATA without Zed dir must not detect zed"
else
  pass "scenario34: APPDATA without Zed dir does not false-detect zed"
fi
mkdir -p "$SCENARIO34/fake-appdata/Zed"
LIST34_ZED="$(HOME="$SCENARIO34/userhome" PATH="$SCENARIO34/bin" APPDATA="$SCENARIO34/fake-appdata" \
  "$BASH" "$INSTALLER" --list-agents 2>&1)"
if grep -E '^  zed ' <<< "$LIST34_ZED" | grep -q '✓'; then
  pass "scenario34: APPDATA/Zed directory detects zed"
else
  fail "scenario34: APPDATA/Zed directory should detect zed"
fi

LIST34_AGY="$(HOME="$SCENARIO34/userhome-agy" PATH="$SCENARIO34/bin" \
  "$BASH" "$INSTALLER" --list-agents 2>&1)"
if grep -E '^  antigravity-app ' <<< "$LIST34_AGY" | grep -q '✓' &&
   ! grep -E '^  gemini-cli ' <<< "$LIST34_AGY" | grep -q '✓'; then
  pass "scenario34: ~/.gemini/config alone detects antigravity-app without false-detecting gemini-cli"
else
  fail "scenario34: ~/.gemini/config detection mismatch (out=$LIST34_AGY)"
fi

# Scenario 35: multi-agent --check-block/--sync-block affinity, --agent/--scope, anti-downgrade,
# symlink-only --upgrade drift check, and Cursor/Windsurf/Copilot drift detection.
SCENARIO35="$WORK_ROOT/scenario35"
mkdir -p "$SCENARIO35/project/.cursor/rules" "$SCENARIO35/project/.windsurf/rules" "$SCENARIO35/project/.github" \
         "$SCENARIO35/standalone" "$SCENARIO35/userhome" "$SCENARIO35/linked/.agents/skills" \
         "$SCENARIO35/linked/.cursor/rules" "$SCENARIO35/linked/.windsurf/rules" "$SCENARIO35/linked/.github"
cp "$INSTALLER" "$SCENARIO35/standalone/install.sh"
HOME="$SCENARIO35/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO35/project' && \"\$BASH\" '$INSTALLER' --quickstart --agent claude-code,codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario35: multi-agent project setup failed"
# Backdate .agents/skills (codex) to stale v5.12 while .claude/skills stays current.
cat > "$SCENARIO35/project/.agents/skills/ssot-bootstrap/assets/templates/adapter-thin.md" <<'EOF'
<!-- SSOT-CONTEXT:BEGIN -->
## SSOT workflow
Old v5.12 block mentioning $ssot-preflight $ssot-bootstrap $ssot-closeout $ssot-doctor.
<!-- SSOT-CONTEXT:END -->
EOF
sed -i.bak 's/protocol_version: "[^"]*"/protocol_version: "5.12"/' "$SCENARIO35/project/.agents/skills/ssot-preflight/SKILL.md"
rm -f "$SCENARIO35/project/.agents/skills/ssot-preflight/SKILL.md.bak"
# Put current managed block in CLAUDE.md.
awk '/^<!-- SSOT-CONTEXT:BEGIN -->$/,/^<!-- SSOT-CONTEXT:END -->$/' \
  "$PROJECT_ROOT/skills/ssot-bootstrap/assets/templates/en/adapter-thin.md" > "$SCENARIO35/project/CLAUDE.md"
cp "$SCENARIO35/project/CLAUDE.md" "$SCENARIO35/project/CLAUDE.before"

CHK35_CLAUDE="$(HOME="$SCENARIO35/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
  "$BASH" -c "cd '$SCENARIO35/project' && \"\$BASH\" '$SCENARIO35/standalone/install.sh' --check-block CLAUDE.md" 2>&1)"
CHK35_CLAUDE_RC=$?
if [[ $CHK35_CLAUDE_RC -eq 0 ]] && grep -q 'managed block up-to-date' <<< "$CHK35_CLAUDE" &&
   grep -q 'version skew' <<< "$CHK35_CLAUDE"; then
  pass "scenario35: --check-block CLAUDE.md uses .claude/skills affinity and warns on version skew"
else
  fail "scenario35: multi-agent --check-block CLAUDE.md failed (rc=$CHK35_CLAUDE_RC, out=$CHK35_CLAUDE)"
fi

if HOME="$SCENARIO35/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO35/project' && \"\$BASH\" '$SCENARIO35/standalone/install.sh' --sync-block CLAUDE.md --agent claude-code --scope project" >/dev/null 2>&1 &&
   cmp -s "$SCENARIO35/project/CLAUDE.md" "$SCENARIO35/project/CLAUDE.before"; then
  pass "scenario35: --sync-block CLAUDE.md --agent claude-code keeps current block untouched"
else
  fail "scenario35: --sync-block CLAUDE.md with --agent claude-code failed or altered file"
fi

# Explicitly targeting stale --agent codex must refuse to downgrade a current CLAUDE.md.
SYNC35_DOWN="$(HOME="$SCENARIO35/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
  "$BASH" -c "cd '$SCENARIO35/project' && \"\$BASH\" '$SCENARIO35/standalone/install.sh' --sync-block CLAUDE.md --agent codex --scope project" 2>&1)"
SYNC35_DOWN_RC=$?
if [[ $SYNC35_DOWN_RC -ne 0 ]] && grep -q 'refusing to downgrade' <<< "$SYNC35_DOWN" &&
   cmp -s "$SCENARIO35/project/CLAUDE.md" "$SCENARIO35/project/CLAUDE.before"; then
  pass "scenario35: --sync-block refuses to downgrade newer block from stale agent copy"
else
  fail "scenario35: anti-downgrade guard failed (rc=$SYNC35_DOWN_RC, out=$SYNC35_DOWN)"
fi

# Symlink-only project --upgrade still reports drift across AGENTS.md, Cursor, Windsurf, and Copilot files.
for skill in ssot-preflight ssot-bootstrap ssot-closeout ssot-doctor; do
  ln -s "$PROJECT_ROOT/skills/$skill" "$SCENARIO35/linked/.agents/skills/$skill"
done
for f in AGENTS.md .cursor/rules/ssot.mdc .windsurf/rules/ssot.md .github/copilot-instructions.md; do
  printf '<!-- SSOT-CONTEXT:BEGIN -->\n## SSOT workflow\nAncient block.\n<!-- SSOT-CONTEXT:END -->\n' > "$SCENARIO35/linked/$f"
done
UPG35_LINKED="$(HOME="$SCENARIO35/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO35/linked' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" 2>&1)"
UPG35_LINKED_RC=$?
if [[ $UPG35_LINKED_RC -eq 0 ]] &&
   grep -q 'managed block outdated: AGENTS.md' <<< "$UPG35_LINKED" &&
   grep -q 'managed block outdated: .cursor/rules/ssot.mdc' <<< "$UPG35_LINKED" &&
   grep -q 'managed block outdated: .windsurf/rules/ssot.md' <<< "$UPG35_LINKED" &&
   grep -q 'managed block outdated: .github/copilot-instructions.md' <<< "$UPG35_LINKED"; then
  pass "scenario35: symlink-only --upgrade reports block drift across AGENTS/Cursor/Windsurf/Copilot"
else
  fail "scenario35: symlink-only --upgrade missed drift (rc=$UPG35_LINKED_RC, out=$UPG35_LINKED)"
fi

# Scenario 36: partial-symlink --upgrade protection and dangling SSOT symlink copy-reinstall.
SCENARIO36="$WORK_ROOT/scenario36"
mkdir -p "$SCENARIO36/partial" "$SCENARIO36/dangling/.agents/skills" "$SCENARIO36/badfile/.agents/skills" \
         "$SCENARIO36/badlink/.agents/skills" "$SCENARIO36/userhome"
HOME="$SCENARIO36/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO36/partial' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario36: partial setup failed"
rm -rf "$SCENARIO36/partial/.agents/skills/ssot-doctor"
ln -s "$PROJECT_ROOT/skills/ssot-doctor" "$SCENARIO36/partial/.agents/skills/ssot-doctor"
UPG36_PART="$(HOME="$SCENARIO36/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO36/partial' && \"\$BASH\" '$INSTALLER' --upgrade --agent codex --scope project" 2>&1)"
if [[ $? -eq 0 ]] && [[ -L "$SCENARIO36/partial/.agents/skills/ssot-doctor" ]] &&
   grep -q 'skipping partially symlink-linked installation' <<< "$UPG36_PART"; then
  pass "scenario36: --upgrade warns and preserves partial symlink in non-primary slot"
else
  fail "scenario36: partial symlink upgrade failed (out=$UPG36_PART)"
fi

for skill in ssot-preflight ssot-bootstrap ssot-closeout ssot-doctor; do
  ln -s "$SCENARIO36/moved-checkout/skills/$skill" "$SCENARIO36/dangling/.agents/skills/$skill"
done
if HOME="$SCENARIO36/userhome" SOURCE_DIR="$PROJECT_ROOT" \
   "$BASH" -c "cd '$SCENARIO36/dangling' && \"\$BASH\" '$INSTALLER' --agent codex --scope project --lang en --yes" >/dev/null 2>&1 &&
   [[ ! -L "$SCENARIO36/dangling/.agents/skills/ssot-preflight" && -f "$SCENARIO36/dangling/.agents/skills/ssot-preflight/SKILL.md" ]]; then
  pass "scenario36: explicit copy reinstall replaces dangling SSOT skill symlinks"
else
  fail "scenario36: explicit copy reinstall failed on dangling SSOT skill symlinks"
fi

printf 'not a dir\n' > "$SCENARIO36/badfile/.agents/skills/ssot-doctor"
if HOME="$SCENARIO36/userhome" SOURCE_DIR="$PROJECT_ROOT" \
   "$BASH" -c "cd '$SCENARIO36/badfile' && \"\$BASH\" '$INSTALLER' --agent codex --scope project --lang en --yes" >/dev/null 2>&1; then
  fail "scenario36: install should refuse replacing regular file at skill slot"
else
  pass "scenario36: install still refuses replacing regular file at skill slot"
fi
ln -s "$SCENARIO36/missing/unrelated" "$SCENARIO36/badlink/.agents/skills/ssot-doctor"
if HOME="$SCENARIO36/userhome" SOURCE_DIR="$PROJECT_ROOT" \
   "$BASH" -c "cd '$SCENARIO36/badlink' && \"\$BASH\" '$INSTALLER' --agent codex --scope project --lang en --yes" >/dev/null 2>&1; then
  fail "scenario36: install should refuse replacing arbitrary dangling symlink"
else
  pass "scenario36: install still refuses replacing arbitrary dangling symlink"
fi

# Scenario 37: fail-fast invalid SOURCE_DIR, stdin piped ./VERSION isolation,
# empty --uninstall refusal, and autodetect_agent session-vs-config precedence.
SCENARIO37="$WORK_ROOT/scenario37"
mkdir -p "$SCENARIO37/consumer" "$SCENARIO37/empty" "$SCENARIO37/userhome"
printf '99.88.77-consumer-app\n' > "$SCENARIO37/consumer/VERSION"

BAD_SRC_OUT="$(HOME="$SCENARIO37/userhome" SOURCE_DIR="$SCENARIO37/does-not-exist" \
  "$BASH" -c "cd '$SCENARIO37/empty' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" 2>&1)"
if [[ $? -ne 0 ]] && grep -q 'SOURCE_DIR does not exist' <<< "$BAD_SRC_OUT"; then
  pass "scenario37: explicit missing SOURCE_DIR fails fast"
else
  fail "scenario37: invalid SOURCE_DIR did not fail fast (out=$BAD_SRC_OUT)"
fi

PIPE_VER="$(cd "$SCENARIO37/consumer" && "$BASH" -s -- --version < "$INSTALLER" 2>&1)"
if [[ "$PIPE_VER" == "unknown" ]]; then
  pass "scenario37: piped stdin --version ignores consumer ./VERSION"
else
  fail "scenario37: piped stdin --version leaked consumer VERSION ('$PIPE_VER')"
fi

EMPTY_UNINST="$(HOME="$SCENARIO37/userhome" \
  "$BASH" -c "cd '$SCENARIO37/empty' && \"\$BASH\" '$INSTALLER' --uninstall --agent codex --scope project --yes" 2>&1)"
if [[ $? -ne 0 ]] && grep -q 'no installed SSOT-CONTEXT bundles found' <<< "$EMPTY_UNINST"; then
  pass "scenario37: --uninstall on empty target fails cleanly instead of claiming Uninstalled"
else
  fail "scenario37: --uninstall on empty target should fail cleanly (out=$EMPTY_UNINST)"
fi

if env -i PATH="$PATH" SSOT_TEST_INSTALLER="$INSTALLER" "$BASH" <<'SH' >"$SCENARIO37/autodetect.log" 2>&1
source <(sed '/^main "\$@"$/d' "$SSOT_TEST_INSTALLER")
DETECTED_AGENTS=()
CODEX_HOME="/tmp/codex-home"
CURSOR_TRACE_ID="trace-123"
[[ "$(autodetect_agent)" == "cursor" ]]
unset CURSOR_TRACE_ID
ANTIGRAVITY_AGENT=1
[[ "$(autodetect_agent)" == "antigravity-app" ]]
unset ANTIGRAVITY_AGENT
[[ "$(autodetect_agent)" == "codex" ]]
unset CODEX_HOME
CLAUDE_CONFIG_DIR="/tmp/claude-cfg"
[[ "$(autodetect_agent)" == "claude-code" ]]
unset CLAUDE_CONFIG_DIR
DSH_HOME="/tmp/dsh-home"
[[ "$(autodetect_agent)" == "dsh" ]]
CODEX_HOME="/tmp/codex-home"
! autodetect_agent >/dev/null 2>&1
SH
then
  pass "scenario37: autodetect_agent honors session precedence, CLAUDE_CONFIG_DIR, DSH_HOME, and rejects ambiguity"
else
  fail "scenario37: autodetect_agent precedence check failed ($(cat "$SCENARIO37/autodetect.log"))"
fi

# Scenario 38: Cross-repo $PWD isolation for --check-block / --sync-block.
# Standing inside repo-old (stale project .agents/skills v5.12) while checking/syncing
# /repo-other/AGENTS.md (which relies on global v5.20) must NEVER pick repo-old's skills.
SCENARIO38="$WORK_ROOT/scenario38"
mkdir -p "$SCENARIO38/repo-old" "$SCENARIO38/repo-other" "$SCENARIO38/standalone" "$SCENARIO38/userhome"
cp "$INSTALLER" "$SCENARIO38/standalone/install.sh"
HOME="$SCENARIO38/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent codex --scope global --lang en --yes >/dev/null 2>&1 \
  || fail "scenario38: global codex install failed"
HOME="$SCENARIO38/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO38/repo-old' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1 \
  || fail "scenario38: repo-old project install failed"
cat > "$SCENARIO38/repo-old/.agents/skills/ssot-bootstrap/assets/templates/adapter-thin.md" <<'EOF'
<!-- SSOT-CONTEXT:BEGIN -->
## SSOT workflow
Stale repo-old v5.12 block mentioning $ssot-preflight $ssot-bootstrap $ssot-closeout $ssot-doctor.
<!-- SSOT-CONTEXT:END -->
EOF
sed -i.bak 's/protocol_version: "[^"]*"/protocol_version: "5.12"/' "$SCENARIO38/repo-old/.agents/skills/ssot-preflight/SKILL.md"
rm -f "$SCENARIO38/repo-old/.agents/skills/ssot-preflight/SKILL.md.bak"
printf '<!-- SSOT-CONTEXT:BEGIN -->\n## SSOT workflow\nOld block.\n<!-- SSOT-CONTEXT:END -->\n' > "$SCENARIO38/repo-other/AGENTS.md"

SYNC38_OUT="$(HOME="$SCENARIO38/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
  "$BASH" -c "cd '$SCENARIO38/repo-old' && \"\$BASH\" '$SCENARIO38/standalone/install.sh' --sync-block '$SCENARIO38/repo-other/AGENTS.md'" 2>&1)"
SYNC38_RC=$?
if [[ $SYNC38_RC -eq 0 ]] &&
   ! grep -q 'Stale repo-old v5.12 block' "$SCENARIO38/repo-other/AGENTS.md" &&
   HOME="$SCENARIO38/userhome" SSOT_CONTEXT_REPO_URL="http://127.0.0.1:1/unreachable.git" \
   "$BASH" -c "cd '$SCENARIO38/repo-old' && \"\$BASH\" '$SCENARIO38/standalone/install.sh' --check-block '$SCENARIO38/repo-other/AGENTS.md'" >/dev/null 2>&1 &&
   SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO38/repo-other/AGENTS.md" >/dev/null 2>&1; then
  pass "scenario38: --sync-block/--check-block isolates target repo from unrelated stale \$PWD"
else
  fail "scenario38: cross-repo \$PWD bleed detected (rc=$SYNC38_RC, out=$SYNC38_OUT)"
fi

# Scenario 39: Canonical symlink deduplication in dedup_targets and promptscript global skip warning.
SCENARIO39="$WORK_ROOT/scenario39"
mkdir -p "$SCENARIO39/userhome/.claude/skills" "$SCENARIO39/userhome/.codex"
ln -s "$SCENARIO39/userhome/.claude/skills" "$SCENARIO39/userhome/.codex/skills"
DEDUP39_OUT="$(HOME="$SCENARIO39/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent claude-code,codex,promptscript --scope global --lang en --yes 2>&1)"
DEDUP39_RC=$?
if [[ $DEDUP39_RC -eq 0 ]] &&
   grep -q 'same target as Claude Code' <<< "$DEDUP39_OUT" &&
   grep -q 'PromptScript has no global install location' <<< "$DEDUP39_OUT" &&
   [[ -f "$SCENARIO39/userhome/.claude/skills/ssot-preflight/SKILL.md" ]]; then
  pass "scenario39: dedup_targets canonicalizes symlinked bases and warns when skipping promptscript"
else
  fail "scenario39: dedup_targets canonicalization/warning failed (rc=$DEDUP39_RC, out=$DEDUP39_OUT)"
fi

# Scenario 40: English format-5 block with Chinese ENTRY path containing 空间/工作流 stays lang=en.
SCENARIO40="$WORK_ROOT/scenario40"
mkdir -p "$SCENARIO40"
cat > "$SCENARIO40/EN-CN-PATH.md" <<'EOF'
<!-- SSOT-CONTEXT:BEGIN -->
## Maintained context

个人空间/工作流/README.md defines this space (`ssot_format: 5`); old text.
<!-- SSOT-CONTEXT:END -->
EOF
SYNC40_OUT="$(SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --sync-block "$SCENARIO40/EN-CN-PATH.md" 2>&1)"
SYNC40_RC=$?
if [[ $SYNC40_RC -eq 0 ]] &&
   grep -q 'lang=en' <<< "$SYNC40_OUT" &&
   grep -q '个人空间/工作流/README.md defines this space' "$SCENARIO40/EN-CN-PATH.md" &&
   SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" --check-block "$SCENARIO40/EN-CN-PATH.md" >/dev/null 2>&1; then
  pass "scenario40: detect_block_lang keeps English format-5 block with Chinese ENTRY path as lang=en"
else
  fail "scenario40: detect_block_lang misclassified EN format-5 block (rc=$SYNC40_RC, out=$SYNC40_OUT)"
fi

# Scenario 41: dsh agent registration (list, project, global, DSH_HOME) and updated WIRE_TARGET_HINT.
SCENARIO41="$WORK_ROOT/scenario41"
mkdir -p "$SCENARIO41/userhome" "$SCENARIO41/proj" "$SCENARIO41/custom-dsh"
LIST41="$(HOME="$SCENARIO41/userhome" "$BASH" "$INSTALLER" --list-agents 2>&1)"
if grep -E '^  dsh +DeepSeek Harness \(dsh\)' <<< "$LIST41" >/dev/null; then
  pass "scenario41: --list-agents includes dsh (DeepSeek Harness)"
else
  fail "scenario41: --list-agents missing dsh entry"
fi
INST41_PROJ="$(HOME="$SCENARIO41/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO41/proj' && \"\$BASH\" '$INSTALLER' --non-interactive --agent dsh --scope project --lang en --yes" 2>&1)"
if [[ $? -eq 0 ]] && [[ -f "$SCENARIO41/proj/.dsh/skills/ssot-preflight/SKILL.md" ]] &&
   grep -q '\.cursor/rules/ssot\.mdc / \.cursorrules' <<< "$INST41_PROJ"; then
  pass "scenario41: dsh project install lands in .dsh/skills and wire hint prioritizes .cursor/rules/ssot.mdc"
else
  fail "scenario41: dsh project install or wire hint failed (out=$INST41_PROJ)"
fi
HOME="$SCENARIO41/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent dsh --scope global --lang en --yes >/dev/null 2>&1 \
  || fail "scenario41: dsh default global install failed"
assert_file "scenario41: dsh global install lands in ~/.dsh/skills" "$SCENARIO41/userhome/.dsh/skills/ssot-preflight/SKILL.md"
HOME="$SCENARIO41/userhome" DSH_HOME="$SCENARIO41/custom-dsh" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" "$INSTALLER" --non-interactive --agent dsh --scope global --lang en --yes >/dev/null 2>&1 \
  || fail "scenario41: dsh DSH_HOME global install failed"
assert_file "scenario41: dsh global install honors DSH_HOME" "$SCENARIO41/custom-dsh/skills/ssot-preflight/SKILL.md"

# Scenario 42: select_agents handles End/PgDn on zero search matches without cur=-1 crash under set -u.
SCENARIO42="$WORK_ROOT/scenario42"
mkdir -p "$SCENARIO42"
if env -i PATH="$PATH" HOME="$SCENARIO42" SSOT_TEST_INSTALLER="$INSTALLER" "$BASH" <<'SH' >"$SCENARIO42/picker.log" 2>&1
set -euo pipefail
source <(sed '/^main "\$@"$/d' "$SSOT_TEST_INSTALLER")
parse_agent_registry
validate_registry
DETECTED_AGENTS=("codex")
# Search non-matching query, press End, PgDn, PgUp, space, Esc (clear), Enter (confirm).
exec 4< <(printf '/zzzz-no-such-agent\n\033[F\033[6~\033[5~ \033\n\n')
PROMPT_FD=4
select_agents "Pick" "project" "${ALL_AGENTS[@]}"
[[ "${#SELECTED_AGENT_KEYS[@]}" -eq 1 && "${SELECTED_AGENT_KEYS[0]}" == "codex" ]]
SH
then
  pass "scenario42: select_agents handles End/PgDn/space on 0 search matches cleanly under set -u"
else
  fail "scenario42: select_agents crashed on empty search navigation ($(cat "$SCENARIO42/picker.log"))"
fi

# Scenario 43: Authentic v2-final backward-compatibility fixture (SSOT-SKILL markers + owned SKILL_STYLE.md + 6 skills)
# and clean upgrade from v2-final to current bundle.
SCENARIO43="$WORK_ROOT/scenario43"
mkdir -p "$SCENARIO43/v2src/skills" "$SCENARIO43/proj" "$SCENARIO43/userhome"
printf '2.86\n' > "$SCENARIO43/v2src/VERSION"
printf '<!-- SSOT-SKILL bundle companion; owned by install.sh -->\n# SKILL_STYLE\n' > "$SCENARIO43/v2src/skills/SKILL_STYLE.md"
for sk in ssot-preflight ssot-bootstrap ssot-closeout ssot-doctor ssot-audit ssot-skill; do
  mkdir -p "$SCENARIO43/v2src/skills/$sk/agents"
  cat > "$SCENARIO43/v2src/skills/$sk/SKILL.md" <<EOF
---
name: $sk
description: v2-final compatibility fixture skill for $sk covering repository workflows.
metadata:
  protocol_version: "2.86"
---
# $sk
EOF
  cat > "$SCENARIO43/v2src/skills/$sk/agents/openai.yaml" <<EOF
interface:
  display_name: "$sk"
  short_description: "v2 fixture"
  default_prompt: "Use \$$sk"
EOF
done
mkdir -p "$SCENARIO43/v2src/skills/ssot-bootstrap/assets/templates/en"
cat > "$SCENARIO43/v2src/skills/ssot-bootstrap/assets/templates/en/adapter-thin.md" <<'EOF'
# Adapter

<!-- SSOT-SKILL:BEGIN -->
## SSOT workflow
Use `$ssot-preflight`, `$ssot-bootstrap`, `$ssot-closeout`, `$ssot-audit`, and `$ssot-doctor`.
<!-- SSOT-SKILL:END -->
EOF
cat > "$SCENARIO43/v2src/skills/ssot-bootstrap/assets/templates/en/architecture-readme.md" <<'EOF'
# Architecture
EOF
git -C "$SCENARIO43/v2src" init -q
git -C "$SCENARIO43/v2src" symbolic-ref HEAD refs/heads/main
git -C "$SCENARIO43/v2src" add -A
git -C "$SCENARIO43/v2src" -c core.hooksPath=/dev/null -c commit.gpgsign=false \
  -c user.name=SSOT-test -c user.email=ssot-test@example.invalid commit -qm 'v2-final authentic fixture'
git -C "$SCENARIO43/v2src" tag v2-final

V2_INST_OUT="$(env -u SOURCE_DIR HOME="$SCENARIO43/userhome" SSOT_CONTEXT_REPO_URL="$SCENARIO43/v2src" \
  "$BASH" -c "cd '$SCENARIO43/proj' && \"\$BASH\" '$INSTALLER' --non-interactive --agent claude-code --scope project --lang en --yes --ref v2-final" 2>&1)"
V2_INST_RC=$?
if [[ $V2_INST_RC -eq 0 ]] &&
   [[ -f "$SCENARIO43/proj/.claude/skills/SKILL_STYLE.md" ]] &&
   [[ -f "$SCENARIO43/proj/.claude/skills/ssot-audit/SKILL.md" ]] &&
   [[ -f "$SCENARIO43/proj/.claude/skills/ssot-skill/SKILL.md" ]] &&
   grep -q 'SSOT-SKILL:BEGIN' <<< "$V2_INST_OUT"; then
  pass "scenario43: authentic v2-final fixture installs all 6 skills, owned SKILL_STYLE.md, and SSOT-SKILL wire block"
else
  fail "scenario43: authentic v2-final fixture install failed (rc=$V2_INST_RC, out=$V2_INST_OUT)"
fi
V2_UPG_OUT="$(HOME="$SCENARIO43/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO43/proj' && \"\$BASH\" '$INSTALLER' --upgrade --agent claude-code --scope project" 2>&1)"
V2_UPG_RC=$?
if [[ $V2_UPG_RC -eq 0 ]] &&
   [[ ! -e "$SCENARIO43/proj/.claude/skills/SKILL_STYLE.md" ]] &&
   [[ -f "$SCENARIO43/proj/.claude/skills/ssot-audit/SKILL.md" ]] &&
   grep -q 'read-only for agents until migrated' <<< "$V2_UPG_OUT"; then
  pass "scenario43: upgrading authentic v2-final install warns on v2->v4, retires SKILL_STYLE.md, and preserves shims"
else
  fail "scenario43: upgrade from authentic v2-final failed (rc=$V2_UPG_RC, out=$V2_UPG_OUT)"
fi

# Scenario 44: --check-block isolates target repo root from ambient GIT_DIR/GIT_WORK_TREE env vars
# (e.g. when invoked from a Git hook or another worktree).
SCENARIO44="$WORK_ROOT/scenario44"
mkdir -p "$SCENARIO44/other-repo" "$SCENARIO44/target-repo/nested" "$SCENARIO44/userhome"
git -C "$SCENARIO44/other-repo" init -q
git -C "$SCENARIO44/target-repo" init -q
HOME="$SCENARIO44/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO44/target-repo' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" >/dev/null 2>&1
cp "$PROJECT_ROOT/skills/ssot-bootstrap/assets/templates/en/adapter-thin.md" "$SCENARIO44/target-repo/nested/AGENTS.md"
S44_OUT="$(env -u SOURCE_DIR HOME="$SCENARIO44/userhome" \
  GIT_DIR="$SCENARIO44/other-repo/.git" GIT_WORK_TREE="$SCENARIO44/other-repo" \
  "$BASH" -c "cd '$SCENARIO44/other-repo' && \"\$BASH\" '$INSTALLER' --check-block '$SCENARIO44/target-repo/nested/AGENTS.md'" 2>&1)"
S44_RC=$?
if [[ $S44_RC -eq 0 ]] && grep -q 'managed block up-to-date' <<< "$S44_OUT"; then
  pass "scenario44: --check-block ignores ambient GIT_DIR/GIT_WORK_TREE when locating target repo skills"
else
  fail "scenario44: --check-block was polluted by ambient GIT_DIR/GIT_WORK_TREE (rc=$S44_RC, out=$S44_OUT)"
fi

# Scenario 45: --scope project inside a Git subdirectory emits a non-blocking monorepo discovery warning,
# while installing at the Git root stays quiet.
SCENARIO45="$WORK_ROOT/scenario45"
mkdir -p "$SCENARIO45/mono/packages/app" "$SCENARIO45/userhome"
git -C "$SCENARIO45/mono" init -q
S45_SUB_OUT="$(HOME="$SCENARIO45/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO45/mono/packages/app' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" 2>&1)"
S45_SUB_RC=$?
if [[ $S45_SUB_RC -eq 0 ]] &&
   [[ -f "$SCENARIO45/mono/packages/app/.agents/skills/ssot-preflight/SKILL.md" ]] &&
   grep -q 'Git subdirectory' <<< "$S45_SUB_OUT" &&
   grep -q -- '--scope global' <<< "$S45_SUB_OUT"; then
  pass "scenario45: --scope project inside a Git subdirectory emits non-blocking monorepo discovery warning"
else
  fail "scenario45: expected monorepo subdirectory warning (rc=$S45_SUB_RC, out=$S45_SUB_OUT)"
fi
S45_ROOT_OUT="$(HOME="$SCENARIO45/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO45/mono' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" 2>&1)"
S45_ROOT_RC=$?
if [[ $S45_ROOT_RC -eq 0 ]] && ! grep -q 'Git subdirectory' <<< "$S45_ROOT_OUT"; then
  pass "scenario45: --scope project at Git repository root does not emit subdirectory warning"
else
  fail "scenario45: unexpected subdirectory warning at Git root (rc=$S45_ROOT_RC, out=$S45_ROOT_OUT)"
fi

# Scenario 46: Target skill identity guard refuses to overwrite an unrelated non-empty directory
# occupying an ssot-* slot, while still allowing an empty placeholder directory.
SCENARIO46="$WORK_ROOT/scenario46"
mkdir -p "$SCENARIO46/proj/.agents/skills/ssot-preflight" "$SCENARIO46/userhome"
cat > "$SCENARIO46/proj/.agents/skills/ssot-preflight/SKILL.md" <<'EOF'
---
name: some-other-skill
description: Unrelated third-party skill occupying the same folder name.
---
# Unrelated
EOF
S46_OUT="$(HOME="$SCENARIO46/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO46/proj' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" 2>&1)"
S46_RC=$?
if [[ $S46_RC -ne 0 ]] &&
   grep -q 'refusing to replace unrelated non-empty directory' <<< "$S46_OUT" &&
   grep -q 'name: some-other-skill' "$SCENARIO46/proj/.agents/skills/ssot-preflight/SKILL.md"; then
  pass "scenario46: target skill identity guard refuses to overwrite unrelated non-empty skill directory"
else
  fail "scenario46: expected refusal on unrelated skill directory (rc=$S46_RC, out=$S46_OUT)"
fi
rm -rf "$SCENARIO46/proj/.agents/skills/ssot-preflight"
mkdir -p "$SCENARIO46/proj/.agents/skills/ssot-preflight"
S46_EMPTY_OUT="$(HOME="$SCENARIO46/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO46/proj' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" 2>&1)"
S46_EMPTY_RC=$?
if [[ $S46_EMPTY_RC -eq 0 ]] &&
   grep -q 'name: ssot-preflight' "$SCENARIO46/proj/.agents/skills/ssot-preflight/SKILL.md"; then
  pass "scenario46: empty placeholder skill directory is still replaced cleanly"
else
  fail "scenario46: empty placeholder directory install failed (rc=$S46_EMPTY_RC, out=$S46_EMPTY_OUT)"
fi

# Scenario 47: Installing when another agent/scope already holds SSOT-CONTEXT emits a read-only
# duplicate discovery warning without touching the other copy.
SCENARIO47="$WORK_ROOT/scenario47"
mkdir -p "$SCENARIO47/proj" "$SCENARIO47/userhome"
HOME="$SCENARIO47/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO47/proj' && \"\$BASH\" '$INSTALLER' --quickstart --agent claude-code --scope global --lang en" >/dev/null 2>&1
S47_OUT="$(HOME="$SCENARIO47/userhome" SOURCE_DIR="$PROJECT_ROOT" \
  "$BASH" -c "cd '$SCENARIO47/proj' && \"\$BASH\" '$INSTALLER' --quickstart --agent codex --scope project --lang en" 2>&1)"
S47_RC=$?
if [[ $S47_RC -eq 0 ]] &&
   grep -q 'another SSOT-CONTEXT installation already exists' <<< "$S47_OUT" &&
   grep -q '.claude/skills' <<< "$S47_OUT" &&
   [[ -f "$SCENARIO47/userhome/.claude/skills/ssot-preflight/SKILL.md" ]]; then
  pass "scenario47: cross-scope/cross-agent duplicate install warns read-only and preserves existing copy"
else
  fail "scenario47: expected duplicate installation warning (rc=$S47_RC, out=$S47_OUT)"
fi

# Scenario 48: a mixed-host project can audit versions and refresh only marked blocks.
SCENARIO48="$WORK_ROOT/scenario48"
mkdir -p "$SCENARIO48/project/.github" "$SCENARIO48/project/.windsurf/skills" "$SCENARIO48/userhome"
batch_install() (
  cd "$SCENARIO48/project" || exit 1
  HOME="$SCENARIO48/userhome" SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" "$@"
)
batch_install --quickstart --agent codex,dsh --scope project --lang en >/dev/null ||
  fail "scenario48: multi-host fixture setup"
S48_VERSION="$(cat "$PROJECT_ROOT/VERSION")"
S48_OUT="$(batch_install --check-all)" &&
  [[ "$S48_OUT" == *".agents/skills: v$S48_VERSION"* && "$S48_OUT" == *".dsh/skills: v$S48_VERSION"* &&
     "$S48_OUT" == *".windsurf/skills: no SSOT skills installed"* ]] &&
  pass "scenario48: two current hosts and an empty host reported" ||
  fail "scenario48: clean project audit ($S48_OUT)"
S48_SKILL="$SCENARIO48/project/.dsh/skills/ssot-preflight/SKILL.md"
sed -E 's/protocol_version: .*/protocol_version: "0.1"/' "$S48_SKILL" > "$SCENARIO48/old-skill"
cp "$SCENARIO48/old-skill" "$S48_SKILL"
if S48_OUT="$(batch_install --check-all)" || ! cmp -s "$S48_SKILL" "$SCENARIO48/old-skill" ||
   [[ "$S48_OUT" != *".dsh/skills: v0.1"* || "$S48_OUT" != *"--upgrade --agent dsh --scope project"* ]]; then
  fail "scenario48: read-only host skew check ($S48_OUT)"
else
  pass "scenario48: outdated dsh version fails audit and identifies the project upgrade"
fi
batch_install --upgrade --agent dsh --scope project >/dev/null && batch_install --check-all >/dev/null &&
  pass "scenario48: targeted dsh upgrade restores host parity" ||
  fail "scenario48: targeted dsh upgrade"

if python3 -B - "$INSTALLER" "$PROJECT_ROOT" "$SCENARIO48" <<'PYTEST'
import os, pathlib, subprocess, sys
installer, source, fixture = map(pathlib.Path, sys.argv[1:])
project = fixture / 'project'
env = dict(os.environ, SOURCE_DIR=str(source), HOME=str(fixture / 'userhome'), SSOT_LANG='en')
def run(flag, success):
    result = subprocess.run([os.environ['BASH_BIN'], installer, flag], env=env, cwd=project, capture_output=True)
    assert (result.returncode == 0) == success, (flag, result.stdout, result.stderr)
    return result.stdout

expected, stale = {}, {}
begin, end = b'<!-- SSOT-CONTEXT:BEGIN -->', b'<!-- SSOT-CONTEXT:END -->'
for name, lang, template in [('AGENTS.md', 'en', 'adapter-thin.md'),
                             ('COPILOT.md', 'zh', 'adapter-thin.md'),
                             ('.github/copilot-instructions.md', 'zh', 'context-adapter.md'),
                             ('Team instructions', 'en', 'context-adapter.md')]:
    data = (source / 'skills/ssot-bootstrap/assets/templates' / lang / template).read_bytes()
    block = data[data.index(begin):data.index(end) + len(end)].replace(b'ENTRY', b'Owners/Team & Context.md')
    prefix, suffix = b'Local instructions  \r\n', b'\n\tLocal tail without newline'
    file = project / name
    block = block.replace(b'\n', b'\r\n')
    expected[file] = prefix + block + suffix
    stale[file] = prefix + block.replace(end, b'old local wording\r\n' + end) + suffix
    file.write_bytes(stale[file])
alias = project / 'CLAUDE.md'
alias.symlink_to('AGENTS.md')
unmarked = project / 'GEMINI.md'
unmarked.write_bytes(b'user-owned\r\n')
out = run('--check-all', False)
assert b'--sync-all' in out and all(os.fsencode(p.name) in out for p in stale)
assert all(p.read_bytes() == data for p, data in stale.items())
run('--sync-all', True)
assert all(p.read_bytes() == data for p, data in expected.items())
assert alias.is_symlink() and unmarked.read_bytes() == b'user-owned\r\n'
run('--check-all', True)
stats = {p: p.stat().st_mtime_ns for p in expected}
run('--sync-all', True)
assert all(p.stat().st_mtime_ns == stamp for p, stamp in stats.items())
PYTEST
then
  pass "scenario48: batch check and idempotent sync preserve mixed formats, languages, entry paths, symlinks and surrounding bytes"
else
  fail "scenario48: mixed project block audit and sync"
fi

# Both harnesses must stop before using an invalid temporary directory.
for harness in "$PROJECT_ROOT/tests/test-bundle-shape.sh" "$PROJECT_ROOT/tests/test-installer-e2e.sh"; do
  if SSOT_E2E_SUBTEST=1 TMPDIR="$WORK_ROOT/nonexistent" "$BASH" "$harness" >"$WORK_ROOT/bad-tmp.log" 2>&1; then
    fail "$(basename "$harness"): invalid TMPDIR unexpectedly succeeded"
  elif grep -q 'failed to create temporary directory' "$WORK_ROOT/bad-tmp.log"; then
    pass "$(basename "$harness"): invalid TMPDIR fails cleanly"
  else
    fail "$(basename "$harness"): invalid TMPDIR did not report failure"
  fi
done

# Exercise rejection and byte preservation for every malformed marker shape.
if python3 -B - "$INSTALLER" "$PROJECT_ROOT" "$WORK_ROOT" <<'PYTEST'
import os, pathlib, subprocess, sys
installer, root, tmp = sys.argv[1:]
env = dict(os.environ, SOURCE_DIR=root)
p = pathlib.Path(tmp) / "marker-parity.md"
b, e = b"<!-- SSOT-CONTEXT:BEGIN -->", b"<!-- SSOT-CONTEXT:END -->"
for data in (b"no markers", b, e, e+b"\n"+b, b+b"\n"+b+b"\n"+e,
             b+b"\n<!-- SSOT-SKILL:END -->", b+b" broken", b+b"\n"+e+b"\n\xff"):
    p.write_bytes(data)
    for flag in ("--check-block", "--sync-block"):
        result = subprocess.run([os.environ["BASH_BIN"], installer, flag, str(p)], env=env, capture_output=True)
        assert result.returncode != 0, (flag, data, result.stdout)
        assert p.read_bytes() == data
for lang in ("en", "zh"):
    for template in ("adapter-thin.md", "context-adapter.md"):
        text = (pathlib.Path(root)/"skills/ssot-bootstrap/assets/templates"/lang/template).read_bytes()
        block = text[text.index(b):text.index(e)+len(e)].replace(b"ENTRY", b"INDEX.md")
        for nl in (b"\n", b"\r\n"):
            p.write_bytes(b"Prefix"+nl+block.replace(b"\n", nl)+nl+b"Suffix")
            assert subprocess.run([os.environ["BASH_BIN"], installer, "--check-block", str(p)], env=env, capture_output=True).returncode == 0
            stale = b"Prefix"+nl+b+nl+b"## SSOT workflow"+nl+b"Stale"+nl+e+nl+b"Suffix"
            p.write_bytes(stale)
            assert subprocess.run([os.environ["BASH_BIN"], installer, "--sync-block", str(p)], env=env, capture_output=True).returncode == 0
            data = p.read_bytes()
            assert data.startswith(b"Prefix"+nl) and data.endswith(nl+b"Suffix")
# The END line separator belongs to the untouched suffix, even if it differs.
p.write_bytes(b"Prefix\r\n"+b+b"\nold\n"+e+b"\r\nSuffix")
assert subprocess.run([os.environ["BASH_BIN"], installer, "--sync-block", str(p)], env=env, capture_output=True).returncode == 0
assert p.read_bytes().startswith(b"Prefix\r\n") and p.read_bytes().endswith(e+b"\r\nSuffix")
# A managed END itself can also be the unterminated last line.
p.write_bytes(b+b"\nold\n"+e)
assert subprocess.run([os.environ["BASH_BIN"], installer, "--sync-block", str(p)], env=env, capture_output=True).returncode == 0
assert p.read_bytes().endswith(e)
PYTEST
then
  pass "managed marker parity and byte preservation"
else
  fail "managed marker parity and byte preservation"
fi

# Exercise both a normal install and the downloaded quickstart with one consumer.
# Fresh installs ship the lean 4-file core toolkit; --with-extra-tools opts into extra tools/hooks.
consumer="$SCENARIO2/project"
for toolkit in "$CLAUDE_BASE/../ssot-tools" "$SCENARIO21/project/.claude/ssot-tools"; do
  for file in ssot _ssot_common.py ssot-layers.py ssot-search.py; do
    cmp -s "$PROJECT_ROOT/tools/$file" "$toolkit/$file" || fail "incorrect installed core $file in $toolkit"
  done
  assert_no_file "default install omits optional ssot-backlinks.py" "$toolkit/ssot-backlinks.py"
  assert_no_file "default install omits optional ssot-precommit.sh" "$toolkit/ssot-precommit.sh"
  [[ -x "$toolkit/ssot" ]] || fail "installed CLI must be executable"
  expected_marker="$(printf 'SSOT-CONTEXT\n%s' "$(cat "$PROJECT_ROOT/VERSION")")"
  [[ "$(cat "$toolkit/.ssot-tools-owner")" == "$expected_marker" ]] || fail "incorrect toolkit marker"
  assert_no_file "release helper stays in checkout" "$toolkit/release-notes.py"
  assert_no_file "local link helper stays in checkout" "$toolkit/link-local.py"
  if (cd "$consumer" && python3 "$toolkit/ssot" --help && python3 "$toolkit/ssot" check SSOT &&
       python3 "$toolkit/ssot" layers --json && python3 "$toolkit/ssot" search --json SSOT) >"$WORK_ROOT/cli.log" 2>&1; then
    pass "installed core CLI help, check, layers and search run from consumer"
  else
    fail "installed core CLI failed in consumer"; cat "$WORK_ROOT/cli.log"
  fi
done

tools_project="$WORK_ROOT/tools project"
mkdir "$tools_project"
toolkit="$tools_project/.agents/ssot-tools"
tools_install() (
  cd "$tools_project" || exit 1
  HOME="$WORK_ROOT/tools-home" SOURCE_DIR="$PROJECT_ROOT" "$BASH" "$INSTALLER" \
    --agent codex --scope project --lang en --yes "$@"
)
if tools_install --quickstart --no-tools --with-extra-tools >"$WORK_ROOT/conflict" 2>&1; then
  fail "--no-tools and --with-extra-tools should fail"
fi
assert_grep "mutually exclusive tools flags rejected" "$WORK_ROOT/conflict" "cannot be combined"
tools_install --quickstart --no-tools >/dev/null || fail "skills-only installation failed"
assert_no_dir "fresh --no-tools skips companion" "$toolkit"
skills_dir="$tools_project/.agents/skills"
echo old > "$skills_dir/ssot-doctor/sentinel"
mkdir "$toolkit"
echo foreign > "$toolkit/data"
if tools_install --upgrade >"$WORK_ROOT/refusal" 2>&1; then fail "took over foreign toolkit"; fi
assert_grep "upgrade identifies ownership conflict" "$WORK_ROOT/refusal" "unowned"
assert_file "foreign toolkit blocks skill promotion too" "$skills_dir/ssot-doctor/sentinel"
tools_install --uninstall >/dev/null || fail "foreign toolkit blocked skill removal"
assert_grep "foreign toolkit survives uninstall" "$toolkit/data" "^foreign$"
mv "$toolkit" "$tools_project/foreign"
tools_install --quickstart >"$WORK_ROOT/installed" || fail "toolkit installation failed"
assert_grep "completion shows runnable CLI" "$WORK_ROOT/installed" "ssot-tools/ssot --help"
assert_no_file "fresh quickstart omits extra tools" "$toolkit/ssot-impact.py"
echo stale > "$toolkit/ssot"
tools_install --upgrade --no-tools >/dev/null || fail "skills-only upgrade failed"
assert_grep "skills-only upgrade preserves prior tool" "$toolkit/ssot" "^stale$"
tools_install --upgrade >/dev/null || fail "toolkit upgrade failed"
cmp -s "$PROJECT_ROOT/tools/ssot" "$toolkit/ssot" || fail "upgrade did not refresh CLI"
assert_no_file "core-only upgrade stays core-only" "$toolkit/ssot-impact.py"
# Opt into extra tools and verify upgrade preserves them automatically.
tools_install --upgrade --with-extra-tools >/dev/null || fail "--with-extra-tools upgrade failed"
for file in ssot _ssot_common.py ssot-{layers,search,backlinks,impact,drift-scan,shard,survey,merge-driver,session-audit}.py \
            ssot-{precommit,claude-hook,codex-hook,hook-common}.sh; do
  cmp -s "$PROJECT_ROOT/tools/$file" "$toolkit/$file" || fail "missing extra tool $file after --with-extra-tools"
done
echo stale > "$toolkit/ssot-impact.py"
tools_install --upgrade >/dev/null || fail "plain upgrade after --with-extra-tools failed"
cmp -s "$PROJECT_ROOT/tools/ssot-impact.py" "$toolkit/ssot-impact.py" || fail "upgrade did not preserve and refresh extra tools"
pass "--with-extra-tools install and upgrade auto-preservation"
mkdir "$skills_dir/ssot-extra"
tools_install --uninstall >/dev/null || fail "uninstall with remaining SSOT skill failed"
assert_file "remaining SSOT skill retains toolkit" "$toolkit/ssot"
rmdir "$skills_dir/ssot-extra"
tools_install --uninstall >/dev/null || fail "uninstall of remaining toolkit failed"
assert_no_dir "owned toolkit removed after last SSOT skill" "$toolkit"

echo "=== RESULT: pass=$PASS fail=$FAIL ==="
[[ $FAIL -eq 0 ]] && exit 0 || exit 1
