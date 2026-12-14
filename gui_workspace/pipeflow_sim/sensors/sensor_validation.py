"""Sensor tests 1-7 plus two integrity checks. Criteria are written before results are judged."""
import numpy as np
import pandas as pd
from core.hydraulic_parameters import HydraulicParameters, G
from core.moc_solver import run_moc
from .pressure_sensor import SensorSpec, measure
from .sensor_array import run_array, OBSERVABLE
from .sensor_noise import gaussian_noise
from .sensor_calibration import lsb, draw_calibration


def row(test, quantity, value, criterion, passed, info=False):
    return dict(test=test, quantity=quantity, value=float(value), criterion=criterion,
                status="INFO" if info else ("PASS" if passed else "FAIL"))


IDEAL = dict(noise_std_Pa=0.0, tau_s=0.0, bits=None, delta_T_K=0.0)


def run_all(p=None):
    p = p or HydraulicParameters(valve_closure_start=1.0, t_end=6.0)
    res = run_moc(p)
    t, P = res.t, res.P[:, int(round(500 / p.dx))]
    rows = []
    # 1 ideal sensor
    d = measure(t, P, SensorSpec(**IDEAL))
    m = np.abs(d.measured_Pa - P).max()
    rows.append(row("S1", "ideal sensor: max |measured - true| [Pa]", m, "< 1e-6", m < 1e-6))
    # 2 quantization
    for bits in (12, 16):
        s = SensorSpec(bits=bits)
        d = measure(t, P, s, noise_seed=1)
        half = lsb(s.p_min_Pa, s.p_max_Pa, bits) / 2
        m = np.abs(d.err_quantization_Pa[~d.out_of_range]).max()
        rows.append(row("S2", f"{bits}-bit: max quantization error [Pa] (half LSB = {half:.3f})", m, "<= LSB/2", m <= half + 1e-9))
    # 3 noise statistics
    n, s0 = 1_000_000, 1000.0
    z = gaussian_noise(n, s0, 7)
    rows.append(row("S3", "noise mean [Pa], n=1e6", z.mean(), "|mean| < 4 sigma/sqrt(n)", abs(z.mean()) < 4 * s0 / np.sqrt(n)))
    rows.append(row("S3", "noise std / configured", z.std() / s0, "within 1 %", abs(z.std() / s0 - 1) < 0.01))
    r1 = np.corrcoef(z[:-1], z[1:])[0, 1]
    rows.append(row("S3", "lag-1 autocorrelation", r1, "|r| < 4/sqrt(n)", abs(r1) < 4 / np.sqrt(n)))
    # 4 first-order response: step and ramp, samples off the input grid
    tau, fs = 0.02, 733.0
    s = SensorSpec(**{**IDEAL, "tau_s": tau, "fs_Hz": fs})
    tg = np.arange(0, 201) * 0.005
    # ramp of slope m from 0: y = m (t - tau (1 - exp(-t/tau)))
    slope = 1e5
    d = measure(tg, slope * tg, s)
    exact = slope * (d.time_s - tau * (1 - np.exp(-d.time_s / tau)))
    e = np.abs(d.dynamic_output_Pa - exact).max() / (slope * tg[-1])
    rows.append(row("S4", "ramp response: max relative error", e, "< 1e-9", e < 1e-9))
    # step approximated by a ramp of width w; analytic response is the difference of two ramps
    w, A = 1e-7, 1e5
    ts = np.concatenate([[0.0, w], tg[1:]])
    d = measure(ts, np.where(ts > 0, A, 0.0), s)
    tm = d.time_s.to_numpy()
    # closed form of (ramp(t) - ramp(t-w))/w for t >= w, written to avoid cancellation
    exact = np.where(tm >= w, A * (1 - np.exp(-tm / tau) * np.expm1(w / tau) / (w / tau)), 0.0)
    e = np.abs(d.dynamic_output_Pa - exact).max() / A
    rows.append(row("S4", "step response (rise time 1e-7 s): max relative error", e, "< 1e-9", e < 1e-9))
    # 5 sampling preserves the wave-front onset (10 % of Joukowsky rise)
    thr = 0.1 * p.rho * p.a * p.V0
    t_on = t[np.argmax(np.abs(P - P[0]) > thr)]
    for fs, tau_s, judged in ((200, 0, True), (100, 0, False), (50, 0, False), (200, 0.001, False), (200, 0.016, False)):
        d = measure(t, P, SensorSpec(**{**IDEAL, "fs_Hz": fs, "tau_s": tau_s}))
        shift = d.time_s[np.argmax(np.abs(d.measured_Pa - P[0]) > thr)] - t_on
        rows.append(row("S5", f"fs={fs} Hz tau={tau_s*1e3:g} ms: onset shift [s]", shift, "0 <= shift <= 1/fs",
                        -1e-12 <= shift <= 1 / fs + 1e-12, info=not judged))
    # 6 range detection
    s = SensorSpec(**{**IDEAL, "p_min_Pa": 2.0e5, "p_max_Pa": 5.0e5})
    d = measure(t, P, s)
    truth = (P < 2.0e5) | (P > 5.0e5)
    miss = int((d.out_of_range.to_numpy() != truth).sum())
    rows.append(row("S6", f"narrow range: wrong flags ({int(truth.sum())} samples truly out)", miss, "= 0 and some out", miss == 0 and truth.sum() > 0))
    clipped = d.measured_Pa.min() >= 2.0e5 and d.measured_Pa.max() <= 5.0e5
    rows.append(row("S6", "output stays inside range", clipped, "true", clipped))
    d = measure(t, P, SensorSpec(**IDEAL))
    rows.append(row("S6", "0-10 bar range: flagged samples", d.out_of_range.sum(), "= 0", d.out_of_range.sum() == 0))
    d = measure(t, P, SensorSpec(**{**IDEAL, "p_overload_Pa": 4.0e5}))
    ok = np.array_equal(d.overload.to_numpy(), P > 4.0e5)
    rows.append(row("S6", "overload flag matches truth (test limit 4 bar)", ok, "true", ok))
    # 7 calibration
    b, eps, dT = 4200.0, -0.0061, 5.0
    s = SensorSpec(**{**IDEAL, "delta_T_K": dT})
    d = measure(t, P, s, b, eps)
    gain, off = np.polyfit(d.true_pressure_Pa, d.measured_Pa, 1)
    exp_off = b + 0.0005 * 1e6 * dT
    rows.append(row("S7", "recovered sensitivity error", gain - 1, f"= {eps} (rel 1e-9)", abs((gain - 1 - eps) / eps) < 1e-9))
    rows.append(row("S7", "recovered offset incl. temperature [Pa]", off, f"= {exp_off:g} (rel 1e-9)", abs(off / exp_off - 1) < 1e-9))
    worst = 0.0
    for k in range(5000):
        bb, ee = draw_calibration(15000.0, 1e6, [5, k])
        worst = max(worst, abs(bb), abs(bb + ee * 1e6))
    rows.append(row("S7", "5000 random calibrations: worst |error| over range [Pa]", worst, "<= 15000", worst <= 15000))
    # integrity
    diag, _ = run_array(res, SensorSpec(), [100, 500, 900])
    parts = diag[[c for c in diag.columns if c.startswith("err_")]].sum(axis=1) + diag.noise_Pa
    m = np.abs(parts - diag.error_Pa).max()
    rows.append(row("S8", "error budget closes: max residual [Pa]", m, "< 1e-6", m < 1e-6))
    a, _ = run_array(res, SensorSpec(), [100, 500, 900])
    same = a[OBSERVABLE].equals(diag[OBSERVABLE])
    rows.append(row("S9", "same seed gives identical observable data", same, "true", same))
    return pd.DataFrame(rows)
