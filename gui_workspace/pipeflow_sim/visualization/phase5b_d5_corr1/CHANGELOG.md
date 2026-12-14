# D5 corr1 changelog
## v1
- Added orifice-law estimator, position scan over all five sensors, leak-size estimate, detection statistic, Monte Carlo
  evaluation, mismatch cases, tests, manifests, regression runner.
- Acceptance criteria and held-out positions were fixed before the first run and not changed. Criterion B failed and is reported.
- Added after the first run (report only, no criterion): opposite-sign mismatch cases. A tidy-up of one seed expression did
  not change any value.
- Relocation: the Stage 0 folder was moved from `pipeflow_sim/phase5b_d5` to `pipeflow_sim/visualization/phase5b_d5`, the
  location its code and tests expect (at the old place `core` could not be imported). No file inside it was changed.
