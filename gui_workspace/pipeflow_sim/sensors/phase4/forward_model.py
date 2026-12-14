"""Candidate pressure traces from the unchanged MOC solver. leak=None gives the no-leak hypothesis."""
import math
import numpy as np
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc
from sensors.sensor_sampling import sample_response


def effective_area(d_m, Cd):
    return Cd * math.pi * d_m ** 2 / 4.0


def simulate(priors, x_sensors, t_samples, N, leak=None):
    """leak = (x_m, d_m) candidate. x_leak is always passed explicitly (never the solver default)."""
    x, d = leak if leak is not None else (priors["hydraulic"]["L"] / 2, 0.005)
    p = HydraulicParameters(N=N, t_end=float(t_samples[-1]), leak_enabled=leak is not None,
                            x_leak=float(x), d_leak=float(d), Cd_leak=priors["search"]["Cd"],
                            **priors["hydraulic"])
    res = run_moc(p)
    idx = [int(round(xs / p.dx)) for xs in x_sensors]
    if not np.allclose(res.x[idx], x_sensors):
        raise ValueError("sensor positions must lie on forward-model nodes")
    P = res.P
    return np.stack([sample_response(res.t, P[:, i], t_samples, priors["sensor"]["tau_s"])[1] for i in idx])


def build_library(priors, x_sensors, t_samples):
    s = priors["search"]
    N = s["template_N"]
    dx = priors["hydraulic"]["L"] / N
    xs = np.arange(math.ceil(s["x_min_m"] / dx), math.floor(s["x_max_m"] / dx) + 1) * dx
    d = np.array(s["d_mm"]) / 1000.0
    T = np.empty((len(xs), len(d), len(x_sensors), len(t_samples)))
    for i, x in enumerate(xs):
        for j, dj in enumerate(d):
            T[i, j] = simulate(priors, x_sensors, t_samples, N, (x, dj))
    return dict(x=xs, d=d, k=effective_area(d, s["Cd"]), T=T,
                T0=simulate(priors, x_sensors, t_samples, N, None))
