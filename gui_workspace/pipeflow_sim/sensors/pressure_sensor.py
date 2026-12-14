"""One sensor: response -> calibration -> sampling -> noise -> range -> quantization."""
from dataclasses import dataclass, asdict
from typing import Optional
import numpy as np
import pandas as pd
from . import sensor_calibration as cal
from .sensor_noise import gaussian_noise
from .sensor_sampling import sample_times, sample_response


@dataclass
class SensorSpec:
    p_min_Pa: float = 0.0
    p_max_Pa: float = 1.0e6
    p_overload_Pa: float = 1.5e6
    accuracy_pct_fs: float = 1.5
    repeatability_pct_fs: float = 0.3
    tempco_pct_fs_per_K: float = 0.05
    delta_T_K: float = 0.0
    noise_std_Pa: float = 1000.0        # assumption
    tau_s: float = 0.001                # assumption
    bits: Optional[int] = 16            # assumption (external DAQ)
    fs_Hz: float = 200.0                # assumption

    @property
    def full_scale(self):
        return self.p_max_Pa - self.p_min_Pa

    @property
    def accuracy_Pa(self):
        return self.accuracy_pct_fs / 100 * self.full_scale

    @property
    def temp_offset_Pa(self):
        return self.tempco_pct_fs_per_K / 100 * self.full_scale * self.delta_T_K

    def uncertainty_Pa(self):
        """Type B standard uncertainty of one absolute reading (dynamic and temperature errors excluded)."""
        d = cal.lsb(self.p_min_Pa, self.p_max_Pa, self.bits)
        return float(np.sqrt(self.accuracy_Pa ** 2 / 3 + self.noise_std_Pa ** 2 + d ** 2 / 12))

    def to_dict(self):
        return asdict(self)


def measure(t, p_true, spec, offset_Pa=0.0, gain_error=0.0, noise_seed=0, clock_offset_s=0.0):
    """Sensor samples at t_m + clock_offset but stamps the sample t_m."""
    tm = sample_times(t[-1], spec.fs_Hz)
    true_at_instant, dyn = sample_response(t, p_true, tm + clock_offset_s, spec.tau_s)
    true_label = np.interp(tm, t, p_true)
    calibrated = cal.apply_calibration(dyn, offset_Pa + spec.temp_offset_Pa, gain_error)
    noise = gaussian_noise(len(tm), spec.noise_std_Pa, noise_seed)
    noisy = calibrated + noise
    limited, out = cal.clip_range(noisy, spec.p_min_Pa, spec.p_max_Pa)
    meas = cal.quantize(limited, spec.p_min_Pa, spec.p_max_Pa, spec.bits)
    return pd.DataFrame({
        "time_s": tm, "true_pressure_Pa": true_label, "dynamic_output_Pa": dyn,
        "calibrated_Pa": calibrated, "noise_Pa": noise, "range_limited_Pa": limited,
        "quantized_Pa": meas, "measured_Pa": meas,
        "err_timing_Pa": true_at_instant - true_label, "err_dynamic_Pa": dyn - true_at_instant,
        "err_calibration_Pa": calibrated - dyn, "err_range_Pa": limited - noisy,
        "err_quantization_Pa": meas - limited, "error_Pa": meas - true_label,
        "out_of_range": out, "overload": true_at_instant > spec.p_overload_Pa})
