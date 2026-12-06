#!/usr/bin/env bash
# Shared, read-only Stop hook checks. Sets HOOK_REASON and returns 2 on a block.
# Resolve missing components and symlinks without GNU readlink options.
# Lexical mode preserves symlinks for Git pathspecs; physical mode follows them.
ssot_resolve_path() (
  local pending="$1" mode="$2" base component link canonical hops=0
  [[ "$pending" == /* ]] || pending="$(pwd -P)/$pending"
  base=""
  while [[ -n "$pending" ]]; do
    pending="${pending#/}"
    [[ -n "$pending" ]] || break
    component="${pending%%/*}"
    if [[ "$pending" == */* ]]; then pending="${pending#*/}"; else pending=""; fi
    case "$component" in
      ''|.) continue ;;
      ..) base="${base%/*}"; continue ;;
    esac
    if [[ "$mode" == physical && -L "$base/$component" ]]; then
      hops=$((hops + 1)); (( hops <= 40 )) || return 1
      link="$(readlink "$base/$component")" || return 1
      [[ -n "$link" ]] || return 1
      if [[ "$link" == /* ]]; then base=""; fi
      pending="$link/$pending"
    else
      base="$base/$component"
      if [[ "$mode" == physical && -d "$base" ]]; then
        (cd "$base" && pwd -P >/dev/null) || return 1
      elif [[ "$mode" == physical && -e "$base" && -n "$pending" ]]; then
        return 1
      fi
    fi
  done
  base="${base:-/}"
  # Cross-check Python's realpath when available; the component walk above
  # rejects loops and inaccessible directories that realpath can leave unresolved.
  if [[ "$mode" == physical ]] && command -v python3 >/dev/null 2>&1; then
    canonical="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1")" || return 1
    [[ "$canonical" == "$base" ]] || return 1
  fi
  printf '%s\n' "$base"
)

ssot_hook_check() {
  local original root target resolved tracked=0 head=0 status_file entry xy path old checker cand output rc line count orig_rel explicit_dir=0 cur_d cand_t t_entry
  local -a dirty=() candidates=() args=() targets=() entries=() all_dirty_paths=()
  local -A seen_t=()
  HOOK_REASON="" HOOK_ENTRY="" HOOK_DIRTY=""
  original="$(pwd -P)"
  [[ -z "${SSOT_DIR:-}" ]] || explicit_dir=1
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
  if [[ "$original" == "$root" ]]; then orig_rel=.
  elif [[ "$original" == "$root/"* ]]; then orig_rel="${original#"$root"/}"
  else orig_rel=.
  fi
  cd "$root" || return 0
  if [[ "$IN_GIT" == 1 ]]; then
    git rev-parse --verify --quiet HEAD >/dev/null 2>&1 && head=1
  fi

  ssot_hook_register_target() {
    local t="$1" req="${2:-0}" trk=0 ent="" r_t r_e
    [[ -z "${seen_t[$t]+x}" ]] || return 0
    r_t="$(ssot_resolve_path "$t" physical)" || { [[ "$req" == 1 ]] && { HOOK_REASON='Cannot resolve SSOT target'; return 2; } || return 0; }
    if [[ "$r_t" != "$root" && "$r_t" != "$root/"* ]]; then
      [[ "$req" == 1 ]] && { HOOK_REASON="SSOT target is outside workspace root: $t"; return 2; } || return 0
    fi
    t="$(ssot_resolve_path "$t" lexical)" || { [[ "$req" == 1 ]] && { HOOK_REASON='Cannot resolve SSOT target'; return 2; } || return 0; }
    if [[ "$t" != "$root" && "$t" != "$root/"* ]]; then
      [[ "$req" == 1 ]] && { HOOK_REASON="SSOT target is outside workspace root: $t"; return 2; } || return 0
    fi
    t="${t#"$root"/}"; [[ "$t" != "$root" ]] || t=.
    [[ -z "${seen_t[$t]+x}" ]] || return 0
    if [[ "$IN_GIT" == 1 ]]; then
      if git ls-files --error-unmatch -- "$t" >/dev/null 2>&1 || { [[ "$head" == 1 ]] && git cat-file -e "HEAD:$t" 2>/dev/null; }; then trk=1; fi
    fi
    if [[ -d "$t" ]]; then
      ent="$t/README.md"
      r_e="$(ssot_resolve_path "$ent" physical)" || { HOOK_REASON='Cannot resolve SSOT entry'; return 2; }
      if [[ "$r_e" != "$root" && "$r_e" != "$root/"* ]]; then HOOK_REASON="SSOT entry is outside workspace root: $ent"; return 2; fi
      if [[ ! -f "$ent" ]]; then
        if [[ "$IN_GIT" == 1 ]] && { git ls-files --error-unmatch -- "$ent" >/dev/null 2>&1 || { [[ "$head" == 1 ]] && git cat-file -e "HEAD:$ent" 2>/dev/null; }; }; then
          HOOK_REASON="Tracked SSOT entry is missing: $ent"; return 2
        fi
        return 0
      fi
    elif [[ -f "$t" ]]; then ent="$t"
    elif [[ "$trk" == 1 ]]; then HOOK_REASON="Tracked SSOT target is missing: $t"; return 2
    else return 0
    fi
    seen_t["$t"]=1
    targets+=("$t")
    entries+=("$ent")
    return 0
  }

  if [[ "$explicit_dir" == 1 ]]; then
    target="${SSOT_DIR}"
    ssot_hook_register_target "$target" 1 || return 2
    (( ${#targets[@]} > 0 )) || return 0
  else
    # Walk ancestors from launch subdirectory up to workspace/Git root.
    cur_d="$orig_rel"
    while :; do
      cand_t="$([[ "$cur_d" == "." ]] && printf 'SSOT' || printf '%s/SSOT' "$cur_d")"
      ssot_hook_register_target "$cand_t" 0 || return 2
      [[ "$cur_d" == "." ]] && break
      cur_d="$(dirname "$cur_d")"
    done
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
        all_dirty_paths+=("$path")
      done
    done < "$status_file"
    rm -f "$status_file"
    if [[ "$explicit_dir" == 0 ]]; then
      for path in "${all_dirty_paths[@]+"${all_dirty_paths[@]}"}"; do
        cur_d="$(dirname "$path")"
        while :; do
          cand_t="$([[ "$cur_d" == "." ]] && printf 'SSOT' || printf '%s/SSOT' "$cur_d")"
          case "$cand_t" in */decisions/*|*/archive/*|*/archives/*|*/history/*|*归档/*) ;; *)
            ssot_hook_register_target "$cand_t" 0 || return 2 ;;
          esac
          [[ "$cur_d" == "." ]] && break
          cur_d="$(dirname "$cur_d")"
        done
      done
    fi
    (( ${#targets[@]} > 0 )) || return 0
    for path in "${all_dirty_paths[@]+"${all_dirty_paths[@]}"}"; do
      if [[ "$path" == *.md ]]; then
        dirty+=("$path")
      else
        for target in "${targets[@]}"; do
          if [[ "$path" == "$target" || "$path" == "$target/"* ]]; then
            dirty+=("$path")
            break
          fi
        done
      fi
    done
    if [[ ${#dirty[@]} -eq 0 && "$HAS_DELETION_OR_RENAME" == 0 && "${SSOT_HOOK_ALWAYS:-0}" != 1 ]]; then HOOK_ENTRY=""; return 0; fi
  else
    (( ${#targets[@]} > 0 )) || return 0
  fi

  for t_entry in "${entries[@]}"; do
    HOOK_ENTRY+="${HOOK_ENTRY:+, }$t_entry"
  done
  for path in "${dirty[@]:0:8}"; do
    # Bash %q escapes control characters, including newlines.
    printf -v line '%q' "$path"; HOOK_DIRTY+="${HOOK_DIRTY:+ }$line"
  done
  [[ "${HOOK_MODE:-stop}" != pre-compact ]] || return 0
  checker=""
  if [[ -n "${SSOT_CHECKER:-}" ]]; then
    [[ ! -f "$SSOT_CHECKER" ]] || checker="$SSOT_CHECKER"
  else
    candidates=("$root/.claude/skills/ssot-doctor/assets/scripts/ssot-check.py" "$root/.agents/skills/ssot-doctor/assets/scripts/ssot-check.py" "$root/.dsh/skills/ssot-doctor/assets/scripts/ssot-check.py" "${CODEX_HOME:-${HOME:-}/.codex}/skills/ssot-doctor/assets/scripts/ssot-check.py" "${CLAUDE_CONFIG_DIR:-${HOME:-}/.claude}/skills/ssot-doctor/assets/scripts/ssot-check.py" "${DSH_HOME:-${HOME:-}/.dsh}/skills/ssot-doctor/assets/scripts/ssot-check.py" "${HOME:-}/.agents/skills/ssot-doctor/assets/scripts/ssot-check.py" "${HOME:-}/.gemini/config/skills/ssot-doctor/assets/scripts/ssot-check.py" "$SCRIPT_DIR/../skills/ssot-doctor/assets/scripts/ssot-check.py")
    for cand in "${candidates[@]}"; do [[ ! -f "$cand" ]] || { checker="$cand"; break; }; done
  fi
  if [[ -z "$checker" ]] || ! command -v python3 >/dev/null 2>&1; then
    if [[ "${SSOT_HOOK_STRICT:-0}" == 1 ]]; then HOOK_REASON='ssot-check.py or python3 not found'; return 2; fi
    return 0
  fi
  for target in "${targets[@]}"; do
    args=("$target"); [[ "$head" != 1 ]] || args+=(--since HEAD)
    if output="$(python3 -B "$checker" "${args[@]}" 2>&1)"; then continue; else rc=$?; fi
    HOOK_REASON="SSOT-CONTEXT stop hook blocked completion: ssot-check.py reported mechanical issues in $target (exit $rc)."
    count=0
    while IFS= read -r line && (( count < 40 )); do HOOK_REASON+=$'\n'"$line"; count=$((count + 1)); done <<< "$output"
    return 2
  done
  return 0
}

# Accept only audited literal forms. Unknown grammar and helper failure deny.
# fd 3 carries the native payload while stdin supplies the trusted parser.
ssot_hook_pre_tool() {
  command -v python3 >/dev/null || return 1
  python3 -IBS - "$SCRIPT_DIR" 3<&0 <<'PY'
import ast
import json
import os
from pathlib import Path
import re
import shlex
import sys

def require(condition):
    if not condition:
        raise ValueError()

def literal(value):
    require(isinstance(value, str) and value and all(c.isprintable() for c in value))
    return Path(value)

def guard():
    policy = json.loads(os.environ['SSOT_HOOK_RESTRICTED_PATHS'])
    require(isinstance(policy, list))
    if not policy:
        return
    with os.fdopen(3, 'rb') as stream:
        raw = stream.read(131073)
    require(len(raw) <= 131072)
    event = json.loads(raw)
    require(event['hook_event_name'] == 'PreToolUse')
    cwd = literal(event['cwd'])
    root = literal(os.environ.get('SSOT_HOOK_ROOT', event['cwd']))
    require(cwd.is_absolute() and root.is_absolute())
    root = root.resolve(strict=True)
    cwd = cwd.resolve(strict=True)
    require(cwd.is_dir() and cwd.is_relative_to(root))
    prefixes = []
    for item in policy:
        part = literal(item)
        require(not part.is_absolute() and part.parts and '..' not in part.parts
                and not re.search(r'[*?\[\]$~]', item))
        prefixes.extend([root / part, (root / part).resolve()])
    def check(value, base=cwd):
        target = base / literal(value)
        resolved = target.resolve()
        require(resolved.is_relative_to(root))
        for candidate in (target, resolved):
            require(not any(candidate.is_relative_to(p) or p.is_relative_to(candidate) for p in prefixes))
        return resolved

    tool, args = event['tool_name'], event['tool_input']
    require(isinstance(args, dict))
    if tool == 'apply_patch':
        require(set(args) == {'command'})
        lines = args['command'].split('\n')
        if lines[-1] == '':
            lines.pop()
        require(lines and lines[0] == '*** Begin Patch' and lines[-1] == '*** End Patch')
        seen = False
        for line in lines[1:-1]:
            header = re.fullmatch(r'\*\*\* (Add File|Update File|Delete File|Move to): (.+)', line)
            if header:
                check(header[2])
                seen = True
            else:
                require(seen and (line.startswith((' ', '+', '-', '@@')) or line == '*** End of File' or not line))
        require(seen)
        return
    if tool != 'Bash':
        # Only filesystem server methods with a known mapping from arguments to operands.
        method = tool.removeprefix('mcp__filesystem__')
        fields = {'read_file': ('path',), 'read_text_file': ('path',), 'list_directory': ('path',),
                  'write_file': ('path', 'content'), 'move_file': ('source', 'destination'),
                  'read_multiple_files': ('paths',)}
        require(tool.startswith('mcp__filesystem__') and method in fields and set(args) == set(fields[method]))
        for key, value in args.items():
            if key == 'paths':
                require(isinstance(value, list) and value)
                for item in value:
                    check(item)
            elif key != 'content':
                check(value)
        return

    require('command' in args and not (set(args) - {'command', 'description', 'timeout'}))
    command = args['command']
    require(isinstance(command, str) and command.isprintable())
    lexer = shlex.shlex(command, posix=True, punctuation_chars='<>;&|')
    lexer.whitespace_split = True
    lexer.commenters = ''
    argv = list(lexer)
    require(argv)
    name, operands = argv[0], argv[1:]
    if name in ('python', 'python3') and operands[:1] == ['-c']:
        require(len(operands) == 2 and not re.search(r'[$' + chr(96) + r']', command))
        # Literal Path/open operations and printing their results only.
        for stmt in ast.parse(operands[1]).body:
            if isinstance(stmt, ast.ImportFrom):
                require(stmt.level == 0 and stmt.module == 'pathlib' and len(stmt.names) == 1
                        and stmt.names[0].name == 'Path' and stmt.names[0].asname is None)
                continue
            require(isinstance(stmt, ast.Expr))
            def expression(node):
                if isinstance(node, ast.Constant):
                    require(isinstance(node.value, (str, int)))
                    return 'value'
                require(isinstance(node, ast.Call) and not node.keywords)
                func = node.func
                if isinstance(func, ast.Name) and func.id == 'print':
                    for arg in node.args:
                        expression(arg)
                    return 'value'
                if isinstance(func, ast.Name) and func.id in ('open', 'Path'):
                    require(len(node.args) == 1 and isinstance(node.args[0], ast.Constant))
                    check(node.args[0].value)
                    return func.id
                require(isinstance(func, ast.Attribute))
                receiver = expression(func.value)
                if receiver == 'Path' and func.attr == 'write_text':
                    require(len(node.args) == 1 and isinstance(node.args[0], ast.Constant))
                else:
                    require(not node.args and (receiver, func.attr) in
                            {('open','read'), ('Path','read_text'), ('Path','read_bytes'), ('Path','exists')})
                return 'value'
            expression(stmt.value)
        return

    require(not re.search(r'[$' + chr(96) + r'*?{}\[\]~\\()!#]', command))
    words = []
    scan = iter(operands)
    for arg in scan:
        if arg in ('>', '>>', '<'):
            dest = next(scan)
            require(re.fullmatch(r'[\w./ -]+', dest))
            check(dest)
        else:
            require(not re.search(r'[<>|;&]', arg))
            words.append(arg)
    if name == 'git':
        require(words and words[0] == 'status')
        rest = words[1:]
        if rest[:1] in (['--short'], ['--porcelain']):
            rest = rest[1:]
        # Fail closed when restricted paths are active: require explicit non-restricted pathspecs after '--'
        # so repo-wide git status cannot expose restricted filenames.
        require(len(rest) >= 2 and rest[0] == '--')
        for path in rest[1:]:
            require(not path.startswith('-'))
            check(path)
        return
    if name in ('python3', 'python'):
        if words and words[0] == '-B':
            words.pop(0)
        trusted = Path(sys.argv[1]).parent / 'skills/ssot-doctor/assets/scripts/ssot-check.py'
        require(len(words) >= 3 and (cwd / literal(words[0])).resolve(strict=True) == trusted.resolve(strict=True))
        entry = check(words[1])
        require(entry.is_file() and entry.suffix == '.md')
        rest = words[2:]
        if rest[:1] == ['--space-root']:
            space = (cwd / literal(rest[1])).resolve(strict=True)
            require(space.is_relative_to(root) and entry.is_relative_to(space))
            rest = rest[2:]
        require(rest[:1] == ['--owners'])
        for owner in rest[1:]:
            require(not owner.startswith('-') and owner.endswith('.md'))
            check(owner, entry.parent)
        return
    options = {'cat': {'-n'}, 'ls': {'-l','-a','-la','-al'}, 'tree': set(),
               'find': set(), 'rg': {'--files','-n','-i'}, 'grep': {'-n','-i','-r'},
               'cp': set(), 'pwd': set()}
    require(name in options)
    require(all(arg in options[name] or not arg.startswith('-') for arg in words))
    paths = [arg for arg in words if arg not in options[name]]
    if name in ('rg', 'grep') and '--files' not in words:
        require(paths)
        paths = paths[1:]
    if name == 'pwd':
        require(not paths)
    else:
        for path in paths or ['.']:
            check(path)

try:
    guard()
except Exception:
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                      'permissionDecisionReason': 'Cannot establish permitted path scope.'}}))
else:
    print('{}')
PY
}
