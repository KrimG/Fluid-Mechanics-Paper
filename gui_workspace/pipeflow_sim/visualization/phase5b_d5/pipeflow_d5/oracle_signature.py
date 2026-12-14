"""D5 Stage 0 - ORACLE signature of the leak echo (simulation only).

ORACLE module: uses the no-leak counterpart and the true leak position. It must never be imported
by the blind detector. Pure functions here; file I/O lives in runner_d5.py.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar


def _finite(a, name):
    a = np.asarray(a, dtype=float)
    if a.size == 0:
        raise ValueError(f"{name} is empty")
    if not np.all(np.isfinite(a)):
        raise ValueError(f"{name} contains NaN or Infinity")
    return a


def remove_pre_event_mean(t, y, window):
    """Subtract the mean of y over window=[t0, t1] (inclusive of samples inside)."""
    t, y = _finite(t, "t"), _finite(y, "y")
    if t.shape != y.shape:
        raise ValueError("t and y must have the same shape")
    m = (t >= window[0]) & (t <= window[1])
    if not m.any():
        raise ValueError("pre-event window contains no samples")
    return y - y[m].mean()


def expected_times(x, x_leak, L, a, t_vs, t_close):
    """Geometry-derived times (oracle side). Returns dict of seconds."""
    onset_direct = t_vs + (L - x) / a
    onset_echo = t_vs + ((L - x_leak) + (x - x_leak)) / a
    return dict(
        direct_onset=onset_direct,
        direct_ramp_end=onset_direct + t_close,
        echo_onset=onset_echo,
        echo_delay_theory=2.0 * (x - x_leak) / a,
        valve_copy_delay=2.0 * (L - x) / a,
        reservoir_contamination=t_vs + (L + x) / a,
    )


def echo_window(x, x_leak, L, a, t_vs, lead, max_len):
    """[start, end) of the echo window free of the later arrivals (valve copy, reservoir reflection)."""
    et = expected_times(x, x_leak, L, a, t_vs, 0.0)
    on = et["echo_onset"]
    end = min(on + max_len, on + et["valve_copy_delay"], et["reservoir_contamination"])
    if x <= x_leak:
        raise ValueError("sensor is not downstream of the leak: no leak echo can reach it")
    return on - lead, end


def fit_echo(t, e, d, win, s_min, s_max, step):
    """Fit e(t) ~ -g d(t - s) on win. Returns dict(s, g, rms, rel_rms, n). No expected delay is used."""
    t, e, d = _finite(t, "t"), _finite(e, "e"), _finite(d, "d")
    if not (t.shape == e.shape == d.shape):
        raise ValueError("t, e, d must have equal shapes")
    m = (t >= win[0]) & (t < win[1])
    if m.sum() < 5:
        raise ValueError("echo window has fewer than 5 samples")
    tw, ew = t[m], e[m]

    def shifted(s):
        return np.interp(tw - s, t, d)

    def cost(s):
        D = shifted(s)
        dd = float(D @ D)
        if dd <= 0.0:
            return float(ew @ ew)
        g = -float(ew @ D) / dd
        r = ew + g * D
        return float(r @ r)

    grid = np.arange(s_min, s_max + 0.5 * step, step)
    c = np.array([cost(s) for s in grid])
    k = int(np.argmin(c))
    lo, hi = grid[max(k - 1, 0)], grid[min(k + 1, len(grid) - 1)]
    res = minimize_scalar(cost, bounds=(lo, hi), method="bounded", options={"xatol": 1e-9})
    s = float(res.x)
    D = shifted(s)
    g = -float(ew @ D) / float(D @ D)
    r = ew + g * D
    return dict(s=s, g=g, rms=float(np.sqrt(np.mean(r ** 2))), rel_rms=float(np.sqrt(np.mean(r ** 2)) / np.max(np.abs(ew))),
                n=int(m.sum()))


def plateau_mean(t, y, lo, hi):
    t, y = _finite(t, "t"), _finite(y, "y")
    m = (t >= lo) & (t <= hi)
    return float(y[m].mean()) if m.sum() >= 3 else float("nan")


def apply_gate(rows, amp_tol, delay_tol, required):
    """rows: list of dicts with sensor, amp_rel_err, delay_err_s. Returns (passed, per-sensor verdicts).
    Missing/NaN values are FAILs - never silently passed."""
    verdicts = {}
    for r in rows:
        ok_a = np.isfinite(r["amp_rel_err"]) and abs(r["amp_rel_err"]) <= amp_tol
        ok_d = np.isfinite(r["delay_err_s"]) and abs(r["delay_err_s"]) <= delay_tol
        verdicts[r["sensor"]] = dict(amplitude_pass=bool(ok_a), delay_pass=bool(ok_d), pass_=bool(ok_a and ok_d))
    passed = all(verdicts.get(s, {}).get("pass_", False) for s in required)
    return bool(passed), verdicts
