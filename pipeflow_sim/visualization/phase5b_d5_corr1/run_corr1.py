#!/usr/bin/env python3
"""D5 corr1 runner. python -B run_corr1.py [--outdir DIR] [--no-figures]. Simulation only, deterministic."""
import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeflow_d5corr import runner  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir")
    ap.add_argument("--no-figures", action="store_true")
    a = ap.parse_args()
    res, samples = runner.evaluate()
    runner.write_outputs(res, samples, a.outdir, not a.no_figures)
    print(json.dumps({k: res[k] for k in ("verdict", "primary_pooled", "primary_per_position", "secondary", "mismatch")}, indent=1))
    for r in res["oracle_window"]:
        print(f"A x={r['x_leak_m']:.0f} {r['sensor']} delay_err={r['delay_err_s']*1e3:+.2f}ms amp={r['amp_rel_err']:+.3f} {r['passed']}")
    for r in res["noise_free"]:
        print(f"B x={r['x_leak_m']:.0f} hat={r['x_hat_m']:.0f} d={r['d_leak_est_m']*1e3:.2f}mm " +
              " ".join(f"{s}:{(v['delay_est_s']-v['delay_theory_s'])*1e3:+.0f}ms" for s, v in r["per_sensor"].items()))
