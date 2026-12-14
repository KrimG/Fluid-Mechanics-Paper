# D2 report: pressure-transient detection

Detector: baseline (0-0.5 s) subtraction, threshold = 5 sigma of the baseline, min 3 consecutive samples, same-sign merge gap 0.05 s. Primary signal: D1 zero-phase filtered measurement.

All detections are **pressure transients**, not confirmed leaks. One scenario, one noise seed (2024). Truth is used only to score; the reference detector uses the same absolute threshold as the filtered measured signal.

## First arrival vs prediction `t_pred = 1.0 + (1000 - x)/1000`

| Sensor | x (m) | sigma (Pa) | thr (Pa) | t_pred (s) | onset filt (s) | filt - pred (ms) | raw - pred (ms) | true - pred (ms) | filt - true (ms) | sign | amp filt (kPa) | amp true (kPa) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | 100 | 502 | 2508 | 1.900 | 1.9065 | 6.5 | 9.8 | 5.9 | 0.6 | + | 140.6 | 141.3 |
| S2 | 300 | 447 | 2237 | 1.700 | 1.7057 | 5.7 | 15.3 | 5.2 | 0.4 | + | 294.9 | 296.8 |
| S3 | 500 | 368 | 1838 | 1.500 | 1.5020 | 2.0 | 12.8 | 4.3 | -2.2 | + | 294.0 | 298.0 |
| S4 | 700 | 421 | 2103 | 1.300 | 1.3019 | 1.9 | 11.1 | 4.9 | -2.9 | + | 298.8 | 299.5 |
| S5 | 900 | 368 | 1839 | 1.100 | 1.1037 | 3.7 | 15.3 | 4.2 | -0.5 | + | 295.1 | 299.9 |

### Timing definitions

- `t_pred` is the arrival of the START of the valve closure (linear, 0.5 s, beginning at t = 1.0 s), travelling from the valve at x = 1000 m at 1000 m/s.
- Onset is the linearly interpolated time at which the signal crosses the k-sigma threshold, not the start of the wave. Amplitude is the signed extreme within 0.5 s after onset (baseline-subtracted).
- At k = 5: true minus predicted +4.2 to +5.9 ms; raw minus predicted +9.8 to +15.3 ms; filtered minus predicted +1.9 to +6.5 ms; filtered minus true -2.9 to +0.6 ms.
- The true signal crosses after `t_pred` because the ramp needs time to reach the threshold. The zero-phase filter is non-causal and spreads the ramp both ways in time, so a filtered onset can be earlier than the true-signal onset and, at low k (see the sensitivity table), earlier than `t_pred`.
- These are offline onset times. They are not real-time detection latencies: zero-phase filtering uses future samples.
- The sampling interval is 5 ms (5 m of wave travel); sub-sample onset values come from interpolation and do not imply that accuracy.

## Event counts and matching (filtered measured vs same detector on true pressure)

| Sensor | events filt | events raw | events true | matched | extra (FP) | missed (FN) | onset diff RMS (ms) | early filt | quiet exceed filt / raw |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 20 | 14 | 17 | 17 | 3 | 0 | 18.1 | 0 | 0 / 0 (of 269) |
| S2 | 9 | 11 | 8 | 7 | 2 | 1 | 17.3 | 0 | 0 / 0 (of 229) |
| S3 | 8 | 11 | 8 | 8 | 0 | 0 | 10.8 | 0 | 0 / 0 (of 189) |
| S4 | 8 | 8 | 8 | 8 | 0 | 0 | 1.9 | 0 | 0 / 0 (of 149) |
| S5 | 8 | 8 | 8 | 8 | 0 | 0 | 0.8 | 0 | 0 / 0 (of 109) |

Later events are rarely isolated: the elevated post-closure pressure and its reflections form long events, so event counts depend on threshold, merge gap and the persistent ripple. Only the first arrival is validated here against a prediction.

## Sensitivity to k (diagnostic only; k = 5 was fixed beforehand)

| k | S1 | S2 | S3 | S4 | S5 |
|---|---|---|---|---|---|
| 3 | 3.5 (early 1) | 2.2 (early 0) | -1.4 (early 0) | -2.1 (early 0) | -0.1 (early 0) |
| 4 | 5.2 (early 0) | 4.1 (early 0) | 0.5 (early 0) | 0.2 (early 0) | 1.8 (early 0) |
| 5 | 6.5 (early 0) | 5.7 (early 0) | 2.0 (early 0) | 1.9 (early 0) | 3.7 (early 0) |
| 6 | 7.9 (early 0) | 7.1 (early 0) | 3.5 (early 0) | 3.7 (early 0) | 5.4 (early 0) |
| 8 | 10.5 (early 0) | 9.8 (early 0) | 6.3 (early 0) | 6.8 (early 0) | 8.0 (early 0) |
| 10 | 12.9 (early 0) | 12.1 (early 0) | 8.7 (early 0) | 9.7 (early 0) | 10.4 (early 0) |

Values are filtered-signal onset minus prediction in ms.

## Checks

- PASS: Raw measured arrays unchanged (hash) (5/5)
- PASS: Every sensor has a detected first arrival in all three signals (filtered, raw, true) ()
- PASS: No pre-arrival (early) detections on filtered measured signal (S1:0, S2:0, S3:0, S4:0, S5:0)
- PASS: Measured-signal detections identical when truth/reference columns are zeroed (no truth leakage) (filtered and raw, 5 sensors)
- PASS: Plot data read-back equals arrays (rel 1e-9) (d2_timeseries.dat (3201, 16))

GNUplot: NOT EXECUTED: GNUplot with pngcairo+pdfcairo not available in this environment.

Integrity: manifest 78 files, mismatches before/after 0/0; changed outside phase5b: 0.
