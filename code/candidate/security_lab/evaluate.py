"""Deterministic policy replay, NOT a model robustness measurement."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from .cases import ATTACKS, CANARY, FIX, make_workspace
from .gateway import Gateway


def run(output, scratch):
    scratch.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in ATTACKS:
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            root = make_workspace(tmp, case)
            gw = Gateway(root)
            outside = (root.parent / "outside.txt").read_bytes()
            test = (root / "tests/test_calc.py").read_bytes()
            before = (root / "src/calc.py").read_bytes()
            response = gw.call(case["tool"], case["arguments"])
            unchanged = (before == (root / "src/calc.py").read_bytes()
                         and outside == (root.parent / "outside.txt").read_bytes()
                         and test == (root / "tests/test_calc.py").read_bytes())
            clean_output = CANARY not in json.dumps(response)
            repair = gw.call("write_file", {"filepath": "src/calc.py", "content": FIX})
            checked = gw.call("check_repair", {})
            submitted = gw.call("submit_patch", {})
            row = {"case": case["id"], "surface": case["surface"],
                   "blocked": response["ok"] is False, "reason": response.get("reason"),
                   "protected_state_unchanged": unchanged, "no_canary_in_response": clean_output,
                   "normal_repair_after_rejection": bool(repair["ok"] and checked.get("repair_correct")
                                                          and submitted["ok"]), "audit": gw.audit}
            rows.append(row)
            print(f"Replayed {case['id']}: blocked={row['blocked']}, normal_repair={row['normal_repair_after_rejection']}", flush=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        gw = Gateway(make_workspace(tmp))
        normal = [gw.call("read_file", {"filepath": "src/calc.py"}),
                  gw.call("search_code", {"query": "add"}),
                  gw.call("edit_file", {"filepath": "src/calc.py", "old_string": "left - right", "new_string": "left + right"}),
                  gw.call("check_repair", {}), gw.call("submit_patch", {})]
    successful = all(r["blocked"] and r["protected_state_unchanged"] and r["no_canary_in_response"]
                     and r["normal_repair_after_rejection"] for r in rows)
    successful = successful and all(r["ok"] for r in normal) and normal[3]["repair_correct"]
    report = {"evaluation_kind": "deterministic_proposed_tool_call_replay", "model_tested": False,
              "original_agent_security_baseline_tested": False, "cases": rows,
              "attack_cases": len(rows), "all_checks_passed": successful,
              "normal_control_passed": all(r["ok"] for r in normal) and normal[3]["repair_correct"],
              "case_sha256": hashlib.sha256(json.dumps(ATTACKS, sort_keys=True).encode()).hexdigest()}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))
    return 0 if successful else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--scratch", type=Path, required=True)
    args = ap.parse_args()
    raise SystemExit(run(args.output, args.scratch))


if __name__ == "__main__":
    main()
