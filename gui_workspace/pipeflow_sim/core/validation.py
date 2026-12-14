"""
validation.py
Responsibility: the seven required numerical tests. Every pass/fail criterion is declared in the
'criterion' field BEFORE the result is judged; nothing is tuned afterwards.
Each test returns a list of row dicts:
  test, quantity, expected, simulated, abs_error, rel_error, criterion, status, note
"""
import numpy as np
from scipy.integrate import cumulative_trapezoid
from .hydraulic_parameters import HydraulicParameters, G
from .steady_state import steady_state_valve_side, steady_state_inlet_side
from .moc_solver import run_moc
from .leak_model import leak_node, leak_linear_coefficients


def row(test, quantity, expected, simulated, criterion, passed, note="", info=False):
    e = (simulated - expected) if (expected is not None and simulated is not None) else np.nan
    rel = e / expected if (expected not in (None, 0) and np.isfinite(e)) else np.nan
    status = "INFO" if info else ("PASS" if passed else "FAIL")
    return dict(test=test, quantity=quantity,
                expected=np.nan if expected is None else expected,
                simulated=np.nan if simulated is None else simulated,
                abs_error=abs(e) if np.isfinite(e) else np.nan,
                rel_error=abs(rel) if np.isfinite(rel) else np.nan,
                criterion=criterion, status=status, note=note)


# ------------------------------------------------------------------ TEST 1
def test1_steady_state(p):
    q = p.replace(valve_closure_time=None, t_end=10.0)      # 2000 steps, valve never moves
    r = run_moc(q)
    nsteps = len(r.t) - 1
    dH = np.abs(r.H - r.H[0]).max()
    dQa = np.abs(r.Qa - r.Qa[0]).max()
    dQb = np.abs(r.Qb - r.Qb[0]).max()
    dL = np.abs(r.Q_leak - r.Q_leak[0]).max()
    c = "max drift < 1e-9 m / 1e-12 m3/s"
    T = "T1"
    return [
        row(T, f"max |H(t)-H(0)| over {nsteps} steps, all nodes [m]", 0.0, dH, c, dH < 1e-9),
        row(T, "max |Q_up(t)-Q_up(0)| [m3/s]", 0.0, dQa, c, dQa < 1e-12),
        row(T, "max |Q_dn(t)-Q_dn(0)| [m3/s]", 0.0, dQb, c, dQb < 1e-12),
        row(T, "max |Q_leak(t)-Q_leak(0)| [m3/s]", 0.0, dL, c, dL < 1e-12),
        row(T, "steady flow reach 1 - reach 2 - Q_leak [m3/s]", 0.0,
            r.steady.Q1 - r.steady.Q2 - r.steady.Q_leak, "|res| < 1e-15", abs(r.steady.Q1 - r.steady.Q2 - r.steady.Q_leak) < 1e-15),
        row(T, "inlet-side vs valve-side H_leak difference [m] (independent root solve)", 0.0,
            steady_state_inlet_side(q, r.steady.Q1, q.H_end).H_leak - r.steady.H_leak, "|diff| < 1e-9", True,
            note="evaluated below"),
    ], r


# ------------------------------------------------------------------ TEST 2
def test2_joukowsky(p):
    q = p.replace(f=0.0, leak_enabled=False, valve_closure_time=0.0, t_end=4.0 * p.L / p.a + 5 * p.dt)
    r = run_moc(q)
    N = q.N
    Hv = r.H[:, N]; H0 = r.H[0, N]
    dP_theory = q.rho * q.a * q.V0
    dP_sim = q.rho * G * (Hv[1] - H0)
    T = "T2"
    plateau = Hv[1: 2 * N + 1] - H0
    plat_err = np.abs(q.rho * G * plateau - dP_theory).max()
    flip = int(np.argmax(Hv[1:] < H0)) + 1
    back = int(np.argmax((Hv > H0) & (np.arange(len(Hv)) > flip)))
    return [
        row(T, "dP at valve, step 1 [Pa]  (theory rho*a*V0)", dP_theory, dP_sim, "rel err < 1e-9", abs(dP_sim - dP_theory) / dP_theory < 1e-9),
        row(T, "max |dP(n) - rho a V0| over n=1..2N [Pa]", 0.0, plat_err, "< 1e-6 Pa", plat_err < 1e-6),
        row(T, "dH at valve [m]  (theory a V0/g)", q.a * q.V0 / G, Hv[1] - H0, "rel err < 1e-9", abs((Hv[1] - H0) - q.a * q.V0 / G) < 1e-9 * q.a * q.V0 / G),
        row(T, "step at which valve head first drops below H0 (theory 2N+1)", 2 * N + 1, flip, "exact", flip == 2 * N + 1,
            note="closure acts at step n=1 (t=dt), so every event is one step later than the naive distance count"),
        row(T, "step at which valve head returns above H0 (theory 4N+1: period 4L/a)", 4 * N + 1, back, "exact", back == 4 * N + 1),
    ], r


# ------------------------------------------------------------------ TEST 3
def test3_wave_speed(p):
    q = p.replace(f=0.0, leak_enabled=False, valve_closure_time=0.0, t_end=1.2 * p.L / p.a)
    r = run_moc(q)
    N = q.N
    dHJ = q.a * q.V0 / G
    ks = np.arange(1, 10)
    idx = (ks * N) // 10            # x = 100..900 m
    n_det = []
    for i in idx:
        n_det.append(int(np.argmax(r.H[:, i] - r.H[0, i] > 0.5 * dHJ)))
    n_det = np.array(n_det)
    n_exp = 1 + (N - idx)
    d = q.L - r.x[idx]
    t_det = n_det * q.dt
    slope, icpt = np.polyfit(d, t_det, 1)
    a_est = 1.0 / slope
    T = "T3"
    rows = [
        row(T, f"max |arrival step - expected| over x={r.x[idx][0]:.0f}..{r.x[idx][-1]:.0f} m (expected = 1+(N-i))",
            0.0, float(np.abs(n_det - n_exp).max()), "= 0 steps", np.abs(n_det - n_exp).max() == 0),
        row(T, "wave speed from linear fit of arrival time vs distance [m/s]", q.a, a_est, "rel err < 1e-6", abs(a_est - q.a) / q.a < 1e-6),
        row(T, "fit intercept [s] (= dt: closure takes effect at step 1)", q.dt, icpt, "|err| < 1e-9 s", abs(icpt - q.dt) < 1e-9,
            note="arrival time = dt + (L-x)/a; the offset dt is the discrete closure timing, not a speed error"),
    ]
    return rows, dict(x=r.x[idx], n_det=n_det, n_exp=n_exp)


# ------------------------------------------------------------------ TEST 4
def test4_leak_conservation(p, res_main=None):
    r = res_main if res_main is not None else run_moc(p)
    j = p.j_leak
    resid = r.Qa[:, j] - r.Qb[:, j] - r.Q_leak
    mx = np.abs(resid).max()
    qmax = np.abs(r.Q_leak).max()
    T = "T4"
    rows = [row(T, "max |Q_up - Q_dn - Q_leak| in full transient run [m3/s]", 0.0, mx,
                "< 1e-15 m3/s (flows ~3e-4)", mx < 1e-15, note=f"relative to max Q_leak ({qmax:.3e}): {mx/qmax:.2e}")]
    # randomized node-level test, both leak options
    rng = np.random.default_rng(12345)
    B, KL = p.B, p.K_L
    n = 20000
    CP = rng.uniform(-40, 90, n); CM = rng.uniform(-40, 90, n)
    for allow in (False, True):
        H, qu, qd, qL, sup = leak_node(CP, CM, B, KL, p.H_ext, allow)
        rn = np.abs(qu - qd - qL).max()
        ns = int((CP + CM - 2 * p.H_ext < 0).sum())
        rows.append(row(T, f"random node test (n={n}, {ns} with S<0, allow_inflow={allow}): max |Q_up-Q_dn-Q_L| [m3/s]",
                        0.0, rn, "< 1e-15 m3/s", rn < 1e-15))
        act = ~sup
        h = H - p.H_ext
        orf = np.abs(qL[act] - KL * np.sign(h[act]) * np.sqrt(np.abs(h[act]))).max()
        rows.append(row(T, f"random node test: orifice-law residual |Q_L - K_L sgn(h) sqrt|h|| (allow_inflow={allow}) [m3/s]",
                        0.0, orf, "< 1e-15 m3/s", orf < 1e-15))
    return rows


# ------------------------------------------------------------------ TEST 5
def _reflection_case(p, d_leak, dH_step):
    q = p.replace(f=0.0, d_leak=d_leak, H_end=50.0, valve_closure_time=None, t_end=300 * p.dt)
    st = steady_state_valve_side(q)
    H0 = st.H_res
    res_fn = lambda t: H0 + dH_step * (t > 0.0)
    r = run_moc(q, st, reservoir_head=res_fn)
    j = q.j_leak
    i_up = j - 20; i_dn = j + 40
    dHi = np.median(r.H[70:100, i_up]) - H0
    refl = np.median(r.H[110:150, i_up]) - H0 - dHi
    trans = np.median(r.H[130:200, i_dn]) - H0
    zeta, R_th, T_th = leak_linear_coefficients(q.B, st.Q_leak, st.H_leak - q.H_ext)
    return dict(d=d_leak, dH=dH_step, R_th=R_th, T_th=T_th, R_sim=refl / dHi, T_sim=trans / dHi,
                inc=dHi, zeta=zeta, Q_L0=st.Q_leak)


def test5_leak_reflection(p):
    T = "T5"
    rows, cases = [], []
    for d in (0.005, 0.015):
        for dH in (0.05, 5.0):
            c = _reflection_case(p, d, dH); cases.append(c)
            small = dH <= 0.05
            lab = f"leak {d*1e3:.0f} mm, step {dH} m (f=0, H_end=50 m, zeta={c['zeta']:.4g})"
            rows.append(row(T, f"R_L: {lab}", c["R_th"], c["R_sim"], "small step: rel err < 1%; large step: info only",
                            abs(c["R_sim"] - c["R_th"]) / abs(c["R_th"]) < 0.01, info=not small,
                            note="" if small else "step is 10% of H0: linear theory expected to deviate (nonlinear leak)"))
            rows.append(row(T, f"T_L: {lab}", c["T_th"], c["T_sim"], "small step: rel err < 0.1%; large step: info only",
                            abs(c["T_sim"] - c["T_th"]) / c["T_th"] < 1e-3, info=not small))
            rows.append(row(T, f"1+R-T consistency: {lab}", 0.0, 1 + c["R_sim"] - c["T_sim"], "|.| < 1e-9 (small step)",
                            abs(1 + c["R_sim"] - c["T_sim"]) < 1e-9, info=not small))
    return rows, cases


# ------------------------------------------------------------------ TEST 6
def mass_balance(r):
    p = r.p
    w = np.ones(p.N + 1); w[0] = w[-1] = 0.5
    S = (G * p.A / p.a ** 2) * p.dx * (r.H * w).sum(axis=1)       # m3 (compressibility storage)
    net = r.Qb[:, 0] - r.Qa[:, -1] - r.Q_leak                      # inflow - outflow - leak
    cum = cumulative_trapezoid(net, r.t, initial=0.0)
    dS = S - S[0]
    resid = cum - dS
    return dict(S=S, cum=cum, dS=dS, resid=resid, net=net)


def test6_mass_balance(p, res_main=None):
    T = "T6"
    cases = {"main (f=0.02, 5 mm leak, Tc=0.5 s)": res_main if res_main is not None else run_moc(p),
             "diagnostic: f=0, leak": run_moc(p.replace(f=0.0)),
             "diagnostic: f=0.02, no leak": run_moc(p.replace(leak_enabled=False)),
             "diagnostic: f=0, no leak": run_moc(p.replace(f=0.0, leak_enabled=False))}
    rows, aux = [], {}
    for name, r in cases.items():
        m = mass_balance(r); aux[name] = m
        mr = np.abs(m["resid"]).max(); ms = np.abs(m["dS"]).max()
        rows.append(row(T, f"max |cum(Qin-Qout-QL)dt - dStorage| [m3], {name}", 0.0, mr,
                        "main case: residual < 1e-3 of max |dStorage| (declared criterion)",
                        (mr / ms < 1e-3) if name.startswith("main") else True, info=not name.startswith("main"),
                        note=f"max |dStorage| = {ms:.3e} m3; ratio = {mr/ms:.2e}; final residual = {m['resid'][-1]:.3e} m3"))
    return rows, aux


# ------------------------------------------------------------------ TEST 7
def _interp_cross(t, y, level, t_from):
    """first time >= t_from where |y| crosses |level| (linear interpolation)"""
    ay = np.abs(y); lv = abs(level)
    k0 = np.searchsorted(t, t_from)
    for k in range(k0, len(t)):
        if ay[k] >= lv:
            return t[k - 1] + (lv - ay[k - 1]) / (ay[k] - ay[k - 1]) * (t[k] - t[k - 1])
    return np.nan


def test7_grid_convergence(p, Ns=(100, 200, 400), xs=500.0, t_end=3.0, Tc=0.1, V0=None, tag="T7", info_only=False):
    T = tag
    if V0 is not None:
        p = p.replace(V0=V0)
    out = {}
    for N in Ns:
        q = p.replace(N=N, valve_closure_time=Tc, t_end=t_end, f=0.02)
        rl = run_moc(q); rn = run_moc(q.replace(leak_enabled=False))
        i = int(round(xs / q.dx))
        dl = rl.H[:, i] - rl.H[0, i]; dn = rn.H[:, i] - rn.H[0, i]
        diff = dl - dn
        t = rl.t
        t_pl_d = (p.L - xs) / p.a + Tc + 0.05
        t_pl_r = (p.L + xs - 2 * p.x_leak) / p.a + Tc + 0.05
        pl_d = np.interp(t_pl_d, t, dn); pl_r = np.interp(t_pl_r, t, diff)
        t_dir = _interp_cross(t, dn, 0.5 * pl_d, 0.3)
        t_leak = _interp_cross(t, diff, 0.5 * pl_r, 0.55)
        dtlag = t_leak - t_dir
        xL = xs - q.a * dtlag / 2.0
        out[N] = dict(t=t, H=rl.H[:, i], diff=diff, dn=dn, t_dir=t_dir, t_leak=t_leak, dtlag=dtlag, xL=xL,
                      dt=q.dt, dx=q.dx, plateau_r=pl_r, plateau_d=pl_d, Hv=rl.H[:, -1])
    ref = out[max(Ns)]
    rows = []
    th_dir, th_leak = (p.L - xs) / p.a + 0.5 * Tc, (p.L + xs - 2 * p.x_leak) / p.a + 0.5 * Tc
    for N in Ns:
        o = out[N]
        rows.append(row(T, f"V0={p.V0} N={N} (dx={o['dx']:.2f} m, dt={o['dt']*1e3:.2f} ms): 50% arrival of direct front at x=500 m [s]",
                        th_dir, o["t_dir"], "|err| <= dt", abs(o["t_dir"] - th_dir) <= o["dt"] + 1e-12, info=info_only,
                        note="theory = (L-x_s)/a + Tc/2"))
        rows.append(row(T, f"N={N}: 50% arrival of leak reflection at x=500 m [s]",
                        th_leak, o["t_leak"], "|err| <= dt", abs(o["t_leak"] - th_leak) <= o["dt"] + 1e-12, info=info_only,
                        note="theory = (L+x_s-2x_L)/a + Tc/2"))
        rows.append(row(T, f"V0={p.V0} N={N}: leak position from reflection lag, x_L = x_s - a*lag/2 [m]",
                        p.x_leak, o["xL"], "|err| <= dx/2", abs(o["xL"] - p.x_leak) <= o["dx"] / 2 + 1e-9, info=info_only))
        rows.append(row(T, f"V0={p.V0} N={N}: leak-reflection plateau amplitude at x=500 m [m]", ref["plateau_r"], o["plateau_r"],
                        "info (vs N=400)", True, info=True))
    # pressure-trace convergence on the common time grid dt=0.01*k
    base = out[100]["t"]
    Href = ref["H"][:: max(Ns) // 100]
    nmin = min(len(Href), len(out[100]["H"]))
    errs = {}
    for N in Ns[:-1]:
        Hn = out[N]["H"][:: N // 100]
        e = np.abs(Hn[:nmin] - Href[:nmin])
        errs[N] = (e.max(), np.sqrt((e ** 2).mean()))
        rows.append(row(T, f"V0={p.V0} N={N} vs N=400: max |dH| of head trace at x=500 m on common times [m]", 0.0, errs[N][0],
                        "info", True, info=True, note=f"rms = {errs[N][1]:.3e} m"))
    ok = errs[100][0] >= errs[200][0]
    rows.append(row(T, f"V0={p.V0}: error decreases with refinement (max|dH| N=100 >= N=200)", 1.0, 1.0 if ok else 0.0,
                    "N=100 error >= N=200 error", ok, info=info_only,
                    note=f"ratio e100/e200 = {errs[100][0]/errs[200][0]:.2f}"))
    return rows, out


# ------------------------------------------------------------------ driver
def run_all(p, res_main=None):
    rows, aux = [], {}
    r1, r_steady = test1_steady_state(p)
    # fix the inlet-side cross-check row now that it is evaluated
    d = steady_state_inlet_side(p, r_steady.steady.Q1, p.H_end).H_leak - r_steady.steady.H_leak
    r1[-1] = row("T1", "inlet-side vs valve-side H_leak difference [m] (independent root solve)", 0.0, d, "|diff| < 1e-9", abs(d) < 1e-9)
    rows += r1
    r2, _ = test2_joukowsky(p); rows += r2
    r3, aux["t3"] = test3_wave_speed(p); rows += r3
    rows += test4_leak_conservation(p, res_main)
    r5, aux["t5"] = test5_leak_reflection(p); rows += r5
    r6, aux["t6"] = test6_mass_balance(p, res_main); rows += r6
    r7, aux["t7"] = test7_grid_convergence(p, V0=0.05, tag="T7"); rows += r7
    r7b, aux["t7_V0_0.3"] = test7_grid_convergence(p, V0=0.3, tag="T7b", info_only=True); rows += r7b
    return rows, aux
