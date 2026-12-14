# Phase 5B — Signal processing and transient diagnostics (D1 and D2)

Separate diagnostic subsystem. It only READS Phase 1-4 data and writes inside `visualization/phase5b/`.

## D1 — Raw vs filtered pressure
Filter: 4th-order Butterworth low-pass, 20 Hz, zero-phase (`sosfiltfilt`, odd padding) by default; causal mode
(`--causal`) exists for delay comparison. Baseline window 0-0.5 s. Parameters were fixed by approval, not tuned on truth.

```
python run_diagnostics.py d1              # needs numpy, scipy, pandas; GNUplot 6 (pngcairo, pdfcairo) for figures
python run_diagnostics.py d1 --skip-plots # numbers and validation only
```
Run from `visualization/phase5b/`. Takes about 1 s plus GNUplot time. No simulation is rerun.

Outputs: `output/reports/` (d1_report.md, d1_results.json, d1_sensor_metrics.csv), `output/tables/` (GNUplot data),
`output/png`, `output/pdf` (4 figures x 2 formats, written only when GNUplot runs), `build/d1_vars.gp`.

## Interpretation rules
- One scenario, one noise seed (2024); no statistical generalisation.
- `true_pressure_Pa` and `calibrated_Pa` are simulated references used ONLY for scoring.
- The calibration bias (Phase 3) is systematic; filtering cannot reduce it and it dominates RMSE vs truth.
- "Peak distortion" = filtered noise-free calibrated signal minus calibrated signal (filter effect alone).
- Peak TIME shifts are unreliable where the peak is a flat/rippled plateau; use the lag metrics for delay.

## Tests and integrity (added 0.1.1-d1)
```
python -B -m unittest discover -s tests -v   # D1 tests; damaged copies are created in build/_tmp_test_* and removed
python make_manifest.py write                # release step: rewrite BOTH manifests
python make_manifest.py write-outputs        # rewrite the generated-output manifest only
python make_manifest.py verify               # every listed file exists, checksum matches, nothing unlisted
```

## D2 — Transient detection (added 0.2.0-d2)
```
python run_diagnostics.py d2              # needs D1 config; GNUplot only for figures (--skip-plots to omit)
```
Baseline (0-0.5 s) subtraction; threshold = k x baseline sigma (default k = 5, fixed beforehand, not tuned);
>= 3 consecutive samples; same-sign events closer than 0.05 s are merged. Applied to D1 zero-phase filtered measurement
(primary), raw measurement, and - for scoring only - true pressure with the SAME absolute threshold as the filtered measurement.
Predicted arrival: t = 1.0 + (1000 - x)/1000. Outputs: `output/reports/d2_*.{md,json,csv}`, `output/tables/d2_*.dat`, figures `d2_*.png/pdf`.
Detections are labelled `pressure_transient`; they are not leaks. The k-sensitivity table is diagnostic only.

## Manifests (from 0.2.1-d2)
- `SHA256SUMS_phase5b_source.txt`: code, config, scripts, tests, documentation. Changes only with a release.
- `SHA256SUMS_phase5b_outputs.txt`: `output/**` and `build/*.gp`. `run_diagnostics.py` rewrites it after every run,
  so it records the files on THIS machine; it is not a cross-platform reference (line endings and last-digit
  floating point differ).
- The old `SHA256SUMS_phase5b.txt` is no longer used and can be deleted.

## Baseline guard (from 0.2.1-d2)
D2 stops with `BaselineError` if the baseline has fewer than 30 samples, or its sigma is non-finite or not above
max(1e-6 Pa, 1e-9 x max |signal| in the window). Accepted input is processed exactly as before.
