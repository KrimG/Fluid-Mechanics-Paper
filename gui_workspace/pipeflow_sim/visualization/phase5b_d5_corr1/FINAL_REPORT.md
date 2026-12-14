# D5 final report: leak echo detection, delay and position (simulation only)

## Outcome
The corrected estimator removes the Stage 0 delay bias and locates a 5 mm leak from noisy simulated records
(median error 7 m). **Not every criterion passed**: noise-free position error reaches 6 m at 850 m (limit 5 m).
It depends strongly on a healthy reference record that matches the test conditions (see Limits).
Nothing here is experimentally validated. The sensor datasheet used in Phase 3 is for air, not water.

## Stage 0 (historical, unchanged)
FAIL: scaled-copy delay errors -14.00 ms (S3), -13.17 ms (S4), -1.92 ms (S5) against a 5 ms limit.

## Cause (diag1)
An orifice reflects `-C (sqrt(1 + dp/P0) - 1)` of an incident step `dp`, not a fixed fraction. The bias shrinks with the
step size, does not depend on leak size, and this law reproduces the simulated echo to within 0.4 % relative RMS.

## Correction (corr1)
- Template: the orifice law applied to each sensor's own healthy direct wave; delay `2 max(x_k - x, 0)/a` plus the
  closed-valve copy at `2(L - x)/a`.
- One candidate position `x` shared by all five sensors (1 m scan), one gain solved in closed form.
- Inputs: test record, healthy reference record, sensor positions, L, a, valve start time. No leak position or expected delay.
- `P0` is interpolated from the measured steady pressures. Leak diameter follows from the gain if `Cd` is assumed.
- Detection: drop in squared error divided by noise variance; threshold = 99 % quantile of leak-free trials.

Stage 0 versus corrected at x = 400 m (development case, same oracle window and thresholds):

| Sensor | Stage 0 delay error | corrected delay error |
|---|---|---|
| S3 | -14.00 ms | -2.07 ms |
| S4 | -13.17 ms | -0.79 ms |
| S5 | -1.92 ms | +0.02 ms |

## Acceptance criteria (fixed before evaluation; held-out positions 150-850 m)

| Criterion | Result |
|---|---|
| A: oracle-window delay <= 5 ms, amplitude within 20 % (20 sensor cases) | PASS, worst 2.18 ms |
| B: noise-free position error <= 5 m | **FAIL**, worst 6 m (850 m) |
| C: median error <= 10 m | PASS, 7 m |
| C: 90th percentile <= 30 m | PASS, 20 m |
| C: detection rate >= 90 % | PASS, 100.0 % |
| C: false-alarm rate <= 5 % (matched reference) | PASS, 0.4 % |

Primary condition: 5 mm leak, 1 kPa white noise, one test record, reference averaged over 10 records, 100 trials per position.

| Leak at (m) | median error (m) | p90 (m) | bias (m) | detected |
|---|---|---|---|---|
| 150 | 13 | 32 | -1.0 | 100 % |
| 250 | 10 | 25 | +0.6 | 100 % |
| 350 | 7 | 19 | -0.0 | 100 % |
| 450 | 6 | 15 | +1.3 | 100 % |
| 550 | 5 | 15 | +1.5 | 100 % |
| 650 | 5 | 13 | +1.9 | 100 % |
| 750 | 7 | 15 | +3.8 | 100 % |
| 850 | 7 | 15 | +6.0 | 100 % |

The pooled median meets 10 m, but the 150 m position alone does not.

## Other conditions (40 trials per position, no criteria)

| Changed | value | median (m) | p90 (m) | detected |
|---|---|---|---|---|
| leak diameter (mm) | 2.5 | 32 | 115 | 88 % |
| leak diameter (mm) | 4 | 10 | 30 | 99 % |
| leak diameter (mm) | 8 | 4 | 10 | 100 % |
| noise (kPa) | 0.5 | 4 | 10 | 100 % |
| noise (kPa) | 2 | 15 | 40 | 95 % |
| noise (kPa) | 5 | 37 | 120 | 85 % |
| test records averaged | 4 | 5 | 12 | 100 % |
| test records averaged | 16 | 3 | 9 | 100 % |

## Failure cases: reference or model mismatch
Position errors are noise-free; false alarms use a healthy pipe with 1 kPa noise.

| Mismatch | error at 350 m | error at 650 m | false alarms |
|---|---|---|---|
| wave speed minus 1pct | +5 m | +5 m | 0 % |
| wave speed plus 1pct | -4 m | -1 m | 0 % |
| reference V0 plus 1pct | +564 m | +181 m | 100 % |
| reference closure time plus 10ms | +8 m | -28 m | 0 % |
| test friction plus 10pct | -14 m | +3 m | 0 % |
| sensor gain drift 0p3pct | -68 m | -39 m | 0 % |
| reference V0 minus 1pct | -325 m | -625 m | 0 % |
| reference closure time minus 10ms | +625 m | +325 m | 100 % |
| test friction minus 10pct | +13 m | +1 m | 40 % |
| sensor gain drift minus 0p3pct | +66 m | +41 m | 100 % |

## Limits
- **Reference matching is the main weakness.** A 1 % flow difference, a 10 ms valve-timing difference or a 0.3 % sensor
  gain drift can cause hundreds of metres of error (flow, timing) or tens of metres (gain), and in one sign up to 100 %
  false alarms. A field method would need the reference taken under tightly repeated conditions, or a reference-free design.
- The generator and estimator share the same pipe physics (MOC, quasi-steady orifice). Real leaks, unsteady friction, pipe
  viscoelasticity, fittings, coloured noise and clock offsets are not modelled.
- Known inputs assumed: L, a, sensor positions, valve start time. One leak only, orifice exponent 0.5.
- The valve copy is modelled as a closed-valve reflection. For leaks beyond 500 m the echo reaches a still-closing valve;
  this is the likely, untested, reason for the growing bias (up to 6 m noise-free) near the valve.
- Small leaks degrade quickly: at 2.5 mm the median error is about 30 m and the p90 above 100 m.
- Positions were tested on solver nodes only (5 m spacing). Leaks outside 150-850 m were not evaluated.
- The estimator was designed after seeing the x = 400 m case; that case is excluded from all held-out criteria.
- D3/D4 agreement is not independent validation: they use the same simulated curves and estimator.

## Cross-version floating-point comparisons
D4 and Stage 0 each have a byte-for-byte published-output test. Both pass with the versions in `REGRESSION_SUMMARY.txt`.
On other NumPy/SciPy versions or platforms, last-digit differences could fail them; that was not reproduced here (only one
environment available). The frozen tests are unchanged. corr1 adds a tolerant check of the Stage 0 outputs (floats within
tolerance; keys, lengths, strings, booleans and integers exact).
## Relation to Phase 4
The existing Phase 4 forward-model localisation reports a 1 m median and 4 m 95th-percentile error in its own validation,
with detection 100 % and false alarms 1 %. That is better than corr1. The conditions and assumptions are not matched, so
this is not a controlled comparison. corr1's role is an echo-delay method that needs a healthy record instead of running
the flow solver for candidate leaks; do not present it as the project's most accurate locator.
