"""Per-sensor performance metrics (evaluation only: these use ground truth)."""
import numpy as np
import pandas as pd


def _snr(signal, err):
    n = np.mean(err ** 2)
    return float("inf") if n == 0 else float(10 * np.log10(np.mean(signal ** 2) / n))


def metrics(diag, spec, pre_event_s):
    rows = []
    for name, d in diag.groupby("sensor", sort=False):
        e = d.error_Pa.to_numpy()
        sig = d.true_pressure_Pa.to_numpy() - d.true_pressure_Pa.iloc[0]
        pre = d.time_s.to_numpy() < pre_event_s
        bias = e[pre].mean() if pre.any() else np.nan
        rows.append(dict(sensor=name, x_m=d.x_m.iloc[0], rmse_Pa=np.sqrt(np.mean(e ** 2)), mae_Pa=np.abs(e).mean(),
                         max_abs_error_Pa=np.abs(e).max(), rmse_after_baseline_Pa=np.sqrt(np.mean((e - bias) ** 2)),
                         snr_raw_dB=_snr(sig, e), snr_after_baseline_dB=_snr(sig, e - bias),
                         sampling_interval_s=1 / spec.fs_Hz, tau_s=spec.tau_s, t90_s=spec.tau_s * np.log(10),
                         std_uncertainty_Pa=spec.uncertainty_Pa(), out_of_range_samples=int(d.out_of_range.sum())))
    return pd.DataFrame(rows)
