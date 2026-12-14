"""Baseline statistics from the pre-event record. The model fit itself uses unfiltered samples."""
import numpy as np


def noise_std(t, y, event_start_s):
    """Pooled within-sensor standard deviation before the valve moves."""
    pre = y[:, t < event_start_s]
    if pre.shape[1] < 20:
        raise ValueError("at least 20 pre-event samples are needed to estimate noise")
    return float(np.sqrt(np.mean(pre.var(axis=1, ddof=1))))
