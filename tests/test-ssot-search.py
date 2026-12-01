"""Regression and CLI latency tests for tools/ssot-search.py."""
import contextlib
import io
import json
import math
import os
from pathlib import Path
import runpy
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

CLI = Path(__file__).resolve().parents[1] / "tools/ssot-search.py"
SEARCH = runpy.run_path(str(CLI))


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "repo"
        self.root.mkdir()

    def put(self, path, text):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        return dest

    def cli(self, *args, code=0):
        p = subprocess.run([CLI, "--root", self.root, *args], capture_output=True,
                           text=True, timeout=10)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        return p

    def search(self, *args, code=0):
        return json.loads(self.cli("--json", *args, code=code).stdout)

    def test_tokenization(self):
        tokenize = lambda s: list(SEARCH["tokens"](s))
        self.assertEqual(tokenize("rateLimit rate_limit rate-limit"), ["rate", "limit"] * 3)
        for forms in ("policy policies", "retry retrying retries retried", "limit limited limiting limits",
                      "box boxes", "rotate rotation", "block blocked blocking"):
            self.assertEqual(len({tuple(tokenize(w)) for w in forms.split()}), 1, forms)
        self.assertEqual(tokenize("结算"), ["结", "算", "结算"])

    def test_exact_identifiers_and_cjk(self):
        self.put("owner.md", "# 支付\n结算冻结 CORRIDOR-EU-7 INV-01 FAULT-180\n")
        self.put("other.md", "# 结\n算术 CORRIDOR-EU-70 INV-010 FAULT-1800\n")
        for code in ("CORRIDOR-EU-7", "inv-01", "FAULT-180"):
            self.assertEqual([h["path"] for h in self.search(code)["results"]], ["owner.md"])
        self.assertEqual(self.search("如何解冻结算")["results"][0]["path"], "owner.md")

    def test_recursive_exclude_pattern_matches_zero_or_more_parents(self):
        for prefix in ("", "nested/area/"):
            self.put(prefix + "secret/a.md", "needle")
            self.put(prefix + "marker.md", "needle")
        hits = self.search("needle", "--exclude", "**/secret/**", "--exclude", "**/marker.md")
        self.assertEqual(hits["results"], [])

    def test_explicit_cold_tier(self):
        self.put("arbitrary.md", "---\nssot_tier: cold\n---\n# Superseded\nneedle")
        self.assertFalse(self.search("needle")["results"])
        self.assertTrue(self.search("needle", "--include-cold")["results"][0]["is_cold"])

    def test_excerpt_locates_cjk_inside_a_long_run(self):
        self.put("policy.md", "# 规则\n" + "甲" * 400 + "结算冻结" + "乙" * 400)
        hit, = self.search("结算", "--max-chars", "32")["results"]
        self.assertIn("结算", hit["excerpt"])
        self.assertLessEqual(len(hit["excerpt"]), 32)

    def test_unrelated_terms_no_match(self):
        self.put("owner.md", "# Rules\nA retry is permitted.")
        self.assertEqual(self.search("unicorn"), dict(results=[], errors=[], message="no matches in searched scope"))
        self.assertEqual(self.cli("unicorn").stdout.strip(), "no matches in searched scope")

    def test_expansion_weight_and_exact_precedence(self):
        self.put("exact.md", "# Storage\nCache entries locally.")
        self.put("alias.md", "# Storage\nMemoize entries locally.")
        exact, alias = self.search("cache")["results"]
        self.assertEqual([exact["path"], alias["path"]], ["exact.md", "alias.md"])
        self.assertAlmostEqual(alias["score"] / exact["score"], 0.35, places=4)
        for i in range(8):
            self.put(f"copy{i}.md", "Cache " + "details " * 80)
        self.put("alias.md", "# Memoization\nintro\nMemoize entries locally.")
        results = self.search("cache", "--top-k", "20")["results"]
        self.assertEqual(results[-1]["path"], "alias.md")
        self.assertTrue(all(hit["score"] > results[-1]["score"] for hit in results[:-1]))
        self.assertEqual(results[-1]["excerpt"], "Memoize entries locally.")
        plain = self.search("cache", "--no-expand", "--top-k", "20")["results"]
        self.assertEqual(plain, results[:-1])

    def test_table_rows_retain_owner_and_original_line(self):
        # An ordinary pipe table with no outer pipes, an escaped pipe and a
        # hidden block before it. Matching terms in sibling rows stay separate.
        owner = "[Storage guide](../design/storage.md#limits)"
        self.put("design/storage.md", "# Limits")
        self.put("design/other.md", "# Other")
        self.put("ops/routes.md", "# Controls\n<!--\nhidden\n-->\n"
                 "ID | Rule | Status | Owner\n:--- | --- | --- | ---:\n"
                 "STORE-1 | Deadline " + "detail " * 60 + r"\| scope | confirmed | " + owner + "\n"
                 "STORE-2 | Cipher rotation | confirmed | [Other](../design/other.md)\n"
                 "\nFollowing prose about retention.")
        result, = self.search("timeout", "--max-chars", "80")["results"]
        self.assertEqual((result["heading"], result["start_line"], result["end_line"]), ("# Controls", 7, 7))
        self.assertTrue(result["is_invariant_table"])
        self.assertIn("Deadline", result["excerpt"])
        self.assertIn(owner, result["excerpt"])
        self.assertLessEqual(len(result["excerpt"]), 80)
        self.assertEqual(result["related"], ["design/storage.md#limits"])
        other, = self.search("encrypt")["results"]
        self.assertEqual(other["start_line"], 8)
        self.assertEqual(other["related"], ["design/other.md"])
        self.assertEqual(self.search("retention")["results"][0]["related"], [])
        self.assertFalse(self.search("timeout", "--no-expand")["results"])

    def test_section_schema_ranges_excerpt(self):
        self.put("policy.md", "# Policy\nIntro\n## Backoff\n" + "neutral " * 100 +
                 "rate_limit is binding.\n### End\nelsewhere\n")
        hit, = self.search("rateLimit", "--max-chars", "44")["results"]
        self.assertEqual(set(hit), {"path", "start_line", "end_line", "heading", "score", "backlinks",
                                    "is_invariant_table", "is_cold", "related", "excerpt"})
        self.assertEqual((hit["heading"], hit["start_line"], hit["end_line"]), ("## Backoff", 3, 4))
        self.assertLessEqual(len(hit["excerpt"]), 44)
        self.assertIn("rate_limit", hit["excerpt"])
        self.assertIn("1. policy.md:3-4 [## Backoff]", self.cli("rateLimit").stdout)

    def test_title_and_active_row_weight(self):
        self.put("a.md", "# Generic\nneedle")
        self.put("b.md", "# Needle\ngeneric")
        hits = self.search("needle")["results"]
        self.assertAlmostEqual(hits[0]["score"] / hits[1]["score"], 2.5, places=4)
        for status in ("confirmed", "candidate", "retired"):
            self.put(f"{status}.md", f"# Register\n| INV-01 | process | ledger | owner | {status} | date |")
        hits = self.search("ledger")["results"]
        self.assertEqual(hits[0]["path"], "confirmed.md")
        self.assertTrue(hits[0]["is_invariant_table"])
        self.assertAlmostEqual(hits[0]["score"] / hits[1]["score"], 1.8, places=4)
        self.assertEqual(hits[1]["score"], hits[2]["score"])
        self.put("confirmed.md", self.root.joinpath("confirmed.md").read_text() + "\nOnly prose mentions foil")
        self.put("candidate.md", self.root.joinpath("candidate.md").read_text() + "\nOnly prose mentions foil")
        hits = self.search("foil")["results"]
        self.assertEqual(hits[0]["score"], hits[1]["score"])

    def test_cold_paths_and_tails(self):
        archive = ["decisions/a.md", "ssot/archive/b.md", "topic-history.md", "项目归档/a.md",
                   "invariants/retired.md", "变动归档.md"]
        for path in archive:
            self.put(path, "# Old\nwithdrawn")
        for i, label in enumerate(("## History (cold)", "## 历史记录（冷读）")):
            self.put(f"mixed{i}.md", f"# Current\nactive route\n{label}\nwithdrawn\n### Later\nwithdrawn")
        self.assertFalse(self.search("withdrawn")["results"])
        hits = self.search("withdrawn", "--include-cold", "--top-k", "20")["results"]
        self.assertEqual(len(hits), len(archive) + 4)
        self.assertTrue(all(h["is_cold"] for h in hits))
        self.assertIn("[COLD]", self.cli("withdrawn", "--include-cold").stdout)
        self.assertTrue(all(h["end_line"] == 2 for h in self.search("active")["results"]))

    def test_active_owner_beats_three_stale_copies(self):
        self.put("policy.md", "# Settlement\nFreeze until acknowledged.")
        for i in range(3):
            self.put(f"archive/{i}.md", "# Settlement freeze\n" + "settlement freeze old order\n" * 20)
        self.assertEqual([r["path"] for r in self.search("settlement freeze")["results"]], ["policy.md"])

    def test_neighbor_limit(self):
        for i in range(5):
            self.put(f"doc{i}.md", "# Retry\n[missing](missing.md) [private](restricted/r.md) "
                     "[a](a.md) [b](b.md) [a again](a.md) [c](c.md) [d](d.md)")
        for owner in ("a", "b", "c", "d", "restricted/r"):
            self.put(f"{owner}.md", "# Authority")
        results = self.search("retry")["results"]
        self.assertEqual([r["related"] for r in results], [["a.md", "b.md", "c.md"]] * 5)
        for flag in ("--with-neighbors", "--expand-links"):
            self.assertEqual(self.search("retry", flag)["results"], results)
        self.assertEqual(self.search("retry", "--no-neighbors")["results"],
                         [dict(hit, related=[]) for hit in results])

    def test_backlink_ablation_and_neighbors(self):
        for name in ("a", "z"):
            self.put(f"{name}/policy.md", "# Settlement\nSee [exception](../exception.md#hold)."
                     "\n## Other\n[unrelated](../other.md)")
        self.put("entry.md", "[route](z/policy.md) [same owner](z/policy.md#settlement)\n"
                 "`[example](a/policy.md)`")
        self.put("exception.md", "## Hold\nRequires review.")
        self.put("other.md", "# Other")
        enhanced = self.search("settlement", "--with-neighbors")["results"]
        plain = self.search("settlement", "--no-backlinks", "--expand-links")["results"]
        self.assertEqual(plain[0]["path"], "a/policy.md")
        self.assertEqual(enhanced[0]["path"], "z/policy.md")
        self.assertEqual(enhanced[0]["backlinks"], 1)
        self.assertAlmostEqual(enhanced[0]["score"] / plain[0]["score"], 1 + 0.15 * math.log(2), places=4)
        self.assertEqual(enhanced[0]["related"], ["exception.md#hold"])
        self.assertIn("related -> exception.md#hold", self.cli("settlement", "--expand-links").stdout)
        self.assertEqual(self.search("settlement", "--with-neighbors", "--paths", "z")["results"][0]["related"], [])

    def test_setext_owner_and_cold_boundary(self):
        self.put("policy.md", "Policy\n======\nprimary\n\nSettlement timing\n---\nneedle\n"
                 "\nHistory (cold)\n---\nobsolete")
        hit, = self.search("needle")["results"]
        self.assertEqual((hit["heading"], hit["start_line"], hit["end_line"]), ("## Settlement timing", 5, 8))
        self.assertFalse(self.search("obsolete")["results"])

    def test_code_and_comments_do_not_change_structure(self):
        self.put("owner.md", "# Working\n~~~\n## History (cold)\n~~~\n<!--\n## Hidden\n-->\nneedle\n")
        hit, = self.search("needle")["results"]
        self.assertEqual((hit["heading"], hit["end_line"]), ("# Working", 8))

    def test_exclusions_before_open_and_scope_before_enumeration(self):
        # Trace the actual os.open / scandir calls around the production entry point.
        self.put("public/ok.md", "# public\nvalid")
        blocked = ["restricted", ".git", "__pycache__", ".venv", "venv", "node_modules",
                   ".agents/skills", ".claude/skills", ".codex/skills", ".dsh/skills", "private", "private-other"]
        for path in blocked:
            self.put(path + "/secret.md", "private secret sentinel")
        real_open, real_scandir = os.open, os.scandir
        opened, enumerated = [], []

        def identity(info):
            return info.st_dev, info.st_ino

        names = {identity(path.stat()): str(path) for path in [self.root, *self.root.rglob("*")]}

        def fd_path(fd):
            return names.get(identity(os.fstat(fd)), "(outside fixture)")

        def track_open(path, flags, *args, **kwargs):
            fd = real_open(path, flags, *args, **kwargs)
            opened.append(fd_path(fd))
            return fd

        def track_scandir(fd):
            enumerated.append(fd_path(fd))
            return real_scandir(fd)

        for scope in ([], ["--paths", "public", "private/secret.md", "restricted/secret.md"]):
            opened.clear()
            enumerated.clear()
            with patch.object(os, "open", track_open), patch.object(os, "scandir", track_scandir):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = SEARCH["main"](["valid", "--root", str(self.root), "--json", "--include-cold",
                                           "--exclude", "private*", "--exclude", "restricted", *scope])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output.getvalue())["results"][0]["path"], "public/ok.md")
            self.assertIn(str(self.root / "public/ok.md"), opened)
            for denied in blocked:
                prefix = str(self.root / denied)
                self.assertFalse(any(p == prefix or p.startswith(prefix + "/") for p in opened + enumerated), denied)
            if scope:
                self.assertEqual(enumerated, [str(self.root / "public")])

    def test_confinement_and_partial_results(self):
        self.put("good.md", "needle")
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "secret.md").write_text("private")
        (self.root / "jump").symlink_to(outside)
        (self.root / "link.md").symlink_to(outside / "secret.md")
        os.mkfifo(self.root / "pipe.md")
        (self.root / "invalid.md").write_bytes(b"\xff")
        result = self.search("needle", code=3)
        self.assertEqual(result["results"][0]["path"], "good.md")
        self.assertEqual(len(result["errors"]), 4)
        self.assertFalse(self.search("private", "--paths", "jump/secret.md", code=3)["results"])
        self.cli("needle", "--paths", "jump/../good.md", code=2)
        self.cli("needle", "--paths", str(outside), code=2)
        self.cli("private", "--root", self.root / "jump", code=2)
        self.cli("needle", "--paths", "missing.md", code=3)
        self.cli("needle", "--max-chars", "0", code=2)

    def test_scope_overlap_and_read_only(self):
        self.put("a/b.md", "needle")
        files = set(self.root.rglob("*"))
        self.assertEqual(len(self.search("needle", "--paths", ".", "a", "a/b.md")["results"]), 1)
        self.assertEqual(files, set(self.root.rglob("*")))

    def test_opt_in_cache_and_invalidation(self):
        cache = self.root / "index.bin"
        args = ("needle", "--index-cache", cache.name)
        self.put("a.md", "# Alpha\nneedle")
        fresh = self.search(*args)
        self.assertEqual(fresh, self.search("needle"))
        identity = cache.stat()
        self.assertEqual(identity.st_mode & 0o777, 0o600)
        self.assertEqual(fresh, self.search(*args))
        self.assertEqual(identity.st_ino, cache.stat().st_ino)
        original_mtime = (self.root / "a.md").stat().st_mtime_ns
        self.put("a.md", "# Alpha\nsecret")
        os.utime(self.root / "a.md", ns=(original_mtime, original_mtime))
        self.assertFalse(self.search(*args)["results"])
        self.put("b.md", "# Beta\nneedle")
        self.assertTrue(self.search(*args)["results"])
        self.assertFalse(self.search(*args, "--paths", "a.md")["results"])
        cache.write_bytes(cache.read_bytes()[:-3])
        self.assertEqual(self.search(*args), self.search("needle"))
        self.put("ordinary.bin", "preserve")
        self.cli("needle", "--index-cache", "ordinary.bin", code=3)
        self.assertEqual((self.root / "ordinary.bin").read_text(), "preserve")
        (self.root / "symlink").symlink_to(cache)
        self.cli("needle", "--index-cache", "symlink", code=3)
        self.cli("needle", "--index-cache", "restricted/index", code=2)

    def test_latency_300_markdown_files(self):
        # Five real CLI processes, no derived index. File creation is outside the timer.
        for i in range(300):
            path = f"area{i % 10}/owner{i}.md"
            route = " See [settlement](../area0/owner180.md#recovery)." if i % 10 == 1 else ""
            self.put(path, f"# Policy {i}\nSettlement requires approval.{route}\n## Recovery\n"
                     f"Retry rateLimit if FAULT-{i} persists.\n")
        samples = []
        for _ in range(5):
            start = time.perf_counter()
            result = self.cli("FAULT-180")
            samples.append((time.perf_counter() - start) * 1000)
            self.assertIn("area0/owner180.md:3-4", result.stdout)
        print(f"300 files, fresh CLI, ms: median={statistics.median(samples):.1f}, "
              f"range={min(samples):.1f}–{max(samples):.1f}", file=sys.stderr)
        self.assertLess(max(samples), 1000)
        # Report startup separately from the same read/parse/rank/output path in-process.
        engine = []
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(5):
                start = time.perf_counter()
                self.assertEqual(SEARCH["main"](["FAULT-180", "--root", str(self.root)]), 0)
                engine.append((time.perf_counter() - start) * 1000)
        print(f"300 files, same interpreter, ms: median={statistics.median(engine):.1f}, "
              f"range={min(engine):.1f}–{max(engine):.1f}", file=sys.stderr)


if __name__ == "__main__":
    unittest.main()
