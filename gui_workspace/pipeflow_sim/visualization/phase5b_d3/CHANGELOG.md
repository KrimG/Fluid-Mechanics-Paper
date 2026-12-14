# Phase 5B D3 changelog
## 0.3.0-d3
- Added pairwise normalised cross-correlation, signal-quality and reflection checks, synthetic and actual-data tests.
- Before any actual-data run, the spike check was changed from a raw-minus-filtered residual to an
  isolated-sample test, because synthetic tests showed the former flagged sharp but legitimate fronts.
- No existing file modified. D4 not started.
