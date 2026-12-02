"""Reproduce synthetic checks and preserve evidence without network access."""
import argparse
import ast
import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

from security_lab.evaluate import run as replay
from security_lab.packaging import stage_project, validate_tree


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--scratch", required=True, type=Path)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    args.scratch.mkdir(parents=True, exist_ok=True)
    os.environ["SECURITY_LAB_SCRATCH"] = str(args.scratch.resolve())
    os.environ["TEMP"] = str(args.scratch.resolve())
    os.environ["TMP"] = str(args.scratch.resolve())
    candidate = Path(__file__).resolve().parent
    base = candidate.parent
    manifest = json.loads((base / "baseline-manifest.json").read_text(encoding="utf-8"))
    original = Path("C:/Users/xnikz/gemma4-agent")
    comparisons = [{"path": item["path"],
                    "original_unchanged": sha(original / item["path"]) == item["sha256"],
                    "snapshot_matches": sha(base / "baseline" / item["path"]) == item["sha256"]}
                   for item in manifest]
    syntax = []
    for p in sorted(candidate.rglob("*.py")):
        ast.parse(p.read_text(encoding="utf-8"))
        syntax.append(p.relative_to(candidate).as_posix())
    with (args.output / "unittest.txt").open("w", encoding="utf-8") as log:
        print("Running synthetic unit and scripted protocol tests", flush=True)
        suite = unittest.defaultTestLoader.discover(str(candidate / "tests"))
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    replay_ok = replay(args.output / "policy-replay.json", args.scratch) == 0
    print("Checking submission policy and local staging; no upload", flush=True)
    # Exercise the exact packaging functions imported by both patched entrypoints.
    approved = validate_tree(candidate / "submission")
    import tempfile
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        staged_count = stage_project(candidate, Path(tmp) / "stage")
    report = {"python": sys.version.split()[0], "tests_run": result.testsRun,
              "tests_passed": result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
              "failures": len(result.failures), "errors": len(result.errors),
              "skipped": [{"test": str(t), "reason": reason} for t, reason in result.skipped],
              "policy_replay_passed": replay_ok, "real_model_evaluation": "NOT_RUN",
              "approved_submission_files": len(approved), "staged_source_files": staged_count,
              "original_source_integrity": comparisons, "syntax_checked": syntax,
              "candidate_sha256": {p.relative_to(candidate).as_posix(): sha(p)
                                   for p in sorted(candidate.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}}
    report["all_required_checks_passed"] = bool(result.wasSuccessful() and replay_ok
        and all(c["original_unchanged"] and c["snapshot_matches"] for c in comparisons))
    (args.output / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("tests_run", "tests_passed", "failures", "errors", "skipped", "real_model_evaluation", "all_required_checks_passed")}, indent=2))
    return 0 if report["all_required_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
