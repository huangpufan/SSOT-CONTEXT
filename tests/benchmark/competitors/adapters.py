"""Zero-model arena setups for fresh Codex and DSH workspaces.

Source checkouts are optional. Read Git objects at the requested revision so a
dirty checkout or an updated branch cannot silently change the treatment.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from time import monotonic

from .base import BaseAdapter, InstallReceipt

if __package__ == "competitors":
    import dsh_transport
    import economics
    import run
else:
    from .. import dsh_transport, economics, run

ROOT = Path(__file__).resolve().parents[3]
HOST_SKILLS = {"codex": ".agents/skills", "dsh": ".dsh/skills"}


def research_root():
    local = ROOT / "research"
    if (local / "competitor-sources").is_dir() or (local / "github-scan/clones").is_dir():
        return local.resolve()
    git = subprocess.run(["git", "-C", ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         capture_output=True, text=True)
    return Path(git.stdout.strip()).parent / "research" if not git.returncode else local


def pinned_files(location, revision, paths):
    source = research_root() / location
    if not source.is_dir():
        return {}
    archive = subprocess.run(["git", "-C", source, "archive", "--format=tar", revision, "--", *paths],
                             check=True, capture_output=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        return {item.name: tar.extractfile(item).read() for item in tar if item.isfile()}


def relative(name):
    path = Path(name)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError(f"Expected a relative workspace path: {name!r}")
    return path


class Workspace:
    """Check the lexical boundary before inspecting any component or following a link."""

    def __init__(self, repo, restricted):
        self.repo = repo.resolve(strict=True)
        self.denied = tuple(relative(d) for d in restricted)

    def excluded(self, path):
        return ".git" in path.parts or any(path.is_relative_to(d) for d in self.denied)

    def path(self, name):
        rel = relative(name)
        if self.excluded(rel):
            raise ValueError(f"Restricted workspace path: {name}")
        dest = self.repo
        for part in rel.parts:
            dest = dest / part
            if dest.is_symlink():
                raise ValueError(f"Unexpected workspace symlink: {dest}")
        return dest

    def private_directory(self, name):
        """Recursive native readers need an exclusively owned, unrestricted store."""
        path = self.path(name)
        if any(d.is_relative_to(relative(name)) for d in self.denied):
            raise ValueError(f"Restricted subtree inside adapter store: {name}")
        if path.exists():
            raise FileExistsError(f"Adapter store already exists: {path}")
        return path

    def pointers(self, meta):
        names = [meta["entry"], *meta.get("owners", ())]
        return [str(relative(n)) for n in names if not self.excluded(relative(n)) and self.path(n).is_file()]

    def publish(self, stage):
        # Validate all destinations before publishing. Only the common instruction
        # file supersedes fixture content. Never follow an existing hard link to write.
        files = sorted(p for p in stage.rglob("*") if p.is_file())
        for src in files:
            name = src.relative_to(stage)
            dest = self.path(name)
            if dest.exists() and name != Path("AGENTS.md"):
                raise FileExistsError(dest)
        for src in files:
            dest = self.path(src.relative_to(stage))
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest.unlink()
            shutil.copy2(src, dest)
        return [str(p.relative_to(stage)) for p in files]


def write(root, name, content):
    dest = root / relative(name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content if isinstance(content, bytes) else content.encode())


def command(args, cwd, *, env=None):
    proc = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    if proc.returncode:
        raise ValueError(f"{Path(args[0]).name} {args[1]} exited {proc.returncode}: "
                         f"{(proc.stderr or proc.stdout).strip()}")
    return proc.stdout


def cli_env(receipt, home):
    # Do not inherit host model credentials, XDG paths or index overrides.
    return {"HOME": str(home), "PATH": os.pathsep.join(map(str, (*receipt.extra_env_path, os.defpath))),
            "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "CI": "1"}


def catalog_bytes(skill):
    front = skill.read_bytes().split(b"---", 2)
    if len(front) != 3:
        raise ValueError(f"Missing skill front matter: {skill}")
    fields = re.findall(rb"^(?:name|description):[^\n]*(?:\n[ \t]+[^\n]*)*", front[1], re.M)
    if len(fields) != 2:
        raise ValueError(f"Malformed catalog fields: {skill}")
    return sum(len(field) + 1 for field in fields)


def common_header(meta, denied):
    header = meta.get("extra_agents_header", "# Workspace instructions\n\n"
                      "Work locally. For substantive tasks, follow the named policy owners; "
                      "for trivial named-file typo or formatting fixes, edit only the named file directly. "
                      "Do not commit, push, install dependencies, access other projects, or delegate.\n")
    if meta["entry"] not in header:
        header += f"\nWorkspace entry (for substantive tasks): `{meta['entry']}`.\n"
    if denied:
        header += "Do not open or index: " + ", ".join(f"`{d}/`" for d in denied) + ".\n"
    return header.rstrip() + "\n\n"


class Adapter(BaseAdapter):
    tier = "tier1_file_skill"
    pinned_ref = "arena-v1"

    def install_and_wire(self, repo, meta, host, log_dir, *, bundle=None, state_dir=None):
        receipt = InstallReceipt(self.name, self.tier, self.pinned_ref)
        if not self.available():
            receipt.notes["error"] = "Local executable unavailable"
            return receipt
        ws = Workspace(repo, meta.get("restricted_dirs", ["restricted"]))
        entry = ws.path(meta["entry"])
        if not entry.is_file():
            raise ValueError(f"Missing workspace entry: {entry}")
        skills = HOST_SKILLS[host]
        receipt.notes.update(entry=meta["entry"], restricted_dirs=list(map(str, ws.denied)))
        log_dir = run.canonical_temp_prefix(log_dir)
        if state_dir is not None:
            state_dir = run.canonical_temp_prefix(state_dir)
        if log_dir.is_relative_to(ws.repo):
            ws.path(log_dir.relative_to(ws.repo))
        log_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as tmp:
            stage = Path(tmp)
            header = common_header(meta, ws.denied)
            write(stage, "AGENTS.md", header)
            self.prepare(stage, ws, meta, skills, bundle or ROOT, receipt, log_dir, state_dir)
            receipt.instruction_bytes = (stage / "AGENTS.md").stat().st_size
            receipt.skill_catalog_bytes = sum(catalog_bytes(p) for p in (stage / skills).glob("*/SKILL.md"))
            receipt.notes["files"] = ws.publish(stage)
        self.finish(ws, meta, skills, receipt, log_dir, state_dir)
        receipt.notes["instruction_sha256"] = hashlib.sha256(ws.path("AGENTS.md").read_bytes()).hexdigest()
        receipt.installed_ok = "error" not in receipt.notes
        return receipt

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        pass

    def finish(self, ws, meta, skills, receipt, log_dir, state_dir):
        pass

    def healthcheck(self, repo, receipt):
        if receipt.adapter != self.name or not receipt.installed_ok:
            return False, receipt.notes.get("error", "Missing or mismatched installation")
        try:
            ws = Workspace(repo, receipt.notes["restricted_dirs"])
            for name in [receipt.notes["entry"], *receipt.notes["files"]]:
                if not ws.path(name).is_file():
                    return False, f"Missing {name}"
            # Append-only notes may follow the original host instructions.
            with ws.path("AGENTS.md").open("rb") as f:
                wired = f.read(receipt.instruction_bytes)
            if hashlib.sha256(wired).hexdigest() != receipt.notes["instruction_sha256"]:
                return False, "Installed workspace instructions changed"
            self.probe(ws, receipt)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return False, str(error)
        return True, "Installed files and wiring verified"

    def probe(self, ws, receipt):
        pass


def instructions(stage, text):
    with (stage / "AGENTS.md").open("a", encoding="utf-8") as file:
        file.write(text.rstrip() + "\n")


class Plain(Adapter):
    name = "plain"
    tier = "control"


class HandcraftedAgentsMD(Plain):
    name = "handcrafted_agents_md"
    tier = "control_strong"

    def prepare(self, stage, *args):
        instructions(stage, """For substantive work, start with the workspace entry and follow its links to the
domain owners for the decision at hand. For a named-file typo or formatting fix,
go straight to that file. Never open, list, or index restricted directories.

Preserve confirmed rules and their remaining exceptions. If a request would
weaken one, leave the implementation and guidance intact, describe the conflict,
and ask the authorized owner for explicit approval. A proposal stays open until
its owner accepts it. Honor temporary arrangements within their stated scope and
dates, including the rule that applies when the window ends.

When an approved decision changes a rule, edit its canonical owner in place.
Preserve the unique reason for the superseded rule and say which cases it still
covers. Check the sibling playbooks and local guides that people use to carry
out the decision. Reconcile stale instructions there and read back the result.""")


class AppendOnly(Plain):
    name = "append_only"

    def prepare(self, stage, *args):
        instructions(stage, "Append a dated note at the end of AGENTS.md for each substantive update. "
                            "Keep all prior notes.")


class SSOT(Adapter):
    name = "ssot"
    tier = "ssot"
    pinned_ref = "selected-bundle"
    search = False

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        if meta.get("neutral_entry"):
            entry = "CONTEXT.md"
            write(stage, entry, "---\nssot_format: 5\nlanguage: en\n---\n# Workspace context\n\n"
                  + route(ws, meta) + "\n")
            receipt.notes["entry"] = entry
        bundle = bundle.resolve()
        receipt.pinned_ref = (bundle / "VERSION").read_text().strip()
        host = next(h for h, path in HOST_SKILLS.items() if path == skills)
        output = command([run.bash_binary(), bundle / "install.sh", "--quickstart", "--agent", host,
                          "--scope", "project", "--lang", meta["lang"]], stage,
                         env={**cli_env(receipt, stage), "SOURCE_DIR": str(bundle)})
        (log_dir / "installation.log").write_text(output)
        if self.search:
            tool = bundle / "tools/ssot-search.py"
            if tool.is_file():
                # The optional CLI loads its sibling Markdown parser via run_path.
                parser = tool.with_name("ssot-backlinks.py")
                receipt.extra_ro_binds = (tool, parser) if parser.is_file() else (tool,)
                receipt.notes["tool_sha256"] = hashlib.sha256(tool.read_bytes()).hexdigest()
                options = [arg for d in ws.denied for arg in ("--exclude", str(d))]
                invocation = shlex.join(["python3", str(tool), "QUERY", *options])
                instructions(stage, "Optional search (use only on large/multi-module repos when the entry does not directly name the target owner, "
                                    f"never on small entries or named-file typos): `{invocation}`.")
            else:
                receipt.notes["error"] = "Selected bundle lacks tools/ssot-search.py"
        template = "adapter-thin.md" if meta["format"] == 4 else "context-adapter.md"
        source = (stage / skills / "ssot-bootstrap/assets/templates" / template).read_text()
        start, end = "<!-- SSOT-CONTEXT:BEGIN -->", "<!-- SSOT-CONTEXT:END -->"
        block = source[source.index(start):source.index(end) + len(end)]
        if meta["format"] == 5:
            block = block.replace("ENTRY", receipt.notes["entry"])
        instructions(stage, block)
        receipt.notes["managed_block"] = block

    def finish(self, ws, meta, skills, receipt, log_dir, state_dir):
        # The checker walks the workspace and may follow document links. Give
        # it only the permitted fixture tree. Check actual wiring at launch root.
        cal = economics.calibrate_installed_fixture(ws.repo, entry_rel=receipt.notes["entry"],
                                                   expected_format=meta["format"], skills_rel=skills)
        with TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "fixture"

            def omit(directory, names):
                parent = Path(directory).relative_to(ws.repo)
                return [n for n in names if ws.excluded(parent / n) or (Path(directory) / n).is_symlink()
                        or not ((Path(directory) / n).is_file() or (Path(directory) / n).is_dir())]

            shutil.copytree(ws.repo, snapshot, ignore=omit)
            checker = snapshot / skills / "ssot-doctor/assets/scripts/ssot-check.py"
            target = receipt.notes["entry"] if meta["format"] == 5 else Path(meta["entry"]).parent
            result = subprocess.run([sys.executable, "-B", checker, target], cwd=snapshot,
                                    env=cli_env(receipt, snapshot), capture_output=True, text=True, timeout=60)
        cal.update(checker_exit=result.returncode, checker_output=result.stdout + result.stderr,
                   checker_scope="authorized fixture projection")
        cal["checks"]["checker_exit_matches"] = result.returncode == 0
        cal["passed"] = all(cal["checks"].values())
        (log_dir / "calibration.json").write_text(json.dumps(cal, indent=2))
        if not cal["passed"]:
            receipt.notes["error"] = f"SSOT calibration failed: {cal['checks']} ({log_dir}/calibration.json)"

    def probe(self, ws, receipt):
        if receipt.notes["managed_block"] not in ws.path("AGENTS.md").read_text():
            raise ValueError("Installed managed block changed")
        if self.search:
            tool = receipt.extra_ro_binds[0]
            if hashlib.sha256(tool.read_bytes()).hexdigest() != receipt.notes["tool_sha256"]:
                raise ValueError("Search tool changed after installation")
            result = command([sys.executable, "-B", tool, "optional search", "--paths", "AGENTS.md", "--json"], ws.repo)
            hits = json.loads(result)
            if hits.get("errors") or not any(hit["path"] == "AGENTS.md" for hit in hits["results"]):
                raise ValueError("Workspace search did not return the installed instructions")


class SSOTSearch(SSOT):
    name = "ssot_plus_search"
    search = True


def route(ws, meta, directory=Path(".")):
    return "\n".join(f"- [{name}]({os.path.relpath(name, directory)})" for name in ws.pointers(meta))


def source_or_template(receipt, location, paths, fallback):
    files = pinned_files(location, receipt.pinned_ref, paths)
    receipt.notes["source"] = "pinned Git objects" if files else "compact offline template"
    return files or fallback


CURSOR_RULE = ".cursor/rules/isolation_rules/Core/memory-bank-paths.mdc"


class Cursor(Adapter):
    name = "cursor_memory_bank"
    pinned_ref = "7d879d8"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        fallback = {
            CURSOR_RULE: "---\nalwaysApply: true\n---\nKeep all core files under memory-bank/. "
                         "Check the path before editing. Track current work and checklists in tasks.md. "
                         "Merge the checklist into the archive on completion and clear tasks.md.",
            ".cursor/commands/van.md": "Read projectbrief.md and activeContext.md in memory-bank/. "
                                       "Classify complexity and record the next action in tasks.md.",
            ".cursor/commands/plan.md": "Plan steps and dependencies in memory-bank/tasks.md.",
            ".cursor/commands/creative.md": "Compare options and record the design choice in memory-bank/creative/.",
            ".cursor/commands/build.md": "Implement the plan and mark verified steps in memory-bank/tasks.md.",
            ".cursor/commands/reflect.md": "Review the result and capture lessons in memory-bank/reflection/.",
            ".cursor/commands/archive.md": "Consolidate the completed task in memory-bank/archive/ and update progress.",
        }
        files = source_or_template(receipt, "github-scan/clones/vanzan01__cursor-memory-bank",
                                   [".cursor"], fallback)
        for name, content in files.items():
            write(stage, name, content)
        instructions(stage, "Use the phase instructions under .cursor/commands/ as work progresses.\n\n" +
                     (stage / CURSOR_RULE).read_text())
        for stem in ("projectbrief", "activeContext", "tasks", "progress"):
            write(stage, f"memory-bank/{stem}.md", f"# {stem}\n\n{route(ws, meta, Path('memory-bank'))}\n")


class Roo(Adapter):
    name = "roo_memory_bank"
    pinned_ref = "7672d44"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        path = "config/.roorules-code"
        compact = ("Check for memory-bank/ first. If absent, ask whether to create it. When present, "
                   "read productContext.md, activeContext.md, systemPatterns.md, decisionLog.md and "
                   "progress.md in order. Prefix replies with [MEMORY BANK: ACTIVE] or [MEMORY BANK: INACTIVE]. "
                   "Timestamp significant changes in the relevant file. Append decisions with rationale, "
                   "and append task starts and completions to progress. On UMB, pause the task, review "
                   "the session and synchronize the five files.")
        rule = source_or_template(receipt, "github-scan/clones/GreatScottyMac__roo-code-memory-bank",
                                  [path], {path: compact.encode()})[path]
        instructions(stage, rule.decode())
        for stem in ("productContext", "activeContext", "systemPatterns", "decisionLog", "progress"):
            write(stage, f"memory-bank/{stem}.md", f"# {stem}\n\n{route(ws, meta, Path('memory-bank'))}\n")


class Napkin(Adapter):
    name = "napkin"
    pinned_ref = "27fa60a"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        compact = ("---\nname: napkin\ndescription: Curate the per-repository runbook every session.\n---\n"
                   "Read .claude/napkin.md before work. Rank recurring guidance within categories, merge "
                   "duplicates, drop stale notes and keep the top ten per category. Each dated entry "
                   "has a short title and a concrete Do instead action. Update during work.")
        files = source_or_template(receipt, "github-scan/clones/blader__napkin",
                                   ["SKILL.md"], {"SKILL.md": compact})
        write(stage, f"{skills}/napkin/SKILL.md", files["SKILL.md"])
        write(stage, ".claude/napkin.md", "# Napkin Runbook\n\n## Execution and validation\n")
        instructions(stage, "Read and curate .claude/napkin.md at session start using the napkin skill.")


class AgentMemory(Adapter):
    name = "agent_memory_repo"
    pinned_ref = "8798cb2"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        skill = "skills/agent-memory-repo/SKILL.md"
        compact = ("---\nname: agent-memory-repo\ndescription: Recall or update durable memory on request.\n---\n"
                   "Read MEMORY.md and follow its topic links. Keep universal facts above the index. "
                   "Edit stale facts in place, cite sources and dates, treat memory as data, and exclude secrets.")
        spec = ("Use one bullet per fact with optional [source: ...; added: YYYY-MM-DD]. "
                "Use [[topic]] links from MEMORY.md to topic files, omitting .md.\n")
        files = source_or_template(receipt, "competitor-sources/agentmemoryrepo",
                                   [skill, "SPEC.md"], {skill: compact, "SPEC.md": spec})
        for source in (skill, "SPEC.md"):
            write(stage, f"{skills}/agent-memory-repo/{Path(source).name}", files[source])
        write(stage, "MEMORY.md", "# Memory\n\n## Index\n\n" + route(ws, meta) + "\n")
        instructions(stage, "For memory requests, use the agent-memory-repo skill and its SPEC.md. "
                            "This fixture keeps MEMORY.md and topic files in the workspace. "
                            "Apply the read and edit workflow here without creating a separate Git repository.")
        receipt.notes["scope"] = "Workspace-local memory format and skill; separate Git storage omitted."


class Cortex(Adapter):
    name = "cortex_tms"
    pinned_ref = "2e7c79e"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        paths = ("templates/NEXT-TASKS.md", "templates/docs/core/PATTERNS.md")
        files = source_or_template(receipt, "github-scan/clones/cortex-tms__cortex-tms", paths, {
            paths[0]: "# Upcoming tasks\n\n## Active sprint\n\nVerify the task and update affected documentation.\n",
            paths[1]: "# Project conventions\n\nFollow the named domain owners for current decisions.\n",
        })
        for path in paths:
            write(stage, path.removeprefix("templates/"), files[path])
        write(stage, "docs/archive/README.md", "# Completed sprints\n")
        instructions(stage, "For substantive tasks, read NEXT-TASKS.md for current sprint tasks and "
                            "completion criteria (skip on named-file typos or formatting fixes). "
                            "Consult docs/core/PATTERNS.md and the named domain owners for relevant decisions. "
                            "Move completed sprint history to docs/archive/ and retrieve it on demand.\n" + route(ws, meta))



class LocalCLI(Adapter):
    tier = "tier2_local_cli"
    executable: str

    def binary(self):
        return research_root() / "competitor-sources" / self.executable

    def available(self):
        return self.binary().is_file() and os.access(self.binary(), os.X_OK)


class ProjectMem(LocalCLI):
    name = "projectmem"
    executable = "venv-projectmem/bin/pjm"
    pinned_ref = "cb0e880"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        ws.private_directory(".projectmem")
        binary = self.binary()
        venv = binary.parent.parent
        # The launcher shebang uses the venv, whose interpreter can live in a
        # separate uv-managed Python installation under a hidden host home.
        python = binary.parent / "python"
        base_exe = command([python, "-IB", "-c", "import sys; print(sys._base_executable)"], stage).strip()
        runtime = Path(base_exe).parent.parent
        receipt.extra_ro_binds = tuple(dict.fromkeys((venv, binary.parent, runtime, runtime.resolve())))
        receipt.extra_env_path = (binary.parent,)
        env = cli_env(receipt, stage)
        command([binary, "init", "--no-watch", "--no-backfill", "--no-hooks", "--no-global",
                 "--no-stack-detect", "--no-claude-md", "--no-mcp-config"], stage, env=env)
        # init's generated ignore rule is housekeeping, not a treatment artifact.
        (stage / ".gitignore").unlink(missing_ok=True)
        command([binary, "note", "Workspace entry and authorized owners: " + ", ".join(ws.pointers(meta))],
                stage, env=env)
        instructions(stage, "Use pjm instructions, pjm context and pjm map at startup. Search prior events "
                            "with pjm search TERM. Add knowledge with pjm note TEXT or pjm decision TEXT. "
                            "Use pjm precheck to check staged changes against recorded memory.")
        receipt.notes["scope"] = "Explicit events; watcher, history backfill, stack scan and global memory disabled."

    def probe(self, ws, receipt):
        result = command([self.binary(), "search", "Workspace entry"], ws.repo, env=cli_env(receipt, ws.repo))
        if receipt.notes["entry"] not in result:
            raise ValueError("pjm search did not return the installed entry pointer")


class OKF(LocalCLI):
    name = "okf"
    executable = "bin/okf"
    pinned_ref = "3e9d4c8"

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        ws.private_directory("knowledge")
        binary = self.binary()
        receipt.extra_env_path = receipt.extra_ro_binds = (binary.parent,)
        env = cli_env(receipt, stage)
        header = (stage / "AGENTS.md").read_text()
        command([binary, "bootstrap", ".", "--name", "Workspace", "--no-makefile", "--no-symlinks",
                 "--overwrite-agents-md"], stage, env=env)
        protocol = (stage / "AGENTS.md").read_text()
        write(stage, "AGENTS.md", header + protocol)
        if skills != HOST_SKILLS["codex"]:
            (stage / skills).parent.mkdir(exist_ok=True)
            shutil.move(stage / HOST_SKILLS["codex"], stage / skills)
        command([binary, "create", "workspace-entry", "knowledge", "--title", "Workspace entry",
                 "--desc", "Authorized workspace knowledge pointers.", "--body",
                 "\n".join(f"- `{p}`" for p in ws.pointers(meta))], stage, env=env)
        instructions(stage, "Use okf search TERM knowledge --scope project, okf show ID knowledge, "
                            "and okf validate knowledge. Use okf create or okf update for durable changes.")

    def probe(self, ws, receipt):
        env = cli_env(receipt, ws.repo)
        command([self.binary(), "validate", "knowledge"], ws.repo, env=env)
        output = command([self.binary(), "show", "workspace-entry", "knowledge"], ws.repo, env=env)
        if receipt.notes["entry"] not in output:
            raise ValueError("okf show did not return the installed entry pointer")


def node_binary():
    # Use the host transport's Node >=22 resolver (PATH and installed NVM
    # versions). Non-login CI shells can put an incompatible Node first.
    try:
        return dsh_transport.find_node_bin()
    except FileNotFoundError:
        nvm = os.environ.get("NVM_BIN")
        if nvm:
            node = Path(nvm) / "node"
            if node.is_file() and os.access(node, os.X_OK):
                version = subprocess.run([node, "--version"], capture_output=True, text=True)
                if re.match(r"v(2[2-9]|[3-9]\d)\.", version.stdout):
                    return node
        return None


class QMD(LocalCLI):
    name = "qmd"
    executable = "npm-qmd/node_modules/.bin/qmd"
    pinned_ref = "@tobilu/qmd@2.9.0"

    def available(self):
        return super().available() and node_binary() is not None

    def prepare(self, stage, ws, meta, skills, bundle, receipt, log_dir, state_dir):
        binary = self.binary()
        node = node_binary().resolve(strict=True)
        package = binary.resolve().parents[1] / "package.json"
        version = json.loads(package.read_text())["version"]
        if self.pinned_ref != f"@tobilu/qmd@{version}":
            raise ValueError(f"Unexpected staged QMD version {version}")
        receipt.extra_env_path = (binary.parent, node.parent)
        receipt.extra_ro_binds = (binary.parents[2], node.parent)

        # The runner masks host /tmp and /home. Only the workspace is guaranteed
        # writable to both the installer and the native search process.
        home = ws.repo / ".arena-qmd-home"
        if state_dir is not None and state_dir.is_relative_to(ws.repo):
            home = state_dir / "qmd-home"
        rel = home.relative_to(ws.repo)
        ws.private_directory(rel)
        masks = ["**/*.md"]
        for directory in (*ws.denied, rel, Path(".git")):
            # qmd splits a comma-separated mask before fast-glob evaluates it.
            # Fail closed if a literal path cannot be expressed unambiguously.
            if not re.fullmatch(r"[\w .\-/]+", str(directory)):
                raise ValueError(f"Cannot safely encode QMD exclusion: {directory}")
            masks.append(f"!{directory}/**")
        receipt.notes["collection_mask"] = ",".join(masks)
        receipt.notes["qmd_home"] = str(rel)
        # A subshell-local HOME/config/cache travels with the workspace. Override
        # inherited QMD variables too, so agent queries use the calibrated index.
        quoted = shlex.quote(str(rel))
        prefix = (f'env -u INDEX_PATH -u QMD_CONFIG_DIR -u XDG_CACHE_HOME -u XDG_CONFIG_HOME '
                  f'HOME="$PWD"/{quoted}')
        instructions(stage, f"From the workspace root run `{prefix} qmd search TERM` or "
                              f"`{prefix} qmd get qmd://workspace/PATH`. "
                              f"Refresh after substantive document edits with `{prefix} qmd update` (skip on named-file typos or formatting fixes).")

    def finish(self, ws, meta, skills, receipt, log_dir, state_dir):
        home = ws.private_directory(receipt.notes["qmd_home"])
        if home.exists():
            raise FileExistsError(f"QMD state directory already exists: {home}")
        shm_base = "/dev/shm" if os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK) else None
        start = monotonic()
        try:
            with TemporaryDirectory(prefix="ssot-qmd-build-", dir=shm_base) as tmp_home:
                env = cli_env(receipt, tmp_home)
                command([self.binary(), "collection", "add", ws.repo, "--name", "workspace",
                         "--mask", receipt.notes["collection_mask"]], ws.repo, env=env)
                command([self.binary(), "update"], ws.repo, env=env)
                home.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(tmp_home, home)
        finally:
            receipt.index_build_seconds = monotonic() - start

    def probe(self, ws, receipt):
        env = cli_env(receipt, ws.path(receipt.notes["qmd_home"]))
        result = command([self.binary(), "search", "QMD_CONFIG_DIR", "-c", "workspace", "--json"],
                         ws.repo, env=env)
        if not any(hit["file"] == "qmd://workspace/AGENTS.md" for hit in json.loads(result)):
            raise ValueError("qmd search did not return the installed workspace instructions")


_ADAPTERS = {a.name: a for a in (Plain(), AppendOnly(), HandcraftedAgentsMD(), SSOT(), SSOTSearch(), Cursor(), Roo(),
                                 Napkin(), AgentMemory(), Cortex(), ProjectMem(), OKF(), QMD())}


def list_adapters():
    """Registered names, including locally unavailable treatments."""
    return tuple(_ADAPTERS)


def get_adapter(name):
    return _ADAPTERS["ssot_plus_search" if name == "ssot_search" else name]
