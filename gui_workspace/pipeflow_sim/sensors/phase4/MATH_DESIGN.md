# Phase 4 mathematical design (written before implementation)

## 1. Forward model
h_s(t; x, k) = rho g H(x_s, t) from the unchanged MOC solver, sampled at the DAQ instants through the
nominal first-order sensor response (tau dp/dt + p = h). x = leak position [m]; k = Cd A_L = effective
leak area [m^2]. MOC: C+ H_P = C_P - B Q_P, C- H_P = C_M + B Q_P, B = a/(gA), R = f dx/(2 g D A^2),
dt = dx/a. Leak node: Q_up - Q_dn = Q_L = k sqrt(2 g H_L) (outflow only). Valve: Q^2 = Cv0 tau_v(t)^2 H.

Known in the controlled baseline: L, D, a, f, V0, H_end, rho, linear closure (start 1.0 s, 0.5 s),
sensor positions, sensor response time, calibration tolerance. Never known: x, k, per-sensor gain/offset.

## 2. Measurement model
y_s[n] = (1 + e_s) h_s(t_n; x, k) + b_s + w_s[n],   w ~ N(0, sigma^2), independent.
sigma is estimated from the pre-event record (t < closure start), pooled over sensors.

## 3. Variables and bounds
| Variable | Bound | Basis |
|---|---|---|
| x | 20 ... 980 m | pipe ends excluded (leak indistinguishable from a boundary) |
| k | Cd pi d^2/4, Cd=0.62, d = 2 ... 12 mm | declared search range |
| e_s | |e_s| <= 0.0075, prior std 0.0075/sqrt(3) | half of +/-1.5 %FS accuracy, as gain |
| b_s | |b_s| <= 7500 Pa, prior std 7500/sqrt(3) | half of +/-1.5 %FS accuracy, as offset |
The equal split and uniform distribution are the Phase 3 assumptions, not datasheet facts. An
optimizer that knows them is matched to the simulator; a real sensor needs its calibration certificate.

## 4. Objective and hypotheses
J(x,k) = min over e,b within bounds of
  sum_s [ sum_n (y_s[n] - (1+e_s) h_s[n] - b_s)^2 / sigma^2 + e_s^2/s_e^2 + b_s^2/s_b^2 ]
The inner problem is linear in (e_s, b_s): a 2-variable box-constrained least squares per sensor.
H0 (no leak): J0 = J with Q_L = 0 (separate simulation). H1: J1 = min J(x,k).
Detection statistic Lambda = J0 - J1. Threshold = 99th percentile of Lambda on independent no-leak
realizations (grid N=400, seeds not reused in testing). x has no meaning under H0, so no
chi-square threshold is assumed.

## 5. Search
Templates on the N=200 grid (5 m) for every node and d = 2,3,4,5,6,7,8,9,10,12 mm. Coarse cost on all
templates, then 0.5 m refinement by linear interpolation of traces in x and k wherever the coarse cost is
within 100 of the minimum. Record used: 0 ... 6 s.

## 6. Uncertainty, ambiguity, status
Profile P(x) = min_k J(x,k). 95 % set: P(x) - J1 <= 3.84 (asymptotic, assumes correct model; its
empirical coverage is measured). NO_LEAK: Lambda <= threshold. AT_BOUND: estimate on a bound of x or k.
AMBIGUOUS: another local minimum of P, >= 25 m away, within 9 of J1, or a 95 % set in separate pieces.
POOR_FIT: J1/n_samples > 1.15. Otherwise LOCALIZED. All local minima within 25 of J1 are reported.

## 7. Identifiability limitations
1. Only the product Cd*d^2 is identifiable; diameter is quoted "at Cd = 0.62".
2. x and k are coupled; their correlation is reported. Separation relies on echo time (x) and size (k).
3. The leak's transmission loss (~0.7 %) is the same size as the gain tolerance, so amplitude between
   sensors carries little information. Echo timing carries it.
4. One echo delay at one sensor is mirror-ambiguous (x_s +/- a tau/2); several sensors resolve it.
5. Sensor-to-sensor direct-wave delay is independent of x and is not used to localize.
6. Near the reservoir the leak sees a nearly fixed pressure and reflects a weak, short-lived signature.
7. Friction is quasi-steady and fixed. Real unsteady friction could be confused with a leak.
8. One leak only. Two leaks would give a wrong single-leak answer, possibly without a POOR_FIT flag.
9. Errors in a, f, V0, H_end, closure or clocks are not fitted here; they are the next scenario study.
10. The solver sets the reservoir head from H_end and the leak; a real rig fixes the reservoir head.

## 8. Controlled-baseline test plan and pass criteria (fixed before running)
Test data: grid N=1000 (templates N=200), d = 5 mm, x = 137, 263, 437, 581, 712, 868 m (all between
template nodes), 50 noise + calibration realizations each (300 trials); 100 no-leak realizations.
PASS requires: detection rate >= 0.95; false-alarm rate <= 0.05; median |error| <= 10 m;
95th percentile |error| <= 25 m (over detected cases); the Wilson 95 % lower bound of the 95 % set coverage >= 0.90 with >= 300 detected leak trials
(nominal level 95 % and minimum acceptable coverage 90 % are separate; passing does not prove 95 % coverage).
Passing shows only that the controlled baseline works. It is not evidence of success under uncertainty.
Residual inverse crime: same equations and sensor model in both grids.
