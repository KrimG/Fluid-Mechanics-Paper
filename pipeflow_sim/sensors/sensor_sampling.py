"""First-order response evaluated exactly at the sample instants; input is piecewise linear
between solver time levels (that linearity is the interpolation assumption)."""
import warnings
import numpy as np


def sample_times(t_end, fs):
    return np.arange(int(np.floor(t_end * fs + 1e-9)) + 1) / fs


def _state_at_nodes(t, p, tau):
    """tau*dy/dt + y = p, y(t0) = p(t0)."""
    y = np.array(p, dtype=float)
    if tau <= 0:
        return y
    for k in range(1, len(p)):
        h = t[k] - t[k - 1]
        al = np.exp(-h / tau)
        y[k] = al * y[k - 1] + (1 - al) * p[k - 1] + (p[k] - p[k - 1]) / h * (h - tau * (1 - al))
    return y


def sample_response(t, p, tm, tau):
    """Return (true pressure at tm, sensor dynamic output at tm)."""
    tm = np.clip(tm, t[0], t[-1])
    true = np.interp(tm, t, p)
    if tau <= 0:
        return true, true.copy()
    y = _state_at_nodes(t, p, tau)
    k = np.clip(np.searchsorted(t, tm + 1e-12, side="right") - 1, 0, len(t) - 2)
    s = tm - t[k]
    m = (p[k + 1] - p[k]) / (t[k + 1] - t[k])
    al = np.exp(-s / tau)
    return true, al * y[k] + (1 - al) * p[k] + m * (s - tau * (1 - al))


def check_rate(fs, dt):
    native = 1.0 / dt
    if fs > native * (1 + 1e-9):
        warnings.warn(f"fs={fs:g} Hz exceeds solver rate {native:g} Hz: interpolation adds no information; increase N")
    elif fs < native * (1 - 1e-9):
        warnings.warn(f"fs={fs:g} Hz is below solver rate {native:g} Hz and no anti-alias filter is modelled")
