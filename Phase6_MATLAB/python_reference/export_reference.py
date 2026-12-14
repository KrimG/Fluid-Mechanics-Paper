"""Export Python reference results (UNMODIFIED Phase-5 solver) as .mat + JSON for MATLAB comparison.
Usage: python export_reference.py <path-to-Phase5>/pipeflow_sim <out_dir>
The Python reference is imported read-only; nothing in it is altered."""
import sys, os, json
import numpy as np
from scipy.io import savemat

src, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, src)
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc
from core.leak_model import leak_node
os.makedirs(out, exist_ok=True)

CASES = {
    "default":        dict(),
    "noleak":         dict(leak_enabled=False),
    "joukowsky":      dict(f=0.0, leak_enabled=False, valve_closure_time=0.0, t_end=4.0*1000/1000 + 5*0.005),
    "instant_leak":   dict(valve_closure_time=0.0, t_end=6.0),
    "N100_slow":      dict(N=100, valve_closure_time=2.0, t_end=8.0, d_leak=0.015),
    "inflow_allowed": dict(leak_inflow_allowed=True, valve_closure_time=0.1, t_end=6.0),
}
index = {}
for name, kw in CASES.items():
    p = HydraulicParameters(**kw)
    r = run_moc(p)
    d = dict(t=r.t, x=r.x, H=r.H, Qa=r.Qa, Qb=r.Qb, Q_leak=r.Q_leak, H_leak=r.H_leak, tau=r.tau, H_res=r.H_res,
             steady_H=r.steady.H, steady_Qa=r.steady.Qa, steady_Qb=r.steady.Qb,
             steady_scalars=np.array([r.steady.Q1, r.steady.Q2, r.steady.H_leak, r.steady.Q_leak, r.steady.H_res, r.steady.Cv0]),
             derived=np.array([p.A, p.dx, p.dt, p.B, p.R, p.K_L, p.j_leak, p.H_vap, p.Re0]),
             flag_valve=r.flags["valve_CP_nonpositive"].astype(float), flag_sup=r.flags["leak_inflow_suppressed"].astype(float),
             flag_vap=r.flags["head_below_vapour"].astype(float), H_min=r.flags["H_min"])
    savemat(os.path.join(out, f"ref_{name}.mat"), d, do_compression=True)
    pd_ = p.to_dict(); pd_["valve_closure_time"] = None if p.valve_closure_time is None else p.valve_closure_time
    index[name] = dict(overrides=kw, shape=list(r.H.shape), params=pd_)
# leak-node random test vectors
rng = np.random.default_rng(12345); n = 20000
CP = rng.uniform(-40, 90, n); CM = rng.uniform(-40, 90, n); p = HydraulicParameters()
rec = {}
for allow in (False, True):
    H, qu, qd, qL, sup = leak_node(CP, CM, p.B, p.K_L, p.H_ext, allow)
    rec[f"H_{int(allow)}"] = H; rec[f"Qup_{int(allow)}"] = qu; rec[f"Qdn_{int(allow)}"] = qd; rec[f"QL_{int(allow)}"] = qL
savemat(os.path.join(out, "ref_leaknode.mat"), dict(CP=CP, CM=CM, B=p.B, K_L=p.K_L, H_ext=p.H_ext, **rec), do_compression=True)
json.dump(index, open(os.path.join(out, "ref_index.json"), "w"), indent=1, default=str)
print("exported", list(CASES))
