"""
output_io.py
Responsibility: CSV / JSON serialisation only. No physics here.
"""
import json, os, platform
import numpy as np
import pandas as pd
import scipy
from .hydraulic_parameters import PARAM_STATUS

UNITS = {"L": "m", "D": "m", "a": "m/s", "N": "-", "rho": "kg/m3", "mu": "Pa s", "f": "-", "x_leak": "m",
         "d_leak": "m", "Cd_leak": "-", "H_ext": "m", "V0": "m/s", "H_end": "m", "valve_closure_time": "s",
         "valve_closure_start": "s", "t_end": "s", "vapour_pressure_Pa": "Pa", "atm_pressure_Pa": "Pa", "mach_flag": "-"}


def write_all(res, outdir, stride=10):
    os.makedirs(outdir, exist_ok=True)
    p = res.p
    nt, nx = res.H.shape
    sel = np.arange(0, nt, stride)
    T = np.repeat(res.t[sel], nx); X = np.tile(res.x, len(sel)); NODE = np.tile(np.arange(nx), len(sel))
    pd.DataFrame({"time_s": T, "node": NODE, "x_m": X, "head_m": res.H[sel].ravel(),
                  "pressure_Pa_gauge": res.P[sel].ravel()}).to_csv(f"{outdir}/pressure_distribution.csv", index=False, float_format="%.9g")
    pd.DataFrame({"time_s": T, "node": NODE, "x_m": X, "Q_up_m3s": res.Qa[sel].ravel(), "Q_down_m3s": res.Qb[sel].ravel(),
                  "V_up_ms": res.V_up[sel].ravel(), "V_down_ms": res.V_dn[sel].ravel()}).to_csv(
        f"{outdir}/flow_distribution.csv", index=False, float_format="%.9g")
    # sensors: full time resolution, snapped to nodes
    frames = []
    for k, xs in enumerate(p.sensors_x):
        i = int(round(xs / p.dx))
        frames.append(pd.DataFrame({"time_s": res.t, "sensor": f"S{k+1}", "x_requested_m": xs, "node": i,
                                    "x_node_m": res.x[i], "head_m": res.H[:, i], "pressure_Pa_gauge": res.P[:, i],
                                    "Q_up_m3s": res.Qa[:, i], "Q_down_m3s": res.Qb[:, i], "V_down_ms": res.V_dn[:, i]}))
    pd.concat(frames).to_csv(f"{outdir}/sensor_measurements.csv", index=False, float_format="%.9g")
    j = p.j_leak
    pd.DataFrame({"time_s": res.t, "valve_opening": res.tau, "H_reservoir_m": res.H_res, "Q_inflow_m3s": res.Q_in,
                  "H_valve_m": res.H[:, -1], "Q_valve_m3s": res.Q_valve,
                  "H_leak_m": res.H_leak, "Q_leak_m3s": res.Q_leak, "Q_leak_up_m3s": res.Q_leak_up, "Q_leak_down_m3s": res.Q_leak_dn,
                  "node_residual_m3s": res.Q_leak_up - res.Q_leak_dn - res.Q_leak,
                  "valve_CP_nonpositive": res.flags["valve_CP_nonpositive"], "leak_inflow_suppressed": res.flags["leak_inflow_suppressed"],
                  "head_below_vapour": res.flags["head_below_vapour"], "mach_exceeded": res.flags["mach_exceeded"],
                  "H_min_m": res.flags["H_min"]}).to_csv(f"{outdir}/leak_results.csv", index=False, float_format="%.9g")
    d = p.to_dict()
    rows = [dict(parameter=k, value=(";".join(map(str, v)) if isinstance(v, list) else v), unit=UNITS.get(k, ""),
                 status=PARAM_STATUS.get(k, "")) for k, v in d.items()]
    der = dict(A=(p.A, "m2"), dx=(p.dx, "m"), dt=(p.dt, "s"), courant=(p.courant, "-"), B=(p.B, "s/m2"), R=(p.R, "s2/m5"),
               K_L=(p.K_L, "m^2.5/s"), j_leak=(p.j_leak, "node"), x_leak_snapped=(p.x_leak_snapped, "m"),
               leak_snap_error=(p.x_leak_snapped - p.x_leak, "m"), Q2=(p.Q2, "m3/s"), Re_steady=(p.Re0, "-"),
               H_vap=(p.H_vap, "m gauge"), H_leak_steady=(res.steady.H_leak, "m"), H_reservoir_steady=(res.steady.H_res, "m"),
               Q_leak_steady=(res.steady.Q_leak, "m3/s"), Q1_steady=(res.steady.Q1, "m3/s"), Cv0=(res.steady.Cv0, "m5/s2"))
    rows += [dict(parameter=k, value=v[0], unit=v[1], status="derived") for k, v in der.items()]
    pd.DataFrame(rows).to_csv(f"{outdir}/simulation_parameters.csv", index=False)
    cfg = dict(parameters=d, derived={k: float(v[0]) for k, v in der.items()},
               software=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, pandas=pd.__version__),
               note="All hydraulic values are numerical test-case placeholders, not measured data.")
    with open(f"{outdir}/config.json", "w") as fh:
        json.dump(cfg, fh, indent=2)


def write_validation(rows, aux, outdir):
    pd.DataFrame(rows).to_csv(f"{outdir}/validation_results.csv", index=False, float_format="%.9g")
    frames = []
    for tag in ("t7", "t7_V0_0.3"):
        for N, o in aux[tag].items():
            frames.append(pd.DataFrame({"case": tag, "N": N, "time_s": o["t"], "head_x500_m": o["H"],
                                        "leak_signal_m": o["diff"], "noleak_dH_m": o["dn"]}))
    pd.concat(frames).to_csv(f"{outdir}/grid_convergence_traces.csv", index=False, float_format="%.9g")
