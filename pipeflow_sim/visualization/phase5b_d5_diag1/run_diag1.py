#!/usr/bin/env python3
"""D5 diag1: controlled variations testing the nonlinear-orifice explanation of the Stage 0 delay bias.
Run from anywhere: python -B run_diag1.py [--outdir DIR]. Oracle study, simulation only."""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SIM = HERE.parents[1]
sys.path.insert(0, str(SIM))
sys.path.insert(0, str(HERE.parent / "phase5b_d5"))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from core.hydraulic_parameters import HydraulicParameters, G  # noqa: E402
from core.moc_solver import run_moc  # noqa: E402
from pipeflow_d5 import oracle_signature as O  # noqa: E402  (unchanged Stage 0 estimator)

CFG = HERE / "config" / "diag1_config.json"


def case(cfg, V0, d_leak):
    kw = dict(N=200, valve_closure_start=1.0, t_end=cfg["t_end_s"], V0=V0, d_leak=d_leak, x_leak=cfg["x_leak_m"])
    pl = HydraulicParameters(**kw)
    rl, rn = run_moc(pl), run_moc(pl.replace(leak_enabled=False))
    t, out = rl.t, []
    for name, x in cfg["sensors"].items():
        i = int(round(x / pl.dx))
        e = O.remove_pre_event_mean(t, rl.P[:, i] - rn.P[:, i], (0, 0.9))
        d = O.remove_pre_event_mean(t, rn.P[:, i], (0, 0.9))
        win = O.echo_window(x, pl.x_leak, pl.L, pl.a, 1.0, 0.05, 0.8)
        th = 2 * (x - pl.x_leak) / pl.a
        f = O.fit_echo(t, e, d, win, 0.0, 1.5, 0.001)
        # mechanism test at the TRUE delay: orifice law versus scaled copy, one free gain each
        m = (t >= win[0]) & (t < win[1])
        ds = np.interp(t[m] - th, t, d)
        P0 = pl.rho * G * rl.steady.H_leak
        rel = {}
        for key, T in (("orifice", np.sqrt(1 + ds / P0) - 1), ("scaled_copy", ds)):
            g = float(e[m] @ T) / float(T @ T)
            rel[key] = float(np.sqrt(np.mean((e[m] - g * T) ** 2)) / np.max(np.abs(e[m])))
        out.append(dict(V0=V0, d_leak=d_leak, sensor=name, step_over_steady=float(d[m].max() / P0),
                        delay_err_s=f["s"] - th, echo_peak_Pa=float(np.max(np.abs(e[m]))),
                        rel_rms_orifice=rel["orifice"], rel_rms_scaled_copy=rel["scaled_copy"]))
    return out


def run(outdir=None, figures=True):
    cfg = json.loads(CFG.read_text())
    out = Path(outdir) if outdir else HERE / "output"
    for s in ("reports", "tables", "png"):
        (out / s).mkdir(parents=True, exist_ok=True)
    b, c = cfg["base"], cfg["criteria"]
    step = [r for v in cfg["step_sweep_V0"] for r in case(cfg, v, b["d_leak"])]
    size = [r for d in cfg["size_sweep_d_leak"] for r in case(cfg, b["V0"], d)]
    series = {s: [r["delay_err_s"] for r in step if r["sensor"] == s] for s in cfg["sensors"]}
    h1 = all(all(abs(y) < abs(x) for x, y in zip(series[s], series[s][1:]))
             and abs(series[s][-1]) <= c["small_step_delay_tol_s"] for s in ("S3", "S4"))
    spread = {s: float(np.ptp([r["delay_err_s"] for r in size if r["sensor"] == s])) for s in cfg["sensors"]}
    h2 = max(spread.values()) <= c["H2_size_max_spread_s"]
    allr = step + size
    worst = max(r["rel_rms_orifice"] for r in allr)
    base = [r for r in step if r["V0"] == b["V0"]]
    improve = min(r["rel_rms_scaled_copy"] / r["rel_rms_orifice"] for r in base)
    h3 = worst <= c["H3_orifice_shape_max_rel_rms"] and improve >= c["H3_min_improvement_over_scaled_copy"]
    res = dict(H1_bias_vanishes_with_small_step=bool(h1), H2_bias_independent_of_leak_size=bool(h2),
               H3_orifice_law_explains_waveform=bool(h3), size_sweep_delay_spread_s=spread,
               worst_orifice_rel_rms=worst, min_improvement_at_base=improve,
               hypothesis_supported=bool(h1 and h2 and h3))
    (out / "reports" / "diag1_results.json").write_text(json.dumps(res, indent=2) + "\n")
    with open(out / "tables" / "diag1_cases.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, ["sweep"] + list(step[0]), lineterminator="\n")
        w.writeheader()
        for name, rows in (("step", step), ("size", size)):
            for r in rows:
                w.writerow({"sweep": name, **{k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in r.items()}})
    if figures:
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
        for s in cfg["sensors"]:
            ax[0].plot([r["step_over_steady"] for r in step if r["sensor"] == s], np.array(series[s]) * 1e3, "o-", label=s)
            ax[1].plot([r["d_leak"] * 1e3 for r in size if r["sensor"] == s],
                       [r["delay_err_s"] * 1e3 for r in size if r["sensor"] == s], "o-", label=s)
        ax[0].set(xlabel="pressure step / steady leak pressure", ylabel="scaled-copy delay error (ms)")
        ax[1].set(xlabel="leak diameter (mm)")
        ax[0].legend()
        for a in ax:
            a.axhline(-5, ls=":", c="k")
            a.grid(alpha=.3)
        fig.tight_layout()
        fig.savefig(out / "png" / "diag1_delay_bias.png", dpi=130)
        plt.close(fig)
    return res, step, size


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir")
    res, step, size = run(ap.parse_args().outdir)
    print(json.dumps(res, indent=2))
    for r in step + size:
        print(f"V0={r['V0']:<5} d={r['d_leak']*1e3:<5} {r['sensor']} dH/H={r['step_over_steady']:.3f} "
              f"err={r['delay_err_s']*1e3:+7.2f} ms orif={r['rel_rms_orifice']:.4f} copy={r['rel_rms_scaled_copy']:.4f}")
