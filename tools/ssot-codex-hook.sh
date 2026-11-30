#!/usr/bin/env bash
# Codex CLI 0.172.0 Stop hook. Configure hooks.json:
# {"hooks":{"Stop":[{"hooks":[{"type":"command","command":"/path/to/ssot-codex-hook.sh"}]}]}}
# SSOT_HOOK_ALWAYS=1 forces checking; SSOT_HOOK_STRICT=1 requires checker,
# Python and readable Git status. Warnings do not block.
set -euo pipefail
resolve_script_dir() {
  local path="${BASH_SOURCE[0]}" dir link hops=0
  while [[ -L "$path" ]]; do
    hops=$((hops + 1)); (( hops <= 40 )) || return 1
    link="$(readlink "$path")" || return 1
    if [[ "$link" == /* ]]; then path="$link"; else
      dir="$(cd "$(dirname "$path")" && pwd -P)" || return 1
      path="$dir/$link"
    fi
  done
  cd "$(dirname "$path")" && pwd -P
}
SCRIPT_DIR="$(resolve_script_dir)"
input="$(cat)"
# Python is required by Codex's JSON protocol and by the checker.
if ! command -v python3 >/dev/null 2>&1; then
  if [[ "${SSOT_HOOK_STRICT:-0}" == 1 && ! "$input" =~ \"stop_hook_active\"[[:space:]]*:[[:space:]]*true ]]; then
    printf '{"decision":"block","reason":"python3 not found"}\n'
  else
    printf '{}\n'
  fi
  exit 0
fi
active="$(python3 -c 'import json,sys
try: d=json.load(sys.stdin); print("1" if d.get("stop_hook_active") is True else "0")
except Exception: print("0")' <<< "$input")"
if [[ "$active" == 1 ]]; then printf '{}\n'; exit 0; fi
hook_cwd="$(python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("cwd") or "")
except Exception: pass' <<< "$input")"
if [[ -n "$hook_cwd" ]] && ! cd -- "$hook_cwd" 2>/dev/null; then
  printf '{"decision":"block","reason":"Cannot access hook cwd"}\n'; exit 0
fi
# shellcheck source=tools/ssot-hook-common.sh
source "$SCRIPT_DIR/ssot-hook-common.sh"
if ssot_hook_check; then printf '{}\n'; else
  python3 -c 'import json,sys; print(json.dumps({"decision":"block","reason":sys.argv[1]}, ensure_ascii=True))' "$HOOK_REASON"
fi
exit 0
