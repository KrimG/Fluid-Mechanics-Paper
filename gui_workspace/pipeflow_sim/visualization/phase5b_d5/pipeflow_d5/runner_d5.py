"""D5 Stage 0 runner: leak vs no-leak oracle signature and feasibility gate. Simulation only. Deterministic."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

D5 = Path(__file__).resolve().parents[1]
SIM = D5.parents[1]                      # .../pipeflow_sim
if str(SIM) not in sys.path:
    sys.path.insert(0, str(SIM))

from core.hydraulic_parameters import HydraulicParameters, G          # noqa: E402
from core.leak_model import leak_linear_coefficients                   # noqa: E402
from core.moc_solver import run_moc                                    # noqa: E402
from . import oracle_signature as O                                    # noqa: E402

CONFIG = D5 / "config" / "d5_config.json"


def load_config(path=CONFIG):
    return json.loads(Path(path).read_text())


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def make_params(cfg, leak):
    s = cfg["simulation"]
    return HydraulicParameters(N=s["N_reaches"], valve_closure_start=s["valve_closure_start_s"],
                               t_end=s["t_end_s"], leak_enabled=leak)


def run_pair(cfg):
    pl, pn = make_params(cfg, True), make_params(cfg, False)
    return pl, pn, run_moc(pl), run_moc(pn)


def integrity_checks(cfg, pl, rl, rn, root=D5):
    """Cross-checks against the stored Phase 3 data. Returns list of (name, ok, detail)."""
    out = []
    rc = json.loads((root / cfg["sources"]["phase3_run_config"]).read_text())["hydraulic"]
    mine = pl.to_dict()
    diff = [k for k in mine if k in rc and mine[k] != rc[k]]
    out.append(("hydraulic_params_equal_phase3_run_config", not diff, f"differing keys: {diff}"))
    import pandas as pd
    dg = pd.read_csv(root / cfg["sources"]["phase3_diagnostics"], usecols=["time_s", "sensor", "true_pressure_Pa"])
    worst = 0.0
    for name, x in cfg["simulation"]["sensors"].items():
        i = int(round(x / pl.dx))
        ref = dg[dg.sensor == name].sort_values("time_s")["true_pressure_Pa"].to_numpy()
        n = min(len(ref), len(rl.t))
        worst = max(worst, float(np.max(np.abs(ref[:n] - rl.P[:n, i]))))
    out.append(("leak_run_equals_phase3_true_pressure", worst < 1e-3, f"max |diff| = {worst:.3e} Pa"))
    out.append(("no_leak_run_has_zero_leak_flow", bool(np.all(rn.Q_leak == 0.0)), "Q_leak == 0 everywhere"))
    out.append(("leak_run_has_outflow", bool(rl.Q_leak.max() > 0.0), f"max Q_leak = {rl.Q_leak.max():.3e} m3/s"))
    out.append(("no_nan_or_inf", not (rl.flags["nan_or_inf"] or rn.flags["nan_or_inf"]), ""))
    out.append(("courant_equals_one", abs(pl.courant - 1.0) < 1e-12, f"{pl.courant}"))
    return out


SHAPE_FRACTIONS = (0.02, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0)


def shape_diagnostic(cfg, t, wave, rows, R_L, x_r, L, a, t_vs, t_c):
    """DIAGNOSTIC ONLY (not used by the gate): effective reflection ratio -e(t+tau_th)/d(t) along the direct ramp.
    A constant ratio would mean the echo is a scaled copy of the direct wave. Only points inside the clean echo window."""
    out = []
    for r in rows:
        e, d = wave[r["sensor"]]
        th = r["echo_delay_theory_s"]
        dp = r["direct_step_Pa"]
        for fr in SHAPE_FRACTIONS:
            k = int(np.argmax(d >= fr * dp))
            tt = float(t[k])
            if tt + th >= r["window_end_s"] or d[k] < fr * dp:
                continue
            dv, ev = float(np.interp(tt, t, d)), float(np.interp(tt + th, t, e))
            out.append(dict(sensor=r["sensor"], direct_fraction_of_step=dv / dp, effective_R=-ev / dv,
                            linear_R_L=abs(R_L), ratio_to_linear=(-ev / dv) / abs(R_L)))
    return out


def compute(cfg):
    od, g = cfg["oracle_definitions"], cfg["gate"]
    pl, pn, rl, rn = run_pair(cfg)
    t, L, a = rl.t, pl.L, pl.a
    t_vs, t_c = pl.valve_closure_start, pl.valve_closure_time
    x_r = cfg["oracle_truth"]["x_leak_m"]
    pre = od["pre_event_window_s"]
    st = rl.steady
    zeta, R_L, T_L = leak_linear_coefficients(pl.B, st.Q_leak, st.H_leak - pl.H_ext)
    dP_J = pl.rho * a * pl.V0                                   # Joukowsky step
    A_th = abs(R_L) * dP_J                                      # pre-declared theory amplitude (linear leak theory)

    # secondary, NOT used by the gate: secant (large-signal) leak conductance from the leak run itself
    lo, hi = od["leak_plateau_window_s"]
    mm = (t >= lo) & (t <= hi)
    dH = float(rl.H_leak[mm].mean() - st.H_leak)
    dQ = float(rl.Q_leak[mm].mean() - st.Q_leak)
    zeta_sec = pl.B * (dQ / dH) / 2.0
    R_sec = -zeta_sec / (1.0 + zeta_sec)

    rows, wave = [], {}
    for name, x in cfg["simulation"]["sensors"].items():
        i = int(round(x / pl.dx))
        e = O.remove_pre_event_mean(t, rl.P[:, i] - rn.P[:, i], pre)
        d = O.remove_pre_event_mean(t, rn.P[:, i], pre)
        wave[name] = (e, d)
    for name in cfg["simulation"]["echo_sensors"]:
        x = cfg["simulation"]["sensors"][name]
        e, d = wave[name]
        et = O.expected_times(x, x_r, L, a, t_vs, t_c)
        w = O.echo_window(x, x_r, L, a, t_vs, od["echo_window"]["lead_s"], od["echo_window"]["max_length_s"])
        ds = od["delay_search"]
        f = O.fit_echo(t, e, d, w, ds["min_s"], ds["max_s"], ds["grid_step_s"])
        dp = O.plateau_mean(t, d, et["direct_ramp_end"] + od["direct_plateau_window_s_after_ramp_end"][0],
                            et["direct_ramp_end"] + od["direct_plateau_window_s_after_ramp_end"][1])
        A_or = f["g"] * dp
        # model-free secondary: observed single-echo plateau (after echo ramp, before any later arrival)
        pl_lo, pl_hi = et["echo_onset"] + t_c + 0.05, w[1]
        plat = O.plateau_mean(t, e, pl_lo, pl_hi)
        rows.append(dict(
            sensor=name, x_m=x, echo_delay_theory_s=et["echo_delay_theory"], echo_delay_oracle_s=f["s"],
            delay_err_s=f["s"] - et["echo_delay_theory"], delay_err_samples=(f["s"] - et["echo_delay_theory"]) * 200.0,
            amp_theory_Pa=A_th, amp_oracle_Pa=A_or, amp_rel_err=(A_or - A_th) / A_th,
            fit_g=f["g"], direct_step_Pa=dp, fit_rel_rms=f["rel_rms"], window_start_s=w[0], window_end_s=w[1],
            window_samples=f["n"], observed_plateau_Pa=plat,
            observed_plateau_rel_err=(abs(plat) - A_th) / A_th if np.isfinite(plat) else float("nan"),
            valve_copy_delay_s=et["valve_copy_delay"]))
    shape = shape_diagnostic(cfg, t, wave, rows, R_L, x_r, L, a, t_vs, t_c)
    amp_tol, d_tol = g["amplitude_rel_tol"], g["delay_abs_tol_s"]
    passed, verd = O.apply_gate(rows, amp_tol, d_tol, g["must_pass_all_of"])
    for r in rows:
        r.update({k: v for k, v in verd[r["sensor"]].items()})
    theory = dict(zeta_linear=zeta, R_L_linear=R_L, T_L_linear=T_L, joukowsky_step_Pa=dP_J, amp_theory_Pa=A_th,
                  leak_steady_head_m=st.H_leak, leak_steady_flow_m3s=st.Q_leak,
                  secant=dict(dH_leak_m=dH, dQ_leak_m3s=dQ, zeta_secant=zeta_sec, R_L_secant=R_sec,
                              amp_secant_Pa=abs(R_sec) * dP_J, used_by_gate=False,
                              note="Diagnostic only: shows how much of the deviation from linear theory is orifice nonlinearity."))
    return dict(cfg=cfg, params=pl, t=t, wave=wave, rows=rows, theory=theory, passed=passed, shape=shape,
                checks=integrity_checks(cfg, pl, rl, rn))


def _fmt(v):
    return "" if (isinstance(v, float) and not np.isfinite(v)) else (f"{v:.10g}" if isinstance(v, float) else str(v))


def write_outputs(res, outdir=None):
    outdir = Path(outdir) if outdir else D5 / "output"
    (outdir / "reports").mkdir(parents=True, exist_ok=True)
    (outdir / "tables").mkdir(parents=True, exist_ok=True)
    rows = res["rows"]
    keys = list(rows[0].keys())
    with open(outdir / "tables" / "d5_oracle_signature.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(keys)
        for r in rows:
            w.writerow([_fmt(r[k]) for k in keys])
    t = res["t"]
    sel = t <= 8.0
    with open(outdir / "tables" / "d5_oracle_waveforms.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        names = list(res["wave"])
        w.writerow(["time_s"] + [f"{n}_{k}_Pa" for n in names for k in ("echo_diff", "noleak_direct")])
        for j in np.where(sel)[0]:
            w.writerow([f"{t[j]:.6g}"] + [f"{res['wave'][n][q][j]:.10g}" for n in names for q in (0, 1)])
    sh = res["shape"]
    with open(outdir / "tables" / "d5_oracle_shape_diagnostic.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        k2 = list(sh[0].keys())
        w.writerow(k2)
        for r in sh:
            w.writerow([_fmt(r[k]) for k in k2])
    g = res["cfg"]["gate"]
    gate = dict(stage=0, passed=res["passed"], required_sensors=g["must_pass_all_of"],
                thresholds=dict(amplitude_rel_tol=g["amplitude_rel_tol"], delay_abs_tol_s=g["delay_abs_tol_s"]),
                per_sensor={r["sensor"]: dict(amp_rel_err=r["amp_rel_err"], delay_err_s=r["delay_err_s"],
                                              amplitude_pass=r["amplitude_pass"], delay_pass=r["delay_pass"],
                                              pass_=r["pass_"]) for r in rows},
                theory=res["theory"],
                verdict=("PASS: Stage 1 may be considered" if res["passed"] else
                         "FAIL: Option A stops here; report as negative result"),
                thresholds_changed_after_results=False,
                diagnostic_nonlinear_echo_shape=dict(
                    used_by_gate=False,
                    effective_R_over_linear_R_at_start_and_end_of_ramp={
                        sn: [x["ratio_to_linear"] for x in sh if x["sensor"] == sn][::max(1, len([x for x in sh if x["sensor"] == sn]) - 1)]
                        for sn in g["must_pass_all_of"]},
                    reading="effective reflection falls as the step grows (orifice nonlinearity), so the echo is not a scaled copy of the direct wave; "
                            "scaled-copy delay estimators read it early"))
    (outdir / "reports" / "d5_stage0_gate.json").write_text(json.dumps(gate, indent=2, sort_keys=True) + "\n")
    chk = [dict(check=n, ok=bool(ok), detail=d) for n, ok, d in res["checks"]]
    report = dict(stage=0, n_checks=len(chk), n_fail=sum(not c["ok"] for c in chk), checks=chk,
                  note="Integrity checks only; the feasibility GATE verdict is in d5_stage0_gate.json and is independent of these.")
    (outdir / "reports" / "d5_validation_report.json").write_text(json.dumps(report, indent=2) + "\n")
    summary = dict(
        module="D5", stage_completed=0, stages_not_implemented=["1 blind detector", "2 delay analysis", "3 position consistency", "4 detectability map"],
        evidence_type="simulation only; no experimental data",
        gate_passed=res["passed"], phase3_sensor_datasheet_is_for_air=True,
        limitations=["oracle quantities use the no-leak twin and the true leak position; not available to a blind detector",
                     "noise-free: Stage 0 says nothing about detectability in noise (Stage 1 question)",
                     "closed-valve reflection overlaps the echo at S4 (0.6 s window) and S5 (0.2 s window)",
                     "leak response is nonlinear (orifice); linear theory is only approximate for a ~300 kPa step"],
        gnuplot="no plots in Stage 0", validation_failed_checks=report["n_fail"])
    (outdir / "reports" / "d5_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return gate, report


def run_d5(outdir=None, cfg_path=CONFIG):
    res = compute(load_config(cfg_path))
    gate, report = write_outputs(res, outdir)
    return dict(result=res, gate=gate, report=report)
