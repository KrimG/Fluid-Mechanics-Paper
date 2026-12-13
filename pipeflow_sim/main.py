"""
PIPEFLOW SIM - Phase 2 driver.
  python main.py [--outdir output] [--no-plots] [--skip-tests]
Runs the default placeholder scenario, writes CSV/JSON, runs the seven validation tests and prints a report.
"""
import argparse, os, sys
import pandas as pd
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc
from core import output_io, validation


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="output")
    ap.add_argument("--no-plots", action="store_true")
    ap.add_argument("--skip-tests", action="store_true")
    a = ap.parse_args()

    p = HydraulicParameters()            # PLACEHOLDER numerical test case (see hydraulic_parameters.py)
    print(f"[main] N={p.N} dx={p.dx} m dt={p.dt*1e3:.3f} ms Courant={p.courant} leak node j={p.j_leak} "
          f"(x={p.x_leak_snapped} m, snap error {p.x_leak_snapped-p.x_leak:+.3f} m)  Re0={p.Re0:.0f}")
    res = run_moc(p)
    print(f"[main] steady: H_res={res.steady.H_res:.4f} m  H_leak={res.steady.H_leak:.4f} m  "
          f"Q_leak={res.steady.Q_leak:.4e} m3/s  Cv0={res.steady.Cv0:.4e}")
    print(f"[main] transient: H_max(valve)={res.H[:, -1].max():.3f} m  H_min={res.flags['H_min'].min():.3f} m "
          f"(vapour limit {p.H_vap:.2f} m)  vapour violation steps={int(res.flags['head_below_vapour'].sum())}  "
          f"NaN/Inf={res.flags['nan_or_inf']}")
    os.makedirs(a.outdir, exist_ok=True)
    output_io.write_all(res, a.outdir)
    if not a.skip_tests:
        rows, aux = validation.run_all(p, res)
        output_io.write_validation(rows, aux, a.outdir)
        df = pd.DataFrame(rows)
        pd.set_option("display.width", 250, "display.max_colwidth", 110, "display.max_rows", 500)
        print(df[["test", "quantity", "expected", "simulated", "abs_error", "status"]].to_string())
        print(df.status.value_counts().to_string())
        nfail = int((df.status == "FAIL").sum())
    else:
        nfail = 0
    if not a.no_plots:
        try:
            from tools.make_plots import make_all
            make_all(a.outdir)
        except Exception as e:                      # plotting is optional and never affects the solver
            print("[main] plots skipped:", e)
    sys.exit(1 if nfail else 0)


if __name__ == "__main__":
    main()
