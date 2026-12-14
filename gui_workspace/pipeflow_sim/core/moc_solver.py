"""
moc_solver.py
Responsibility: time marching of the Method of Characteristics (Courant = 1, discharge form).
Contains NO plotting, NO file output.

INDEXING CONVENTION
  nodes i = 0..N, x_i = i dx   (i=0 reservoir, i=N valve, i=j_leak leak node)
  time levels n = 0..n_steps, t_n = n dt
  H[n,i]   head (m, gauge)
  Qa[n,i]  flow in reach i-1 arriving at node i   (upstream-side flow)
  Qb[n,i]  flow in reach i leaving node i         (downstream-side flow)
           Qa == Qb everywhere except at the leak node:  Qa[:,j] - Qb[:,j] = Q_leak
  Q positive in +x (towards the valve).

CHARACTERISTICS (audit C2/C3, discharge form)
  C+ :  C_P(i) = H[i-1] + B Qb[i-1] - R Qb[i-1]|Qb[i-1]|
  C- :  C_M(i) = H[i+1] - B Qa[i+1] + R Qa[i+1]|Qa[i+1]|
  interior: H = (C_P + C_M)/2,  Q = (C_P - C_M)/(2B)
"""
from dataclasses import dataclass, field
import numpy as np
from .hydraulic_parameters import HydraulicParameters, G
from .steady_state import SteadyState, steady_state_valve_side
from .boundary_conditions import valve_opening, valve_boundary, reservoir_boundary
from .leak_model import leak_node


@dataclass
class MOCResult:
    p: HydraulicParameters
    t: np.ndarray               # (nt,)
    x: np.ndarray               # (N+1,)
    H: np.ndarray               # (nt, N+1)
    Qa: np.ndarray              # (nt, N+1)
    Qb: np.ndarray              # (nt, N+1)
    Q_leak: np.ndarray          # (nt,)
    H_leak: np.ndarray          # (nt,)
    tau: np.ndarray             # (nt,)  valve relative opening
    H_res: np.ndarray           # (nt,)  reservoir head boundary
    steady: SteadyState
    flags: dict = field(default_factory=dict)

    # ---- derived arrays ----
    @property
    def P(self):                # Pa gauge
        return self.p.rho * G * self.H

    @property
    def V_up(self):
        return self.Qa / self.p.A

    @property
    def V_dn(self):
        return self.Qb / self.p.A

    @property
    def Q_leak_up(self):        # flow arriving at leak node
        return self.Qa[:, self.p.j_leak]

    @property
    def Q_leak_dn(self):        # flow leaving leak node
        return self.Qb[:, self.p.j_leak]

    @property
    def Q_in(self):
        return self.Qb[:, 0]

    @property
    def Q_valve(self):
        return self.Qa[:, -1]


def run_moc(p: HydraulicParameters, steady: SteadyState = None, reservoir_head=None, tau_fn=None) -> MOCResult:
    """reservoir_head: callable t -> head (default: constant steady H_res).
       tau_fn: callable t -> opening (default: linear closure from p)."""
    p.validate()
    st = steady if steady is not None else steady_state_valve_side(p)
    N, j = p.N, p.j_leak
    B, R, dt = p.B, p.R, p.dt
    n_steps = int(round(p.t_end / dt))
    nt = n_steps + 1
    if reservoir_head is None:
        H_res0 = st.H_res
        reservoir_head = lambda t: H_res0
    if tau_fn is None:
        tau_fn = lambda t: valve_opening(t, p.valve_closure_start, p.valve_closure_time)

    H = np.empty((nt, N + 1)); Qa = np.empty_like(H); Qb = np.empty_like(H)
    Q_leak = np.zeros(nt); H_leak = np.full(nt, np.nan); tau = np.ones(nt); H_res = np.empty(nt)
    f_valve = np.zeros(nt, bool); f_leak_sup = np.zeros(nt, bool)
    H[0], Qa[0], Qb[0] = st.H, st.Qa, st.Qb
    Q_leak[0] = st.Q_leak
    if p.leak_enabled:
        H_leak[0] = st.H[j]
    H_res[0] = st.H[0]
    tau[0] = tau_fn(0.0)
    Cv0 = st.Cv0

    for n in range(1, nt):
        t = n * dt
        Hp, Qap, Qbp = H[n - 1], Qa[n - 1], Qb[n - 1]
        CP = Hp[:-1] + B * Qbp[:-1] - R * Qbp[:-1] * np.abs(Qbp[:-1])     # node k+1
        CM = Hp[1:] - B * Qap[1:] + R * Qap[1:] * np.abs(Qap[1:])          # node k
        Hn, Qan, Qbn = H[n], Qa[n], Qb[n]
        Hn[1:N] = 0.5 * (CP[: N - 1] + CM[1: N])
        Qan[1:N] = Qbn[1:N] = (CP[: N - 1] - CM[1: N]) / (2.0 * B)
        if p.leak_enabled:
            hL, qu, qd, qL, sup = leak_node(CP[j - 1], CM[j], B, p.K_L, p.H_ext, p.leak_inflow_allowed)
            Hn[j], Qan[j], Qbn[j] = hL, qu, qd
            Q_leak[n], H_leak[n], f_leak_sup[n] = qL, hL, sup
        h0, q0 = reservoir_boundary(reservoir_head(t), CM[0], B)
        Hn[0] = h0; Qan[0] = Qbn[0] = q0; H_res[n] = h0
        tau[n] = tau_fn(t)
        Cv = Cv0 * tau[n] ** 2
        hN, qN, viol = valve_boundary(CP[N - 1], B, Cv)
        Hn[N] = hN; Qan[N] = Qbn[N] = qN; f_valve[n] = viol

    Hmin = H.min(axis=1)
    flags = dict(
        valve_CP_nonpositive=f_valve,
        leak_inflow_suppressed=f_leak_sup,
        head_below_vapour=Hmin < p.H_vap,
        mach_exceeded=(np.abs(Qb).max(axis=1) / p.A / p.a) > p.mach_flag,
        H_min=Hmin,
        nan_or_inf=bool(~np.isfinite(H).all() or ~np.isfinite(Qa).all() or ~np.isfinite(Qb).all()),
        courant=p.courant,
    )
    return MOCResult(p, np.arange(nt) * dt, p.x, H, Qa, Qb, Q_leak, H_leak, tau, H_res, st, flags)
