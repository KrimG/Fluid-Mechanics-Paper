# Python↔MATLAB and MATLAB↔Simulink report
**Status: NOT YET EXECUTED on MATLAB.** No MATLAB-side error numbers are reported because none exist. Do not read this as a pass.

## Declared tolerances (fixed before any MATLAB run)
Numerical: |err| ≤ atol + 1e-9·max|ref|; atol: H 1e-9 m, Q 1e-12 m³/s, τ 1e-12. Exact: array sizes, j_leak, flag arrays, sensor identities.
Sensor: dynamic output 1e-6 Pa; quantised output ≤ 1 LSB (15.26 Pa), count of >0.5 LSB differences reported. D2 onsets 1e-9 s, event count exact. D3/D4 1e-12. D5 corrected: x_hat exact, cost curve rel 1e-9.
Simulink vs MATLAB: same tolerances as H/Q above; dimensions exact.

## Reference (Python, executed, unmodified code)
Default case: H_res=40.4723 m, H_leak=40.2752 m, Q_leak=3.4221e-4 m³/s, Cv0=2.2207e-6; H_max(valve)=70.811 m; no NaN/Inf.
Validation: 36 PASS, 0 FAIL, 29 INFO. D5 corrected estimator on the exported 400 m case: noise-free x_hat=400 m, noisy (1 kPa, ref avg 10) x_hat=405 m.
Cases exported: default, noleak, joukowsky, instant_leak, N100_slow, inflow_allowed (+20000-point leak-node vectors).

## Evidence available now
Static transliteration of the MATLAB 1-based solver indexing in Python vs the reference: max|ΔH|=0, max|ΔQ|=0 (3 s run). This checks index logic only.

## To close
`T=compare_python_matlab; T2=compare_detection_python_matlab; T3=compare_matlab_simulink;` → CSVs in `output/`. Any FAIL must be investigated at its source; the Python reference and acceptance criteria are not to be changed.
