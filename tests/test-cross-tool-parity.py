#!/usr/bin/env python3
"""Cross-tool semantic parity and standalone/installed packaging contract tests.

Locks the shared SSOT parsing rules (invariant IDs, front matter inline comments,
closed cold blocks, explicit warm overrides, GFM/CJK heading slugs, and checker
discovery) across `ssot-check.py` (standalone) and `tools/` (`_ssot_common.py`
consumers), plus isolated `install.sh` packaging and `--no-tools` checks.
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
CHECKER = REPO / "skills/ssot-doctor/assets/scripts/ssot-check.py"


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHK = load_mod("parity_ssot_check", CHECKER)
COMMON = load_mod("parity_ssot_common", TOOLS / "_ssot_common.py")
LAYERS = load_mod("parity_ssot_layers", TOOLS / "ssot-layers.py")
SHARD = load_mod("parity_ssot_shard", TOOLS / "ssot-shard.py")
MERGE = load_mod("parity_ssot_merge", TOOLS / "ssot-merge-driver.py")
SEARCH = load_mod("parity_ssot_search", TOOLS / "ssot-search.py")
SURVEY = load_mod("parity_ssot_survey", TOOLS / "ssot-survey.py")
IMPACT = load_mod("parity_ssot_impact", TOOLS / "ssot-impact.py")


class CrossToolParityTests(unittest.TestCase):
    def test_invariant_id_parity_across_all_tools(self):
        valid_ids = ["INV-01", "TOP-SEC-01", "PAY-V2-001", "A-1"]
        invalid_ids = ["foo-01", "inv-01", "INV", "123-01", "INV-01a"]

        for inv_id in valid_ids:
            with self.subTest(valid=inv_id):
                self.assertTrue(re.fullmatch(CHK.ID_PAT, inv_id))
                self.assertTrue(COMMON.ID_RE.fullmatch(inv_id))
                self.assertTrue(LAYERS.RULE_ID_RE.fullmatch(inv_id))
                self.assertTrue(SHARD.ID.fullmatch(inv_id))
                self.assertTrue(MERGE.ID_RE.fullmatch(inv_id))
                row = f"| {inv_id} | security | Must enforce boundary | [Auth](auth.md) | confirmed | owner, 2026-12-01 |"
                self.assertTrue(SEARCH.active_row(row))

        for bad_id in invalid_ids:
            with self.subTest(invalid=bad_id):
                self.assertFalse(re.fullmatch(CHK.ID_PAT, bad_id))
                self.assertFalse(COMMON.ID_RE.fullmatch(bad_id))
                self.assertFalse(LAYERS.RULE_ID_RE.fullmatch(bad_id))
                self.assertFalse(SHARD.ID.fullmatch(bad_id))
                self.assertFalse(MERGE.ID_RE.fullmatch(bad_id))

        # End-to-end: TOP-SEC-01 parses in shard and merges cleanly in merge-driver.
        doc = (
            "---\nssot_format: 4\nlanguage: en\n---\n# Demo\n\n## Invariants\n\n"
            "| ID | Kind | Rule | Explained in | Status | Source |\n"
            "|---|---|---|---|---|---|\n"
            "| TOP-SEC-01 | security | Require TLS | [Auth](auth.md) | confirmed | owner, 2026-12-01 |\n"
        )
        parsed = SHARD.parse(doc, "SSOT/README.md")
        self.assertEqual([r["id"] for r in parsed["rows"]], ["TOP-SEC-01"])

        ours = doc + "| TOP-SEC-02 | security | Pin keys | [Auth](auth.md) | confirmed | owner, 2026-12-02 |\n"
        theirs = doc + "| PAY-V2-01 | product | Idempotent charge | [Pay](pay.md) | confirmed | owner, 2026-12-03 |\n"
        clean, merged = MERGE.merge_ssot_markdown(doc, ours, theirs)
        self.assertTrue(clean)
        self.assertIn("TOP-SEC-02", merged)
        self.assertIn("PAY-V2-01", merged)

        # Lowercase foo-01 must NOT be accepted as a keyed invariant merge.
        bad_doc = doc.replace("TOP-SEC-01", "foo-01")
        bad_ours = bad_doc + "| foo-02 | security | A | [A](a.md) | confirmed | owner, 2026-12-02 |\n"
        bad_theirs = bad_doc + "| foo-03 | security | B | [B](b.md) | confirmed | owner, 2026-12-03 |\n"
        clean_bad, _ = MERGE.merge_ssot_markdown(bad_doc, bad_ours, bad_theirs)
        self.assertFalse(clean_bad)

    def test_front_matter_inline_comments_parity(self):
        sample = (
            "\ufeff---\n"
            "ssot_format: 5 # space format\n"
            "language: en # english\n"
            "ssot_tier: warm # keep active\n"
            "parent: ../CONTEXT.md # upstream\n"
            "---\n# Space\n"
        )
        expected = {
            "ssot_format": "5",
            "language": "en",
            "ssot_tier": "warm",
            "parent": "../CONTEXT.md",
        }
        self.assertEqual(CHK.front_matter(sample.lstrip("\ufeff")), expected)
        self.assertEqual(COMMON.front_matter(sample), expected)
        self.assertEqual(LAYERS.front_matter(sample), expected)
        for key, val in expected.items():
            self.assertEqual(SURVEY.meta(sample, key), val)

        # Verify both survey and ssot-check.py handle BOM + inline comments on disk.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            on_disk = (
                "\ufeff---\n"
                "ssot_format: 5 # space format\n"
                "language: en # english\n"
                "ssot_tier: warm # keep active\n"
                "---\n# Space\n\nFormat 5 requires SSOT-CONTEXT 5.0+ writers.\n\n## Invariants\n"
            )
            (root / "CONTEXT.md").write_text(on_disk, encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-B", str(TOOLS / "ssot-survey.py"), str(root), "--json"],
                capture_output=True, text=True, check=True,
            )
            report = json.loads(run.stdout)
            spaces = {sp["entry"]: sp["ssot_format"] for sp in report["existing_ssot"]["spaces"]}
            self.assertEqual(spaces.get("CONTEXT.md"), "5")
            chk_run = subprocess.run(
                [sys.executable, "-B", str(CHECKER), str(root / "CONTEXT.md"), "--json"],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(json.loads(chk_run.stdout)["errors"], 0)

    def test_closed_cold_block_resumes_active_content_in_check_search_and_impact(self):
        for closer in ("<!-- /ssot:cold -->", "<!-- ssot:cold:end -->"):
            with self.subTest(closer=closer):
                doc = (
                    "# Policy\n\n"
                    "<!-- ssot:cold -->\n"
                    "Superseded note referencing [old](old.md) and INV-99.\n"
                    f"{closer}\n\n"
                    "## Current\n"
                    "Active rule referencing [live](live.md) and TOP-SEC-01.\n"
                )
                vis, opens, closes = CHK.scan_document_lines(doc)
                hs = list(CHK.headings(doc))
                c_start, active_spans, _ = CHK.find_cold_boundary(vis, hs, opens, closes)
                current_line = next(n for n, _, r in hs if r == "Current")
                self.assertFalse(CHK.in_cold(current_line, c_start, active_spans))

                secs = list(SEARCH.sections("SSOT/policy.md", doc.encode("utf-8"), include_cold=False))
                headings = [s.heading for s in secs]
                self.assertIn("## Current", headings)
                joined = "\n".join(s.text for s in secs)
                self.assertIn("TOP-SEC-01", joined)
                self.assertNotIn("INV-99", joined)

                warm, edges = IMPACT.markdown_doc("SSOT/policy.md", doc)
                warm_text = "\n".join(ln for _, ln, _ in warm)
                targets = [t for _, t in edges]
                self.assertIn("TOP-SEC-01", warm_text)
                self.assertNotIn("INV-99", warm_text)
                self.assertIn("SSOT/live.md", targets)
                self.assertNotIn("SSOT/old.md", targets)

        # A stray close marker must NOT reopen a ## History (cold) tail, and nested opens require matching closes.
        heading_tail = (
            "# Policy\n\n## History (cold)\nOld [stale](stale.md) INV-88.\n"
            "<!-- /ssot:cold -->\nStill cold [stale2](stale2.md) INV-89.\n"
        )
        tail_secs = list(SEARCH.sections("SSOT/policy.md", heading_tail.encode("utf-8"), include_cold=False))
        self.assertNotIn("INV-89", "\n".join(s.text for s in tail_secs))
        tail_warm, tail_edges = IMPACT.markdown_doc("SSOT/policy.md", heading_tail)
        self.assertNotIn("INV-89", "\n".join(ln for _, ln, _ in tail_warm))
        self.assertNotIn("SSOT/stale2.md", [t for _, t in tail_edges])

        nested = (
            "# Policy\n<!-- ssot:cold -->\nOuter INV-91\n<!-- ssot:cold -->\nInner INV-92\n"
            "<!-- /ssot:cold -->\nStill outer INV-93\n<!-- /ssot:cold -->\n## Active\nLive TOP-SEC-09\n"
        )
        nested_text = "\n".join(s.text for s in SEARCH.sections("SSOT/policy.md", nested.encode("utf-8"), include_cold=False))
        self.assertIn("TOP-SEC-09", nested_text)
        for hidden in ("INV-91", "INV-92", "INV-93"):
            self.assertNotIn(hidden, nested_text)
        nested_warm, _ = IMPACT.markdown_doc("SSOT/policy.md", nested)
        nested_imp = "\n".join(ln for _, ln, _ in nested_warm)
        self.assertIn("TOP-SEC-09", nested_imp)
        for hidden in ("INV-91", "INV-92", "INV-93"):
            self.assertNotIn(hidden, nested_imp)

        # Setext H2 cold headings must be treated as cold across check, search, and impact.
        setext = "# Policy\nActive [live](live.md) TOP-SEC-01.\n\nHistory (cold)\n---\nStale [old](old.md) INV-99.\n"
        setext_secs = list(SEARCH.sections("SSOT/policy.md", setext.encode("utf-8"), include_cold=False))
        self.assertNotIn("INV-99", "\n".join(s.text for s in setext_secs))
        setext_warm, setext_edges = IMPACT.markdown_doc("SSOT/policy.md", setext)
        self.assertIn("TOP-SEC-01", "\n".join(ln for _, ln, _ in setext_warm))
        self.assertNotIn("INV-99", "\n".join(ln for _, ln, _ in setext_warm))
        self.assertIn("SSOT/live.md", [t for _, t in setext_edges])
        self.assertNotIn("SSOT/old.md", [t for _, t in setext_edges])

    def test_explicit_warm_tier_overrides_cold_filename_heuristics(self):
        warm_doc = "---\nssot_tier: warm\n---\n# Active Override\nLive rule [owner](owner.md) TOP-SEC-01.\n"
        self.assertFalse(CHK.declared_cold_shard("SSOT/invariants/retired.md", warm_doc))
        self.assertFalse(COMMON.is_cold_shard("retired", "warm"))

        secs = list(SEARCH.sections("SSOT/invariants/retired.md", warm_doc.encode("utf-8"), include_cold=False))
        self.assertTrue(any("TOP-SEC-01" in s.text and not s.is_cold for s in secs))

        warm, edges = IMPACT.markdown_doc("SSOT/archive/current.md", warm_doc)
        self.assertTrue(any("TOP-SEC-01" in ln for _, ln, _ in warm))
        self.assertIn("SSOT/archive/owner.md", [t for _, t in edges])

        # Verify layers counts active invariants inside a retired.md shard marked ssot_tier: warm.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            (root / "SSOT/invariants").mkdir(parents=True)
            (root / "SSOT/README.md").write_text(
                "---\nssot_format: 4\nlanguage: en\n---\n# App\n\n## Invariants\n\n"
                "- [Warm shard](invariants/retired.md)\n",
                encoding="utf-8",
            )
            (root / "SSOT/invariants/retired.md").write_text(
                "---\nssot_register: shard\nssot_tier: warm\n---\n# Shards\n\n## Invariants\n\n"
                "| ID | Kind | Rule | Explained in | Status | Source |\n"
                "|---|---|---|---|---|---|\n"
                "| TOP-SEC-01 | security | Keep warm | [README](../README.md) | confirmed | owner, 2026-12-01 |\n",
                encoding="utf-8",
            )
            run = subprocess.run(
                [sys.executable, "-B", str(TOOLS / "ssot-layers.py"), "--root", str(root), "--json"],
                capture_output=True, text=True, check=True,
            )
            data = json.loads(run.stdout)
            entry_info = data["spaces"]["SSOT/README.md"]
            self.assertIn("TOP-SEC-01", entry_info["active_invariants"])

            # End-to-end default CLI search must discover ssot_tier: warm in invariants/retired.md
            # while still skipping non-warm cold filenames and cold directories.
            (root / "SSOT/topic-history.md").write_text("# Old\nHidden coldhistorytoken.\n", encoding="utf-8")
            srun = subprocess.run(
                [sys.executable, "-B", str(TOOLS / "ssot-search.py"), "--root", str(root), "TOP-SEC-01", "--json"],
                capture_output=True, text=True, check=True,
            )
            hits = json.loads(srun.stdout)["results"]
            self.assertTrue(any(h["path"] == "SSOT/invariants/retired.md" and not h["is_cold"] for h in hits))
            cold_run = subprocess.run(
                [sys.executable, "-B", str(TOOLS / "ssot-search.py"), "--root", str(root), "coldhistorytoken", "--json"],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(json.loads(cold_run.stdout)["results"], [])

    def test_gfm_cjk_slug_and_duplicate_anchor_preview_parity(self):
        samples = [
            "A  B",
            "A & B",
            "中文 规则",
            "[Retry](a.md) & `code`",
            "[Nested](foo(and(bar)))",
            "**Bold** and _italic_ 2.0",
        ]
        for raw in samples:
            with self.subTest(heading=raw):
                chk_slug = CHK.slug(CHK.heading_text(raw))
                self.assertEqual(COMMON.gfm_slug(f"## {raw}"), chk_slug)
                self.assertEqual(SEARCH.heading_slug(f"## {raw}"), chk_slug)

        # Duplicate headings get -1 suffix while multi-row tables under one heading do NOT.
        doc = (
            "# Doc\n\n"
            "## Rules\nFirst rules block.\n\n"
            "## Invariants\n\n"
            "| ID | Kind | Rule | Explained in | Status | Source |\n"
            "|---|---|---|---|---|---|\n"
            "| TOP-SEC-01 | sec | One | [A](a.md) | confirmed | u |\n"
            "| TOP-SEC-02 | sec | Two | [A](a.md) | confirmed | u |\n\n"
            "## Rules\nSecond rules block.\n"
        )
        secs = list(SEARCH.sections("SSOT/doc.md", doc.encode("utf-8"), include_cold=False))
        _, by_anchor = SEARCH.build_previews(secs)
        self.assertIn(("SSOT/doc.md", "rules"), by_anchor)
        self.assertIn(("SSOT/doc.md", "rules-1"), by_anchor)
        self.assertIn("First rules block", by_anchor[("SSOT/doc.md", "rules")])
        self.assertIn("Second rules block", by_anchor[("SSOT/doc.md", "rules-1")])
        self.assertIn(("SSOT/doc.md", "invariants"), by_anchor)
        self.assertNotIn(("SSOT/doc.md", "invariants-1"), by_anchor)

    def test_standalone_checker_and_installed_toolkit_packaging(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            # 1. Standalone checker works with zero tools/ directory (--no-tools contract).
            solo = root / "solo_checker"
            solo.mkdir()
            solo_chk = solo / "ssot-check.py"
            shutil.copy2(CHECKER, solo_chk)
            proj = root / "proj"
            (proj / "SSOT").mkdir(parents=True)
            (proj / "SSOT/README.md").write_text(
                "---\nssot_format: 4\nlanguage: en\n---\n# Demo\n\n## Task routes\n"
                "- **Auth** -> [Auth](auth.md)\n\n## Invariants\n\n"
                "| ID | Kind | Rule | Explained in | Status | Source |\n"
                "|---|---|---|---|---|---|\n"
                "| TOP-SEC-01 | security | Require TLS | [Auth](auth.md) | confirmed | owner, 2026-12-01 |\n",
                encoding="utf-8",
            )
            (proj / "SSOT/auth.md").write_text("# Auth\nRequire TLS on every endpoint.\n", encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-B", str(solo_chk), str(proj / "SSOT"), "--json"],
                cwd=proj, capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(json.loads(run.stdout)["errors"], 0)

            # 2. Default quickstart ships the self-contained 4-file core toolkit (zero ssot-backlinks.py dep).
            env = dict(os.environ, SOURCE_DIR=str(REPO))
            inst = subprocess.run(
                ["bash", str(REPO / "install.sh"), "--quickstart", "--agent", "codex", "--scope", "project", "--lang", "en"],
                cwd=proj, env=env, capture_output=True, text=True,
            )
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
            tools_dir = proj / ".agents/ssot-tools"
            self.assertTrue((tools_dir / "_ssot_common.py").is_file())
            self.assertFalse((tools_dir / "ssot-backlinks.py").exists())
            hub = tools_dir / "ssot"
            for subcmd in (
                ["check", "SSOT", "--json"],
                ["layers", "--json"],
                ["search", "TLS", "--json"],
            ):
                r = subprocess.run([sys.executable, "-B", str(hub), *subcmd], cwd=proj, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{subcmd}: {r.stdout}\n{r.stderr}")
            # --with-extra-tools adds optional tools (survey, impact, etc.) without bytecode writes.
            inst_extra = subprocess.run(
                ["bash", str(REPO / "install.sh"), "--quickstart", "--with-extra-tools", "--agent", "codex", "--scope", "project", "--lang", "en"],
                cwd=proj, env=env, capture_output=True, text=True,
            )
            self.assertEqual(inst_extra.returncode, 0, inst_extra.stdout + inst_extra.stderr)
            for subcmd in (
                ["survey", ".", "--json"],
                ["impact", "--invariant", "TOP-SEC-01", "--json"],
            ):
                r = subprocess.run([sys.executable, "-B", str(hub), *subcmd], cwd=proj, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{subcmd}: {r.stdout}\n{r.stderr}")
            self.assertFalse((tools_dir / "__pycache__").exists())

            # 3. SSOT_SKILLS_DIR fallback resolves checker when sibling skills/ is absent.
            isolated_tools = root / "isolated/ssot-tools"
            shutil.copytree(tools_dir, isolated_tools)
            with tempfile.TemporaryDirectory() as _:
                old = os.environ.get("SSOT_SKILLS_DIR")
                try:
                    os.environ["SSOT_SKILLS_DIR"] = str(proj / ".agents/skills")
                    found = COMMON.find_checker(isolated_tools)
                    self.assertIsNotNone(found)
                    self.assertTrue(found.is_file())
                finally:
                    if old is None:
                        os.environ.pop("SSOT_SKILLS_DIR", None)
                    else:
                        os.environ["SSOT_SKILLS_DIR"] = old


if __name__ == "__main__":
    unittest.main()
