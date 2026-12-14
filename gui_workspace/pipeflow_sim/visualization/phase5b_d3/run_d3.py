#!/usr/bin/env python3
"""Usage (from visualization/phase5b_d3): python run_d3.py"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_manifest_d3  # noqa: E402
from pipeflow_d3.runner_d3 import run_d3  # noqa: E402

if __name__ == "__main__":
    r = run_d3()
    make_manifest_d3.write_outputs()
    n = {k: sum(p["validity"] == k for p in r["pairs"]) for k in ("valid", "inconclusive", "rejected")}
    i = r["integrity"]
    print("D3 pairs:", n, "| baseline mismatches:", len(i["baseline_mismatches"]),
          "| outside D3 changed:", len(i["files_outside_d3_changed_during_run"]))
    sys.exit(1 if i["baseline_mismatches"] or i["files_outside_d3_changed_during_run"] else 0)
