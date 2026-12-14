#!/usr/bin/env python3
"""Usage (from visualization/phase5b_d5): python run_d5.py   -- Stage 0 only."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeflow_d5.runner_d5 import run_d5  # noqa: E402

if __name__ == "__main__":
    r = run_d5()
    g = r["gate"]
    print("D5 Stage 0 | integrity checks failed:", r["report"]["n_fail"], "| GATE:", "PASS" if g["passed"] else "FAIL")
    for s, v in g["per_sensor"].items():
        print(f"  {s}: amp_rel_err={v['amp_rel_err']:+.4f} delay_err={v['delay_err_s']*1e3:+.3f} ms "
              f"amp_pass={v['amplitude_pass']} delay_pass={v['delay_pass']}")
    sys.exit(1 if r["report"]["n_fail"] else 0)
