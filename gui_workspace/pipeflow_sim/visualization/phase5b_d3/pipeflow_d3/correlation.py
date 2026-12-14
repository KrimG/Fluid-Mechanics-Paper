"""Normalised cross-correlation of one leading-sensor template against another sensor.

LAG SIGN CONVENTION: for the ordered pair (A, B), lag = t_B - t_A.
  lag > 0: B receives the transient LATER than A.   lag < 0: B receives it EARLIER than A.

The lag is a property of sensor separation and wave speed. It is NOT a leak position.
"""
import numpy as np


class SignalError(ValueError):
    pass


def check_arrays(t, *xs):
    t = np.asarray(t, float)
    if t.ndim != 1 or t.size < 3 or not np.all(np.isfinite(t)):
        raise SignalError("time must be a finite 1-D array with at least 3 samples")
    d = np.diff(t)
    if np.any(d <= 0) or np.ptp(d) > 1e-6 * d.mean():
        raise SignalError("time must be strictly increasing and uniform")
    for x in xs:
        x = np.asarray(x)
        if x.shape != t.shape:
            raise SignalError("signal and time lengths differ")
        if not np.all(np.isfinite(x)):
            raise SignalError("signal contains NaN or inf")


def feature(x, dt):
    """Central-difference time derivative (no half-sample shift)."""
    return np.gradient(np.asarray(x, float), dt)


def pearson(u, v):
    u = u - u.mean()
    v = v - v.mean()
    den = np.sqrt(np.dot(u, u) * np.dot(v, v))
    return float(np.dot(u, v) / den) if den > 0 else 0.0


def ncc_curve(lead, follow, i0, n, max_lag_n, follow_valid):
    """rho[k] = corr(lead[i0:i0+n], follow[i0+k:i0+k+n]), k in [-max_lag_n, max_lag_n].
    NaN where the shifted window leaves the record or holds invalid samples."""
    tmpl = lead[i0:i0 + n]
    lags = np.arange(-max_lag_n, max_lag_n + 1)
    rho = np.full(lags.size, np.nan)
    for j, k in enumerate(lags):
        a = i0 + k
        if a >= 0 and a + n <= follow.size and follow_valid[a:a + n].all():
            rho[j] = pearson(tmpl, follow[a:a + n])
    return lags, rho


def analyse_peak(lags, rho, dt, exclusion_s):
    """Best positive peak, parabolic sub-sample refinement and the strongest competitor outside the exclusion zone."""
    if not np.any(np.isfinite(rho)):
        raise SignalError("no usable lag (all shifted windows invalid or outside the record)")
    j = int(np.nanargmax(rho))
    peak = float(rho[j])
    at_edge = j == 0 or j == rho.size - 1 or not (np.isfinite(rho[j - 1]) and np.isfinite(rho[j + 1]))
    frac = 0.0
    if not at_edge:
        den = rho[j - 1] - 2 * rho[j] + rho[j + 1]
        if den < 0:
            frac = float(np.clip(0.5 * (rho[j - 1] - rho[j + 1]) / den, -0.5, 0.5))
    outside = np.where(np.abs(lags - lags[j]) * dt > exclusion_s + 1e-12, rho, np.nan)
    if np.any(np.isfinite(outside)):
        m = int(np.nanargmax(outside))
        second, second_lag = float(outside[m]), float(lags[m] * dt)
    else:
        second, second_lag = float("nan"), float("nan")
    return {"lag_s": float((lags[j] + frac) * dt), "peak_corr": peak, "at_edge": bool(at_edge),
            "second_corr": second, "second_lag_s": second_lag,
            "n_excluded_lags": int(np.sum(~np.isfinite(rho)))}
