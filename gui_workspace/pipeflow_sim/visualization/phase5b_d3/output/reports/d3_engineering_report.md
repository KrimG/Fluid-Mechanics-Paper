# Phase 5B D3 engineering report: cross-correlation diagnostics

**D4 has NOT been started.** Package: `phase5b_d3_increment_v1.zip`.

## 1. Implementation summary
Pairwise normalised cross-correlation for all ten sensor pairs, with quality and reflection screening and a
validity status with explanation per pair. Result on the Phase 3 dataset: **6 valid, 4 inconclusive, 0 rejected**.
This is a signal diagnostic. It does not detect or locate leaks.

## 2. New and modified files
All files are new, under `visualization/phase5b_d3/`: `run_d3.py`, `make_manifest_d3.py`,
`config/d3_config.json`, `pipeflow_d3/{__init__,correlation,quality,runner_d3}.py`, `tests/test_d3.py`,
`output/reports/*`, `README.md`, `CHANGELOG.md`, two `SHA256SUMS_d3_*.txt`.

**Modified existing files: none.** The proposed location was `visualization/phase5b/`. It was not used because the
D1/D2 manifest tests fail on any added or edited file there, and fixing that would mean editing protected manifests.
D1 filtering, D2 onset detection and the loader helpers are imported read-only.

## 3. Algorithm
1. Read only time, sensor, position, `measured_Pa`, `out_of_range`, `overload`.
2. Apply the D1 filter (4th-order Butterworth, 20 Hz, zero-phase); find each sensor's first 5-sigma onset with the D2 detector.
3. Differentiate (central difference), so the closure ramp becomes a pulse.
4. Template: the earlier-onset sensor, from onset - 0.1 s for up to 0.9 s, cut short so that it ends before the
   first reservoir reflection at the sensor nearer x = 0.
5. Pearson correlation against the other sensor over lags of -1 to +1 s; parabolic sub-sample peak.
6. Apparent speed = separation / |lag| for valid pairs only. Resolution figure = speed x 5 ms / |lag|.

Inconclusive if: reflection overlap, peak at range edge, peak < 0.7, another value >= 0.9 x peak more than
0.1 s away, lag under 2 samples, or lag sign opposite to onset order.

## 4. Lag sign convention
For pair (A, B): **lag = t_B - t_A**. Positive: B receives later. Negative: B receives earlier.
Pairs are ordered S1..S5 and the wave travels from the valve (x = 1000 m), so all lags here are negative.

## 5. Reflection handling
- The reservoir reflection reaches a sensor at x about 2x/a after the direct wave (a = 1000 m/s).
- A pair is **contaminated** if that time, less a 0.05 s guard, is shorter than the 0.5 s closure ramp. This
  applies to S1 (0.2 s), so all four S1 pairs are inconclusive even though their correlation peaks are high.
- "no boundary reflection expected in window" rests on geometry and an assumed wave speed. It is not proof of
  a pure direct wave.
- **Interior reflectors are not modelled.** The simulated scenario includes a leak, which reflects part of the
  wave, so such reflections may lie inside windows. D3 does not use leak information and cannot separate them.

## 6. Clipping and signal quality
Invalid samples: instrument flags, within one ADC step of the 0 or 1 MPa range limit, runs of 5 or more
identical samples (flat bottom or top), and isolated spikes (beyond both neighbours by 10 x baseline raw std).
A window is rejected if it holds any invalid sample, is constant, or varies by less than 5 x baseline sigma.
Constant records, near-zero baseline sigma and missing onsets reject the pair.
**Actual data: no flagged, range-limit, flat-run or spike samples found**, so these checks are exercised only
by synthetic tests.

## 7. Synthetic test results
20 of 20 passed, 0 failed, 0 skipped (0.16 s): known, sub-sample, positive, negative and swapped lags; noise;
weak correlation; ambiguous peaks; five-sensor consistency; constant, no-transient, flat-bottom, clipped,
flagged, spike, low-variation, short-window, end-of-record, reflection-overlap and invalid-array cases.
These show the code behaves as designed on generated signals. They do not validate sensor performance.

One change during development: the first spike check (raw minus filtered) rejected sharp legitimate fronts in two
synthetic tests. It was replaced before any actual-data run. No parameter was changed after seeing actual results.

## 8. Actual Phase 3 results (simulated measurements)
| Pair | Sep. (m) | Template window (s) | Lag or candidate (s) | Speed (m/s) | Peak r | Reflection | Validity |
|---|---|---|---|---|---|---|---|
| S1-S2 | 200 | 1.605-1.855 (S2) | -0.1969 (candidate) | - | 0.992 | contaminated | inconclusive |
| S1-S3 | 400 | 1.400-1.650 (S3) | -0.3954 (candidate) | - | 0.979 | contaminated | inconclusive |
| S1-S4 | 600 | 1.200-1.450 (S4) | -0.5967 (candidate) | - | 0.991 | contaminated | inconclusive |
| S1-S5 | 800 | 1.005-1.255 (S5) | -0.7939 (candidate) | - | 0.993 | contaminated | inconclusive |
| S2-S3 | 200 | 1.400-2.050 (S3) | -0.2006 | 996.8 +/- 25 | 0.987 | none expected | valid |
| S2-S4 | 400 | 1.200-1.850 (S4) | -0.4009 | 997.7 +/- 12 | 0.988 | none expected | valid |
| S2-S5 | 600 | 1.005-1.655 (S5) | -0.6000 | 999.9 +/- 8 | 0.992 | none expected | valid |
| S3-S4 | 200 | 1.200-2.100 (S4) | -0.1990 | 1005.0 +/- 25 | 0.993 | none expected | valid |
| S3-S5 | 400 | 1.005-1.905 (S5) | -0.3989 | 1002.9 +/- 13 | 0.993 | none expected | valid |
| S4-S5 | 200 | 1.005-1.905 (S5) | -0.1994 | 1002.9 +/- 25 | 0.995 | none expected | valid |

Signal quality was "ok" and clipping "none found" for every pair. S1-S2 is also ambiguous (second peak 0.983
against 0.992). Full reasons are in `d3_pairs.csv`.

Closure check (lag AC = lag AB + lag BC): all 4 triples of valid pairs agree within 1.3 ms (tolerance 10 ms).

Regression: the existing D1/D2 suite passed 46 of 46. D3 suite: 27 of 27 (20 synthetic, 5 actual-data, 2 integrity).

## 9. Integrity verification
- Original baseline: 78/78 hashes match.
- All 182 files present before D3 (Phase 1-4, 5A, D1, D2, data, manifests) are unchanged.
- D1/D2 manifests verify (25 source, 30 output). D3 has its own source and output manifests.
- Rerunning D3 reproduces its reports and manifests byte for byte on the same machine.
- Clean-extraction results are reported at delivery (they can only be measured after this file is packaged).

## 10. Scientific limitations
- One simulated scenario and one noise seed; no statistics, field data or parameter sensitivity study.
- Speeds of 997-1005 m/s agree with the simulator's 1000 m/s input. This is a consistency check, not an
  independent measurement, and the window rules also use that input.
- Lags and D2-style onset differences come from the same signals; closure agreement is not independent either.
- The sampling step is 5 ms. Sub-sample lags rely on interpolation; the +/- figure is one sample, not a confidence interval.
- Zero-phase filtering is offline (non-causal).
- Thresholds (0.7, 0.9, run length 5, spike factor 10) are engineering choices and have not been calibrated.
- Windowing needs known geometry, wave speed and closure duration.

## 11. Exact ZIP filename
`phase5b_d3_increment_v1.zip`
