#!/usr/bin/env bash
# Reproduce the native sources and tool paths consumed by competitors/adapters.py.
set -euo pipefail

mode=check
top=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
research="$top/research"
if [[ ! -d "$research/competitor-sources" && ! -d "$research/github-scan/clones" ]]; then
    common=$(git -C "$top" rev-parse --path-format=absolute --git-common-dir)
    research="$(dirname "$common")/research"
fi
while (($#)); do
    case "$1" in
        --install|--check) mode=${1#--} ;;
        --research-dir) research=${2:?missing research directory}; shift ;;
        *) echo "Usage: $0 [--check|--install] [--research-dir PATH]" >&2; exit 2 ;;
    esac
    shift
done
research=$(realpath -m "$research")
sources="$research/competitor-sources"
failed=0
while read -r name slug pin folder; do
    dest="$research/$folder"
    if [[ $mode == install && ! -e "$dest" ]]; then
        mkdir -p "$(dirname "$dest")"
        git clone --no-checkout "https://github.com/$slug.git" "$dest"
        git -C "$dest" checkout --detach "$pin"
    fi
    if [[ ! -e "$dest/.git" ]]; then
        echo "$name missing ($dest)"
        failed=1
        continue
    fi
    actual=$(git -C "$dest" rev-parse --verify HEAD)
    # Require the adapter pin to identify exactly one object in this checkout.
    expected=$(git -C "$dest" rev-parse --disambiguate="$pin")
    if [[ "$actual" != "$expected" ]]; then
        echo "$name mismatch $actual (expected $pin in $dest)"
        failed=1
        continue
    fi
    echo "$name pinned $actual"
    if [[ $mode == install && $name =~ ^(okf|projectmem)$ ]]; then
        if [[ -n $(git --no-optional-locks -C "$dest" status --porcelain) ]]; then
            echo "Build requires a clean pinned source checkout in $dest" >&2
            exit 1
        fi
        if [[ $name == okf ]]; then
            mkdir -p "$sources/bin"
            (cd "$dest" && go build -o "$sources/bin/okf" ./cmd/okf)
        else
            python3 -m venv "$sources/venv-projectmem"
            "$sources/venv-projectmem/bin/python" -m pip install "$dest"
        fi
    fi
done <<'PEERS'
cursor_memory_bank vanzan01/cursor-memory-bank 7d879d8 github-scan/clones/vanzan01__cursor-memory-bank
roo_memory_bank GreatScottyMac/roo-code-memory-bank 7672d44 github-scan/clones/GreatScottyMac__roo-code-memory-bank
napkin blader/napkin 27fa60a github-scan/clones/blader__napkin
agent_memory_repo AgentMemoryRepo/agentmemoryrepo 8798cb2 competitor-sources/agentmemoryrepo
cortex_tms cortex-tms/cortex-tms 2e7c79e github-scan/clones/cortex-tms__cortex-tms
okf okf-memory/okf-agent-memory 3e9d4c8 competitor-sources/okf-agent-memory
projectmem riponcm/projectmem cb0e880 github-scan/clones/riponcm__projectmem
PEERS

# QMD upstream is https://github.com/tobi/qmd; the adapter consumes its npm distribution.
if [[ $mode == install ]]; then
    npm install --prefix "$sources/npm-qmd" @tobilu/qmd@2.9.0
fi
qmd="$sources/npm-qmd/node_modules"
if [[ -x "$qmd/.bin/qmd" ]] && python3 - "$qmd/@tobilu/qmd/package.json" <<'PY'
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
pkg = json.loads(path.read_text()) if path.is_file() else {}
sys.exit((pkg.get("name"), pkg.get("version")) != ("@tobilu/qmd", "2.9.0"))
PY
then
    echo 'qmd pinned @tobilu/qmd@2.9.0'
else
    echo 'qmd missing or mismatched (expected @tobilu/qmd@2.9.0)'
    failed=1
fi
for launcher in bin/okf venv-projectmem/bin/pjm; do
    if [[ ! -x "$sources/$launcher" ]]; then
        echo "missing executable $sources/$launcher"
        failed=1
    fi
done
if ((failed)); then
    echo "For missing peers run $0 --install --research-dir '$research'. For mismatches use a fresh directory." >&2
fi
exit "$failed"
