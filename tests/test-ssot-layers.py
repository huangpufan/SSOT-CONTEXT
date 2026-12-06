#!/usr/bin/env python3
"""Offline regression tests for nested multi-layer SSOT tooling, checker, hooks, and installer."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
LAYERS = TOOLS / "ssot-layers.py"
SEARCH = TOOLS / "ssot-search.py"
IMPACT = TOOLS / "ssot-impact.py"
DRIFT = TOOLS / "ssot-drift-scan.py"
SURVEY = TOOLS / "ssot-survey.py"
HUB = TOOLS / "ssot"
CHECKER = ROOT / "skills/ssot-doctor/assets/scripts/ssot-check.py"
PRECOMMIT = TOOLS / "ssot-precommit.sh"
CLAUDE_HOOK = TOOLS / "ssot-claude-hook.sh"
INSTALLER = ROOT / "install.sh"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ENV)
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def init_git(path):
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.email", "test@example.com")
    git(path, "config", "user.name", "Test")


def write_file(base: Path, rel: str, content: str):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def f4_readme(title, inv_rows="", routes="", extra_fm=""):
    fm = f"---\nssot_format: 4\nlanguage: en\n{extra_fm}---\n"
    return (
        f"{fm}# {title}\n\n"
        f"{title} overview.\n\n"
        f"## Map\n\n{routes or '- [Architecture](architecture.md): system rules.'}\n\n"
        f"## Open questions\n\nNone.\n\n"
        f"## Invariants\n\n"
        f"| ID | Kind | Rule | Explained in | Status | Source |\n"
        f"| --- | --- | --- | --- | --- | --- |\n"
        f"{inv_rows}"
    )


def f5_readme(title, routes="", extra_fm=""):
    fm = f"---\nssot_format: 5\nlanguage: en\n{extra_fm}---\n"
    return (
        f"{fm}# {title}\n\n"
        f"{title} workspace.\n\n"
        f"## Map\n\n{routes or '- [Ops](ops.md): operations owner.'}\n\n"
        f"## Open questions\n\nNone.\n\n"
        f"## Invariants\n\n"
        f"| ID | Kind | Rule | Explained in | Status | Source |\n"
        f"| --- | --- | --- | --- | --- | --- |\n"
    )


class NestedLayersTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name).resolve()
        self.addCleanup(self._restore_perms)
        self._chmod_paths = []

    def _restore_perms(self):
        for p in self._chmod_paths:
            try:
                os.chmod(p, 0o700)
            except OSError:
                pass

    def _lock_dir(self, path: Path):
        path.mkdir(parents=True, exist_ok=True)
        os.chmod(path, 0)
        self._chmod_paths.append(path)

    def _build_3layer_monorepo(self) -> Path:
        repo = self.tmp / "monorepo"
        repo.mkdir()
        init_git(repo)
        write_file(
            repo,
            "SSOT/README.md",
            f4_readme(
                "Root Platform",
                "| TOP-01 | architecture invariant | Every service emits X-Trace-Id | [Architecture](architecture.md#tracing) | confirmed | user, 2026-05-01 |\n",
                "- [Architecture](architecture.md): global rules.\n"
                "- [Shop](../apps/shop/SSOT/README.md): shop domain.\n"
                "- [Analytics](../apps/analytics/SSOT/README.md): analytics domain.\n",
            ),
        )
        write_file(repo, "SSOT/architecture.md", "# Architecture\n\n## Tracing\n\nEvery service emits `X-Trace-Id` on all responses (`TOP-01`).\n")
        write_file(
            repo,
            "apps/shop/SSOT/README.md",
            f4_readme(
                "Shop",
                "| SHOP-01 | product promise | Cart prices stay immutable during checkout | [Rules](architecture.md#cart) | confirmed | user, 2026-05-02 |\n",
                "- [Architecture](architecture.md): shop rules.\n"
                "- [Checkout](../checkout/SSOT/README.md): checkout service.\n",
                extra_fm="parent: ../../../SSOT/README.md\n",
            ),
        )
        write_file(repo, "apps/shop/SSOT/architecture.md", "# Shop Architecture\n\n## Cart\n\nCart prices stay immutable; honors `TOP-01`.\n")
        write_file(repo, "apps/shop/.agents/skills/shop-release/SKILL.md", "---\nname: shop-release\ndescription: Release shop safely\n---\nAlways check TOP-01 and SHOP-01.\n")
        write_file(
            repo,
            "apps/shop/checkout/SSOT/README.md",
            f4_readme(
                "Checkout",
                "| CHK-01 | product promise | Payment retry reuses original idempotency key | [Retries](architecture.md#retries) | confirmed | user, 2026-05-03 |\n",
                "- [Architecture](architecture.md): checkout retries.\n",
                extra_fm="parent: ../../SSOT/README.md\n",
            ),
        )
        write_file(repo, "apps/shop/checkout/SSOT/architecture.md", "# Checkout Architecture\n\n## Retries\n\n`src/retry.py` keeps the original payment retry key.\n")
        write_file(repo, "apps/shop/checkout/src/retry.py", "def retry_payment(key):\n    return key\n")
        write_file(
            repo,
            "apps/analytics/SSOT/README.md",
            f4_readme(
                "Analytics",
                "| ANA-01 | process rule | Analytics retry jobs drop PII | [Pipeline](architecture.md#pipeline) | confirmed | user, 2026-05-04 |\n",
                extra_fm="parent: ../../../SSOT/README.md\n",
            ),
        )
        write_file(repo, "apps/analytics/SSOT/architecture.md", "# Analytics Architecture\n\n## Pipeline\n\nAnalytics retry jobs drop PII (`src/retry.py`).\n")
        write_file(repo, "apps/analytics/src/retry.py", "def retry_analytics():\n    return True\n")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "init 3-layer monorepo")
        return repo

    def test_3layer_topology_focus_and_subdir_ascent(self):
        repo = self._build_3layer_monorepo()
        # Mode-000 restricted canary at root must never be opened
        self._lock_dir(repo / "restricted")

        res = subprocess.run(
            [sys.executable, "-B", str(LAYERS), "--root", str(repo), "apps/shop/checkout/src/retry.py", "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(
            data["active_chain"],
            ["SSOT/README.md", "apps/shop/SSOT/README.md", "apps/shop/checkout/SSOT/README.md"],
        )
        self.assertEqual(data["skipped_siblings"], ["apps/analytics/SSOT/README.md"])
        self.assertEqual(data["spaces"]["apps/shop/checkout/SSOT/README.md"]["depth"], 2)
        self.assertEqual(data["spaces"]["apps/shop/checkout/SSOT/README.md"]["parent_binding"], "explicit_parent")

        # Subdirectory launch without --root ascends ONLY ancestor chain to Git root
        sub = subprocess.run(
            [sys.executable, "-B", str(LAYERS), "--json"],
            cwd=repo / "apps/shop/checkout/src",
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(sub.returncode, 0, sub.stderr)
        sdata = json.loads(sub.stdout)
        self.assertEqual(
            sdata["active_chain"],
            ["SSOT/README.md", "apps/shop/SSOT/README.md", "apps/shop/checkout/SSOT/README.md"],
        )
        self.assertEqual(sdata["errors"], [])

        # Explicit --root inside child never ascends above --root, reports external_parent
        confined = subprocess.run(
            [sys.executable, "-B", str(LAYERS), "--root", str(repo / "apps/shop/checkout"), "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(confined.returncode, 0, confined.stderr)
        cdata = json.loads(confined.stdout)
        self.assertEqual(list(cdata["spaces"]), ["SSOT/README.md"])
        self.assertEqual(cdata["spaces"]["SSOT/README.md"]["external_parent"], "../../SSOT/README.md")
        self.assertTrue(any(d["kind"] == "external_parent" for d in cdata["diagnostics"]))

    def test_cross_format_workspace_diagnostics_and_cycles(self):
        ws = self.tmp / "workspace"
        ws.mkdir()
        write_file(
            ws,
            "CONTEXT.md",
            "---\nssot_format: 5\nlanguage: en\n---\n# Org Workspace\n\n"
            "## Owners and task routes\n\n- [Policy](policy.md)\n\n"
            "## Open questions\n\nNone.\n\n## Invariants\n\n"
            "| ID | Kind | Rule | Explained in | Status | Source |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| INV-01 | boundary | Never copy company data to personal repos | [Policy](policy.md) | confirmed | user, 2026-05-01 |\n",
        )
        write_file(ws, "policy.md", "# Policy\n\nKeep company data separate.\n")
        (ws / ".agents/skills/ssot-preflight").mkdir(parents=True)
        write_file(ws, ".agents/skills/ssot-preflight/SKILL.md", "---\nname: ssot-preflight\ndescription: x\n---\n")

        child = ws / "repos/payments"
        child.mkdir(parents=True)
        init_git(child)
        # Child reuses INV-01 AND lacks parent backlink AND parent does not route to it
        write_file(
            child,
            "SSOT/README.md",
            f4_readme(
                "Payments",
                "| INV-01 | product promise | Retry keeps ID | [Arch](architecture.md) | confirmed | user, 2026-05-02 |\n",
            ),
        )
        write_file(child, "SSOT/architecture.md", "# Arch\n\nRetry keeps ID.\n")
        git(child, "add", ".")
        git(child, "commit", "-q", "-m", "init child")

        res = subprocess.run(
            [sys.executable, "-B", str(LAYERS), "--root", str(ws), "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        kinds = {d["kind"] for d in data["diagnostics"]}
        self.assertIn("missing_parent_backlink", kinds)
        self.assertIn("unrouted_child", kinds)
        self.assertIn("duplicate_chain_id", kinds)
        self.assertIn("nested_git_skill_boundary", kinds)
        self.assertTrue(data["spaces"]["repos/payments/SSOT/README.md"]["nested_git_repo"])

        # Cycle detection returns exit 1
        cyc = self.tmp / "cycle"
        cyc.mkdir()
        write_file(cyc, "a/CONTEXT.md", "---\nssot_format: 5\nlanguage: en\nparent: ../b/CONTEXT.md\n---\n# A\n## Invariants\nNone.\n")
        write_file(cyc, "b/CONTEXT.md", "---\nssot_format: 5\nlanguage: en\nparent: ../a/CONTEXT.md\n---\n# B\n## Invariants\nNone.\n")
        cres = subprocess.run(
            [sys.executable, "-B", str(LAYERS), "--root", str(cyc), "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(cres.returncode, 1)
        self.assertTrue(any(d["kind"] == "parent_cycle" for d in json.loads(cres.stdout)["diagnostics"]))

    def test_layers_check_and_hub_check_recursive(self):
        repo = self._build_3layer_monorepo()
        ok = subprocess.run(
            [sys.executable, "-B", str(HUB), "check", "--recursive", "--root", str(repo), "--json"],
            cwd=repo, capture_output=True, text=True, check=False,
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        payload = json.loads(ok.stdout)
        self.assertEqual(len(payload["checks"]["results"]), 4)
        self.assertTrue(all(r["status"] == "PASS" for r in payload["checks"]["results"]))

        # Tamper with confirmed invariant in Layer 3 child
        p = repo / "apps/shop/checkout/SSOT/README.md"
        p.write_text(p.read_text().replace("reuses original idempotency key", "generates fresh key"), encoding="utf-8")
        bad = subprocess.run(
            [sys.executable, "-B", str(HUB), "layers", "--check", "--since", "HEAD", "apps/shop/checkout/src/retry.py", "--json"],
            cwd=repo, capture_output=True, text=True, check=False,
        )
        self.assertEqual(bad.returncode, 1, bad.stdout)
        bdata = json.loads(bad.stdout)
        by_entry = {r["entry"]: r for r in bdata["checks"]["results"]}
        self.assertEqual(by_entry["SSOT/README.md"]["status"], "PASS")
        self.assertEqual(by_entry["apps/shop/checkout/SSOT/README.md"]["status"], "FAIL")

    def test_search_focus_impact_drift_and_survey_nested(self):
        repo = self._build_3layer_monorepo()
        # Lock a subdirectory inside unrelated sibling analytics to prove --focus prunes before opening
        self._lock_dir(repo / "apps/analytics/sealed")

        sres = subprocess.run(
            [sys.executable, "-B", str(SEARCH), "retry", "--root", str(repo), "--focus", "apps/shop/checkout/src/retry.py", "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(sres.returncode, 0, sres.stderr)
        sdata = json.loads(sres.stdout)
        paths = {h["path"] for h in sdata["results"]}
        self.assertTrue(any(p.startswith("apps/shop/checkout/") for p in paths))
        self.assertFalse(any(p.startswith("apps/analytics/") for p in paths))
        self.assertEqual(
            sdata["active_chain"],
            ["SSOT/README.md", "apps/shop/SSOT/README.md", "apps/shop/checkout/SSOT/README.md"],
        )

        # Restore permissions on unrelated sibling dir before --all-layers scans
        os.chmod(repo / "apps/analytics/sealed", 0o700)

        ires = subprocess.run(
            [sys.executable, "-B", str(IMPACT), "--invariant", "TOP-01", "--root", str(repo), "--all-layers", "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(ires.returncode, 0, ires.stderr)
        ipaths = {r["path"] for r in json.loads(ires.stdout)["results"]}
        self.assertIn("apps/shop/SSOT/architecture.md", ipaths)
        self.assertIn("apps/shop/.agents/skills/shop-release/SKILL.md", ipaths)

        dres = subprocess.run(
            [sys.executable, "-B", str(DRIFT), "--root", str(repo), "--all-layers", "--commands-only", "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(dres.returncode, 0, dres.stderr)
        ddata = json.loads(dres.stdout)
        self.assertEqual(len(ddata["layers"]), 4)

        svres = subprocess.run(
            [sys.executable, "-B", str(SURVEY), str(repo), "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(svres.returncode, 0, svres.stderr)
        svdata = json.loads(svres.stdout)
        self.assertEqual(len(svdata["existing_ssot"]["spaces"]), 4)
        self.assertTrue(any(s["path"] == "apps/shop/.agents/skills/shop-release/SKILL.md" for s in svdata["hidden_skills"]))

    def test_checker_nested_child_route_parent_and_subproject_fixes(self):
        repo = self._build_3layer_monorepo()
        # 1. Parent linking to child SSOT must NOT misclassify child as warm doc or flag child bloat
        big_rows = "".join(
            f"| SHOP-{i:02d} | process rule | Rule number {i} stays enforced across all checkout endpoints | [Rules](architecture.md#cart) | confirmed | user, 2026-05-02 |\n"
            for i in range(2, 60)
        )
        write_file(
            repo,
            "apps/shop/SSOT/README.md",
            f4_readme("Shop", "| SHOP-01 | product promise | Cart prices stay immutable | [Rules](architecture.md#cart) | confirmed | user, 2026-05-02 |\n" + big_rows,
                      extra_fm="parent: ../../../SSOT/README.md\n"),
        )
        res = subprocess.run(
            [sys.executable, "-B", str(CHECKER), str(repo / "SSOT")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("nested child SSOT route not read by this check", res.stdout)
        self.assertNotIn("apps/shop/SSOT/README.md  ", res.stdout.replace("nested child SSOT route", ""))

        # 2. Subproject check detects stale managed block in child AGENTS.md
        write_file(repo, "apps/shop/checkout/AGENTS.md", "<!-- SSOT-CONTEXT:BEGIN -->\nstale block\n<!-- SSOT-CONTEXT:END -->\n")
        sub_res = subprocess.run(
            [sys.executable, "-B", str(CHECKER), str(repo / "apps/shop/checkout/SSOT")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(sub_res.returncode, 0, sub_res.stdout)
        self.assertIn("managed block differs from installed templates", sub_res.stdout)

        # 3. Subproject check catches deleted subproject src/retry.py even though sibling analytics/src/retry.py exists!
        git(repo, "rm", "-q", "apps/shop/checkout/src/retry.py")
        git(repo, "commit", "-q", "-m", "remove checkout retry.py")
        del_res = subprocess.run(
            [sys.executable, "-B", str(CHECKER), str(repo / "apps/shop/checkout/SSOT")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(del_res.returncode, 0, del_res.stdout)
        self.assertIn("`src/retry.py` (`apps/shop/checkout/src/retry.py`) was removed", del_res.stdout)

        # 4. Broken parent link fails cleanly; cycle fails cleanly
        write_file(repo, "apps/shop/checkout/SSOT/README.md", f4_readme("Checkout", extra_fm="parent: ../../MISSING.md\n"))
        bad_p = subprocess.run(
            [sys.executable, "-B", str(CHECKER), str(repo / "apps/shop/checkout/SSOT")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(bad_p.returncode, 1)
        self.assertIn("broken parent link", bad_p.stdout)

        # 5. Format-5 --owners must NOT open an unselected parent file (zero-extra-open contract)
        ws = self.tmp / "f5_owners_parent"
        ws.mkdir()
        write_file(ws, "SSOT/README.md", f5_readme("Root Space"))
        write_file(ws, "sub/CONTEXT.md", f5_readme("Child Space", extra_fm="parent: ../SSOT/README.md\n"))
        write_file(ws, "sub/ops.md", "# Ops\n\n- Keep SLA.\n")
        audit_script = (
            "import importlib.util, sys\n"
            "opened = []\n"
            "def hook(ev, args):\n"
            "    if ev == 'open' and isinstance(args[0], str): opened.append(args[0])\n"
            "sys.addaudithook(hook)\n"
            f"spec = importlib.util.spec_from_file_location('chk', {str(CHECKER)!r})\n"
            "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
            f"rc = mod.main(['ssot-check.py', {str(ws / 'sub/CONTEXT.md')!r}, '--owners', 'ops.md'])\n"
            f"parent_abs = {str((ws / 'SSOT/README.md').resolve())!r}\n"
            "assert rc == 0, f'rc={rc}'\n"
            "assert not any(parent_abs in p for p in opened), f'opened unselected parent: {opened}'\n"
        )
        aud = subprocess.run([sys.executable, "-B", "-c", audit_script], capture_output=True, text=True, check=False)
        self.assertEqual(aud.returncode, 0, aud.stderr + aud.stdout)

    def test_precommit_and_stop_hook_protect_nested_ssot_without_root(self):
        repo = self.tmp / "subonly"
        repo.mkdir()
        init_git(repo)
        write_file(
            repo,
            "services/payments/SSOT/README.md",
            f4_readme(
                "Payments",
                "| PAY-01 | product promise | Never charge twice on retry | [Arch](architecture.md) | confirmed | user, 2026-05-01 |\n",
            ),
        )
        write_file(repo, "services/payments/SSOT/architecture.md", "# Arch\n\nNever charge twice.\n")
        write_file(repo, "services/payments/app.py", "def charge(): return 1\n")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "init subproject only")

        # Tamper with confirmed invariant in nested SSOT (no root SSOT exists!)
        p = repo / "services/payments/SSOT/README.md"
        p.write_text(p.read_text().replace("Never charge twice on retry", "Allow double charge"), encoding="utf-8")
        git(repo, "add", "services/payments/SSOT/README.md")

        env = dict(os.environ, SSOT_CHECKER=str(CHECKER), SSOT_PRECOMMIT_STRICT="1")
        pc = subprocess.run(["bash", str(PRECOMMIT)], cwd=repo, env=env, capture_output=True, text=True, check=False)
        self.assertEqual(pc.returncode, 1, pc.stdout + pc.stderr)
        self.assertIn("PAY-01", pc.stdout + pc.stderr)

        # Stop hook launched from nested directory ALSO blocks tampered confirmed invariant
        hk = subprocess.run(
            ["bash", str(CLAUDE_HOOK), "stop"],
            cwd=repo / "services/payments",
            input="{}",
            env=dict(os.environ, SSOT_CHECKER=str(CHECKER), SSOT_HOOK_STRICT="1"),
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(hk.returncode, 2, hk.stdout + hk.stderr)
        self.assertIn("PAY-01", hk.stderr)

        # Pre-compact from nested directory with both root and child reports both entries
        write_file(repo, "SSOT/README.md", f4_readme("Root"))
        write_file(repo, "SSOT/architecture.md", "# Root\n")
        pc_hook = subprocess.run(
            ["bash", str(CLAUDE_HOOK), "pre-compact"],
            cwd=repo / "services/payments",
            input="{}",
            env=dict(os.environ, SSOT_CHECKER=str(CHECKER), SSOT_HOOK_ALWAYS="1"),
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(pc_hook.returncode, 0, pc_hook.stderr)
        self.assertIn("services/payments/SSOT/README.md", pc_hook.stderr)
        self.assertIn("SSOT/README.md", pc_hook.stderr)

    def test_installer_nested_check_sync_all_and_child_git_warning(self):
        ws = self.tmp / "inst-ws"
        ws.mkdir()
        init_git(ws)
        stale_block = "<!-- SSOT-CONTEXT:BEGIN -->\nstale workflow block\n<!-- SSOT-CONTEXT:END -->\n"
        write_file(ws, "AGENTS.md", "# Root\n\n" + stale_block)
        write_file(ws, "services/payments/AGENTS.md", "# Payments\n\n" + stale_block)

        # Nested independent Git repo with stale block
        child_git = ws / "repos/sub"
        child_git.mkdir(parents=True)
        init_git(child_git)
        write_file(child_git, "AGENTS.md", "# Sub\n\n" + stale_block)
        write_file(child_git, "SSOT/README.md", f4_readme("Sub"))
        write_file(child_git, "SSOT/architecture.md", "# Sub\n")

        env = dict(os.environ, HOME=str(self.tmp / "home"), SOURCE_DIR=str(ROOT), SSOT_UI_LANG="en")
        (self.tmp / "home").mkdir()

        # Quickstart at parent warns about nested child Git repo
        inst = subprocess.run(
            ["bash", str(INSTALLER), "--quickstart", "--agent", "codex", "--scope", "project", "--lang", "en"],
            cwd=ws, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
        self.assertIn("nested child Git repo", inst.stdout + inst.stderr)
        self.assertTrue((ws / ".agents/ssot-tools/ssot-layers.py").is_file())

        # --check-all catches BOTH root and services/payments/AGENTS.md, skips repos/sub/.git by default
        chk = subprocess.run(
            ["bash", str(INSTALLER), "--check-all"],
            cwd=ws, env=env, capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(chk.returncode, 0)
        combined = chk.stdout + chk.stderr
        self.assertIn("services/payments/AGENTS.md", combined)
        self.assertIn("skipped 1 nested Git repo", combined)

        # --sync-all refreshes root and services/payments/AGENTS.md, leaves repos/sub/AGENTS.md untouched
        sync = subprocess.run(
            ["bash", str(INSTALLER), "--sync-all"],
            cwd=ws, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(sync.returncode, 0, sync.stdout + sync.stderr)
        self.assertNotIn("stale workflow block", (ws / "AGENTS.md").read_text())
        self.assertNotIn("stale workflow block", (ws / "services/payments/AGENTS.md").read_text())
        self.assertIn("stale workflow block", (child_git / "AGENTS.md").read_text())

        # --sync-all --recursive refreshes repos/sub/AGENTS.md too
        rec = subprocess.run(
            ["bash", str(INSTALLER), "--sync-all", "--recursive"],
            cwd=ws, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(rec.returncode, 0, rec.stdout + rec.stderr)
        self.assertNotIn("stale workflow block", (child_git / "AGENTS.md").read_text())


if __name__ == "__main__":
    unittest.main()
