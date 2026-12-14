#!/usr/bin/env python3
"""Full regression: all unit-test suites plus the Phase 1-4 drivers (outputs go to a temporary folder).
python -B run_regression.py   -> prints a summary and writes REGRESSION_SUMMARY.txt next to this file."""
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
import numpy
import pandas
import scipy

HERE = Path(__file__).resolve().parent
SIM = HERE.parents[1]
SUITES = ["phase5b", "phase5b_d3", "phase5b_d4", "phase5b_d5", "phase5b_d5_diag1", "phase5b_d5_corr1"]


def main():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    lines = [f"python {platform.python_version()} | numpy {numpy.__version__} | scipy {scipy.__version__} | "
             f"pandas {pandas.__version__} | matplotlib {matplotlib.__version__} | {platform.system()} | "
             f"gnuplot {'found' if shutil.which('gnuplot') else 'NOT installed (.gp scripts not executed)'}"]
    failed = False
    for s in SUITES:
        r = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                           cwd=HERE.parent / s, env=env, capture_output=True, text=True)
        ran = re.search(r"Ran (\d+) tests?", r.stderr)
        lines.append(f"unit  {s:<18} {ran.group(1) if ran else '?':>3} tests  {'OK' if r.returncode == 0 else 'FAIL'}")
        if r.returncode:
            failed = True
            print(r.stderr[-4000:])
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("main.py", "run_sensors.py", "run_phase4.py"):
            r = subprocess.run([sys.executable, "-B", name, "--outdir", str(Path(tmp) / name[:-3])],
                               cwd=SIM, env=env, capture_output=True, text=True)
            lines.append(f"driver {name:<17} exit {r.returncode}")
            if r.returncode:
                failed = True
                print((r.stdout + r.stderr)[-3000:])
    text = "\n".join(lines) + "\n"
    (HERE / "REGRESSION_SUMMARY.txt").write_text(text)
    print(text)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
