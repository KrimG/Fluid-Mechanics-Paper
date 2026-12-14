"""
boundary_conditions.py
Responsibility: reservoir (x=0) and valve (x=L) boundaries, valve opening law.
Discharge convention (H, Q), Q positive in +x (towards the valve).
"""
import math


def valve_opening(t, t_start, Tc):
    """Relative opening tau(t). Tc=None: no movement; Tc<=0: instantaneous (tau=0 for t>t_start);
    otherwise linear 1 -> 0 over Tc."""
    if Tc is None or t <= t_start:
        return 1.0
    if Tc <= 0.0:
        return 0.0
    return max(0.0, 1.0 - (t - t_start) / Tc)


def reservoir_boundary(H_res, C_M, B):
    """x=0:  H_P = H_res(t); Q_P = (H_P - C_M)/B   (C- characteristic)."""
    return H_res, (H_res - C_M) / B


def valve_boundary(C_P, B, C_v):
    """x=L, valve to atmosphere:  Q_P^2 = C_v H_P,  H_P = C_P - B Q_P.
    Positive root (stable form):  Q_P = 2 C_v C_P / (B C_v + sqrt((B C_v)^2 + 4 C_v C_P)).
    Returns (H_P, Q_P, violation_flag). If C_P <= 0: Q_P = 0 and violation flagged (C6)."""
    if C_v <= 0.0:                    # closed valve
        return C_P, 0.0, False
    if C_P <= 0.0:                    # no admissible outflow root
        return C_P, 0.0, True
    bc = B * C_v
    Q = 2.0 * C_v * C_P / (bc + math.sqrt(bc * bc + 4.0 * C_v * C_P))
    return C_P - B * Q, Q, False
