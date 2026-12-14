# Phase 5B changelog
## 0.1.0-d1
- Added D1: loader, filtering, metrics, validation, runner, 4 GNUplot scripts, config, reports.
- Validation: 7 pipeline checks + 11 synthetic filter checks (all executed).
- GNUplot figures were NOT rendered in the authoring environment (GNUplot unavailable); run on target machine.
- D2-D4 not started.
## 0.1.1-d1
- Fixed: SHA256SUMS_phase5b.txt listed deleted `__pycache__/*.pyc` files. Regenerated with `make_manifest.py` (excludes caches).
- Added: `make_manifest.py`; `tests/test_d1.py` (loading errors, NaN/inf, sampling, filter behaviour, reproducibility, stored-result match, integrity, damaged copies).
- No change to D1 algorithms, parameters, plots or numerical outputs.
## 0.2.0-d2
- Added D2: `detection.py`, `runner_d2.py`, `config/d2_config.json`, `scripts/d2/` (3 GNUplot scripts), `tests/test_d2.py`.
- `run_diagnostics.py` accepts `d2` (only change to an existing D1-era file; D1 code paths unchanged).
- GNUplot figures not rendered in the authoring environment.
## 0.2.1-d2
- Fixed: one manifest mixed source and generated files, so rerunning diagnostics broke verification. Split into
  `_source` and `_outputs` manifests; `run_diagnostics.py` refreshes the output manifest after each run.
- Fixed: zero / near-zero baseline sigma and very short baselines were accepted. Added a rejecting guard and tests.
- Corrected D2 report timing text (filtered onset is not always later than the true-signal onset).
- D2 wall-clock runtime is printed only, no longer stored, so stored D2 files repeat exactly between runs.
- Filter parameters, thresholds, D1 code and D1 outputs unchanged.
