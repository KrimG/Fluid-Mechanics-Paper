#!/usr/bin/env python3
"""Phase 5B diagnostics entry point.  Usage: python run_diagnostics.py d1|d2 [--causal] [--skip-plots]"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_manifest  # noqa: E402
from pipeflow_diagnostics import runner  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module", choices=["d1", "d2"])
    ap.add_argument("--causal", action="store_true", help="use causal filtering instead of the zero-phase default")
    ap.add_argument("--skip-plots", action="store_true")
    a = ap.parse_args()
    if a.module == "d2":
        from pipeflow_diagnostics import runner_d2
        r = runner_d2.run_d2(skip_plots=a.skip_plots)
        make_manifest.write_outputs()
        bad = [c for c in r["checks"] if not c["passed"]]
        print(f"D2 done in {r['runtime_s']:.2f} s | checks failed: {len(bad)} | gnuplot: {r['gnuplot']['status']}")
        return 1 if bad else 0
    r = runner.run_d1(mode="causal" if a.causal else None, skip_plots=a.skip_plots)
    make_manifest.write_outputs()
    bad = [c for c in r["checks"] + r["synthetic_validation"] if not c["passed"]]
    print(f"D1 done in {r['runtime_s']:.2f} s | checks failed: {len(bad)} | gnuplot: {r['gnuplot']['status']}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
