# Phase 7 — 3D Simscape pipe-flow (UNTESTED first delivery)
Nothing here has been executed in MATLAB by its author. Results/PASS claims exist only after you run the tests.
## Install
Folder layout: put `Phase7_Simscape/` next to `Phase6_MATLAB/` (both inside PAPER_MEKANIKA_FLUIDA/). Phase 6 files are read, never modified.
Required: MATLAB + Simulink + Simscape (you have these, R2026b). Not required: Simscape Fluids, Multibody, Signal Processing Toolbox.
## Run
```matlab
cd Phase7_Simscape/tests
T = run_phase7_tests();      % builds Phase7_lib, 4 scenarios, 13 tests, CSV/MAT/PNG in ../output
```
To see one 3D scene: `load('../output/phase7_results.mat'); phase7_scene(phase7_geometry(), R.D_leak_valve, 0.6);`
Docs: `docs/PHASE7_DESIGN.md`, `PHASE7_LIMITATIONS.md`, `PHASE7_VALIDATION.md`.
