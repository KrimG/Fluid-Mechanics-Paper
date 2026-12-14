# Phase 7 validation record
Status: **no run recorded yet.** Run `tests/run_phase7_tests.m`; it writes `output/phase7_test_results.csv` (PASS/FAIL/BLOCKED per test), `phase7_vs_phase6_comparison.csv`, `phase7_vs_phase6_arrival.csv`, scenario CSV/MAT files and 3D PNGs. Paste the console table back so this record can be completed with real numbers.
Tests: T01 geometry; T02 library build; T03 model construction+compile; T05 no-leak (A); T06 leak (B); T07 valve (C); T08 leak transient (D); T09 five sensors; T10 mass balance; T11 stability; T12 Phase 6 comparison (report-only); T13 3D visualization.

## First run (user-reported, BEFORE the log-truncation fix; not a final result)
T01 PASS, T02 PASS, T03 PASS, T05 PASS (max dH vs Phase 6 2.5e-11 m), T06 PASS (Q_leak 3.4221e-4 m3/s, rel 8e-13), T09 PASS, T10 PASS, T11 PASS, T12 report written.
T07 FAIL (rise 3.91 m vs Joukowsky 30.58 m), T08 FAIL (arrival NaN), T13 FAIL (invalid FaceColor).
Suspected cause: Simscape logging limited to the last 5000 points, truncating the transient start. Fix applied (SimscapeLogLimitData off + extractor guard); re-run pending. The T07/T12 transient numbers from this run must not be used.
