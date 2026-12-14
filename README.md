# PIPEFLOW SIM — Phase 2: MOC solver (no GUI, no GNUplot)

All hydraulic values are **numerical test-case placeholders, not measured data**
(L, D, a, N, f=0.02, V0, H_end, x_leak, Cd_leak=0.62, sensor positions, vapour pressure).

## Layout
```
pipeflow_sim/
├── main.py                      driver: run scenario, write CSV/JSON, run tests, (optional) plots
├── requirements.txt
├── core/
│   ├── hydraulic_parameters.py  inputs + derived quantities (A, dx, dt, B, R, K_L ...)
│   ├── steady_state.py          per-reach steady state (valve-side; inlet-side root-solve cross-check)
│   ├── boundary_conditions.py   reservoir, valve (stable quadratic root), valve opening law
│   ├── leak_model.py            leak node (signed orifice, outflow-only option) + linear R_L/T_L theory
│   ├── moc_solver.py            time marching; returns MOCResult (structured arrays)
│   ├── validation.py            TEST 1-7
│   └── output_io.py             CSV / JSON writers
├── tools/make_plots.py          2D diagnostic plots from the CSVs only (solver never imports it)
└── output/                      generated: 6 CSVs + config.json + grid_convergence_traces.csv + plots/
```

## Install / run
```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py                 # full run + all tests, writes ./output   (~20 s)
python main.py --no-plots      # skip matplotlib
python main.py --skip-tests    # solver + CSV only
```
Exit code is 1 if any test is FAIL. Solver use from Python:
```python
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc
res = run_moc(HydraulicParameters(valve_closure_time=1.0, Cd_leak=0.7))
res.H, res.Qa, res.Qb, res.Q_leak, res.tau, res.P, res.V_dn   # see indexing below
```

## Indexing convention
Nodes i = 0..N (x_i = i·dx; 0 = reservoir, N = valve, j = leak node). Time levels n = 0..n_steps (t_n = n·dt).
`H[n,i]` head; `Qa[n,i]` flow in reach i-1 arriving at node i; `Qb[n,i]` flow in reach i leaving node i.
`Qa == Qb` everywhere except the leak node, where `Qa[:,j] - Qb[:,j] = Q_leak`. Q > 0 towards the valve.

## Algorithm (Phase 1 audit equations, unchanged)
* Δx = L/N, Δt = Δx/a, Courant = 1 (enforced). B = a/(gA), R = fΔx/(2gDA²).
* Interior: C_P = H_{i-1} + B·Qb_{i-1} − R·Qb_{i-1}|Qb_{i-1}|, C_M = H_{i+1} − B·Qa_{i+1} + R·Qa_{i+1}|Qa_{i+1}|; H = (C_P+C_M)/2, Q = (C_P−C_M)/(2B).
* Reservoir: H = H_res, Q = (H − C_M)/B.
* Valve: Q² = C_v H, C_v = C_v0·τ(t)², Q = 2C_vC_P/(B C_v + √((B C_v)² + 4C_vC_P)), H = C_P − BQ; C_P ≤ 0 ⇒ Q = 0 and flag.
* Leak: S = C_P+C_M−2H_ext, β = B K_L, s = 2|S|/(β+√(β²+8|S|)), H = H_ext + sgn(S)s², Q_L = K_L sgn(S) s, Q_up = (C_P−H)/B, Q_dn = (H−C_M)/B. Outflow-only (default): S<0 ⇒ Q_L=0, H=(C_P+C_M)/2.
* Steady state: per-reach friction drop, valve-side parametrization (given V0, H_end → H_leak, Q_L, Q1, H_res, C_v0).
* Valve opening at time level n is τ(t_n), so an "instantaneous" closure takes effect at step n = 1 (t = Δt).
* Per-step flags: valve C_P ≤ 0, leak inflow suppressed, H < H_vap, |V|/a > 1e-2, NaN/Inf.

## Not done / caveats
* `Cd_leak = 0.62`, f, V0, H_end, vapour pressure are placeholders. No cavitation model (flagged only).
* Friction is quasi-steady (first order), fixed f; no unsteady friction.
* The wave-speed anchoring factor, D/e criterion and Antoine constants remain unverified (see audit).


## Phase 8 — Unified desktop GUI

The existing Tkinter application now provides a single entry point for the Python workflows and the
GNUplot, MATLAB, Simulink, and Simscape 3D results:

```bash
python Phase5_GUI/app.py
```

See `Phase5_GUI/PHASE8_INTEGRATION.md` for engine setup, page descriptions, test instructions, and
scientific-integrity limitations. Saved result files can be browsed even when MATLAB or GNUplot is
not installed; regenerating those outputs requires the corresponding external software.
