"""
tools/make_plots.py - 2D diagnostic plots from the CSV files ONLY (the solver never imports this).
Matplotlib is used strictly for diagnostics; the final visualisation is planned for GNUplot.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def make_all(outdir):
    pdir = os.path.join(outdir, "plots"); os.makedirs(pdir, exist_ok=True)
    pr = pd.read_csv(f"{outdir}/pressure_distribution.csv")
    se = pd.read_csv(f"{outdir}/sensor_measurements.csv")
    lk = pd.read_csv(f"{outdir}/leak_results.csv")
    gc = pd.read_csv(f"{outdir}/grid_convergence_traces.csv")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for t in (0.0, 0.5, 1.0, 1.5, 2.0, 4.0):
        s = pr[np.isclose(pr.time_s, t)]
        if len(s): ax.plot(s.x_m, s.head_m, label=f"t = {t:g} s")
    ax.set_xlabel("x [m]"); ax.set_ylabel("head [m gauge]"); ax.set_title("Head profiles (placeholder test case)"); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"{pdir}/head_profiles.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for k, s in se.groupby("sensor"):
        ax.plot(s.time_s, s.head_m, label=f"{k} x={s.x_node_m.iloc[0]:.0f} m", lw=.9)
    ax.set_xlim(0, 6); ax.set_xlabel("t [s]"); ax.set_ylabel("head [m]"); ax.set_title("Sensor head traces"); ax.legend(ncol=2); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"{pdir}/sensor_heads.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(3, 1, figsize=(8, 7), sharex=True)
    ax[0].plot(lk.time_s, lk.valve_opening); ax[0].set_ylabel("valve opening")
    ax[1].plot(lk.time_s, lk.Q_leak_m3s * 1e3, label="Q_leak"); ax[1].set_ylabel("Q_leak [L/s]"); ax[1].grid(alpha=.3)
    ax[2].plot(lk.time_s, lk.node_residual_m3s, lw=.8); ax[2].set_ylabel("Q_up-Q_dn-Q_leak [m3/s]"); ax[2].set_xlabel("t [s]"); ax[2].grid(alpha=.3)
    ax[0].set_xlim(0, 6); ax[0].set_title("Valve, leak discharge and leak-node conservation residual"); fig.tight_layout()
    fig.savefig(f"{pdir}/leak_and_valve.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    for N, s in gc[gc.case == "t7"].groupby("N"):
        ax[0].plot(s.time_s, s.leak_signal_m, label=f"N={N}", lw=1)
    ax[0].set_xlim(0.4, 1.6); ax[0].set_xlabel("t [s]"); ax[0].set_ylabel("leak-run minus no-leak-run head [m]")
    ax[0].set_title("Leak signal at x=500 m (V0=0.05 m/s)"); ax[0].legend(); ax[0].grid(alpha=.3)
    for N, s in gc[gc.case == "t7_V0_0.3"].groupby("N"):
        ax[1].plot(s.time_s, s.head_x500_m, label=f"N={N}", lw=1)
    ax[1].set_xlim(0.4, 1.2); ax[1].set_xlabel("t [s]"); ax[1].set_ylabel("head at x=500 m [m]")
    ax[1].set_title("Head trace, grid convergence (V0=0.3 m/s)"); ax[1].legend(); ax[1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(f"{pdir}/grid_convergence.png", dpi=130); plt.close(fig)
    print("[plots] written to", pdir)


if __name__ == "__main__":
    make_all(os.sys.argv[1] if len(os.sys.argv) > 1 else "output")
