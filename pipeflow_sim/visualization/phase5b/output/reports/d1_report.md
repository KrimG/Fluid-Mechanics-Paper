# D1 report: raw vs filtered pressure

Filter: **4th-order Butterworth, 20 Hz, zero-phase** (fs = 200 Hz). Runtime 0.77 s.

Scope: one scenario, one noise seed (2024). Truth and calibrated columns are used **only for scoring**, never to choose the filter.

## Noise reduction

| Sensor | x (m) | baseline std raw (Pa) | baseline std filt (Pa) | ratio | noise RMS raw | noise RMS filt | ratio |
|---|---|---|---|---|---|---|---|
| S1 | 100 | 987 | 502 | 0.508 | 1009 | 433 | 0.429 |
| S2 | 300 | 1034 | 447 | 0.433 | 985 | 424 | 0.430 |
| S3 | 500 | 985 | 368 | 0.373 | 1016 | 418 | 0.412 |
| S4 | 700 | 944 | 421 | 0.446 | 985 | 430 | 0.437 |
| S5 | 900 | 1098 | 368 | 0.335 | 995 | 427 | 0.429 |

Theory for white noise (this filter): std ratio 0.4246. Baseline window = 0 to 0.5 s (100 samples, so its ratio is statistically noisy and includes record-start edge effects).

## RMSE against simulated true pressure

| Sensor | raw (Pa) | filtered (Pa) | calibration bias RMS (Pa) | filter distortion RMS (Pa) |
|---|---|---|---|---|
| S1 | 6323 | 6260 | 6255 | 162.2 |
| S2 | 3547 | 3439 | 3400 | 161.4 |
| S3 | 5419 | 5342 | 5315 | 160.8 |
| S4 | 4621 | 4538 | 4531 | 165.0 |
| S5 | 2120 | 1929 | 1870 | 163.6 |

The calibration bias (Phase 3 systematic error) is not removable by filtering and sets the RMSE floor.

## Peak distortion and delay

| Sensor | surge (kPa) | max distortion (Pa) | % of surge | min distortion (Pa) | peak-time shift (ms) | lag filt vs raw (ms) |
|---|---|---|---|---|---|---|
| S1 | 141.7 | -1103 | -0.778 | 1045 | -5.0 | -0.000 |
| S2 | 296.0 | 407 | 0.138 | -391 | -85.0 | -0.001 |
| S3 | 297.2 | 307 | 0.103 | -533 | -15.0 | 0.001 |
| S4 | 300.8 | 424 | 0.141 | 7 | -85.0 | 0.000 |
| S5 | 298.9 | -3 | -0.001 | 2 | 10.0 | -0.000 |

Peak distortion = max(H(calibrated)) - max(calibrated): filter effect only, noise-free. Causal-filter DC group delay would be 20.1 ms; zero-phase has none by construction.

## Validation

- PASS: Raw measured arrays unchanged after filtering (hash) (5/5 sensors identical)
- PASS: Raw arrays are write-protected in memory (flags.writeable=False)
- PASS: Filter outputs are distinct buffers from raw ()
- PASS: Filtered output bit-identical when truth/reference columns are zeroed (no truth leakage) (5/5 sensors)
- PASS: Time grid: 3201 samples, uniform dt, fs matches run_config (N=3201, dt=5.000000 ms, max deviation 9.9e-16 s, fs=200 Hz)
- PASS: No out-of-range / overload flags in the records (S1: oor=0, ovl=0; S2: oor=0, ovl=0; S3: oor=0, ovl=0; S4: oor=0, ovl=0; S5: oor=0, ovl=0)
- PASS: Plot data file read-back equals arrays (rel 1e-9) (d1_timeseries.dat: 3201x21 values, worst excess over tolerance -1.0e-09)
- PASS: V1 poles inside unit circle (max |pole| = 0.795449)
- PASS: V2 |H(f)| equals analytic pre-warped Butterworth (<1e-10) (max abs deviation = 1.33e-15)
- PASS: V3 DC gain = 1; |H(fc)| = 1/sqrt2 (causal) ; |H(fc)|^2 = 0.5 (zero-phase) (|H(0)|=1.000000000000, |H(fc)|=0.707106781 (-3.010 dB), zero-phase -6.021 dB)
- PASS: V4 constant (400 kPa) preserved (<1e-6 Pa) (max err zero_phase=2.33e-10 Pa, causal=3.49e-10 Pa)
- PASS: V5 zero-phase sine gain = |H|^2 and zero lag (2, 20, 60 Hz) (2 Hz: gain meas 1.00000 vs pred 1.00000, lag 0.0000 ms; 20 Hz: gain meas 0.50000 vs pred 0.50000, lag -0.0000 ms; 60 Hz: gain meas 0.00001 vs pred 0.00001, lag -0.0000 ms)
- PASS: V6 causal delay at 2 Hz matches analytic phase delay (<0.2 ms) (measured 20.140 ms, analytic 20.139 ms; DC group delay 20.106 ms)
- PASS: V7 white-noise std ratio matches theory (<1 %) (zero_phase: measured 0.4256, predicted 0.4246; causal: measured 0.4524, predicted 0.4515)
- PASS: V8 zero-phase output is time-reversal symmetric away from record ends (<1e-9, interior > 0.5 s) (interior max diff = 2.81e-12; end-region (first/last 0.5 s) max diff = 1.76e-02 (unit-variance input; edge-only, from initial-condition handling of sosfiltfilt))
- PASS: V9 linearity (<1e-9) (max deviation = 5.49e-15)
- PASS: V10 apply_filter signature has no truth/reference arguments (parameters = ['sos', 'x', 'mode', 'padtype'])
- PASS: V11 mean level at the first 0.25 s retained (|bias| < 1 kPa; odd padding) (mean offset = 102.0 Pa (white-noise driven))

GNUplot: NOT EXECUTED: GNUplot with pngcairo+pdfcairo not available in this environment.

Integrity: manifest 78 files, mismatches before/after = 0/0; 124 project files hashed, changed outside phase5b: 0.
