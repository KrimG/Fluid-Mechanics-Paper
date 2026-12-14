# D5 corr1: orifice-law echo estimator, leak position, detectability
See `FINAL_REPORT.md` for results and limits. Simulation only.

    python -B run_corr1.py                          # about 3-5 min, writes output/
    python -B make_manifest_corr1.py write-outputs
    python -B -m unittest discover -s tests
    python -B run_regression.py                     # all suites + Phase 1-4 drivers

- `pipeflow_d5corr/estimator.py`  estimator only (no solver, no leak truth)
- `pipeflow_d5corr/simulate.py`   unchanged core solver + Phase 3 sensor chain
- `pipeflow_d5corr/runner.py`     evaluation and figures (matplotlib)
- `pipeflow_d5corr/compare.py`    float-tolerant, otherwise strict comparison
- `config/corr1_config.json`      cases, seeds, criteria

Using it on records: `EchoScanner(t, record, reference, x_sensors, L, a, t_valve_start).estimate()`, where `record` and
`reference` are (n_sensors, n_samples) pressures in Pa gauge. Calibrate the detection threshold on leak-free data.
