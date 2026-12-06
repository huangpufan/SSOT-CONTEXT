"""Reusable isolated DSH headless transport and native session-v4 receipt parser.

Runs `@deepseek-ai/dsh --profile headless` inside Linux `bwrap` with an isolated
`$DSH_HOME` and `$DSH_AGENTS_HOME` so host personal instructions, global skills,
and sibling workspaces cannot leak into subjects. Never writes credentials to
disk or logs; API keys are passed strictly through child process env.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

DEFAULT_PROVIDER = "agent-plan"
DEFAULT_MODEL = "deepseek-v4.1-flash"
DEFAULT_REASONING = "medium"

_NODE_MIN_MAJOR = 22
_CRED_KEY_RE = re.compile(r"^\s+([A-Z0-9_]+)\s*:\s*(.+?)\s*$")
_SHM_ROOT = Path("/dev/shm")


def find_node_bin() -> Path:
    """Resolve a Node >= 22 binary (required by dsh's `import.meta.main`)."""
    candidates: list[Path] = []
    if os.environ.get("DSH_NODE_BIN"):
        candidates.append(Path(os.environ["DSH_NODE_BIN"]))
    which_node = shutil.which("node")
    if which_node:
        candidates.append(Path(which_node))
    home = Path.home()
    nvm_dir = home / ".nvm/versions/node"
    if nvm_dir.is_dir():
        for p in sorted(nvm_dir.glob("v*/bin/node"), reverse=True):
            candidates.append(p)
    for extra in (home / ".local/bin/node", Path("/usr/local/bin/node")):
        candidates.append(extra)
    seen: set[Path] = set()
    for cand in candidates:
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        if resolved in seen or not resolved.is_file() or not os.access(resolved, os.X_OK):
            continue
        seen.add(resolved)
        try:
            out = subprocess.check_output([str(resolved), "--version"], text=True, timeout=5).strip()
            m = re.match(r"v(\d+)\.", out)
            if m and int(m.group(1)) >= _NODE_MIN_MAJOR:
                return resolved
        except (OSError, subprocess.SubprocessError):
            continue
    raise FileNotFoundError(f"No Node >= {_NODE_MIN_MAJOR} binary found (set DSH_NODE_BIN)")


def find_dsh_entry() -> tuple[Path, Path]:
    """Return `(real_bin_js, package_root)` for the installed `@deepseek-ai/dsh` CLI."""
    candidates: list[Path] = []
    if os.environ.get("DSH_BIN"):
        candidates.append(Path(os.environ["DSH_BIN"]))
    which_dsh = shutil.which("dsh")
    if which_dsh:
        candidates.append(Path(which_dsh))
    candidates.append(Path.home() / ".local/bin/dsh")
    for cand in candidates:
        if cand.exists():
            real = cand.resolve()
            if real.is_file():
                pkg_root = real.parent.parent
                return real, pkg_root
    raise FileNotFoundError("dsh CLI not found (set DSH_BIN or install @deepseek-ai/dsh)")


def extract_provider_yaml_block(source_patch: Path, block_id: str = "llm-pi-ai") -> str:
    """Extract a single top-level YAML list entry (e.g. `- id: llm-pi-ai`) from a patch file."""
    lines = source_patch.read_text(encoding="utf-8").splitlines()
    start = None
    for idx, line in enumerate(lines):
        if re.match(rf"^-\s+id:\s*{re.escape(block_id)}\s*$", line):
            start = idx
            break
    if start is None:
        raise ValueError(f"Block '- id: {block_id}' not found in {source_patch}")
    end = len(lines)
    for idx in range(start + 1, len(lines)):
        if re.match(r"^-\s+[a-zA-Z0-9_]+\s*:", lines[idx]):
            end = idx
            break
    return "\n".join(lines[start:end]).rstrip() + "\n"


def read_host_credential_env(var_name: str, cred_path: Path | None = None) -> str | None:
    """Read an API key from env or `~/.dsh/.credentials.yaml` strictly in memory."""
    val = os.environ.get(var_name)
    if val:
        return val
    cred_path = cred_path or (Path.home() / ".dsh/.credentials.yaml")
    if not cred_path.is_file():
        return None
    in_refs = False
    for line in cred_path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^refs\s*:\s*$", line):
            in_refs = True
            continue
        if in_refs and re.match(r"^[a-zA-Z0-9_]+\s*:", line):
            in_refs = False
        if in_refs:
            m = _CRED_KEY_RE.match(line)
            if m and m.group(1) == var_name:
                raw = m.group(2).strip()
                if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
                    raw = raw[1:-1]
                return raw or None
    return None


def find_api_key_envs(provider_yaml: str) -> list[str]:
    """Return all `apiKeyEnv:` names declared in a provider YAML snippet."""
    return sorted(set(re.findall(r"(?m)^\s*apiKeyEnv\s*:\s*([A-Z0-9_]+)\s*$", provider_yaml)))


def build_trial_patch(
    patch_path: Path,
    *,
    provider: str = DEFAULT_PROVIDER,
    model: str = DEFAULT_MODEL,
    reasoning: str = DEFAULT_REASONING,
    provider_yaml: str | None = None,
    source_patch: Path | None = None,
) -> list[str]:
    """Write an isolated Cordis patch selecting model/provider and disabling side-channel calls.

    Returns the list of `apiKeyEnv` variable names required by the provider block.
    """
    if provider_yaml is None:
        src = source_patch
        if src is None and os.environ.get("DSH_PROVIDER_PATCH"):
            src = Path(os.environ["DSH_PROVIDER_PATCH"])
        if src is None:
            src = Path.home() / ".dsh/profiles/web/cordis.patch.yml"
        if src.is_file():
            provider_yaml = extract_provider_yaml_block(src, "llm-pi-ai")
        else:
            provider_yaml = ""
    parts = [
        "# Ephemeral trial overlay: pin model/reasoning and disable side-channel requests.\n",
        f"- id: agent-default-model\n"
        f"  config:\n"
        f"    provider: {provider}\n"
        f"    model: {model}\n"
        f"    reasoningEffort: {reasoning}\n",
        "- id: session-log-deepseek\n  disabled: true\n",
        "- id: session-telemetry-otel\n  disabled: true\n",
        "- id: session-title\n  disabled: true\n",
        "- id: session-title-llm\n  disabled: true\n",
    ]
    if provider_yaml:
        parts.append(provider_yaml)
    patch_path.parent.mkdir(parents=True, exist_ok=True)
    patch_path.write_text("\n".join(parts), encoding="utf-8")
    return find_api_key_envs(provider_yaml)


def isolated_bwrap_command(
    repo: Path,
    dsh_home: Path,
    agents_home: Path,
    node_bin: Path,
    dsh_pkg_root: Path,
    extra_ro_binds: tuple[Path, ...] = (),
    *,
    reader: bool = False,
    mask_restricted: bool = False,
    extra_rw_binds: tuple[tuple[Path, Path], ...] = (),
    launch_dir: Path | None = None,
) -> list[str]:
    """Construct a Linux `bwrap` command hiding host `/home`, `/root`, `/tmp`, `/var/tmp`."""
    dsh_home.mkdir(parents=True, exist_ok=True)
    agents_home.mkdir(parents=True, exist_ok=True)
    work_dir = (launch_dir or repo).resolve()
    if not work_dir.is_dir() or not work_dir.is_relative_to(repo.resolve()):
        raise ValueError("launch_dir must be a directory inside repo")
    node_root = node_bin.parent.parent
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--unshare-pid",
        "--ro-bind", "/", "/",
        "--tmpfs", "/home",
        "--tmpfs", "/root",
        "--tmpfs", "/var/tmp",
        "--tmpfs", "/tmp",
        "--proc", "/proc",
        "--dev", "/dev",
        "--ro-bind", str(node_root), str(node_root),
        "--ro-bind", str(dsh_pkg_root), str(dsh_pkg_root),
        "--ro-bind" if reader else "--bind", str(repo), str(repo),
        "--bind", str(dsh_home), str(dsh_home),
        "--bind", str(agents_home), str(agents_home),
    ]
    for path in dict.fromkeys(Path(p) for p in extra_ro_binds):
        if path.exists():
            cmd += ["--ro-bind", str(path), str(path)]
    for src, dst in extra_rw_binds:
        cmd += ["--bind", str(src), str(dst)]
    if mask_restricted and (repo / "restricted").is_dir():
        cmd += ["--tmpfs", str(repo / "restricted"), "--remount-ro", str(repo / "restricted")]
    cmd += ["--chdir", str(work_dir), "--"]
    return cmd


def _extract_stream_response_models(stream: object) -> set[str]:
    """Extract provider-returned response model identifiers from a compact DSH stream."""
    models: set[str] = set()
    if not isinstance(stream, list):
        return models
    for rec in stream:
        if not isinstance(rec, dict):
            continue
        for key in ("model", "responseModel"):
            val = rec.get(key)
            if isinstance(val, str) and val.strip():
                models.add(val.strip())
        for sub_key in ("message", "chunk", "data", "event"):
            sub = rec.get(sub_key)
            if isinstance(sub, dict):
                val = sub.get("model")
                if isinstance(val, str) and val.strip():
                    models.add(val.strip())
                inner = sub.get("message")
                if isinstance(inner, dict):
                    val2 = inner.get("model")
                    if isinstance(val2, str) and val2.strip():
                        models.add(val2.strip())
    return models


def _step_usage(usage: object) -> dict[str, int] | None:
    """Normalize one DSH `TokenUsage` dict into benchmark token keys.

    Matches `@deepseek-ai/dsh-llm-pi-ai/src/stream.ts`: `totalTokens` equals
    `input + output + cacheRead + cacheWrite`, and cache keys are omitted when 0.
    Returns None if required input/output counts are missing or invalid.
    """
    if not isinstance(usage, dict):
        return None
    inp_raw = usage.get("inputTokens")
    out_raw = usage.get("outputTokens")
    if not (isinstance(inp_raw, int) and not isinstance(inp_raw, bool) and inp_raw >= 0):
        return None
    if not (isinstance(out_raw, int) and not isinstance(out_raw, bool) and out_raw >= 0):
        return None
    cache_read = usage.get("cacheReadTokens", 0)
    cache_write = usage.get("cacheWriteTokens", 0)
    if not (isinstance(cache_read, int) and not isinstance(cache_read, bool) and cache_read >= 0):
        return None
    if not (isinstance(cache_write, int) and not isinstance(cache_write, bool) and cache_write >= 0):
        return None
    total_raw = usage.get("totalTokens")
    if isinstance(total_raw, int) and not isinstance(total_raw, bool) and total_raw >= out_raw:
        total_input = total_raw - out_raw
    else:
        total_input = inp_raw + cache_read + cache_write
    if cache_read > total_input:
        return None
    uncached = total_input - cache_read
    res = {
        "input_tokens": total_input,
        "cached_input_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "uncached_input_tokens": uncached,
        "output_tokens": out_raw,
    }
    reasoning_tokens = usage.get("reasoningTokens")
    if isinstance(reasoning_tokens, int) and not isinstance(reasoning_tokens, bool) and reasoning_tokens >= 0:
        res["reasoning_tokens"] = reasoning_tokens
    return res


def _extract_assistant_text(message: object) -> str:
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def parse_dsh_session_events(events: list[dict]) -> dict:
    """Parse canonical DSH v4 session events into a normalized benchmark receipt."""
    session_id = None
    providers: set[str] = set()
    requested_models: set[str] = set()
    requested_efforts: set[str] = set()
    response_models: set[str] = set()

    discovered_skills: set[str] = set()
    instruction_blocks: list[dict] = []
    tool_calls: list[dict] = []
    tool_output_bytes = 0

    step_usages: list[dict[str, int]] = []
    missing_usage_steps = 0
    api_steps = 0
    title_requests = 0
    final_text = ""
    turn_end_reason = None

    for ev in events:
        if not isinstance(ev, dict):
            continue
        etype = ev.get("type")
        data = ev.get("data")

        if etype == "session":
            if isinstance(ev.get("id"), str):
                session_id = ev["id"]
        elif etype == "request/context" and isinstance(data, dict):
            if isinstance(data.get("provider"), str):
                providers.add(data["provider"])
            if isinstance(data.get("model"), str):
                requested_models.add(data["model"])
        elif etype == "request/header" and isinstance(data, dict):
            header = data.get("header")
            if isinstance(header, dict):
                cfg = header.get("config")
                if isinstance(cfg, dict) and isinstance(cfg.get("reasoningEffort"), str):
                    requested_efforts.add(cfg["reasoningEffort"])
                ad = header.get("adapterDefaults")
                if isinstance(ad, dict) and isinstance(ad.get("reasoningEffort"), str):
                    requested_efforts.add(ad["reasoningEffort"])
        elif etype == "session/title-llm-request":
            title_requests += 1
        elif etype == "user/message" and isinstance(data, dict):
            src = data.get("source")
            content = data.get("content")
            content_str = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
            if isinstance(src, dict):
                kind = src.get("kind")
                if kind == "skill-catalog":
                    for entry in src.get("entries", []):
                        if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                            discovered_skills.add(entry["name"])
                elif kind == "agent-instructions":
                    for ch in src.get("changes", []):
                        if isinstance(ch, dict):
                            instruction_blocks.append({
                                "path": ch.get("path"),
                                "scope": ch.get("scope"),
                                "action": ch.get("action"),
                                "ssot_wired": "<!-- SSOT-CONTEXT:BEGIN -->" in content_str,
                            })
        elif etype == "assistant/message" and isinstance(data, dict):
            api_steps += 1
            msg = data.get("message")
            if isinstance(msg, dict) and isinstance(msg.get("model"), str) and msg["model"].strip():
                response_models.add(msg["model"].strip())
            response_models.update(_extract_stream_response_models(data.get("stream")))
            text = _extract_assistant_text(msg)
            if text.strip():
                final_text = text
            norm = _step_usage(data.get("usage"))
            if norm is None:
                missing_usage_steps += 1
            else:
                step_usages.append(norm)
        elif etype == "tool/call" and isinstance(data, dict):
            tool_calls.append({
                "turn": data.get("turn"),
                "step": data.get("step"),
                "name": data.get("name"),
                "arguments": data.get("arguments", ""),
                "id": data.get("id") or data.get("call_id") or data.get("toolCallId"),
            })
        elif etype == "tool/result" and isinstance(data, dict):
            msg = data.get("message")
            if isinstance(msg, dict):
                content = msg.get("content")
                if isinstance(content, str):
                    tool_output_bytes += len(content.encode("utf-8"))
                else:
                    tool_output_bytes += len(json.dumps(content, ensure_ascii=False).encode("utf-8"))
        elif etype == "turn/end" and isinstance(data, dict):
            turn_end_reason = data.get("reason")

    native_usage = None
    if api_steps > 0 and missing_usage_steps == 0 and len(step_usages) == api_steps:
        native_usage = {
            "input_tokens": sum(u["input_tokens"] for u in step_usages),
            "cached_input_tokens": sum(u["cached_input_tokens"] for u in step_usages),
            "cache_write_tokens": sum(u["cache_write_tokens"] for u in step_usages),
            "uncached_input_tokens": sum(u["uncached_input_tokens"] for u in step_usages),
            "output_tokens": sum(u["output_tokens"] for u in step_usages),
        }
        if all("reasoning_tokens" in u for u in step_usages):
            native_usage["reasoning_tokens"] = sum(u["reasoning_tokens"] for u in step_usages)

    completed = isinstance(turn_end_reason, dict) and turn_end_reason.get("kind") == "completed"
    return {
        "session_id": session_id,
        "native_providers": sorted(providers),
        "native_models": sorted(requested_models),
        "native_response_models": sorted(response_models),
        "native_reasoning": sorted(requested_efforts),
        "native_turn_usage": native_usage,
        "api_steps": api_steps,
        "missing_usage_steps": missing_usage_steps,
        "tool_items": len(tool_calls),
        "tool_output_bytes": tool_output_bytes,
        "tool_calls": tool_calls,
        "title_requests": title_requests,
        "native_completed": completed,
        "turn_end_reason": turn_end_reason,
        "final_text": final_text,
        "native_discovery": {
            "skills": sorted(discovered_skills),
            "ssot_skills": sorted(s for s in discovered_skills if s.startswith("ssot-")),
            "instruction_blocks": instruction_blocks,
        },
    }


def load_zstd_jsonl(path: Path) -> tuple[list[dict], list[str]]:
    """Decompress a `.jsonl.zstd` file via `zstd -dc` and parse each JSON line."""
    raw = subprocess.check_output(["zstd", "-dc", str(path)], text=True)
    events: list[dict] = []
    errors: list[str] = []
    for lineno, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                events.append(obj)
            else:
                errors.append(f"line {lineno}: expected object")
        except ValueError as exc:
            errors.append(f"line {lineno}: {exc}")
    return events, errors


def combine_usages(usages: list[dict[str, int] | None]) -> dict[str, int] | None:
    """Sum normalized usage dicts across root + subagent sessions; never zero-fill unknowns."""
    if not usages or any(u is None for u in usages):
        return None
    keys = ("input_tokens", "cached_input_tokens", "cache_write_tokens", "uncached_input_tokens", "output_tokens")
    total = {k: sum(u[k] for u in usages if u is not None) for k in keys}
    if all(u is not None and "reasoning_tokens" in u for u in usages):
        total["reasoning_tokens"] = sum(u["reasoning_tokens"] for u in usages if u is not None)
    return total


def dsh_identity_matches(parsed_session, model, reasoning):
    def model_matches(value):
        return value == model or value.endswith("/" + model)

    requested = parsed_session.get("native_models", [])
    responses = parsed_session.get("native_response_models", [])
    # Some DSH providers (e.g. agent-plan) populate native_models without a separate response.model field;
    # require non-empty matching native_models, matching native_reasoning, and zero mismatched response models.
    return (
        bool(requested)
        and all(model_matches(v) for v in requested)
        and all(model_matches(v) for v in responses)
        and parsed_session.get("native_reasoning") == [reasoning]
    )


def transport_error_fields(stderr, events, *, failed, timed_out):
    """Only error envelopes and failed-process stderr are transport evidence."""
    texts = [stderr] if failed else []

    def visit(value, error=False):
        if isinstance(value, dict):
            error = error or value.get('type') in ('error', 'turn.failed') or value.get('isError') is True
            for key, child in value.items():
                if error and key.lower().replace('_', '-') == 'retry-after':
                    texts.append(f'Retry-After: {child}')
                elif error and key in ('status', 'status_code', 'http_status', 'code') and type(child) is int:
                    texts.append(str(child))
                elif key in ('error', 'message') or error:
                    if isinstance(child, str):
                        texts.append(child)
                    else:
                        visit(child, True)
                elif isinstance(child, (dict, list)):
                    visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child, error)
        elif error and isinstance(value, str):
            texts.append(value)

    visit(events)
    text = '\n'.join(texts)
    status, kind = None, None
    if re.search(r'\b429\b|rate[ _-]?limit|too many requests', text, re.I):
        status, kind = 429, 'rate_limit'
    elif re.search(r'\b(?:500|502|503|529)\b|internal server error|bad gateway|service unavailable|overloaded', text, re.I):
        match = re.search(r'\b(500|502|503|529)\b', text)
        status, kind = int(match.group(1)) if match else None, 'transient_5xx'
    elif re.search(r'\beof\b|connection reset|broken pipe|remote disconnected|stream closed before', text, re.I):
        kind = 'transient_eof'
    retry = re.search(r'retry[ _-]after[\s\"\']*[:=][\s\"\']*([^\r\n\"}]+)', text, re.I)
    return {'http_status': status, 'error_kind': kind, 'transient_error': bool(kind) and not timed_out,
            'rate_limited': kind == 'rate_limit' and not timed_out,
            'retry_after': retry.group(1).strip() if retry else None}


@contextmanager
def _staged_dsh_runtime_dirs(dsh_home: Path, agents_home: Path):
    """Stage ephemeral per-turn DSH home/cache dirs in `/dev/shm` tmpfs to avoid VHDX fsync stalls."""
    dsh_home = Path(dsh_home)
    agents_home = Path(agents_home)
    shm = _SHM_ROOT
    use_shm = False
    if shm.is_dir() and os.access(shm, os.W_OK | os.X_OK):
        try:
            dsh_home.resolve().relative_to(shm.resolve())
        except ValueError:
            use_shm = True
    if not use_shm:
        dsh_home.mkdir(parents=True, exist_ok=True)
        agents_home.mkdir(parents=True, exist_ok=True)
        yield dsh_home, agents_home
        return

    stage_root = Path(tempfile.mkdtemp(prefix="dsh-home-", dir=str(shm)))
    try:
        runtime_dsh = stage_root / "dsh-home"
        runtime_agents = stage_root / "agents-home"
        if dsh_home.is_dir():
            shutil.copytree(dsh_home, runtime_dsh, symlinks=True, dirs_exist_ok=True)
        else:
            runtime_dsh.mkdir(parents=True, exist_ok=True)
        if agents_home.is_dir():
            shutil.copytree(agents_home, runtime_agents, symlinks=True, dirs_exist_ok=True)
        else:
            runtime_agents.mkdir(parents=True, exist_ok=True)
        yield runtime_dsh, runtime_agents
    finally:
        shutil.rmtree(stage_root, ignore_errors=True)


def execute_turn(
    run_dir: Path,
    repo: Path,
    prompt: str,
    turn: int,
    cap: int,
    *,
    dsh_home: Path,
    agents_home: Path,
    provider: str = DEFAULT_PROVIDER,
    model: str = DEFAULT_MODEL,
    reasoning: str = DEFAULT_REASONING,
    source_patch: Path | None = None,
    extra_ro_binds: tuple[Path, ...] = (),
    extra_env_path: tuple[Path, ...] = (),
    reader: bool = False,
    mask_restricted: bool = False,
    extra_rw_binds: tuple[tuple[Path, Path], ...] = (),
    launch_dir: Path | None = None,
) -> dict:
    """Run one isolated `dsh --profile headless` turn and persist native receipts."""
    if os.environ.get("CI"):
        raise ValueError("Billable models disabled in CI")

    node_bin = find_node_bin()
    dsh_entry, dsh_pkg = find_dsh_entry()
    dsh_home = Path(dsh_home)
    agents_home = Path(agents_home)
    with _staged_dsh_runtime_dirs(dsh_home, agents_home) as (runtime_dsh_home, runtime_agents_home):
        patch_path = runtime_dsh_home / "trial.patch.yml"
        needed_envs = build_trial_patch(
            patch_path,
            provider=provider,
            model=model,
            reasoning=reasoning,
            source_patch=source_patch,
        )
        if runtime_dsh_home != dsh_home and patch_path.is_file():
            dsh_home.mkdir(parents=True, exist_ok=True)
            shutil.copy2(patch_path, dsh_home / "trial.patch.yml")

        child_env: dict[str, str] = {}
        for key in (
            "LANG", "LC_ALL", "TERM", "TZ",
            "http_proxy", "https_proxy", "no_proxy",
            "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
        ):
            if key in os.environ:
                child_env[key] = os.environ[key]
        private_tmp = runtime_dsh_home / "tmp"
        private_tmp.mkdir(parents=True, exist_ok=True)
        child_env["TMPDIR"] = str(private_tmp)
        child_env["HOME"] = str(runtime_dsh_home)
        child_env["DSH_HOME"] = str(runtime_dsh_home)
        child_env["DSH_AGENTS_HOME"] = str(runtime_agents_home)
        path_entries = [*(str(p) for p in extra_env_path), str(node_bin.parent), "/usr/local/bin", "/usr/bin", "/bin"]
        child_env["PATH"] = os.pathsep.join(dict.fromkeys(path_entries))
        child_env["PYTHONDONTWRITEBYTECODE"] = "1"
        for env_name in needed_envs:
            secret = read_host_credential_env(env_name)
            if not secret:
                raise RuntimeError(f"Required DSH credential env '{env_name}' not found in env or ~/.dsh/.credentials.yaml")
            child_env[env_name] = secret

        if extra_ro_binds or reader or mask_restricted or extra_rw_binds or launch_dir is not None:
            bwrap = isolated_bwrap_command(
                repo, runtime_dsh_home, runtime_agents_home, node_bin, dsh_pkg,
                extra_ro_binds=tuple(extra_ro_binds),
                reader=reader,
                mask_restricted=mask_restricted,
                extra_rw_binds=tuple(extra_rw_binds),
                launch_dir=launch_dir,
            )
        else:
            bwrap = isolated_bwrap_command(repo, runtime_dsh_home, runtime_agents_home, node_bin, dsh_pkg)
        cmd = [
            *bwrap,
            str(node_bin),
            str(dsh_entry),
            "--profile", "headless",
            "--patch", str(patch_path),
            "--permission-mode", "danger-full-access",
            "--approval-policy", "never",
            "--json",
            "-",
        ]

        run_dir.mkdir(parents=True, exist_ok=True)
        work_dir = (launch_dir or repo).resolve()
        started = time.monotonic()
        timed_out = False
        try:
            proc = subprocess.run(
                cmd,
                input=prompt,
                cwd=work_dir,
                env=child_env,
                capture_output=True,
                text=True,
                timeout=cap,
            )
            rc = proc.returncode
            stdout, stderr = proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            rc = 124
            stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        elapsed = round(time.monotonic() - started, 3)

        (run_dir / f"{turn}.jsonl").write_text(stdout, encoding="utf-8")
        (run_dir / f"{turn}.stderr.txt").write_text(stderr, encoding="utf-8")

        stream_events = []
        stream_session_id = None
        stream_final_answer = ""
        stream_final_reason = None
        for line in stdout.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            stream_events.append(ev)
            if ev.get("type") == "session" and isinstance(ev.get("sessionId"), str):
                stream_session_id = ev["sessionId"]
            elif ev.get("type") == "final":
                if isinstance(ev.get("answer"), str):
                    stream_final_answer = ev["answer"]
                elif isinstance(ev.get("text"), str):
                    stream_final_answer = ev["text"]
                stream_final_reason = ev.get("reason")

        parsed: dict = {}
        native_errors: list[str] = []
        subagent_parsed: list[dict] = []
        session_files = sorted((runtime_dsh_home / "sessions").rglob("session.v4.jsonl.zstd")) if (runtime_dsh_home / "sessions").is_dir() else []
        target_session = None
        if stream_session_id:
            for cand in session_files:
                if stream_session_id in cand.parts:
                    target_session = cand
                    break
        if target_session is None and len(session_files) == 1:
            target_session = session_files[0]

        if target_session is not None:
            raw_jsonl = subprocess.check_output(["zstd", "-dc", str(target_session)], text=True)
            (run_dir / f"{turn}.native.jsonl").write_text(raw_jsonl, encoding="utf-8")
            events, native_errors = load_zstd_jsonl(target_session)
            parsed = parse_dsh_session_events(events)
            sub_files = [sf for sf in session_files if sf != target_session]
            for idx, sf in enumerate(sub_files, 1):
                sub_raw = subprocess.check_output(["zstd", "-dc", str(sf)], text=True)
                (run_dir / f"{turn}.subagent-{idx}.native.jsonl").write_text(sub_raw, encoding="utf-8")
                sub_evs, sub_errs = load_zstd_jsonl(sf)
                native_errors.extend(f"subagent-{idx}: {e}" for e in sub_errs)
                subagent_parsed.append(parse_dsh_session_events(sub_evs))
        else:
            native_errors.append(f"session.v4.jsonl.zstd not found under {runtime_dsh_home / 'sessions'} (found {len(session_files)})")

    root_usage = parsed.get("native_turn_usage")
    sub_usages = [s.get("native_turn_usage") for s in subagent_parsed]
    combined_usage = combine_usages([root_usage, *sub_usages]) if target_session is not None else None
    subagent_usage = combine_usages(sub_usages) if subagent_parsed else None
    total_tool_items = parsed.get("tool_items", 0) + sum(s.get("tool_items", 0) for s in subagent_parsed)
    total_tool_bytes = parsed.get("tool_output_bytes", 0) + sum(s.get("tool_output_bytes", 0) for s in subagent_parsed)
    total_api_steps = parsed.get("api_steps", 0) + sum(s.get("api_steps", 0) for s in subagent_parsed)
    total_title_reqs = parsed.get("title_requests", 0) + sum(s.get("title_requests", 0) for s in subagent_parsed)

    final_answer = stream_final_answer or parsed.get("final_text", "")
    (run_dir / f"{turn}.final.md").write_text(final_answer, encoding="utf-8")

    identity_ok = bool(parsed) and all(
        dsh_identity_matches(item, model, reasoning) for item in [parsed, *subagent_parsed]
    )
    if not parsed or not parsed.get('native_models') or not parsed.get('native_reasoning'):
        identity_state = 'observer_failure'
    elif any(v != model and not v.endswith('/' + model)
             for item in [parsed, *subagent_parsed]
             for v in item.get('native_models', []) + item.get('native_response_models', [])):
        identity_state = 'model_mismatch'
    elif any(item.get('native_reasoning') != [reasoning] for item in [parsed, *subagent_parsed]):
        identity_state = 'reasoning_mismatch'
    else:
        identity_state = None
    timed_out = timed_out or rc == 124
    failure = transport_error_fields(stderr, stream_events,
        failed=rc != 0 or not parsed.get('native_completed'), timed_out=timed_out)
    summary = {
        **failure,
        "native_identity_state": identity_state,
        "identity_ok": identity_ok,
        "host": "dsh",
        "requested_provider": provider,
        "requested_model": model,
        "requested_reasoning": reasoning,
        "returncode": rc,
        "timed_out": timed_out,
        "seconds": elapsed,
        "session_id": parsed.get("session_id") or stream_session_id,
        "completed": (rc == 0) and not timed_out and bool(parsed.get("native_completed")) and identity_ok,
        "stream_final_reason": stream_final_reason,
        "final_answer": final_answer,
        "native_completed": bool(parsed.get("native_completed")),
        "native_providers": parsed.get("native_providers", []),
        "native_models": parsed.get("native_models", []),
        "native_response_models": parsed.get("native_response_models", []),
        "native_reasoning": parsed.get("native_reasoning", []),
        "root_turn_usage": root_usage,
        "subagent_count": len(subagent_parsed),
        "subagent_turn_usage": subagent_usage,
        "native_turn_usage": combined_usage,
        "api_steps": total_api_steps,
        "root_api_steps": parsed.get("api_steps", 0),
        "missing_usage_steps": parsed.get("missing_usage_steps", 0) + sum(s.get("missing_usage_steps", 0) for s in subagent_parsed),
        "tool_items": total_tool_items,
        "tool_output_bytes": total_tool_bytes,
        "tool_calls": parsed.get("tool_calls", []),
        "title_requests": total_title_reqs,
        "native_discovery": parsed.get("native_discovery", {}),
        "native_receipt_errors": native_errors,
        "observation_complete": (target_session is not None) and (not native_errors) and (combined_usage is not None),
    }
    (run_dir / f"{turn}.summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary
