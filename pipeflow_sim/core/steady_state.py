"""
steady_state.py
Responsibility: initial steady state, per-reach convention (audit C7).

Per-reach friction drop:  H_{i+1} = H_i - R Q_reach^2.
Valve-side parametrization (explicit): given Q2 and H_end,
    H_L = H_end + (N-j) R Q2^2,  Q_L = K_L sqrt(H_L - H_ext),  Q1 = Q2 + Q_L,
    H_res = H_L + j R Q1^2,       Cv0 = Q2^2 / H_end   (so that Q^2 = Cv H at the valve).
Inlet-side parametrization (one root, brentq) is provided as an independent cross-check.

Array convention (same as the solver):
    Qa[i] = flow in reach i-1 arriving at node i  (upstream-side flow)
    Qb[i] = flow in reach i leaving node i        (downstream-side flow)
    Qa[0]=Qb[0], Qa[N]=Qb[N]; Qa[j]!=Qb[j] only at the leak node.
"""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq
from .hydraulic_parameters import HydraulicParameters


@dataclass
class SteadyState:
    H: np.ndarray
    Qa: np.ndarray
    Qb: np.ndarray
    Q1: float
    Q2: float
    H_leak: float
    Q_leak: float
    H_res: float
    Cv0: float


def _profile(p: HydraulicParameters, Q1, Q2, H_end):
    N, j, R = p.N, p.j_leak, p.R
    H = np.empty(N + 1)
    Qa = np.empty(N + 1)
    Qb = np.empty(N + 1)
    if p.leak_enabled:
        H[N] = H_end
        for i in range(N - 1, j - 1, -1):          # downstream of (and including) leak node
            H[i] = H[i + 1] + R * Q2 * Q2
        for i in range(j - 1, -1, -1):             # upstream of the leak
            H[i] = H[i + 1] + R * Q1 * Q1
        Qa[:] = Q2
        Qb[:] = Q2
        Qa[: j + 1] = Q1                           # nodes 0..j receive Q1 from upstream
        Qb[:j] = Q1                                # nodes 0..j-1 send Q1 downstream
    else:
        H[N] = H_end
        for i in range(N - 1, -1, -1):
            H[i] = H[i + 1] + R * Q2 * Q2
        Qa[:] = Q2
        Qb[:] = Q2
    return H, Qa, Qb


def steady_state_valve_side(p: HydraulicParameters) -> SteadyState:
    Q2, H_end = p.Q2, p.H_end
    if p.leak_enabled:
        H_L = H_end + (p.N - p.j_leak) * p.R * Q2 * Q2
        h_L = H_L - p.H_ext
        if h_L <= 0:
            raise ValueError("leak head not above H_ext: no outflow leak in steady state")
        Q_L = p.K_L * np.sqrt(h_L)
    else:
        H_L, Q_L = H_end, 0.0
    Q1 = Q2 + Q_L
    H, Qa, Qb = _profile(p, Q1, Q2, H_end)
    return SteadyState(H, Qa, Qb, Q1, Q2, float(H[p.j_leak]) if p.leak_enabled else float("nan"),
                       Q_L, float(H[0]), Q2 * Q2 / H_end)


def steady_state_inlet_side(p: HydraulicParameters, Q1: float, H_end: float) -> SteadyState:
    """Given the inlet flow Q1 and valve head H_end solve for the leak head (unique root)."""
    if not p.leak_enabled:
        return steady_state_valve_side(p.replace(V0=Q1 / p.A, H_end=H_end))
    k = p.N - p.j_leak

    def F(H_L):
        Q2 = Q1 - p.K_L * np.sqrt(H_L - p.H_ext)
        return H_L - H_end - k * p.R * Q2 * Q2

    lo = p.H_ext
    hi = p.H_ext + (Q1 / p.K_L) ** 2            # Q2 = 0 at this head
    if F(lo) * F(hi) > 0:
        raise ValueError("no bracketed root: inputs inconsistent (Q2 would be <= 0)")
    H_L = brentq(F, lo, hi, xtol=1e-14, rtol=1e-14)
    Q_L = p.K_L * np.sqrt(H_L - p.H_ext)
    Q2 = Q1 - Q_L
    H, Qa, Qb = _profile(p, Q1, Q2, H_end)
    return SteadyState(H, Qa, Qb, Q1, Q2, float(H_L), Q_L, float(H[0]), Q2 * Q2 / H_end)
