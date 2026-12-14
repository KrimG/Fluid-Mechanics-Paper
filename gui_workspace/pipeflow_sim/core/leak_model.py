"""
leak_model.py
Responsibility: the internal leak node (Phase 1 audit C4) and the linear
leak reflection theory (C5). Array-capable (works on scalars and ndarrays).

Node equations (signed orifice law):
    S = C_P + C_M - 2 H_ext,  beta = B K_L
    s = [-beta + sqrt(beta^2 + 8|S|)]/4  = 2|S| / (beta + sqrt(beta^2 + 8|S|))   (stable form)
    h = sgn(S) s^2, H = H_ext + h, Q_L = K_L sgn(S) s
    Q_up = (C_P - H)/B   (flow arriving from reach j-1)
    Q_dn = (H - C_M)/B   (flow leaving into reach j)
Outflow-only option: if S < 0, Q_L = 0 and H = (C_P + C_M)/2.
"""
import numpy as np


def leak_node(C_P, C_M, B, K_L, H_ext=0.0, allow_inflow=False):
    C_P = np.asarray(C_P, dtype=float)
    C_M = np.asarray(C_M, dtype=float)
    S = C_P + C_M - 2.0 * H_ext
    absS = np.abs(S)
    beta = B * K_L
    root = np.sqrt(beta * beta + 8.0 * absS)
    denom = beta + root
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(denom > 0.0, 2.0 * absS / denom, 0.0)
    sgn = np.where(S >= 0.0, 1.0, -1.0)
    H_leak = H_ext + sgn * s * s
    Q_L = K_L * sgn * s
    suppressed = np.zeros_like(S, dtype=bool)
    if not allow_inflow:
        suppressed = S < 0.0
        H_leak = np.where(suppressed, 0.5 * (C_P + C_M), H_leak)
        Q_L = np.where(suppressed, 0.0, Q_L)
    Q_up = (C_P - H_leak) / B
    Q_dn = (H_leak - C_M) / B
    if H_leak.ndim == 0:
        return float(H_leak), float(Q_up), float(Q_dn), float(Q_L), bool(suppressed)
    return H_leak, Q_up, Q_dn, Q_L, suppressed


def leak_linear_coefficients(B, Q_L0, h_L0):
    """Linear (small-amplitude) leak theory, audit C5.
    G_L = dQ_L/dH = Q_L0/(2 h_L0), zeta = B G_L/2, R_L = -zeta/(1+zeta), T_L = 1/(1+zeta).
    h_L0 = H_L0 - H_ext.  Returns (zeta, R_L, T_L)."""
    G_L = Q_L0 / (2.0 * h_L0)
    zeta = B * G_L / 2.0
    return zeta, -zeta / (1.0 + zeta), 1.0 / (1.0 + zeta)


def valve_linear_reflection(B, Q_v0, H_v0):
    """R_v = (1 - B G_v)/(1 + B G_v), G_v = Q_v0/(2 H_v0)  (derived in audit, used for reference only)."""
    Gv = Q_v0 / (2.0 * H_v0)
    return (1.0 - B * Gv) / (1.0 + B * Gv)
