"""D1 metrics. Truth/reference arrays are used ONLY here, for scoring."""
import numpy as np


def rmse(a, b=0.0):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def mask(t, lo, hi):
    return (t >= lo - 1e-12) & (t <= hi + 1e-12)


def lag_subsample(a, b, max_lag):
    """Lag (samples) of b relative to a (positive = b is later) from the normalised
    cross-correlation peak, refined by a 3-point parabola."""
    a = np.asarray(a, float) - np.mean(a)
    b = np.asarray(b, float) - np.mean(b)
    n = len(a)
    lags = np.arange(-max_lag, max_lag + 1)
    c = []
    for L in lags:
        if L >= 0:
            x, y = a[: n - L], b[L:]
        else:
            x, y = a[-L:], b[: n + L]
        c.append(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y)))
    c = np.array(c)
    k = int(np.argmax(c))
    if 0 < k < len(c) - 1:
        d = c[k - 1] - 2 * c[k] + c[k + 1]
        frac = 0.5 * (c[k - 1] - c[k + 1]) / d if d != 0 else 0.0
    else:
        frac = 0.0
    return float(lags[k] + frac), float(c[k])


def sensor_metrics(t, dt, rec, filt, filt_cal, cfg, fs):
    """rec: raw+truth arrays; filt = H(measured); filt_cal = H(calibrated) (noise-free filter response)."""
    raw, true, cal = rec["measured_Pa"], rec["true_pressure_Pa"], rec["calibrated_Pa"]
    b0, b1 = cfg["baseline_window_s"]
    e0, e1 = cfg["extended_baseline_window_s"]
    tr0, tr1 = cfg["transient_window_s"]
    ex = cfg["edge_exclusion_s"]
    mb, me = mask(t, b0, b1), mask(t, e0, e1)
    mi = mask(t, t[0] + ex, t[-1] - ex)          # interior (edge-effect-free) samples
    mt = mask(t, tr0, tr1)
    m = {"x_m": rec["x_m"], "n_samples": int(len(t)), "n_baseline": int(mb.sum()),
         "n_interior": int(mi.sum())}

    # --- blind noise estimates (measured signal only) ---
    m["baseline_std_raw_Pa"] = float(np.std(raw[mb], ddof=1))
    m["baseline_std_filt_Pa"] = float(np.std(filt[mb], ddof=1))
    m["baseline_ratio"] = m["baseline_std_filt_Pa"] / m["baseline_std_raw_Pa"]
    m["extbaseline_std_raw_Pa"] = float(np.std(raw[me], ddof=1))
    m["extbaseline_std_filt_Pa"] = float(np.std(filt[me], ddof=1))
    m["extbaseline_ratio"] = m["extbaseline_std_filt_Pa"] / m["extbaseline_std_raw_Pa"]

    # --- scoring against simulated references ---
    noise_raw = raw - cal                      # actual injected noise + quantization (+range) component
    noise_filt = filt - filt_cal               # residual noise after filtering
    m["noise_rms_raw_Pa"] = rmse(noise_raw)
    m["noise_rms_filt_Pa"] = rmse(noise_filt)
    m["noise_rms_filt_interior_Pa"] = rmse(noise_filt[mi])
    m["noise_ratio"] = m["noise_rms_filt_Pa"] / m["noise_rms_raw_Pa"]
    m["noise_reduction_pct"] = 100.0 * (1.0 - m["noise_ratio"])
    m["rmse_true_raw_Pa"] = rmse(raw, true)
    m["rmse_true_filt_Pa"] = rmse(filt, true)
    m["rmse_true_filt_interior_Pa"] = rmse(filt[mi], true[mi])
    m["rmse_true_raw_interior_Pa"] = rmse(raw[mi], true[mi])
    m["rmse_cal_raw_Pa"] = rmse(raw, cal)
    m["rmse_cal_filt_Pa"] = rmse(filt, cal)
    m["rmse_cal_filt_interior_Pa"] = rmse(filt[mi], cal[mi])
    m["calibration_bias_mean_Pa"] = float(np.mean(cal - true))          # systematic, filter cannot remove
    m["calibration_bias_rms_Pa"] = rmse(cal, true)
    m["filter_distortion_rms_Pa"] = rmse(filt_cal, cal)                # noise-free: pure filter effect
    m["filter_distortion_rms_interior_Pa"] = rmse(filt_cal[mi], cal[mi])
    m["filter_distortion_max_abs_Pa"] = float(np.max(np.abs(filt_cal - cal)))

    # --- peaks inside the transient window ---
    base = float(np.mean(cal[mask(t, b0, b1)]))
    def pk(a):
        i = int(np.argmax(np.where(mt, a, -np.inf))); j = int(np.argmin(np.where(mt, a, np.inf)))
        return float(a[i]), float(t[i]), float(a[j]), float(t[j])
    for tag, a in [("raw", raw), ("filt", filt), ("true", true), ("cal", cal), ("filtcal", filt_cal)]:
        mx, tmx, mn, tmn = pk(a)
        m[f"peak_max_{tag}_Pa"], m[f"peak_max_{tag}_t_s"] = mx, tmx
        m[f"peak_min_{tag}_Pa"], m[f"peak_min_{tag}_t_s"] = mn, tmn
    m["surge_amp_cal_Pa"] = m["peak_max_cal_Pa"] - base
    m["trough_amp_cal_Pa"] = base - m["peak_min_cal_Pa"]
    m["peak_distortion_max_Pa"] = m["peak_max_filtcal_Pa"] - m["peak_max_cal_Pa"]    # filter-only
    m["peak_distortion_min_Pa"] = m["peak_min_filtcal_Pa"] - m["peak_min_cal_Pa"]
    m["peak_distortion_max_pct_of_surge"] = 100 * m["peak_distortion_max_Pa"] / m["surge_amp_cal_Pa"]
    m["peak_distortion_min_pct_of_trough"] = (100 * m["peak_distortion_min_Pa"] / m["trough_amp_cal_Pa"]
                                              if m["trough_amp_cal_Pa"] > 0 else float("nan"))
    m["peak_max_err_raw_vs_true_Pa"] = m["peak_max_raw_Pa"] - m["peak_max_true_Pa"]
    m["peak_max_err_filt_vs_true_Pa"] = m["peak_max_filt_Pa"] - m["peak_max_true_Pa"]
    m["peak_max_time_shift_filtcal_s"] = m["peak_max_filtcal_t_s"] - m["peak_max_cal_t_s"]

    # --- delay (sub-sample cross-correlation, interior samples) ---
    L = cfg["delay_search_samples"]
    lag, rho = lag_subsample(raw[mi], filt[mi], L)
    m["lag_filt_vs_raw_ms"], m["lag_filt_vs_raw_rho"] = 1e3 * lag * dt, rho
    lag2, rho2 = lag_subsample(cal[mi], filt_cal[mi], L)
    m["lag_filtcal_vs_cal_ms"], m["lag_filtcal_vs_cal_rho"] = 1e3 * lag2 * dt, rho2
    return m
