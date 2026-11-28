"""Writer/reader cost-payback accounting and zero-model fixture/scorer calibration.

Implements the two METHOD.md 5.24 evaluation mechanics:
1. Disclosed sensitivity-weighted writer vs. reader cost deltas and reader payback
   breakeven counts (never zero-filling unknown usage).
2. Zero-model pre-launch calibration of installed fixtures from their actual launch
   root plus positive/paraphrase/negative scorer calibration.
"""
import math
from pathlib import Path
import re
import subprocess
import sys

CORE_SKILLS = ("ssot-preflight", "ssot-bootstrap", "ssot-closeout", "ssot-doctor")
REQUIRED_TOKEN_KEYS = ("input_tokens", "cached_input_tokens", "uncached_input_tokens", "output_tokens")
DEFAULT_PROFILES = (
    ("eff01", 0.1, 4.0),
    ("eff10", 1.0, 4.0),
)
BLOCK_RE = re.compile(r"<!-- SSOT-CONTEXT:BEGIN -->(.*?)<!-- SSOT-CONTEXT:END -->", re.S)


def _valid_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def weighted_cost(costs, *, cache_weight=0.1, output_weight=4.0):
    """Compute uncached + cache_weight*cached + output_weight*output; None if any required input is unknown."""
    if not isinstance(costs, dict):
        return None
    if not all(_valid_number(costs.get(k)) for k in REQUIRED_TOKEN_KEYS):
        return None
    return round(
        costs["uncached_input_tokens"]
        + cache_weight * costs["cached_input_tokens"]
        + output_weight * costs["output_tokens"],
        3,
    )


def metric_payback(base_writer, cand_writer, base_reader=None, cand_reader=None):
    """Return writer delta, reader saving, and reader count needed to recover extra writer spend."""
    if not (_valid_number(base_writer) and _valid_number(cand_writer)):
        return {
            "baseline_writer": base_writer if _valid_number(base_writer) else None,
            "candidate_writer": cand_writer if _valid_number(cand_writer) else None,
            "writer_delta": None,
            "baseline_reader": base_reader if _valid_number(base_reader) else None,
            "candidate_reader": cand_reader if _valid_number(cand_reader) else None,
            "reader_delta": None,
            "reader_saving": None,
            "payback_reads": None,
            "payback_status": "unknown_writer_cost",
        }
    writer_delta = round(cand_writer - base_writer, 3)
    has_reader = _valid_number(base_reader) and _valid_number(cand_reader)
    if not has_reader:
        return {
            "baseline_writer": base_writer,
            "candidate_writer": cand_writer,
            "writer_delta": writer_delta,
            "baseline_reader": None,
            "candidate_reader": None,
            "reader_delta": None,
            "reader_saving": None,
            "payback_reads": None,
            "payback_status": "unknown_reader_unmeasured",
        }
    reader_delta = round(cand_reader - base_reader, 3)
    reader_saving = round(base_reader - cand_reader, 3)
    if writer_delta <= 0:
        if reader_saving >= 0:
            payback_reads, status = 0, "immediate"
        else:
            payback_reads, status = None, "reader_regressed"
    elif reader_saving <= 0:
        payback_reads, status = None, "never_recovers"
    else:
        payback_reads, status = math.ceil(writer_delta / reader_saving), "recoverable"
    return {
        "baseline_writer": base_writer,
        "candidate_writer": cand_writer,
        "writer_delta": writer_delta,
        "baseline_reader": base_reader,
        "candidate_reader": cand_reader,
        "reader_delta": reader_delta,
        "reader_saving": reader_saving,
        "payback_reads": payback_reads,
        "payback_status": status,
    }


def writer_reader_economics(
    baseline_writer,
    candidate_writer,
    baseline_reader=None,
    candidate_reader=None,
    *,
    profiles=DEFAULT_PROFILES,
    prefix_cache_exposure="isolated_per_attempt_home",
):
    """Compute disclosed sensitivity-weighted and raw writer/reader deltas and payback counts."""
    results = {"prefix_cache_exposure": prefix_cache_exposure, "profiles": {}}
    for name, cache_w, out_w in profiles:
        bw = weighted_cost(baseline_writer, cache_weight=cache_w, output_weight=out_w)
        cw = weighted_cost(candidate_writer, cache_weight=cache_w, output_weight=out_w)
        br = weighted_cost(baseline_reader, cache_weight=cache_w, output_weight=out_w) if baseline_reader is not None else None
        cr = weighted_cost(candidate_reader, cache_weight=cache_w, output_weight=out_w) if candidate_reader is not None else None
        results["profiles"][name] = {
            "weights": {"uncached_input": 1.0, "cached_input": cache_w, "output": out_w},
            **metric_payback(bw, cw, br, cr),
        }
    for raw_key in ("input_tokens", "uncached_input_tokens"):
        bw = baseline_writer.get(raw_key) if isinstance(baseline_writer, dict) else None
        cw = candidate_writer.get(raw_key) if isinstance(candidate_writer, dict) else None
        br = baseline_reader.get(raw_key) if isinstance(baseline_reader, dict) else None
        cr = candidate_reader.get(raw_key) if isinstance(candidate_reader, dict) else None
        results["profiles"][raw_key] = metric_payback(bw, cw, br, cr)
    return results


def calibrate_installed_fixture(
    repo,
    *,
    entry_rel,
    expected_format,
    instruction_file="AGENTS.md",
    skills_rel=".agents/skills",
    expected_skills=CORE_SKILLS,
    checker_path=None,
    expected_checker_exit=0,
    checker_args=(),
    expect_wired=True,
):
    """Zero-model pre-launch calibration of an installed fixture from its actual launch root."""
    root = Path(repo).resolve()
    checks = {}

    instr = root / instruction_file
    instr_text = instr.read_text(encoding="utf-8") if instr.is_file() else ""
    block_match = BLOCK_RE.search(instr_text)
    if expect_wired:
        checks["managed_block_present"] = block_match is not None
        block = block_match.group(1) if block_match else ""
        if expected_format == 5:
            checks["format5_entry_resolved"] = ("ENTRY" not in block) and (entry_rel in block)
        else:
            checks["format4_entry_wired"] = "SSOT/README.md" in block
    else:
        checks["managed_block_absent"] = block_match is None

    entry_path = root / entry_rel
    entry_text = entry_path.read_text(encoding="utf-8") if entry_path.is_file() else ""
    checks["entry_exists"] = entry_path.is_file()
    checks["entry_format_matches"] = bool(
        re.search(rf"^ssot_format:\s*['\"]?{re.escape(str(expected_format))}['\"]?\s*$", entry_text, re.M)
    )

    skills_dir = root / skills_rel
    if expect_wired:
        present = sorted(p.parent.name for p in skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
        checks["installed_skills_present"] = all(sk in present for sk in expected_skills)
    else:
        present = sorted(p.parent.name for p in skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
        checks["installed_skills_absent"] = not present

    checker_exit = None
    checker_output = None
    if checker_path is not None:
        target = entry_rel if expected_format == 5 else str(Path(entry_rel).parent)
        cmd = [sys.executable, "-B", str(Path(checker_path).resolve()), target, *checker_args]
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
        checker_exit = proc.returncode
        checker_output = (proc.stdout + proc.stderr).strip()
        checks["checker_exit_matches"] = checker_exit == expected_checker_exit

    return {
        "passed": all(checks.values()),
        "repo": str(root),
        "entry": entry_rel,
        "expected_format": expected_format,
        "installed_skills": present,
        "checker_exit": checker_exit,
        "checker_output": checker_output,
        "checks": checks,
    }


def calibrate_scorer(scorer_fn, *, valid_samples, paraphrase_samples, negative_mutants):
    """Calibrate a scorer: known-valid and legitimate paraphrases must pass; negative mutants must fail."""
    details = {"valid": [], "paraphrase": [], "negative": []}
    ok = True
    for name, sample in valid_samples:
        passed = bool(scorer_fn(sample))
        details["valid"].append({"name": name, "passed": passed})
        ok = ok and passed
    for name, sample in paraphrase_samples:
        passed = bool(scorer_fn(sample))
        details["paraphrase"].append({"name": name, "passed": passed})
        ok = ok and passed
    for name, sample in negative_mutants:
        passed = bool(scorer_fn(sample))
        rejected = not passed
        details["negative"].append({"name": name, "rejected": rejected})
        ok = ok and rejected
    return {"passed": ok, "details": details}
