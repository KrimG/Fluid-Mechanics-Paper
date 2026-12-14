# D5 changelog
## v1 (Stage 0 only)
- Added isolated increment `visualization/phase5b_d5`; no D1-D4 or earlier-phase file was modified.
- Oracle leak/no-leak comparison, pre-registered gate, shape diagnostic, tests, manifests.
- Disclosure: before fixing the estimator, the raw leak-minus-no-leak waveforms were inspected (exploration). This showed the
  echo plateau about 15 % below linear theory and valve-reflected copies at S4/S5. Gate thresholds were not changed after the formal run.
- Gate outcome: FAIL (delay at S3, S4). Option A halted per the agreed protocol.
