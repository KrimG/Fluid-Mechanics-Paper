"""Orifice-law echo estimator. Pure functions; no file I/O, no solver, no leak truth.

Inputs: pressure records of the pipe under test, records of the same sensors on the healthy pipe
(reference), sensor positions, pipe length, wave speed, valve closure start.

Physics: a quasi-steady orifice reflects  dp_r = -C (sqrt(1 + dp/P0) - 1)  of an incident step dp,
P0 = steady gauge pressure at the leak. For a candidate leak position xc, sensor k sees
  first arrival at delay 2 max(x_k - xc, 0)/a   (0 for sensors upstream of the leak)
  closed-valve copy at delay 2 (L - xc)/a
relative to its own healthy direct wave d_k. One common gain g >= 0 is solved in closed form.
"""
from __future__ import annotations

import numpy as np


def shape(dp, P0):
    return np.sqrt(np.maximum(1.0 + np.asarray(dp, float) / P0, 0.0)) - 1.0


class EchoScanner:
    def __init__(self, t, record, reference, x_s, L, a, t_vs, pre=(0.0, 0.9), lead=0.05, grid=None):
        t = np.asarray(t, float)
        record, reference = np.asarray(record, float), np.asarray(reference, float)
        x_s = np.asarray(x_s, float)
        if record.shape != reference.shape or record.shape != (len(x_s), len(t)):
            raise ValueError("record and reference must be (n_sensors, n_samples)")
        if not (np.isfinite(record).all() and np.isfinite(reference).all() and np.isfinite(t).all()):
            raise ValueError("NaN or Infinity in input")
        pm = (t >= pre[0]) & (t <= pre[1])
        if pm.sum() < 5:
            raise ValueError("pre-event window too short")
        self.t, self.x_s, self.L, self.a = t, x_s, float(L), float(a)
        self.P_pre = record[:, pm].mean(axis=1)
        if np.any(self.P_pre <= 0):
            raise ValueError("steady gauge pressure must be positive")
        self.d = reference - reference[:, pm].mean(axis=1)[:, None]
        e = (record - self.P_pre[:, None]) - self.d
        self.win = [(t >= t_vs + (L - x) / a - lead) & (t < t_vs + (L + x) / a) for x in x_s]
        if any(w.sum() < 5 for w in self.win):
            raise ValueError("a sensor window has fewer than 5 samples (record too short?)")
        self.e = [e[k, w] for k, w in enumerate(self.win)]
        self.sigma = float(np.sqrt(np.mean(e[:, pm] ** 2)))
        self.grid = np.arange(25.0, 975.5, 1.0) if grid is None else np.asarray(grid, float)
        order = np.argsort(x_s)
        self.P0 = np.interp(self.grid, x_s[order], self.P_pre[order])
        self._parts = None

    def _templates(self, k):
        tw = self.t[self.win[k]]
        s = 2.0 * np.maximum(self.x_s[k] - self.grid, 0.0) / self.a
        c = 2.0 * (self.L - self.grid) / self.a
        P0 = self.P0[:, None]
        first = shape(np.interp(tw[None, :] - s[:, None], self.t, self.d[k]), P0)
        copy = shape(np.interp(tw[None, :] - c[:, None], self.t, self.d[k]), P0)
        return -(first + copy)

    def _sums(self):
        if self._parts is None:
            te, tt, ee = [], [], []
            for k in range(len(self.x_s)):
                T = self._templates(k)
                te.append(T @ self.e[k])
                tt.append(np.einsum("ij,ij->i", T, T))
                ee.append(float(self.e[k] @ self.e[k]))
            self._parts = np.array(te), np.array(tt), np.array(ee)
        return self._parts

    def estimate(self, sensors=None):
        """sensors: indices to use (default all). Returns position, gain, statistic and the cost curve."""
        te, tt, ee = self._sums()
        idx = list(range(len(self.x_s))) if sensors is None else list(sensors)
        TE, TT, EE = te[idx].sum(0), tt[idx].sum(0), ee[idx].sum()
        g = np.where(TT > 0, np.maximum(TE, 0.0) / np.where(TT > 0, TT, 1.0), 0.0)
        cost = EE - g * np.maximum(TE, 0.0)
        i = int(np.argmin(cost))
        stat = float((EE - cost[i]) / max(self.sigma, 1.0) ** 2)   # 1 Pa floor for noise-free input
        return dict(x_hat=float(self.grid[i]), gain_Pa=float(g[i]), statistic=stat, P0_Pa=float(self.P0[i]), cost=cost)


def leak_diameter(gain_Pa, P0_Pa, rho, B, Cd, g=9.81):
    """Invert gain = (B K / 2) sqrt(rho g P0) for the orifice diameter (needs an assumed Cd)."""
    K = 2.0 * gain_Pa / (B * np.sqrt(rho * g * P0_Pa))
    return float(np.sqrt(4.0 * K / (np.pi * Cd * np.sqrt(2.0 * g))))


def fit_delay(t, e, d, win, P0_of_s, s_min=0.0, s_max=1.5, step=0.001):
    """Orifice-shape replacement for Stage 0 fit_echo on a given window: e ~ -g shape(d(t - s))."""
    t = np.asarray(t, float)
    m = (t >= win[0]) & (t < win[1])
    if m.sum() < 5:
        raise ValueError("window has fewer than 5 samples")
    tw, ew = t[m], np.asarray(e, float)[m]
    s = np.arange(s_min, s_max + step / 2, step)
    T = -shape(np.interp(tw[None, :] - s[:, None], t, d), np.asarray(P0_of_s(s))[:, None])
    te, tt = T @ ew, np.einsum("ij,ij->i", T, T)
    g = np.where(tt > 0, np.maximum(te, 0) / np.where(tt > 0, tt, 1), 0)
    cost = ew @ ew - g * np.maximum(te, 0)
    i = int(np.argmin(cost))
    if 0 < i < len(s) - 1:                                    # parabolic sub-step refinement
        y0, y1, y2 = cost[i - 1:i + 2]
        den = y0 - 2 * y1 + y2
        off = 0.5 * (y0 - y2) / den if den > 0 else 0.0
    else:
        off = 0.0
    return dict(s=float(s[i] + off * step), g=float(g[i]))
