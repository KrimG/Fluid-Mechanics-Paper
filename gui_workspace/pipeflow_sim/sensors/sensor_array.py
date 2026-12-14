"""Several sensors on an MOCResult. Positions snap to the nearest node; the snap error is reported."""
import json
import numpy as np
import pandas as pd
from .pressure_sensor import SensorSpec, measure
from .sensor_calibration import draw_calibration
from .sensor_sampling import check_rate

OBSERVABLE = ["time_s", "sensor", "x_m", "measured_Pa"]


def load_config(path):
    with open(path) as fh:
        c = json.load(fh)
    c["spec"] = SensorSpec(**c["spec"])
    return c


def run_array(res, spec, positions, seed=2024, clock_offsets=None):
    """Returns (diagnostics DataFrame, sensor table). The leak position is never used here."""
    p = res.p
    offs = [0.0] * len(positions) if clock_offsets is None else list(clock_offsets)
    if len(offs) != len(positions):
        raise ValueError("one clock offset per sensor is required")
    check_rate(spec.fs_Hz, p.dt)
    frames, info = [], []
    for k, (x, dt_c) in enumerate(zip(positions, offs)):
        if not 0 <= x <= p.L:
            raise ValueError(f"sensor position {x} m is outside the pipe")
        i = int(round(x / p.dx))
        b, eps = draw_calibration(spec.accuracy_Pa, spec.full_scale, [seed, k, 1])
        d = measure(res.t, res.P[:, i], spec, b, eps, [seed, k, 2], dt_c)
        d.insert(1, "sensor", f"S{k + 1}")
        d.insert(2, "x_m", res.x[i])
        frames.append(d)
        info.append(dict(sensor=f"S{k + 1}", x_requested_m=x, x_node_m=res.x[i], snap_error_m=res.x[i] - x,
                         offset_Pa=b, gain_error=eps, clock_offset_s=dt_c))
    return pd.concat(frames, ignore_index=True), pd.DataFrame(info)
