# PHASE 7 DESIGN v0.2 — 3D Simscape pipe-flow model
Status: code written, **NOT YET EXECUTED in MATLAB by the author**. Baseline: Phase 6 (user-reported 14/14 PASS; not re-run here).
Simulation-only; all values are Phase 6 placeholders; this is NOT CFD and NOT experimentally validated.

## 1. Architecture
| Layer | Implementation | Link to the others |
|---|---|---|
| Geometry | `geometry/phase7_geometry.m` -> struct `g` (L, D, 20 segment edges, leak/sensor edge indices, MOC column map) | Consumed by BOTH the network builder and the 3D scene |
| Physics | Simscape (base) custom domain `Phase7.PipeFlow` (gauge pressure / flow) + components `PipeSegment`, `Reservoir`, `Valve`, `Leak` in `simscape/+Phase7/*.ssc`; built into `Phase7_lib.slx` by `ssc_build` | Network built by `p7_build_network.m` from `g` and Phase 6 parameters |
| Simulink | Generated model per scenario (`simscape/models/*.slx`): Simscape network + Solver Configuration, Simscape logging `simlog_p7`, variable-step `ode23t` | Results read by `p7_extract.m` |
| 3D scene | `visualization/phase7_scene.m` (MATLAB graphics, not Multibody) | Same `g`; colours = logged node pressures; tags let the tests verify extent/radius |

**Deviation from the draft v0.1 (decided after your toolbox report):** Simscape Fluids is not installed, so the network uses a self-contained custom domain/components instead of Fluids/Isothermal-Liquid blocks. Multibody is licensed but NOT used (3D layer is MATLAB graphics bound to the same geometry/results). The 3D scene is a visualization of 1-D hydraulics, not CFD, and not a Multibody assembly.

## 2. Mapping Phase 6 -> Phase 7 (all derived, nothing tuned)
| Phase 6 | Phase 7 |
|---|---|
| L=1000 m, D=0.2 m | 20 x `PipeSegment`, 50 m, D=0.2 m (every leak/sensor position is a segment edge; asserted) |
| a=1000 m/s | compliance per segment C = A*L/(rho*a^2), split half per end node (same relation as MOC B = a/(gA)) |
| Fluid inertia | I = rho*L/A per segment |
| Friction: R*Q\|Q\| with fixed f=0.02 | Rf = f*rho*L/(2*D*A^2) per segment (identical law, 10 MOC reaches lumped) |
| Reservoir H_res = steady-state head (40.47 m) | `Reservoir`: p = rho*g*H(1) (gauge) |
| Valve Q^2 = Cv0*tau^2*H to atmosphere, tau linear 1->0 over 0.5 s | `Valve`: Q = sqrt(Cv0)*tau*sqrt(H/1 m), tau from `time`; closing flag = 0 reproduces "no movement" |
| Leak Q_L = K_L*sqrt(H), K_L = Cd*A*sqrt(2g), outflow only, H_ext=0 | `Leak`: same law at edge 9 (x=400 m) |
| Pressure/head | gauge p = rho*g*H |
| Sensors 100/300/500/700/900 m | ideal virtual probes = node pressures at edges 3/7/11/15/19 |
| Initial state | Phase 6 `steady_state` (per-segment flow, node pressures set as variable targets) |
Smooth max(p,0) with delta = 1 Pa is used inside Leak/Valve to keep the equations differentiable at p=0 (negligible at ~4e5 Pa).

## 3. Scenarios and a-priori acceptance (declared in `config/phase7_default_config.json`)
A no leak/static; B default leak/static; C valve closure (no leak); D leak + valve closure (full Phase 6 scenario).
Static A/B vs Phase 6 steady state: max head difference <= 1e-3 m, flow rel <= 1e-3, drift <= 1e-3 m. Mass balance rel <= 1e-3.
Valve transient: head rise within 0.7–1.3 x Joukowsky (a*V0/g). Transient Simscape-vs-MOC differences are REPORTED (max abs, max rel, RMSE, sensor arrival times), not forced to match, and no pass/fail is set on them.

## 4. Expected, documented differences vs MOC
20 lumped segments vs 200 reaches (numerical dispersion/smeared front, wave speed effectively slightly lower), solver (ode23t vs exact Courant=1 grid), smooth regularization near p=0, no wall mechanics (wave speed imposed via compliance), time grids differ (linear interpolation onto MOC 5 ms grid).

## 5. Test status
See `output/phase7_test_results.csv` after running `tests/run_phase7_tests.m`. Until run: all T01–T13 are **NOT RUN**.
