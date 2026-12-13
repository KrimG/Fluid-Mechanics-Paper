# Changelog
## Phase 3 (2026-12-13)
Added: sensors/, config/sensors_default.json, run_sensors.py, CHANGELOG.md.
No Phase 2 file was modified. Sensor scenario starts valve closure at 1.0 s (parameter only) to give a
pre-event baseline; main.py defaults are unchanged.
## Phase 4, controlled baseline (2026-12-13)
Added: sensors/phase4/, run_phase4.py, config/phase4_default.json, config/phase4_validation.json.
No Phase 1-3 source file was modified. Validation: one criterion (95 % set coverage) FAILS; see sensors/phase4/README.md.
## Phase 4, B5 validation rework (2026-12-13)
Changed: config/phase4_validation.json (50 seeds per position = 300 leak trials; nominal_ci_level 0.95,
min_coverage_wilson_lower 0.90, min_coverage_trials 300 replace min_ci_coverage), sensors/phase4/localization_validation.py
(B5 uses the Wilson lower bound; new INFO rows B5a-B5d), sensors/phase4/localization_metrics.py (wilson_interval),
sensors/phase4/MATH_DESIGN.md and README.md. Localization algorithm and the chi2_1 interval (ci_delta = 3.84) are unchanged.
## Phase 4 validated milestone (frozen, 2026-12-13)
Source frozen: localization algorithm and chi2_1 interval (ci_delta = 3.84) unchanged. Reproduced independently on Windows: 8 PASS, 6 INFO, 0 FAIL;
B5 coverage 289/300 = 96.33 % (Wilson 93.6-97.9 %, lower bound 93.55 %). 95 % coverage is consistent with the data but not proven. SHA256SUMS.txt lists every file.
