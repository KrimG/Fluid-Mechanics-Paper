# Phase 5B D4: quantitative propagation-delay analysis

A delay diagnostic. **Not a leak detector or localiser.** The delays evaluated here describe sensor separation and wave
speed; D4 makes no claim that they determine a leak position.

Run from `visualization/phase5b_d4/` (needs numpy, scipy, pandas; reads D3 and D2 outputs, never writes there):

    python run_d4.py [--skip-plots]
    python -B -m unittest discover -s tests -v
    python make_manifest_d4.py verify

D4 is a sibling of `phase5b/` (D1/D2) and `phase5b_d3/`, so earlier manifests stay valid without being edited.

## What it does
1. Re-derives a sub-sample lag from each D3 correlation curve with a **three-point parabola** (non-uniform and descending
   lag grids supported; maxima on the curve edge or next to an excluded lag are reported as `boundary`, not refined).
2. Compares that lag with D3's lag within a configurable tolerance (`config/d4_config.json`, initially 1 ms).
   **D3's accepted lag stays authoritative.** D3 `inconclusive` / `rejected` pairs are never promoted: they get no
   accepted delay, speed or error.
3. Theoretical delay, apparent speed, delay errors, half-sample sensitivity envelope, and a comparison with D2 onset
   differences (kept in separate columns).

## Conventions
* `lag = t_B - t_A` (as in D3). Negative: B receives the corresponding wave earlier than A.
* `theoretical_delay = separation / reference_wave_speed`; `theoretical_signed_lag = direction * (x_B - x_A) / reference_wave_speed`
  with direction -1 (valve at x = L toward reservoir at x = 0), a declared scenario input, not estimated from data.
* `apparent_speed = separation / |accepted_delay|`.
* `delay_error = |accepted lag| - theoretical delay` (positive: longer measured delay); relative error divides by the
  theoretical delay. Errors are computed for D3-valid pairs only.
* Sensitivity envelope: `|lag| +/- dt/2`, dt = 1 / fs from the Phase 3 run configuration. A **deterministic
  timing-resolution sensitivity estimate, not a statistical confidence interval.** (D3's `speed_resolution_mps` uses +/- one sample.)
* The D2-vs-cross-correlation flag threshold (`d2_comparison_s`, 5 ms = one sample) is an analysis choice fixed in the config.

## Outputs (`output/`)
`reports/d4_pairs.csv`, `d4_summary.json`, `d4_validation_report.json`, `d4_run_log.txt` (no timestamps, byte-reproducible);
`tables/*.dat` and `tables/d4_vars.gp` (GNUplot inputs derived from the pair table); `png/`, `pdf/` (figures).

## GNUplot
Four scripts in `scripts/` (`d4_1` correlation vs lag, `d4_2` measured vs theoretical delay, `d4_3` apparent speed,
`d4_4` delay error). **They were not executed in the environment where D4 was built because GNUplot was not installed**, so
`output/png` and `output/pdf` contain no figures and the scripts' rendering is untested. The runner renders them
automatically when GNUplot with `pngcairo` and `pdfcairo` is present and records the real outcome in the summary.
Plots show D3-valid pairs only.

## Limitations
* A valid correlation does not guarantee direct-wave purity; reservoir reflections may contaminate results.
* The 1000 m/s reference is a declared simulation parameter, not an independent experimental measurement.
* The half-sample envelope is not a confidence interval.
* Overlapping sensor pairs are dependent observations; summary statistics are descriptive only.
* D3 already uses the same three-point parabolic refinement on the same curves, so D3/D4 agreement checks hand-off and
  re-derivation, not an independent estimate. D2 onsets and D3 onset differences share one detector.
* D4 does not localise leaks. Simulation consistency does not establish real-world experimental validity.
