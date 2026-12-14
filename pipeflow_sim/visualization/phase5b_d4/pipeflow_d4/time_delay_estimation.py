"""Sub-sample peak interpolation of a cross-correlation curve (three-point parabola).

LAG SIGN CONVENTION (inherited from D3): for the ordered pair (A, B), lag = t_B - t_A.
  lag < 0: B receives the transient EARLIER than A.   lag > 0: B receives it LATER than A.

The curve is taken exactly as D3 wrote it (lag axis already in the pair convention, possibly descending).
This module does not decide whether a pair is valid; D3 remains authoritative for that.
"""
import numpy as np


class CurveError(ValueError):
    """The correlation curve cannot be interpreted."""


def clean_curve(lags, rho):
    """Validate and return (lags, rho) as float arrays sorted by ascending lag.

    rho may contain NaN (windows that D3 excluded); +/-inf is rejected. The lag axis must be finite and strictly
    monotonic (ascending or descending, uniform or not).
    """
    lags = np.asarray(lags, float)
    rho = np.asarray(rho, float)
    if lags.ndim != 1 or rho.ndim != 1 or lags.shape != rho.shape:
        raise CurveError("lags and correlation must be 1-D arrays of equal length")
    if lags.size < 3:
        raise CurveError("at least 3 points are needed")
    if not np.all(np.isfinite(lags)):
        raise CurveError("lag axis contains NaN or inf")
    if np.any(np.isinf(rho)):
        raise CurveError("correlation contains inf")
    if not np.any(np.isfinite(rho)):
        raise CurveError("correlation has no finite value")
    d = np.diff(lags)
    if np.all(d > 0):
        return lags.copy(), rho.copy()
    if np.all(d < 0):
        return lags[::-1].copy(), rho[::-1].copy()
    raise CurveError("lag axis must be strictly monotonic")


def parabola_vertex(x0, y0, x1, y1, x2, y2):
    """Vertex of the parabola through three points with x0 < x1 < x2 (non-uniform spacing allowed).

    Returns (x_vertex, y_vertex, curvature_a) where y = y1 + b u + a u^2 with u = x - x1.
    Raises CurveError if the parabola is not concave (a >= 0).
    """
    u0, u2 = x0 - x1, x2 - x1
    det = u0 * u2 * (u2 - u0)
    b = ((y0 - y1) * u2 ** 2 - (y2 - y1) * u0 ** 2) / det
    a = (u0 * (y2 - y1) - u2 * (y0 - y1)) / det
    if not a < 0:
        raise CurveError("three points do not form a concave parabola")
    u = -b / (2.0 * a)
    return float(x1 + u), float(y1 - b * b / (4.0 * a)), float(a)


def parabolic_peak(lags, rho):
    """Locate the correlation maximum and refine it with a three-point parabola.

    status: "interpolated" - refined between grid points
            "boundary"     - maximum on the edge of the curve or next to an excluded (NaN) lag; NOT refined
            "degenerate"   - the three points are flat / not concave; NOT refined
    Returned lag_s is the refined lag for "interpolated" and the grid lag otherwise.
    """
    x, y = clean_curve(lags, rho)
    j = int(np.nanargmax(y))
    out = {"status": "", "grid_index": j, "grid_lag_s": float(x[j]), "peak_corr_grid": float(y[j]),
           "lag_s": float(x[j]), "peak_corr_interp": float(y[j]), "offset_s": 0.0, "curvature": None,
           "interpolated": False}
    if j == 0 or j == x.size - 1 or not (np.isfinite(y[j - 1]) and np.isfinite(y[j + 1])):
        out["status"] = "boundary"
        return out
    try:
        xv, yv, a = parabola_vertex(x[j - 1], y[j - 1], x[j], y[j], x[j + 1], y[j + 1])
    except CurveError:
        out["status"] = "degenerate"
        return out
    if not (x[j - 1] <= xv <= x[j + 1]):          # cannot happen for a true local maximum; guard anyway
        out["status"] = "degenerate"
        return out
    out.update({"status": "interpolated", "lag_s": xv, "peak_corr_interp": yv, "offset_s": xv - float(x[j]),
                "curvature": a, "interpolated": True})
    return out
