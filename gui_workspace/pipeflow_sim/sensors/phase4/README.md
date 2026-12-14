# Phase 4: leak localization (controlled baseline only)

    pip install -r requirements.txt
    python run_phase4.py                     # estimate + validation, about 2-3 min, writes output_phase4/
    python run_phase4.py --skip-validation   # estimate only

Exit code 1 if any validation row is FAIL. Equations: MATH_DESIGN.md.

## Status: controlled baseline only; 95 % coverage NOT proven
* B5 criterion (fixed before the run): Wilson 95 % lower bound of the 95 %-set coverage >= 90 %, with >= 300
  detected leak trials. Nominal level (95 %) and minimum acceptable coverage (90 %) are separate quantities.
* Result (6 positions x 50 seeds): 289 covered / 11 missed of 300 = 96.3 %, Wilson 95 % interval 93.6-97.9 %. B5 PASS.
  The interval contains 95 %, so the data are consistent with 95 % but do not prove it.
* The earlier 60-trial run (10 seeds per position, 0.883, 53/60) is the first 10 seeds of each position of this
  run; the sample was too small to resolve the criterion (standard error about 3 points).
* Phase 3 dataset: the 95 % set just misses the true position (by 0.25 m); a single case, INFO only.
* Not tested: parameter uncertainty (wave speed, friction, closure timing, clock error), other sensor layouts,
  leak sizes, noise levels, multiple leaks. The inverse crime is only partly avoided (same equations and sensor model).
  The 95 % set assumes the chi2_1 asymptotic cutoff (3.84); it is not recalibrated.

## Built
data_loader, signal_preprocessing (noise estimate only), forward_model, leak_localization,
localization_metrics, localization_validation, plots.
## Not yet built
filtering, transient_detection, cross_correlation, time_delay_estimation, scenario_analysis, and the
model-free residual and echo-delay cross-checks of the design.
