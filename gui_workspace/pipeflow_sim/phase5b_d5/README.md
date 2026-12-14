# Phase 5B - D5 (Stage 0 only): oracle feasibility gate for the leak echo

**Status: Stage 0 complete. Gate result: FAIL (delay criterion at S3 and S4). Stages 1-4 are NOT implemented.**
Simulation only. No experimental data. The Phase 3 sensor datasheet is for air, not water.

## Question
Can the weak leak-induced reflected wave ("echo") be identified from the valve-closure direct wave, and does its delay
follow tau(x) = 2(x - x_r)/a? Stage 0 answers this with *oracle* information (a no-leak twin simulation and the true
leak position), noise-free. It must pass before any blind detector is built.

## Method (pre-registered in `config/d5_config.json` before the formal run)
- Leak run = same setup as `run_sensors.py` (checked against `output_sensors/run_config.json` and against the stored
  `true_pressure_Pa`); no-leak twin differs only by `leak_enabled=False`.
- e(t) = leak - no-leak pressure, d(t) = no-leak pressure, both minus their 0-0.9 s mean.
- Echo window per sensor ends before the closed-valve copy of the echo and before the reservoir reflection reaches the sensor.
  Window lengths: S3 0.85 s, S4 0.65 s, S5 0.25 s.
- Estimator: least-squares fit e(t) ~ -g d(t - s); 1 ms grid over 0-1.5 s plus bounded refinement (the search does not use the expected delay).
- Gate (authorised thresholds, unchanged): amplitude within 20 % of linear theory |R_L| x Joukowsky step (= 2.05 kPa) and
  delay within 5 ms of 2(x - x_r)/a, at S3, S4 and S5.

## Result
| Sensor | delay error | amplitude error | verdict |
|---|---|---|---|
| S3 | -14.00 ms (-2.8 samples) | -15.5 % | FAIL (delay) |
| S4 | -13.17 ms (-2.6 samples) | -15.2 % | FAIL (delay) |
| S5 | -1.92 ms (-0.4 samples) | -6.3 % | pass |

## Why (diagnostic, not used by the gate)
The leak is an orifice: the steady leak head is about 40 m and the valve step raises it by about 30 m. The effective
reflection coefficient is 0.0068 at the start of the ramp (matches linear theory, -0.006845) and falls to about 0.0058 at
full amplitude (`output/tables/d5_oracle_shape_diagnostic.csv`). The echo is therefore front-loaded and is not a scaled
copy of the direct wave; scaled-copy delay estimators read it early. A secant-conductance estimate gives 1.77 kPa,
close to the observed 1.73-1.74 kPa. At S5 the usable window is only the first 0.25 s of the ramp, where the echo is
still nearly linear, so S5 passes.

## Consequences / limits
- A shape-based delay bias of about -13 to -14 ms corresponds to roughly 7 m in position at 2 ms/m. That is not negligible against the proposed 10 m median-error criterion.
- Stage 0 is noise-free; passing it would not have shown detectability in noise (about 1 kPa noise vs about 1.7 kPa echo, plus +/-7.5 kPa offset and about +/-0.7 % gain errors).
- S4 and S5 see the closed-valve copy of the echo after 0.6 s and 0.2 s.
- Stage 0 results were seen only after the estimator and gate were fixed, but the estimator definition was chosen after a preliminary look at the difference waveforms (disclosed in CHANGELOG). Any amended definition would be post hoc.

## Reproduce
`python -B run_d5.py` then `python -B make_manifest_d5.py write-outputs`; tests: `python -B -m unittest discover -s tests`.
GNUplot is not installed and no plots exist in Stage 0.
