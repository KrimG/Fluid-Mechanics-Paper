"""Controlled-baseline validation. The ONLY module that knows true leak positions."""
import json
import os
import warnings
import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc
from sensors.sensor_array import load_config, run_array, OBSERVABLE
from .data_loader import to_arrays
from .leak_localization import box_fit
from .localization_metrics import summarize, wilson_interval


def _data(res, spec, positions, seed, priors):
    diag, _ = run_array(res, spec, positions, seed)
    return to_arrays(diag[OBSERVABLE], priors["sensor"]["fs_Hz"], priors["record_s"])[2]


def _solve(N, priors, x=None, d=None):
    h = priors["hydraulic"]
    p = HydraulicParameters(N=N, t_end=priors["record_s"], leak_enabled=x is not None,
                            x_leak=500.0 if x is None else float(x), d_leak=0.005 if d is None else d,
                            Cd_leak=priors["search"]["Cd"], **h)
    return run_moc(p)


def _setup(cfg_path):
    with open(cfg_path) as fh:
        v = json.load(fh)
    spec = load_config("config/sensors_default.json")["spec"]
    warnings.filterwarnings("ignore", message="fs=")
    return v, spec


def calibrate_threshold(loc, priors, cfg_path):
    """99th percentile of the detection statistic on no-leak data from a third grid."""
    v, spec = _setup(cfg_path)
    res = _solve(v["threshold_N"], priors)
    lam = [loc.detection_statistic(_data(res, spec, v["sensor_positions_m"], v["seed_base_threshold"] + i, priors))
           for i in range(v["threshold_trials"])]
    return float(np.quantile(lam, priors["decision"]["false_alarm_quantile"])), np.array(lam)


def _row(test, quantity, value, criterion, passed=None):
    status = "INFO" if passed is None else ("PASS" if passed else "FAIL")
    return dict(test=test, quantity=quantity, value=value, criterion=criterion, status=status)


def unit_checks():
    rng = np.random.default_rng(1)
    worst = 0.0
    for i in range(200):
        p = 4e5 + 1e5 * rng.standard_normal(300)
        e, b = rng.uniform(-.015, .015), rng.uniform(-15000, 15000)      # often outside the box
        y = (1 + e) * p + b + 1000 * rng.standard_normal(300)
        c = box_fit(p @ p, p.sum(), p @ y, y.sum(), y @ y, 300, 1000.0, .0075, 7500.0)[0]
        A = np.vstack([np.c_[p / 1000, np.ones(300) / 1000], np.diag([np.sqrt(3) / .0075, np.sqrt(3) / 7500])])
        rhs = np.r_[(y - p) / 1000, 0, 0]
        S = np.array([.0075, 7500.0])
        ref = 2 * lsq_linear(A * S, rhs, bounds=(-1, 1), tol=1e-14).cost
        worst = max(worst, abs(float(c) - ref) / ref)
    bad = pd.DataFrame(columns=OBSERVABLE + ["true_pressure_Pa"])
    try:
        to_arrays(bad, 200.0, 6.0)
        rejected = False
    except ValueError:
        rejected = True
    return [_row("U1", "bounded gain/offset solver vs scipy.lsq_linear, max rel. cost difference", worst,
                 "< 1e-6", worst < 1e-6),
            _row("U2", "loader rejects a file carrying ground-truth columns", float(rejected), "true", rejected)]


def evaluate_supplied(result, truth_path="output_sensors/run_config.json"):
    """Post-estimation check of the Phase 3 dataset. Same grid as the templates, so INFO only."""
    if not os.path.exists(truth_path):
        return []
    with open(truth_path) as fh:
        x = float(json.load(fh)["hydraulic"]["x_leak"])
    covered = any(lo <= x <= hi for lo, hi in result["ci"])
    return [_row("D1", "Phase 3 dataset: estimate - truth [m] (same grid)", result["x_hat_m"] - x, "info"),
            _row("D2", "Phase 3 dataset: truth inside 95 % set", float(covered), "info")]


def run_baseline(loc, priors, cfg_path):
    v, spec = _setup(cfg_path)
    pos, L, crit = v["sensor_positions_m"], priors["hydraulic"]["L"], v["criteria"]
    trials = []

    def record(case, x_true, seed, r):
        cover = x_true is not None and any(lo <= x_true <= hi for lo, hi in r["ci"])
        trials.append(dict(case=case, x_true_m=x_true, seed=seed, status=r["status"], detected=r["detected"],
                           x_hat_m=r["x_hat_m"], error_m=None if x_true is None else r["x_hat_m"] - x_true,
                           d_hat_mm=r["d_hat_mm_at_Cd"], std_x_local_m=r["std_x_local_m"], corr_x_k=r["corr_x_k"],
                           ci=";".join(f"{a:.2f}:{b:.2f}" for a, b in r["ci"]), ci_covers=cover,
                           n_minima=len(r["minima"]), Lambda=r["Lambda"], fit_ratio=r["fit_ratio"]))

    for ip, x in enumerate(v["positions_m"]):
        res = _solve(v["truth_N"], priors, x, v["d_leak"])
        for k in range(v["seeds_per_position"]):
            seed = v["seed_base_leak"] + 100 * ip + k
            record("leak", float(x), seed, loc.estimate(_data(res, spec, pos, seed, priors)))
    res = _solve(v["truth_N"], priors)
    for k in range(v["no_leak_trials"]):
        seed = v["seed_base_noleak"] + k
        record("no_leak", None, seed, loc.estimate(_data(res, spec, pos, seed, priors)))

    T = pd.DataFrame(trials)
    leak, none = T[T.case == "leak"], T[T.case == "no_leak"]
    det = leak[leak.detected]
    rate, fa = len(det) / len(leak), float(none.detected.mean())
    m = summarize(det.x_hat_m, det.x_true_m, L)
    n_det, n_cov = len(det), int(det.ci_covers.sum())
    cov = n_cov / n_det
    wlo, whi = wilson_interval(n_cov, n_det)
    rows = [_row("B1", "detection rate", rate, f">= {crit['min_detection_rate']}", rate >= crit["min_detection_rate"]),
            _row("B2", "false-alarm rate (no leak)", fa, f"<= {crit['max_false_alarm_rate']}",
                 fa <= crit["max_false_alarm_rate"]),
            _row("B3", "median |error| [m]", m["median_abs_m"], f"<= {crit['max_median_abs_error_m']}",
                 m["median_abs_m"] <= crit["max_median_abs_error_m"]),
            _row("B4", "95th percentile |error| [m]", m["p95_abs_m"], f"<= {crit['max_p95_abs_error_m']}",
                 m["p95_abs_m"] <= crit["max_p95_abs_error_m"]),
            _row("B5", "Wilson 95 % lower bound of 95 %-set coverage", wlo,
                 f">= {crit['min_coverage_wilson_lower']} and n >= {crit['min_coverage_trials']}",
                 wlo >= crit["min_coverage_wilson_lower"] and n_det >= crit["min_coverage_trials"]),
            _row("B5a", f"observed coverage of 95 % set [%] (nominal {100*crit['nominal_ci_level']:g} %)",
                 100 * cov, "info"),
            _row("B5b", "covered / missed / detected trials", f"{n_cov} / {n_det - n_cov} / {n_det}", "info"),
            _row("B5c", "Wilson 95 % interval of coverage [%]", f"{100*wlo:.1f} - {100*whi:.1f}", "info"),
            _row("B5d", "nominal level inside Wilson interval", float(wlo <= crit["nominal_ci_level"] <= whi), "info"),
            _row("B6", "fraction of detected leak cases with status LOCALIZED",
                 float((det.status == "LOCALIZED").mean()), "info")]
    metrics = [dict(group="all detected", **m)]
    metrics += [dict(group=f"x={x:g} m", **summarize(g.x_hat_m, g.x_true_m, L)) for x, g in det.groupby("x_true_m")]
    return T, pd.DataFrame(metrics), rows
