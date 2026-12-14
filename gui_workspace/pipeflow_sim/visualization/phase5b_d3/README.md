# Phase 5B D3: pairwise cross-correlation diagnostics

A signal diagnostic. **Not a leak detector or localiser**: a direct-wave lag reflects sensor separation and wave speed.

Run from `visualization/phase5b_d3/` (needs numpy, scipy, pandas; reads `../phase5b` D1/D2 code, never writes there):

    python run_d3.py
    python -B -m unittest discover -s tests -v
    python make_manifest_d3.py verify

This folder is a sibling of `phase5b/` so that the existing D1/D2 manifests stay valid without being edited.

**Lag sign:** for pair (A, B), lag = t_B - t_A. Positive: B receives later. Negative: B receives earlier.

**Validity:** `valid` (lag and speed reported), `inconclusive` (only `candidate_lag_s`), `rejected` (not correlated).

Outputs in `output/reports/`: `d3_pairs.csv`, `d3_sensor_quality.csv`, `d3_closure.csv`, `d3_curves.csv`,
`d3_results.json`, `d3_engineering_report.md`. Parameters: `config/d3_config.json`.
