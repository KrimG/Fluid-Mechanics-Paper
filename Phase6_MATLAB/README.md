# Phase 6 — MATLAB & Simulink implementation of the pipe-flow MOC leak simulation

Reference implementation: Python `pipeflow_sim/` (Phase 5 archive, **unmodified**). All hydraulic values are
simulation **placeholders**, not measured data. Nothing here is experimental validation; MATLAB/Simulink are
independent *software* implementations of the same numerical model.

## STATUS (read first)
| Item | State |
|---|---|
| MATLAB core (params, steady state, BCs, leak, MOC, validation T1–T7b, IO) | Written; **not executed** (no MATLAB in the authoring sandbox) |
| Index/logic of the solver | Checked statically by a 1-based Python transliteration against the Python reference (max diff 0.0) — *not* a MATLAB run |
| Sensor chain, D2, D3 NCC, D4 parabola, D5 corrected estimator | Written; **not executed** |
| Simulink model | Builder script `simulink/build_pipeflow_simulink.m` written; **`.slx` not generated or executed** (needs MATLAB+Simulink) |
| Python↔MATLAB / MATLAB↔Simulink comparison | Tools + Python reference data ready; **no MATLAB-side numbers exist yet** |

So the Phase 6 acceptance gate (“Simulink executed, MATLAB tests verified”) is **open**: run the three commands below.

## Run (MATLAB R2019b+; `max(...,'all')`, `exportgraphics` need R2018b/R2020a+)
```matlab
cd Phase6_MATLAB
res = main();                         % simulate, CSV/MAT, validation T1-T7b, figure -> output/
results = run_all_tests();            % 13 test groups (Python/Simulink ones skip with a message if unavailable)
build_pipeflow_simulink();            % writes simulink/pipeflow_simulink.slx, then:
T = compare_matlab_simulink();        % executes the model and compares with moc_solver
```
Python reference data is in `python_reference/data` (regenerate: `python python_reference/export_reference.py <Phase5>/pipeflow_sim python_reference/data`
and `export_detection_reference.py`). Expected Python validation: **36 PASS, 0 FAIL, 29 INFO** (`python_reference/expected_validation_results.csv`).

## Layout
`core/` solver · `sensors/` · `detection/` (D2, D3, D4, D5 corrected, D1 filter) · `simulink/` · `tests/` · `config/` · `visualization/` · `python_reference/` · `docs/`

## Toolboxes
Core, sensors, D2–D5, Simulink model: **base MATLAB + Simulink only**. `butter_zero_phase` (D1) needs Signal Processing Toolbox.
`fzero` (steady-state inlet cross-check) is base MATLAB.

## Known limitations (documented, not hidden)
* **Noise streams**: MATLAB cannot reproduce numpy PCG64. Cross-platform sensor comparison feeds Python’s exported noise/calibration draws; `sensor_noise.m` gives only statistically equivalent noise. T4 random node test uses MATLAB’s RNG (different draws, same criterion).
* **Not ported** (Python remains authoritative): Phase 4 leak localisation, D3 pair-validity/“inconclusive” classification runner (the 6 valid / 4 inconclusive S1 pairs stay as published in Python outputs), D4 runner/report, D5 Stage 0 and oracle-window code, D1 plots/PSD. Nothing was rewritten or re-judged; Stage 0 failure stays in the Python reports.
* D3 and D4 share curves and estimator: agreement is not independent validation.
* D1 filter: `filtfilt` edge padding differs from `scipy.sosfiltfilt`; agreement expected only away from record edges.
* Simulink MATLAB Function blocks call the same `core/*.m` functions; if your release rejects a construct inside a block, report the compile message (not yet tested on any release).
* Phase 7 (Simscape) is intentionally not started.
