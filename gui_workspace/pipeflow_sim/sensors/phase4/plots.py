"""Diagnostic plots, drawn from the Phase 4 CSVs only."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def make_all(outdir):
    c = pd.read_csv(f"{outdir}/cost_profile.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.semilogy(c.x_m, c.delta_J + 0.1)
    ax.axhline(3.94, ls="--", c="k", lw=0.8, label="95 % limit (delta J = 3.84)")
    ax.set(xlabel="candidate leak position [m]", ylabel="delta J + 0.1", title="Cost profile, input dataset")
    ax.legend()
    fig.tight_layout(); fig.savefig(f"{outdir}/cost_profile.png", dpi=130); plt.close(fig)
    t = pd.read_csv(f"{outdir}/validation_trials.csv")
    t = t[(t.case == "leak") & t.detected]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4))
    a.plot([0, 1000], [0, 1000], "k--", lw=0.8); a.plot(t.x_true_m, t.x_hat_m, "o", alpha=0.5)
    a.set(xlabel="true position [m]", ylabel="estimated position [m]", title="Baseline validation")
    b.axhline(0, c="k", lw=0.8); b.plot(t.x_true_m, t.error_m, "o", alpha=0.5)
    b.set(xlabel="true position [m]", ylabel="error [m]", title="Localization error")
    fig.tight_layout(); fig.savefig(f"{outdir}/estimated_vs_actual.png", dpi=130); plt.close(fig)
