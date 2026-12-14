# Error-handling test (damaged copies inside build/damaged_copy; originals untouched)

- [PASS] NaN in pressure -> p1: status=SKIPPED, figures=0; message: pressure_distribution.csv: column 'pressure_Pa_gauge' has 1 missing/non-finite values
- [PASS] missing column -> p3: status=SKIPPED, figures=0; message: pressure_distribution.csv: missing columns ['pressure_Pa_gauge']; found ['time_s', 'node', 'x_m', 'head_m', 'p_bad']
- [PASS] irregular position grid -> p1: status=SKIPPED, figures=0; message: position grid: irregular spacing (min 2, max 8)
- [PASS] truncated rows (incomplete grid) -> p3: status=SKIPPED, figures=0; message: pressure_distribution.csv: 60494 rows != 301 x 201 (incomplete grid)

Overall: PASS
