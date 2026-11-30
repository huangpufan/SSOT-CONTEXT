#!/usr/bin/env python3
"""Deterministic regression tests for tools/ssot-claude-hook.sh (zero model calls)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "tools/ssot-claude-hook.sh"
CHECKER = ROOT / "skills/ssot-doctor/assets/scripts/ssot-check.py"


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


class ClaudeHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def make_f4_repo(self) -> Path:
        repo = self.root / "repo"
        (repo / "SSOT").mkdir(parents=True)
        (repo / "docs").mkdir(parents=True)
        (repo / "src").mkdir(parents=True)
        (repo / "SSOT/README.md").write_text(
            "---\n"
            "ssot_format: 4\n"
            "language: en\n"
            "---\n"
            "# Demo\n\n"
            "Demo service.\n\n"
            "## Map\n\n"
            "[Spec](../docs/spec.md) owns behavior.\n\n"
            "## Task routes\n\n"
            "| Task | Read first |\n"
            "| --- | --- |\n"
            "| Behavior | [Spec](../docs/spec.md) |\n\n"
            "## Open questions\n\n"
            "None.\n\n"
            "## Invariants\n\n"
            "| ID | Kind | Rule | Explained in | Status | Source |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| INV-01 | product promise | Never charge twice | [Retries](../docs/spec.md#retries) | confirmed | User, 2026-10-01 |\n",
            encoding="utf-8",
        )
        (repo / "docs/spec.md").write_text(
            "# Spec\n\n## Retries\n\nRetries always reuse the original idempotency key.\n",
            encoding="utf-8",
        )
        (repo / "src/app.py").write_text("VALUE = 1\n", encoding="utf-8")
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "test@example.com")
        git(repo, "config", "user.name", "Tester")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "init")
        return repo

    def run_hook(self, cwd: Path, mode: str = "stop", stdin_obj=None, env_extra=None):
        env = os.environ.copy()
        env["SSOT_CHECKER"] = str(CHECKER)
        if env_extra:
            env.update(env_extra)
        stdin_text = json.dumps(stdin_obj) if stdin_obj is not None else ""
        return subprocess.run(
            ["bash", str(HOOK), mode],
            cwd=cwd,
            input=stdin_text,
            capture_output=True,
            text=True,
            env=env,
        )

    def test_claude_bsd_readlink_and_global_checkers(self):
        repo = self.make_f4_repo()
        tools = self.root / "tools"
        tools.mkdir()
        for name in ("ssot-claude-hook.sh", "ssot-hook-common.sh"):
            shutil.copy2(ROOT / "tools" / name, tools / name)
        bindir = self.root / "bin"
        bindir.mkdir()
        stub = bindir / "readlink"
        stub.write_text('#!/bin/sh\ncase "$1" in -*) exit 1;; esac\nexec /usr/bin/readlink "$@"\n')
        stub.chmod(0o755)
        home = self.root / "home"
        home.mkdir()
        env = {**os.environ, "HOME": str(home), "PATH": str(bindir) + os.pathsep + os.environ["PATH"],
               "SSOT_HOOK_ALWAYS": "1"}
        for key in ("SSOT_CHECKER", "CODEX_HOME", "CLAUDE_CONFIG_DIR", "DSH_HOME", "SSOT_DIR", "SSOT_HOOK_STRICT"):
            env.pop(key, None)
        def run(**extra):
            return subprocess.run(["bash", str(tools / "ssot-claude-hook.sh")], cwd=repo,
                                  input="{}", text=True, capture_output=True, env={**env, **extra})
        for variable in ("CODEX_HOME", "CLAUDE_CONFIG_DIR", "DSH_HOME"):
            location = self.root / variable
            checker = location / "skills/ssot-doctor/assets/scripts/ssot-check.py"
            checker.parent.mkdir(parents=True)
            marker = self.root / "marker"
            checker.write_text(f'from pathlib import Path\nPath({str(marker)!r}).write_text("ran")\n')
            for strict in ("0", "1"):
                marker.unlink(missing_ok=True)
                result = run(**{variable: str(location), "SSOT_HOOK_STRICT": strict})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(marker.exists())
        self.assertEqual(run(SSOT_DIR="missing/child").returncode, 0)
        (repo / "escape").symlink_to(self.root / "outside")
        self.assertEqual(run(SSOT_DIR="escape/missing").returncode, 2)

    def test_clean_repo_skips_with_zero(self) -> None:
        repo = self.make_f4_repo()
        res = self.run_hook(repo, "stop", {"stop_hook_active": False})
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), "")

    def test_unrelated_code_edit_fast_skips_no_cochange_gate(self) -> None:
        repo = self.make_f4_repo()
        (repo / "src/app.py").write_text("VALUE = 2\n", encoding="utf-8")
        res = self.run_hook(repo, "stop", {"stop_hook_active": False})
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), "")

    def test_broken_ssot_link_blocks_with_exit_2(self) -> None:
        repo = self.make_f4_repo()
        readme = repo / "SSOT/README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8") + "\nSee [Missing](../docs/nope.md).\n",
            encoding="utf-8",
        )
        res = self.run_hook(repo, "stop", {"stop_hook_active": False})
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn("ssot-check.py reported mechanical issues", res.stderr)
        self.assertIn("nope.md", res.stderr)

    def test_confirmed_invariant_mutation_blocks_with_exit_2(self) -> None:
        repo = self.make_f4_repo()
        readme = repo / "SSOT/README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8").replace("Never charge twice", "Allow charging twice"),
            encoding="utf-8",
        )
        res = self.run_hook(repo, "stop", {"stop_hook_active": False})
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn("INV-01", res.stderr)

    def test_stop_hook_active_prevents_infinite_loop(self) -> None:
        repo = self.make_f4_repo()
        readme = repo / "SSOT/README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8") + "\nSee [Broken](../docs/missing.md).\n",
            encoding="utf-8",
        )
        res = self.run_hook(repo, "stop", {"stop_hook_active": True})
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_deleted_linked_doc_triggers_checker_and_blocks(self) -> None:
        repo = self.make_f4_repo()
        (repo / "docs/spec.md").unlink()
        res = self.run_hook(repo, "stop", {"stop_hook_active": False})
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn("spec.md", res.stderr)

    def test_pre_compact_silent_when_clean_and_reminds_when_dirty(self) -> None:
        repo = self.make_f4_repo()
        clean = self.run_hook(repo, "pre-compact")
        self.assertEqual(clean.returncode, 0)
        self.assertEqual(clean.stderr.strip(), "")

        (repo / "docs/spec.md").write_text("# Spec\n\n## Retries\n\nUpdated.\n", encoding="utf-8")
        dirty = self.run_hook(repo, "pre-compact")
        self.assertEqual(dirty.returncode, 0)
        self.assertIn("pre-compact reminder", dirty.stderr)
        self.assertIn("docs/spec.md", dirty.stderr)

    def test_gitless_format5_space_checks_and_blocks_on_broken_link(self) -> None:
        space = self.root / "space"
        space.mkdir()
        (space / "notes.md").write_text("# Notes\n\nValid.\n", encoding="utf-8")
        (space / "CONTEXT.md").write_text(
            "---\nssot_format: 5\nlanguage: en\n---\n# Space\n\nSee [Notes](notes.md).\n",
            encoding="utf-8",
        )
        ok = self.run_hook(space, "stop", {"stop_hook_active": False}, {"SSOT_DIR": "CONTEXT.md"})
        self.assertEqual(ok.returncode, 0, ok.stderr)

        (space / "CONTEXT.md").write_text(
            "---\nssot_format: 5\nlanguage: en\n---\n# Space\n\nSee [Missing](gone.md).\n",
            encoding="utf-8",
        )
        bad = self.run_hook(space, "stop", {"stop_hook_active": False}, {"SSOT_DIR": "CONTEXT.md"})
        self.assertEqual(bad.returncode, 2, bad.stderr)
        self.assertIn("gone.md", bad.stderr)

    def test_outside_ssot_dir_does_not_escape(self) -> None:
        repo = self.make_f4_repo()
        res = self.run_hook(repo, "stop", {"stop_hook_active": False}, {"SSOT_DIR": "../outside"})
        self.assertEqual(res.returncode, 2)

    def test_claude_format5_deletion_and_symlink(self):
        repo = self.make_f4_repo()
        entry = repo / 'context.md'
        entry.write_text('# Context\n')
        git(repo, 'add', 'context.md')
        git(repo, 'commit', '-qm', 'context')
        entry.unlink()
        self.assertEqual(self.run_hook(repo, env_extra={'SSOT_DIR': 'context.md'}).returncode, 2)
        entry.symlink_to(self.root / 'outside')
        self.assertEqual(self.run_hook(repo, env_extra={'SSOT_DIR': 'context.md'}).returncode, 2)

    def test_claude_relative_checker_and_large_output(self):
        repo = self.make_f4_repo()
        checker = repo / 'src/check.py'
        checker.write_text('import sys\nprint("failure\\n" * 10000)\nsys.exit(1)\n')
        result = self.run_hook(repo / 'src', env_extra={'SSOT_CHECKER': 'check.py', 'SSOT_HOOK_ALWAYS': '1'})
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('failure', result.stderr)
        self.assertLess(len(result.stderr), 1000)

    def test_claude_rename_and_sanitized_reminder(self):
        repo = self.make_f4_repo()
        git(repo, 'mv', 'docs/spec.md', 'docs/renamed.md')
        (repo / 'docs/hostile\nname.md').write_text('# Name')
        result = self.run_hook(repo, 'pre-compact')
        self.assertIn('docs/spec.md', result.stderr)
        self.assertIn('docs/renamed.md', result.stderr)
        self.assertNotIn('hostile\nname.md', result.stderr)

    def test_claude_deleted_entry_and_directory(self):
        repo = self.make_f4_repo()
        (repo / "SSOT/README.md").unlink()
        self.assertEqual(self.run_hook(repo).returncode, 2)
        (repo / "SSOT").rmdir()
        self.assertEqual(self.run_hook(repo).returncode, 2)

    def test_claude_strict_missing_checker(self):
        repo = self.make_f4_repo()
        env = {"SSOT_CHECKER": "missing.py", "SSOT_HOOK_ALWAYS": "1"}
        self.assertEqual(self.run_hook(repo, env_extra=env).returncode, 0)
        env["SSOT_HOOK_STRICT"] = "1"
        self.assertEqual(self.run_hook(repo, env_extra=env).returncode, 2)


if __name__ == "__main__":
    unittest.main()
