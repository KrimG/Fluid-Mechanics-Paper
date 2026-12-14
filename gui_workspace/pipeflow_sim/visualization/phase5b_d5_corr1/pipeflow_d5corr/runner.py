"""corr1 evaluation. Truth is used here only to generate data and to score estimates."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from . import estimator as E
from . import simulate as S
from core.leak_model import leak_linear_coefficients          # noqa: E402  (path set by simulate)

HERE = Path(__file__).resolve().parents[1]
CFG = HERE / "config" / "corr1_config.json"


def load_config():
    return json.loads(CFG.read_text())


def scanner(cfg, t, rec, ref, a=None):
    k, g = cfg["pipe_known_to_estimator"], cfg["search_x_m"]
    return E.EchoScanner(t, rec, ref, S.XS, k["L_m"], a or k["a_mps"], k["valve_closure_start_s"],
                         cfg["pre_event_window_s"], cfg["window_lead_s"],
                         np.arange(g["min"], g["max"] + g["step"] / 2, g["step"]))


def oracle_window_test(cfg, positions):
    """Criterion A: Stage-0-type test (oracle window, noise free), scaled copy replaced by orifice shape."""
    c, rows = cfg["criteria"], []
    for x_r in positions:
        t, P = S.true_pressure(x_r, t_end=cfg["t_end_s"])
        _, Pn = S.true_pressure(x_r, leak=False, t_end=cfg["t_end_s"])
        p = S.params(x_r)
        rl = S.run_moc(p)
        pre = (t >= 0) & (t <= 0.9)
        P_pre = P[:, pre].mean(axis=1)
        _, R_L, _ = leak_linear_coefficients(p.B, rl.steady.Q_leak, rl.steady.H_leak)
        A_th = abs(R_L) * p.rho * p.a * p.V0
        for k, (name, x) in enumerate(cfg["sensors"].items()):
            if x <= x_r:
                continue
            on = 1.0 + (p.L - x_r) / p.a + (x - x_r) / p.a
            win = (on - 0.05, min(on + 0.8, on + 2 * (p.L - x) / p.a, 1.0 + (p.L + x) / p.a))
            if win[1] - on < c["A_min_window_s"] - 1e-9:
                continue
            d = Pn[k] - Pn[k, pre].mean()
            e = (P[k] - P_pre[k]) - d
            P0 = lambda s: np.interp(x - p.a * s / 2, S.XS, P_pre)
            f = E.fit_delay(t, e, d, win, P0)
            ramp_end = 1.0 + (p.L - x) / p.a + p.valve_closure_time
            dp = d[(t >= ramp_end) & (t <= ramp_end + 0.1)].mean()
            amp = f["g"] * float(E.shape(dp, P0(f["s"])))
            th = 2 * (x - x_r) / p.a
            err, aerr = f["s"] - th, (amp - A_th) / A_th
            rows.append(dict(x_leak_m=x_r, sensor=name, delay_theory_s=th, delay_est_s=f["s"], delay_err_s=float(err),
                             amp_rel_err=float(aerr),
                             passed=bool(abs(err) <= c["A_oracle_window_delay_tol_s"] and abs(aerr) <= c["A_amplitude_rel_tol"])))
    return rows


def noise_free(cfg, positions, chain):
    rows = []
    for x_r in positions:
        t, P = S.true_pressure(x_r, t_end=cfg["t_end_s"])
        _, Pn = S.true_pressure(x_r, leak=False, t_end=cfg["t_end_s"])
        sc = scanner(cfg, t, chain.record(t, P, 0.0, 0), chain.record(t, Pn, 0.0, 0))
        r = sc.estimate()
        p = S.params(x_r)
        per = {}
        for k, (name, x) in enumerate(cfg["sensors"].items()):
            if x > x_r:                       # truth used only to pick which delays are meaningful
                xk = sc.estimate([k])["x_hat"]
                per[name] = dict(delay_est_s=2 * max(x - xk, 0) / p.a, delay_theory_s=2 * (x - x_r) / p.a)
        rows.append(dict(x_leak_m=x_r, x_hat_m=r["x_hat"], error_m=r["x_hat"] - x_r,
                         d_leak_est_m=E.leak_diameter(r["gain_Pa"], r["P0_Pa"], p.rho, p.B, p.Cd_leak),
                         per_sensor=per))
    return rows


def trials(cfg, chain, x_r, n, seed, d_leak=0.005, noise=1000.0, n_test=1, leak=True, ref_kw=(), test_kw=(),
           a=None, gain_drift=0.0):
    """Monte Carlo: fresh reference and test noise in every trial. Returns (x_hat, statistic) arrays."""
    t, P = S.true_pressure(x_r, d_leak, leak, cfg["t_end_s"], tuple(test_kw))
    _, Pn = S.true_pressure(x_r, d_leak, False, cfg["t_end_s"], tuple(ref_kw))
    n_ref = cfg["primary"]["n_reference_records"]
    out = []
    for i in range(n):
        ref = chain.record(t, Pn, noise, seed * 1000000 + i * 2, n_ref)
        rec = chain.record(t, P, noise, seed * 1000000 + i * 2 + 1, n_test, gain_drift)
        r = scanner(cfg, t, rec, ref, a).estimate()
        out.append((r["x_hat"], r["statistic"]))
    o = np.array(out)
    return o[:, 0], o[:, 1]


def summarise(x_hat, stat, x_r, thr):
    err = np.abs(x_hat - x_r)
    return dict(n=len(err), median_abs_error_m=float(np.median(err)), p90_abs_error_m=float(np.quantile(err, 0.9)),
                bias_m=float(np.mean(x_hat - x_r)), detection_rate=float(np.mean(stat > thr)))


def evaluate(cfg=None, mc_scale=1.0):
    cfg = cfg or load_config()
    mc, pr, c = cfg["monte_carlo"], cfg["primary"], cfg["criteria"]
    n = lambda k: max(3, int(round(mc[k] * mc_scale)))
    chain = S.SensorChain(mc["seed_sensor_calibration"])
    held, dev = cfg["heldout_x_leak_m"], cfg["development_x_leak_m"]

    A = oracle_window_test(cfg, [dev] + held)
    B = noise_free(cfg, [dev] + held, chain)

    _, s_cal = trials(cfg, chain, 400.0, n("null_calibration_trials"), mc["seed_calibration"], leak=False)
    thr = float(np.quantile(s_cal, mc["threshold_quantile"]))
    _, s_null = trials(cfg, chain, 400.0, n("null_eval_trials"), mc["seed_null_eval"], leak=False)
    fa = float(np.mean(s_null > thr))

    per_pos, samples = [], {}
    all_x, all_s, all_true = [], [], []
    for j, x_r in enumerate(held):
        xh, st = trials(cfg, chain, x_r, n("trials_per_position"), mc["seed_leak_eval"] + j)
        per_pos.append(dict(x_leak_m=x_r, **summarise(xh, st, x_r, thr)))
        samples[x_r] = xh
        all_x += list(xh); all_s += list(st); all_true += [x_r] * len(xh)
    err = np.abs(np.array(all_x) - np.array(all_true))
    pooled = dict(median_abs_error_m=float(np.median(err)), p90_abs_error_m=float(np.quantile(err, 0.9)),
                  detection_rate=float(np.mean(np.array(all_s) > thr)), false_alarm_rate=fa, threshold=thr)

    secondary = []
    cases = ([("d_leak_m", v, dict(d_leak=v)) for v in cfg["secondary"]["d_leak_m"]]
             + [("noise_std_Pa", v, dict(noise=v)) for v in cfg["secondary"]["noise_std_Pa"]]
             + [("n_test_records", v, dict(n_test=v)) for v in cfg["secondary"]["n_test_records"]])
    for m, (factor, value, kw) in enumerate(cases):
        # threshold must be recalibrated when noise or averaging changes (leak-free data only)
        null_kw = {k: v for k, v in kw.items() if k != "d_leak"}
        th = thr
        if null_kw:
            th = float(np.quantile(trials(cfg, chain, 400.0, n("null_calibration_trials") // 2 or 3,
                                          mc["seed_secondary"] + 500 + m, leak=False, **null_kw)[1], mc["threshold_quantile"]))
        errs, det = [], []
        for j, x_r in enumerate(held):
            xh, st = trials(cfg, chain, x_r, n("secondary_trials_per_position"), mc["seed_secondary"] + 20 * m + j, **kw)
            errs += list(np.abs(xh - x_r)); det += list(st > th)
        secondary.append(dict(factor=factor, value=value, median_abs_error_m=float(np.median(errs)),
                              p90_abs_error_m=float(np.quantile(errs, 0.9)), detection_rate=float(np.mean(det))))

    mism = []
    specs = [("wave_speed_minus_1pct", dict(a=990.0)), ("wave_speed_plus_1pct", dict(a=1010.0)),
             ("reference_V0_plus_1pct", dict(ref_kw=(("V0", 0.303),))),
             ("reference_closure_time_plus_10ms", dict(ref_kw=(("valve_closure_time", 0.51),))),
             ("test_friction_plus_10pct", dict(test_kw=(("f", 0.022),))),
             ("sensor_gain_drift_0p3pct", dict(gain_drift=0.003)),
             # opposite signs (report only, added after the first run): a false alarm can depend on the sign
             ("reference_V0_minus_1pct", dict(ref_kw=(("V0", 0.297),))),
             ("reference_closure_time_minus_10ms", dict(ref_kw=(("valve_closure_time", 0.49),))),
             ("test_friction_minus_10pct", dict(test_kw=(("f", 0.018),))),
             ("sensor_gain_drift_minus_0p3pct", dict(gain_drift=-0.003))]
    for name, kw in specs:
        row = dict(case=name)
        for x_r in cfg["mismatch_x_leak_m"]:
            xh, _ = trials(cfg, chain, x_r, 1, 90000, noise=0.0, **kw)
            row[f"error_m_at_{int(x_r)}"] = float(xh[0] - x_r)
        _, st = trials(cfg, chain, 400.0, n("secondary_trials_per_position"), 91000, leak=False, **kw)
        row["false_alarm_rate"] = float(np.mean(st > thr))
        mism.append(row)

    held_A = [r for r in A if r["x_leak_m"] != dev]
    held_B = [r for r in B if r["x_leak_m"] != dev]
    verdict = dict(
        A_oracle_window_delay_and_amplitude=bool(all(r["passed"] for r in held_A)),
        B_noise_free_position=bool(all(abs(r["error_m"]) <= c["B_noise_free_position_tol_m"] for r in held_B)),
        C_median_error=bool(pooled["median_abs_error_m"] <= c["C_median_position_error_m"]),
        C_p90_error=bool(pooled["p90_abs_error_m"] <= c["C_p90_position_error_m"]),
        C_detection=bool(pooled["detection_rate"] >= c["C_min_detection_rate"]),
        C_false_alarm=bool(fa <= c["C_max_false_alarm_rate"]))
    verdict["all_pass"] = all(verdict.values())
    return dict(verdict=verdict, oracle_window=A, noise_free=B, primary_per_position=per_pos,
                primary_pooled=pooled, secondary=secondary, mismatch=mism), samples


def write_outputs(res, samples, outdir=None, figures=True):
    out = Path(outdir) if outdir else HERE / "output"
    for s in ("reports", "tables", "png"):
        (out / s).mkdir(parents=True, exist_ok=True)
    (out / "reports" / "corr1_results.json").write_text(json.dumps(res, indent=2) + "\n")
    for name in ("oracle_window", "primary_per_position", "secondary", "mismatch"):
        rows = res[name]
        with open(out / "tables" / f"corr1_{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
            w.writeheader()
            for r in rows:
                w.writerow({k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in r.items()})
    if not figures:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(out / "png" / name, dpi=130)
        plt.close(fig)

    xs = list(samples)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.boxplot([samples[x] - x for x in xs], tick_labels=[int(x) for x in xs], whis=(5, 95), showfliers=True)
    ax.axhline(0, c="k", lw=.8)
    ax.set(xlabel="true leak position (m), held out", ylabel="position error (m)",
           title="1 kPa noise, one test record (whiskers 5-95 %)")
    save(fig, "corr1_position_error.png")

    cfg = load_config()
    fig, ax = plt.subplots(figsize=(8, 4))
    chain = S.SensorChain(cfg["monte_carlo"]["seed_sensor_calibration"])
    for x_r in (250.0, 400.0, 650.0):
        t, P = S.true_pressure(x_r)
        _, Pn = S.true_pressure(x_r, leak=False)
        sc = scanner(cfg, t, chain.record(t, P, 1000.0, 5), chain.record(t, Pn, 1000.0, 6, 10))
        cost = sc.estimate()["cost"]
        line, = ax.plot(sc.grid, (cost - cost.min()) / sc.sigma ** 2, label=f"true {int(x_r)} m")
        ax.axvline(x_r, ls=":", c=line.get_color())
    ax.set(xlabel="candidate leak position (m)", ylabel="cost increase / noise variance", title="Position scan (one noisy example each)")
    ax.legend()
    save(fig, "corr1_position_scan.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    A = res["oracle_window"]
    lab = [f"{int(r['x_leak_m'])}/{r['sensor']}" for r in A]
    ax.bar(range(len(A)), [r["delay_err_s"] * 1e3 for r in A])
    ax.axhline(5, ls=":", c="k"); ax.axhline(-5, ls=":", c="k")
    ax.set_xticks(range(len(A)), lab, rotation=90, fontsize=7)
    ax.set(ylabel="delay error (ms)", title="Orifice-shape estimator, oracle window, noise free (limit 5 ms)")
    save(fig, "corr1_delay_error.png")
