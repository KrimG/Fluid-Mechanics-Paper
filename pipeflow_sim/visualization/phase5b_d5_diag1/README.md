# D5 diag1: why did Stage 0 read the echo early?
Oracle study (no-leak twin, true position), noise free, simulation only. Criteria in `config/diag1_config.json` were written before the sweeps.

| Test | Result |
|---|---|
| H1: bias vanishes for small pressure steps | S3 -14.0 -> -3.1 ms, S4 -13.2 -> -2.2 ms as step/steady pressure goes 0.76 -> 0.05: pass |
| H2: bias independent of leak size (2.5-10 mm) | spread <= 0.51 ms: pass |
| H3: orifice law reproduces the echo at the true delay | relative RMS <= 0.39 % (scaled copy at base case >= 5.3x worse): pass |

Conclusion (for this model): the bias comes from the square-root orifice law. A scaled copy is the wrong template.
A residual of about -3 ms at S3 remains at the smallest step; its cause was not investigated.
Run: `python -B run_diag1.py`, then `python -B make_manifest_diag1.py write-outputs`.
