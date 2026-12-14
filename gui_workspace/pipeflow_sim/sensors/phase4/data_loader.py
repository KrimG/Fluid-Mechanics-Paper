"""Loads the only two things the estimator may see: observable samples and prior knowledge."""
import json
import numpy as np
import pandas as pd

COLUMNS = ["time_s", "sensor", "x_m", "measured_Pa"]
HYDRAULIC_KEYS = {"L", "D", "a", "f", "V0", "H_end", "rho", "valve_closure_time", "valve_closure_start"}


def load_priors(path):
    with open(path) as fh:
        c = json.load(fh)
    extra = set(c["hydraulic"]) - HYDRAULIC_KEYS
    if extra:
        raise ValueError(f"priors contain keys the estimator may not know: {sorted(extra)}")
    return c


def to_arrays(df, fs, record_s):
    """Returns (t, x_sensors, y[n_sensors, n_samples], names). Requires a common, gap-free time base."""
    if list(df.columns) != COLUMNS:
        raise ValueError(f"expected exactly the observable columns {COLUMNS}, got {list(df.columns)}")
    names, xs, ys, t = [], [], [], None
    for name, g in df.groupby("sensor", sort=False):
        g = g.sort_values("time_s")
        g = g[g.time_s <= record_s + 1e-9]
        tg = g.time_s.to_numpy()
        if t is None:
            t = tg
            if len(t) != int(round(record_s * fs)) + 1 or not np.allclose(t, np.arange(len(t)) / fs, atol=1e-9):
                raise ValueError("time base does not match the declared sampling rate and record length")
        elif len(tg) != len(t) or not np.allclose(tg, t, atol=1e-9):
            raise ValueError(f"sensor {name} is on a different time base (not supported in the baseline)")
        if not np.isfinite(g.measured_Pa).all():
            raise ValueError(f"sensor {name} has non-finite samples")
        names.append(name)
        xs.append(float(g.x_m.iloc[0]))
        ys.append(g.measured_Pa.to_numpy(float))
    return t, np.array(xs), np.stack(ys), names


def load_observable(path, fs, record_s):
    return to_arrays(pd.read_csv(path), fs, record_s)
