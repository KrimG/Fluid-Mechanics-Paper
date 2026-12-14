"""Descriptive wave-speed summaries over D3-valid pairs.

Pairs that share a sensor, or are nested (S2-S3 inside S2-S4), are DEPENDENT observations. The summaries below are
descriptive only: no standard error, confidence interval or independence assumption is attached to them.
"""
import math

import numpy as np


def pooled_summary(speeds):
    v = np.asarray([s for s in speeds if s is not None], float)
    if v.size == 0:
        return {"n": 0, "mean_mps": None, "median_mps": None, "min_mps": None, "max_mps": None, "std_mps": None}
    if not np.all(np.isfinite(v)) or np.any(v <= 0):
        raise ValueError("speeds must be finite and > 0")
    return {"n": int(v.size), "mean_mps": float(v.mean()), "median_mps": float(np.median(v)),
            "min_mps": float(v.min()), "max_mps": float(v.max()),
            "std_mps": float(v.std(ddof=1)) if v.size > 1 else None}


def through_origin_speed(separations_m, abs_delays_s):
    """Least-squares fit |tau| = sep / c through the origin: c = sum(sep^2) / sum(sep * |tau|). Descriptive only."""
    s = np.asarray(separations_m, float)
    t = np.abs(np.asarray(abs_delays_s, float))
    if s.size == 0 or s.shape != t.shape:
        raise ValueError("need equal-length, non-empty arrays")
    if not (np.all(np.isfinite(s)) and np.all(np.isfinite(t))) or np.any(s <= 0) or np.any(t <= 0):
        raise ValueError("separations and delays must be finite and > 0")
    c = float(np.dot(s, s) / np.dot(s, t))
    resid = t - s / c
    return {"n": int(s.size), "speed_mps": c, "slope_s_per_m": 1.0 / c,
            "rms_delay_residual_s": float(math.sqrt(np.mean(resid ** 2)))}
