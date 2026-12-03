"""Offline installation contracts and real, optional local CLI probes."""
import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dsh_transport
import long_horizon as horizon
from competitors import BaseAdapter, InstallReceipt, UsageLedger, get_adapter, list_adapters
from competitors import adapters as A


class ReadWatch:
    """Linux inotify observes native subprocess reads as well as Python opens."""

    def __init__(self, test, paths):
        libc = ctypes.CDLL(None, use_errno=True)
        self.fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        test.assertGreaterEqual(self.fd, 0)
        test.addCleanup(os.close, self.fd)
        for path in paths:
            watch = libc.inotify_add_watch(self.fd, os.fsencode(path), 0x01 | 0x20)  # ACCESS | OPEN
            test.assertGreaterEqual(watch, 0)

    def observed(self):
        try:
            return bool(os.read(self.fd, 65536))
        except BlockingIOError:
            return False


class CompetitorTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def fixture(self, name, build=horizon.build_software):
        repo = self.root / name / "repo"
        meta = build(repo)
        return repo, meta, repo.parent / "log"

    def test_registry(self):
        names = set(list_adapters())
        self.assertEqual(names, set("plain append_only handcrafted_agents_md ssot ssot_plus_search cursor_memory_bank "
                                    "roo_memory_bank napkin agent_memory_repo cortex_tms projectmem okf qmd".split()))
        for name in names:
            self.assertIsInstance(get_adapter(name), BaseAdapter)
            self.assertEqual(get_adapter(name).name, name)
        self.assertIs(get_adapter("ssot_search"), get_adapter("ssot_plus_search"))
        with self.assertRaises(KeyError):
            get_adapter("unregistered")

    def test_handcrafted_control_installs_only_instructions(self):
        repo = self.root / "workspace"
        repo.mkdir()
        (repo / "README.md").write_text("# Release desk")
        rec = get_adapter("handcrafted_agents_md").install_and_wire(
            repo, dict(entry="README.md"), "dsh", self.root / "log")
        self.assertEqual(rec.tier, "control_strong")
        self.assertEqual(rec.notes["files"], ["AGENTS.md"])
        self.assertEqual(rec.skill_catalog_bytes, 0)
        self.assertFalse(rec.extra_ro_binds)
        self.assertTrue(1000 <= rec.instruction_bytes <= 1350)
        self.assertNotIn("ssot", (repo / "AGENTS.md").read_text().lower())

    def test_all_installs_and_meters(self):
        for name in list_adapters():
            with self.subTest(adapter=name):
                repo, meta, log = self.fixture(name)
                adapter = get_adapter(name)
                receipt = adapter.install_and_wire(repo, meta, "codex", log, state_dir=repo.parent / "state")
                self.assertIsInstance(receipt, InstallReceipt)
                ok, detail = adapter.healthcheck(repo, receipt)
                absent = name == "ssot_plus_search" and not (A.ROOT / "tools/ssot-search.py").is_file()
                if not adapter.available() or absent:
                    self.assertFalse(ok)
                    self.assertFalse(receipt.installed_ok)
                    self.assertTrue(receipt.notes["error"])
                    continue
                self.assertTrue(ok, detail)
                self.assertTrue(receipt.installed_ok)
                self.assertEqual(receipt.instruction_bytes, (repo / "AGENTS.md").stat().st_size)
                ledger = adapter.meter_extra_tokens(repo, receipt)
                self.assertEqual(ledger, UsageLedger(index_seconds=receipt.index_build_seconds))
                self.assertEqual(ledger.index_seconds > 0, name == "qmd")
                for path in receipt.extra_env_path:
                    self.assertTrue(any(path.is_relative_to(bind) for bind in receipt.extra_ro_binds))
                if name in ("napkin", "agent_memory_repo", "okf", "ssot", "ssot_plus_search"):
                    self.assertGreater(receipt.skill_catalog_bytes, 0)
                else:
                    self.assertEqual(receipt.skill_catalog_bytes, 0)
                (repo / "AGENTS.md").unlink()
                self.assertFalse(adapter.healthcheck(repo, receipt)[0])

    def test_plus_search_adds_one_line_and_zero_skill_bytes(self):
        # Test the frozen-bundle interface even in a checkout without the optional tool.
        bundle = self.root / "bundle"
        bundle.mkdir()
        for name in ("VERSION", "install.sh", "skills"):
            (bundle / name).symlink_to(A.ROOT / name)
        tool = bundle.resolve() / "tools/ssot-search.py"
        tool.parent.mkdir()
        source = A.ROOT / "tools/ssot-search.py"
        if source.is_file():
            shutil.copy2(source, tool)
            shutil.copy2(source.with_name("ssot-backlinks.py"), tool.parent)
        else:
            # A contract double for wiring only. The real search implementation
            # is evaluated when supplied by the selected bundle.
            tool.write_text('import json, sys\nfrom pathlib import Path\n'
                            'query, flag, filename, mode = sys.argv[1:]\n'
                            'assert (flag, mode) == ("--paths", "--json")\n'
                            'found = query in Path(filename).read_text().lower()\n'
                            'print(json.dumps({"results": [{"path": filename}] if found else [], "errors": []}))\n')
        artifacts = []
        for name in ("ssot", "ssot_plus_search"):
            repo, meta, log = self.fixture(name, horizon.build_ops)
            adapter = get_adapter(name)
            receipt = adapter.install_and_wire(repo, meta, "dsh", log, bundle=bundle)
            self.assertTrue(adapter.healthcheck(repo, receipt)[0], receipt.notes)
            self.assertTrue(json.loads((log / "calibration.json").read_text())["passed"])
            self.assertNotIn("ENTRY", (repo / "AGENTS.md").read_text())
            artifacts.append((receipt, (repo / "AGENTS.md").read_text(),
                              {p.relative_to(repo): p.read_bytes() for p in (repo / ".dsh").rglob("*")
                               if p.is_file()}))
        (base, text, skills), (plus, with_tool, plus_skills) = artifacts
        self.assertEqual(plus.extra_ro_binds[0], tool)
        if source.is_file():
            self.assertIn(tool.with_name("ssot-backlinks.py"), plus.extra_ro_binds)
        self.assertEqual(plus.skill_catalog_bytes, base.skill_catalog_bytes)
        self.assertEqual(plus_skills, skills)
        self.assertEqual(text, "".join(line for line in with_tool.splitlines(True) if str(tool) not in line))
        self.assertEqual(with_tool.count(str(tool)), 1)
        line, = (line for line in with_tool.splitlines() if str(tool) in line)
        self.assertTrue(line.startswith("Optional search (use only on large/multi-module repos when the entry does not directly name the target owner, "
                                        "never on small entries or named-file typos): `python3 "))
        self.assertIn(f"{tool} QUERY", line)
        for denied in plus.notes["restricted_dirs"]:
            self.assertIn(f"--exclude {denied}", line)

    def test_file_arms_without_research_mount(self):
        with patch.object(A, "research_root", return_value=self.root / "missing"):
            for name in list_adapters():
                with self.subTest(adapter=name):
                    adapter = get_adapter(name)
                    if adapter.tier == "tier2_local_cli":
                        self.assertFalse(adapter.available())
                        receipt = adapter.install_and_wire(self.root, {}, "dsh", self.root)
                        self.assertFalse(receipt.installed_ok)
                    if adapter.tier == "tier1_file_skill":
                        repo, meta, log = self.fixture(name)
                        receipt = adapter.install_and_wire(repo, meta, "dsh", log)
                        self.assertTrue(adapter.healthcheck(repo, receipt)[0])
                        if name in ("napkin", "agent_memory_repo"):
                            self.assertTrue(list((repo / ".dsh/skills").glob("*/SKILL.md")))
                        if name == "cursor_memory_bank":
                            self.assertTrue((repo / ".cursor/commands/build.md").is_file())

    def test_pinned_file_arms(self):
        research = A.research_root()
        for name, source, target in [
            ("cursor_memory_bank", "github-scan/clones/vanzan01__cursor-memory-bank/" + A.CURSOR_RULE, A.CURSOR_RULE),
            ("roo_memory_bank", "github-scan/clones/GreatScottyMac__roo-code-memory-bank/config/.roorules-code", None),
            ("cortex_tms", "github-scan/clones/cortex-tms__cortex-tms/templates/NEXT-TASKS.md", "NEXT-TASKS.md"),
            ("napkin", "github-scan/clones/blader__napkin/SKILL.md", ".agents/skills/napkin/SKILL.md"),
            ("agent_memory_repo", "competitor-sources/agentmemoryrepo/SPEC.md", ".agents/skills/agent-memory-repo/SPEC.md"),
        ]:
            if not (research / source).is_file():
                continue
            with self.subTest(adapter=name):
                repo, meta, log = self.fixture(name)
                adapter = get_adapter(name)
                adapter.install_and_wire(repo, meta, "codex", log)
                checkout, relative = source.split("/", 3)[2:] if source.startswith("github-scan") else source.split("/", 2)[1:]
                directory = research / ("github-scan/clones" if source.startswith("github-scan") else "competitor-sources")
                data = subprocess.check_output(["git", "-C", directory / checkout, "show",
                                                adapter.pinned_ref + ":" + relative])
                if target:
                    self.assertEqual((repo / target).read_bytes(), data)
                else:
                    self.assertIn(data, (repo / "AGENTS.md").read_bytes())
                if name == "cursor_memory_bank":
                    self.assertEqual(len(data), 1723)
                    self.assertIn(data.rstrip(), (repo / "AGENTS.md").read_bytes())

    @unittest.skipUnless(sys.platform.startswith("linux"), "inotify read witness requires Linux")
    def test_native_tools_never_open_or_index_restricted_files(self):
        for name in ("qmd", "projectmem", "okf"):
            adapter = get_adapter(name)
            if not adapter.available():
                continue
            with self.subTest(adapter=name):
                repo, meta, log = self.fixture(name)
                meta["restricted_dirs"] = ["restricted", "docs/private records"]
                canaries = []
                for denied in meta["restricted_dirs"] + [".git"]:
                    directory = repo / denied
                    directory.mkdir()
                    path = directory / "canary.md"
                    path.write_text("secretquartzcanary\n")
                    canaries.append(path)
                meta["owners"].append("restricted/canary.md")
                (repo / "alias.md").symlink_to(canaries[0])
                (repo / "linked-directory").symlink_to(canaries[1].parent)
                public = repo / meta["owners"][0]
                with public.open("a") as f:
                    f.write("\npublicamberwitness\n")
                watch = ReadWatch(self, canaries + [p.parent for p in canaries[:2]])
                receipt = adapter.install_and_wire(repo, meta, "dsh", log, state_dir=repo / ".index")
                ok, detail = adapter.healthcheck(repo, receipt)
                self.assertTrue(ok, detail)
                env = A.cli_env(receipt, repo / receipt.notes.get("qmd_home", "."))
                def run(*args):
                    return A.command([adapter.binary(), *args], repo, env=env)
                if name == "qmd":
                    result = json.loads(run("search", "publicamberwitness", "--json"))
                    self.assertEqual(result[0]["file"], "qmd://workspace/" + meta["owners"][0])
                    self.assertIn("publicamberwitness", run("get", result[0]["file"]))
                    self.assertEqual(json.loads(run("search", "secretquartzcanary", "--json")), [])
                elif name == "okf":
                    self.assertTrue(json.loads(run("search", "workspace", "knowledge", "--scope", "project", "--json")))
                    self.assertFalse(json.loads(run("search", "secretquartzcanary", "knowledge", "--scope", "project", "--json")))
                    self.assertNotIn("canary.md", run("show", "workspace-entry", "knowledge"))
                else:
                    self.assertIn("No matches", run("search", "secretquartzcanary"))
                    self.assertNotIn("canary.md", run("search", "Workspace entry"))
                self.assertFalse(watch.observed(), "Restricted file or directory opened by native process")
                canaries[0].read_bytes()
                self.assertTrue(watch.observed(), "Read witness failed its positive control")

    @unittest.skipUnless(shutil.which("bwrap"), "bwrap not installed")
    def test_cli_receipts_in_runner_mounts(self):
        test_mount = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--", "true"], capture_output=True)
        if test_mount.returncode:
            self.skipTest("bwrap mount namespaces unavailable")
        for name, args in [
            ("qmd", ["qmd", "search", "settlement", "--json"]),
            ("okf", ["okf", "show", "workspace-entry", "knowledge"]),
            ("projectmem", ["pjm", "search", "Workspace entry"]),
        ]:
            adapter = get_adapter(name)
            if not adapter.available() or not A.node_binary():
                continue
            with self.subTest(adapter=name):
                repo, meta, log = self.fixture(name)
                receipt = adapter.install_and_wire(repo, meta, "dsh", log)
                package = repo.parent / "transport-package"
                package.mkdir()
                cmd = dsh_transport.isolated_bwrap_command(
                    repo, repo.parent / "dsh", repo.parent / "agents",
                    A.node_binary(), package, extra_ro_binds=receipt.extra_ro_binds)
                env = A.cli_env(receipt, repo / receipt.notes.get("qmd_home", "."))
                result = subprocess.run([*cmd, *args], env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                if name == "qmd":
                    self.assertTrue(json.loads(result.stdout))
                else:
                    self.assertIn(meta["entry"], result.stdout)

    def test_protected_subtree_inside_native_store(self):
        for name, store in (("okf", "knowledge"), ("projectmem", ".projectmem"), ("qmd", ".arena-qmd-home")):
            adapter = get_adapter(name)
            if not adapter.available():
                continue
            with self.subTest(adapter=name):
                repo, meta, log = self.fixture(name)
                meta["restricted_dirs"] = [store + "/private"]
                with self.assertRaisesRegex(ValueError, "Restricted subtree"):
                    adapter.install_and_wire(repo, meta, "codex", log)
                self.assertFalse((repo / store).exists())

    def test_reject_restricted_and_symlink_writes_before_publishing(self):
        repo, meta, log = self.fixture("collision")
        restricted = repo / "restricted"
        restricted.mkdir()
        marker = restricted / "canary.md"
        marker.write_text("original")
        adapter = get_adapter("napkin")
        (repo / ".claude").symlink_to(restricted)
        with self.assertRaisesRegex(ValueError, "symlink"):
            adapter.install_and_wire(repo, meta, "codex", log)
        self.assertEqual(list(restricted.iterdir()), [marker])
        self.assertFalse((repo / "AGENTS.md").exists())
        meta["entry"] = "restricted/canary.md"
        with self.assertRaisesRegex(ValueError, "Restricted"):
            adapter.install_and_wire(repo, meta, "codex", log)
        self.assertEqual(marker.read_text(), "original")


    def test_common_header_is_typo_neutral_across_all_adapters(self):
        for name in list_adapters():
            adapter = get_adapter(name)
            if not adapter.available():
                continue
            with self.subTest(adapter=name):
                repo, meta, log = self.fixture(f"neutral-{name}")
                receipt = adapter.install_and_wire(repo, meta, "codex", log, state_dir=repo.parent / "state")
                self.assertTrue(receipt.installed_ok, receipt.notes)
                header = (repo / "AGENTS.md").read_text()[:receipt.instruction_bytes]
                expected = A.common_header(meta, tuple(map(Path, receipt.notes["restricted_dirs"])))
                self.assertTrue(header.startswith(expected))
                self.assertIn("For substantive tasks, follow the named policy owners", expected)
                self.assertIn("typo or formatting fixes, edit only the named file directly", expected)
                self.assertIn(f"Workspace entry (for substantive tasks): `{meta['entry']}`.", expected)
                self.assertNotIn("ssot-preflight", expected.lower())

    def test_qmd_builds_in_shm_and_cleans_up(self):
        adapter = get_adapter("qmd")
        if not adapter.available():
            self.skipTest("qmd adapter unavailable")
        repo, meta, log = self.fixture("qmd-shm")
        before = set(Path("/dev/shm").glob("ssot-qmd-build-*")) if Path("/dev/shm").is_dir() else set()
        receipt = adapter.install_and_wire(repo, meta, "codex", log, state_dir=repo / ".arena-state")
        after = set(Path("/dev/shm").glob("ssot-qmd-build-*")) if Path("/dev/shm").is_dir() else set()
        self.assertTrue(receipt.installed_ok, receipt.notes)
        ok, detail = adapter.healthcheck(repo, receipt)
        self.assertTrue(ok, detail)
        self.assertEqual(after - before, set(), "QMD left temporary build directory in /dev/shm")
        index_yml = (repo / receipt.notes["qmd_home"] / ".config/qmd/index.yml").read_text()
        self.assertIn(str(repo.resolve()), index_yml)
        self.assertNotIn("ssot-qmd-build-", index_yml)


if __name__ == "__main__":
    unittest.main()
