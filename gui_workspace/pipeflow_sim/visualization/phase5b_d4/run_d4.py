#!/usr/bin/env python3
"""Usage (from visualization/phase5b_d4): python run_d4.py [--skip-plots]"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_manifest_d4  # noqa: E402
from pipeflow_d4.runner_d4 import run_d4  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-plots", action="store_true")
    a = ap.parse_args()
    r = run_d4(skip_plots=a.skip_plots)
    make_manifest_d4.write_outputs()
    s, rep = r["summary"], r["report"]
    print("D4 pairs:", s["counts"], "| checks failed:", rep["n_fail"], "| gnuplot:", s["gnuplot"]["status"])
    sys.exit(1 if rep["n_fail"] else 0)
