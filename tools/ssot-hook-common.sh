#!/usr/bin/env bash
# Shared, read-only Stop hook checks. Sets HOOK_REASON and returns 2 on a block.
ssot_hook_check() {
  local original root target resolved tracked=0 head=0 status_file entry xy path old checker cand output rc line count
  local -a dirty=() candidates=() args=()
  HOOK_REASON="" HOOK_ENTRY="" HOOK_DIRTY=""
  original="$(pwd -P)"
  if [[ -n "${SSOT_CHECKER:-}" && "$SSOT_CHECKER" != /* ]]; then
    SSOT_CHECKER="$original/$SSOT_CHECKER"
  fi
  for git_var in GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_SHALLOW_FILE; do
    git_val="${!git_var:-}"
    [[ -z "$git_val" || "$git_val" == /* ]] || export "$git_var=$original/$git_val"
  done
  root="$original"; IN_GIT=0
  if command -v git >/dev/null 2>&1 && root_candidate="$(git rev-parse --show-toplevel 2>/dev/null)" && [[ -d "$root_candidate" ]]; then
    root="$(cd "$root_candidate" && pwd -P)"; IN_GIT=1
  fi
  cd "$root" || return 0
  target="${SSOT_DIR:-SSOT}"
  resolved="$(readlink -m -- "$target")" || { HOOK_REASON='Cannot resolve SSOT target'; return 2; }
  if [[ "$resolved" != "$root" && "$resolved" != "$root/"* ]]; then
    HOOK_REASON="SSOT target is outside workspace root: $target"; return 2
  fi
  # Keep the lexical name for Git, including when the target is a symlink.
  target="$(readlink -ms -- "$target")"
  if [[ "$target" != "$root" && "$target" != "$root/"* ]]; then
    HOOK_REASON="SSOT target is outside workspace root: $target"; return 2
  fi
  target="${target#"$root"/}"; [[ "$target" != "$root" ]] || target=.
  if [[ "$IN_GIT" == 1 ]]; then
    git rev-parse --verify --quiet HEAD >/dev/null 2>&1 && head=1
    if git ls-files --error-unmatch -- "$target" >/dev/null 2>&1 || { [[ "$head" == 1 ]] && git cat-file -e "HEAD:$target" 2>/dev/null; }; then tracked=1; fi
  fi
  if [[ -d "$target" ]]; then
    HOOK_ENTRY="$target/README.md"
    resolved="$(readlink -m -- "$HOOK_ENTRY")"
    if [[ "$resolved" != "$root" && "$resolved" != "$root/"* ]]; then HOOK_REASON="SSOT entry is outside workspace root: $HOOK_ENTRY"; return 2; fi
    if [[ ! -f "$HOOK_ENTRY" ]]; then
      if [[ "$IN_GIT" == 1 ]] && { git ls-files --error-unmatch -- "$HOOK_ENTRY" >/dev/null 2>&1 || { [[ "$head" == 1 ]] && git cat-file -e "HEAD:$HOOK_ENTRY" 2>/dev/null; }; }; then
        HOOK_REASON="Tracked SSOT entry is missing: $HOOK_ENTRY"; return 2
      fi
      HOOK_ENTRY=""; return 0
    fi
  elif [[ -f "$target" ]]; then HOOK_ENTRY="$target"
  elif [[ "$tracked" == 1 ]]; then HOOK_REASON="Tracked SSOT target is missing: $target"; return 2
  else return 0
  fi
  HAS_DELETION_OR_RENAME=0
  if [[ "$IN_GIT" == 1 ]]; then
    status_file="$(mktemp)" || { HOOK_REASON='Cannot create status file'; return 2; }
    if ! git status --porcelain=v1 -z --untracked-files=normal >"$status_file" 2>/dev/null; then
      rm -f "$status_file"
      if [[ "${SSOT_HOOK_STRICT:-0}" == 1 ]]; then HOOK_REASON='Cannot read git status'; return 2; fi
      return 0
    fi
    while IFS= read -r -d '' entry; do
      xy="${entry:0:2}"; path="${entry:3}"; old=""
      if [[ "$xy" == *R* || "$xy" == *C* ]]; then IFS= read -r -d '' old || break; fi
      [[ "$xy" != *D* && "$xy" != *R* ]] || HAS_DELETION_OR_RENAME=1
      for path in "$path" "$old"; do
        [[ -n "$path" ]] || continue
        if [[ "$path" == "$target" || "$path" == "$target/"* || "$path" == *.md ]]; then dirty+=("$path"); fi
      done
    done < "$status_file"
    rm -f "$status_file"
    if [[ ${#dirty[@]} -eq 0 && "$HAS_DELETION_OR_RENAME" == 0 && "${SSOT_HOOK_ALWAYS:-0}" != 1 ]]; then HOOK_ENTRY=""; return 0; fi
  fi
  for path in "${dirty[@]:0:8}"; do
    # Bash %q escapes control characters, including newlines.
    printf -v line '%q' "$path"; HOOK_DIRTY+="${HOOK_DIRTY:+ }$line"
  done
  [[ "${HOOK_MODE:-stop}" != pre-compact ]] || return 0
  checker=""
  if [[ -n "${SSOT_CHECKER:-}" ]]; then
    [[ ! -f "$SSOT_CHECKER" ]] || checker="$SSOT_CHECKER"
  else
    candidates=("$root/.claude/skills/ssot-doctor/assets/scripts/ssot-check.py" "$root/.agents/skills/ssot-doctor/assets/scripts/ssot-check.py" "$root/.dsh/skills/ssot-doctor/assets/scripts/ssot-check.py" "${HOME:-}/.claude/skills/ssot-doctor/assets/scripts/ssot-check.py" "${HOME:-}/.agents/skills/ssot-doctor/assets/scripts/ssot-check.py" "${HOME:-}/.gemini/config/skills/ssot-doctor/assets/scripts/ssot-check.py" "$SCRIPT_DIR/../skills/ssot-doctor/assets/scripts/ssot-check.py")
    for cand in "${candidates[@]}"; do [[ ! -f "$cand" ]] || { checker="$cand"; break; }; done
  fi
  if [[ -z "$checker" ]] || ! command -v python3 >/dev/null 2>&1; then
    if [[ "${SSOT_HOOK_STRICT:-0}" == 1 ]]; then HOOK_REASON='ssot-check.py or python3 not found'; return 2; fi
    return 0
  fi
  args=("$target"); [[ "$head" != 1 ]] || args+=(--since HEAD)
  if output="$(python3 -B "$checker" "${args[@]}" 2>&1)"; then return 0; else rc=$?; fi
  HOOK_REASON="SSOT-CONTEXT stop hook blocked completion: ssot-check.py reported mechanical issues (exit $rc)."
  count=0
  while IFS= read -r line && (( count < 40 )); do HOOK_REASON+=$'\n'"$line"; count=$((count + 1)); done <<< "$output"
  return 2
}
