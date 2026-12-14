# CHANGELOG — Phase 6
## 6.0.0-rc (unverified on MATLAB)
* Added MATLAB port of hydraulic parameters, steady state (valve-side + inlet-side), BCs, nonlinear orifice leak, MOC solver, validation T1–T7b.
* Added sensor chain, D2 events, D3 NCC/peak, D4 parabolic peak, D5 corrected echo estimator, D1 zero-phase Butterworth (Signal Processing Toolbox).
* Added Simulink builder/runner, MATLAB unit tests (13 groups), Python↔MATLAB and MATLAB↔Simulink comparison tools, Python reference exporters + data.
* Not done: Phase 4 localisation, D3 pair classification runner, D4 runner, D5 Stage 0/oracle (Python authoritative). Phase 7 Simscape not started.
* Phase 5 sources untouched.

## Unreleased — D5 corrected MATLAB/Python parity fix

- Replaced shape-sensitive `interp1` calls in `detection/echo_scanner.m` with an explicit, shape-preserving clamped linear interpolator matching NumPy `interp` endpoint behavior.
- Applied the same interpolation rule to the candidate-position baseline pressure `P0` and shifted reference-wave templates.
- Kept all comparison tolerances unchanged; the 1e-9 D5 cost-curve criterion remains in force.
- MATLAB execution is still required to confirm `t11b_detection_vs_python` passes in the target MATLAB release.
