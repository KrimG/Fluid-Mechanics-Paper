# Model architecture
MATLAB (`core/`): `hydraulic_parameters` → `steady_state` → `moc_solver` (calls `moc_characteristics`, `moc_interior`, `leak_node`, `reservoir_boundary`, `valve_boundary`, `valve_opening`) → `write_results`, `validation`.
Indexing: column k = Python node k−1, row n = Python level n−1. Q>0 toward the valve. `Qa−Qb = Q_leak` only at the leak node.
Python-semantics notes: `round_half_even` reproduces Python `round()`; `valve_closure_time = NaN` ≙ Python `None`.

## Simulink (`simulink/build_pipeflow_simulink.m` → `pipeflow_simulink.slx`)
Fixed-step discrete, step = dt = dx/a (Courant 1), StopTime = n_steps·dt. State x=[H;Qa;Qb] (3(N+1)×1) in Unit Delay `State Memory`, IC = steady profile (`pf_x0`, set in model InitFcn from `steady_state`).
Subsystems: Hydraulic Parameters · Initial Steady State · Pipe MOC · Reservoir Boundary · Valve Boundary (+closure law, Digital Clock) · Leak Boundary · State Assembly · Sensor Outputs · Result Logging (To Workspace `pf_state, pf_pressure, pf_QL, pf_tau`).
Timing: block output at t_k is level k; the new level k+1 is computed with τ(t_k+dt), identical to Python (τ at level n is τ(t_n)). Leak and τ logs are delayed one step to align.
Parameters are embedded as literals at build time (re-run builder after editing config).

# Equations (unchanged from Python)
A=πD²/4, Δx=L/N, Δt=Δx/a, B=a/(gA), R=fΔx/(2gDA²).
C_P=H_{i−1}+B Qb_{i−1}−R Qb_{i−1}|Qb_{i−1}|, C_M=H_{i+1}−B Qa_{i+1}+R Qa_{i+1}|Qa_{i+1}|; H=(C_P+C_M)/2, Q=(C_P−C_M)/(2B).
Reservoir: H=H_res, Q=(H−C_M)/B. Valve: Q²=C_v H, C_v=C_v0 τ², Q=2C_vC_P/(BC_v+√((BC_v)²+4C_vC_P)), C_P≤0 ⇒ Q=0 + flag.
Leak (nonlinear orifice): S=C_P+C_M−2H_ext, β=B K_L, s=2|S|/(β+√(β²+8|S|)), H=H_ext+sgn(S)s², Q_L=K_L sgn(S) s; outflow-only: S<0 ⇒ Q_L=0, H=(C_P+C_M)/2.
Distinct from: linear leak-reflection theory (`leak_linear_coefficients`, R_L, T_L) and the D5 echo law dp_r=−C(√(1+dp/P0)−1) (`echo_scanner`).
