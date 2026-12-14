"""Forward runs (unchanged core solver) and the Phase 3 sensor chain. Simulation side only."""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

SIM = Path(__file__).resolve().parents[3]
if str(SIM) not in sys.path:
    sys.path.insert(0, str(SIM))

from core.hydraulic_parameters import HydraulicParameters          # noqa: E402
from core.moc_solver import run_moc                                 # noqa: E402
from sensors import sensor_calibration as cal                       # noqa: E402
from sensors.sensor_array import load_config                        # noqa: E402
from sensors.sensor_noise import gaussian_noise                     # noqa: E402
from sensors.sensor_sampling import sample_response                 # noqa: E402

SPEC = load_config(SIM / "config" / "sensors_default.json")["spec"]
XS = (100.0, 300.0, 500.0, 700.0, 900.0)


def params(x_leak=400.0, d_leak=0.005, leak=True, t_end=4.0, **kw):
    return HydraulicParameters(N=200, valve_closure_start=1.0, t_end=t_end, x_leak=x_leak, d_leak=d_leak,
                               leak_enabled=leak, **kw)


@lru_cache(maxsize=None)
def true_pressure(x_leak=400.0, d_leak=0.005, leak=True, t_end=4.0, extra=()):
    """(t, P[n_sensors, n_t]) noise free; fs = solver rate = 200 Hz."""
    p = params(x_leak, d_leak, leak, t_end, **dict(extra))
    r = run_moc(p)
    return r.t, np.array([r.P[:, int(round(x / p.dx))] for x in XS])


class SensorChain:
    """Same physical sensors for reference and test records: fixed offset and gain, fresh noise per record."""

    def __init__(self, seed=2024, spec=SPEC):
        self.spec = spec
        self.cal = [cal.draw_calibration(spec.accuracy_Pa, spec.full_scale, [seed, k, 1]) for k in range(len(XS))]
        self._dyn = {}

    def _response(self, t, P):
        key = (P.shape, P.tobytes())
        if key not in self._dyn:
            rows = [sample_response(t, P[k], t, self.spec.tau_s)[1] for k in range(len(XS))]
            self._dyn[key] = np.array([cal.apply_calibration(rows[k], *self.cal[k]) for k in range(len(XS))])
        return self._dyn[key]

    def record(self, t, P, noise_std, seed, n_average=1, gain_drift=0.0):
        """Mean of n_average repeated records (each quantised) of the same event."""
        clean = self._response(t, P) * (1.0 + gain_drift)
        s = self.spec
        acc = np.zeros_like(clean)
        for r in range(n_average):
            for k in range(len(XS)):
                y = clean[k] + gaussian_noise(len(t), noise_std, [seed, r, k])
                y = cal.clip_range(y, s.p_min_Pa, s.p_max_Pa)[0]
                acc[k] += cal.quantize(y, s.p_min_Pa, s.p_max_Pa, s.bits)
        return acc / n_average
