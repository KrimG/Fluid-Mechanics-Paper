# D5 corrected cost-curve parity fix

## Observed issue

The Phase 6 detection comparison reported matching D5 corrected `x_hat` and `gain_Pa`, but mismatching `nf` and `ny` cost curves. The Python reference estimator uses `numpy.interp`, whose behavior is linear interpolation inside the sample interval and constant endpoint clamping outside it.

## Source change

`detection/echo_scanner.m` now routes both candidate baseline pressure interpolation (`P0`) and shifted reference-wave interpolation through `interp_clamped`. The helper normalizes sample vectors to columns, flattens query arrays, interpolates, clamps both ends, and reshapes to the original query dimensions. This removes dependence on `interp1` input orientation and matches the Python interpolation contract.

No test tolerance was changed. The D5 cost-curve tolerance remains `1e-9`.

## Independent numerical cross-check

Using the exported `ref_d5_echo.mat` vectors and a separate Python translation of the estimator with NumPy endpoint clamping, the cost curves reproduce the stored Python references with:

- Noise-free (`nf`) maximum relative error: `5.023e-16`.
- Noisy (`ny`) maximum relative error: `2.640e-16`.

This confirms the reference data and intended interpolation/estimator equations are internally consistent. It is not a MATLAB execution result.

## Required MATLAB verification

From the `Phase6_MATLAB` directory, run:

```matlab
T = compare_detection_python_matlab();
T(strcmp(T.component, 'D5 corrected'), :)
results = run_all_tests();
```

Confirm both D5 cost-curve rows pass at the unchanged `1e-9` tolerance and all 14 test groups pass with no incomplete tests. MATLAB/Simulink is not available in the packaging environment, so runtime verification must be performed in the user's MATLAB installation.
