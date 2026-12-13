"""Error statistics. Uses truth, so only the validation side imports this."""
import numpy as np


def summarize(est, truth, L):
    e = np.asarray(est, float) - np.asarray(truth, float)
    a = np.abs(e)
    return dict(n=len(e), bias_m=float(e.mean()), mae_m=float(a.mean()), rmse_m=float(np.sqrt(np.mean(e ** 2))),
                median_abs_m=float(np.median(a)), p95_abs_m=float(np.percentile(a, 95)),
                max_abs_m=float(a.max()), mean_rel_error_pct=float(100 * a.mean() / L))


def wilson_interval(k, n, z=1.959964):
    """Two-sided 95 % Wilson score interval for a binomial proportion k/n (uses counts only)."""
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return float(c - h), float(c + h)
