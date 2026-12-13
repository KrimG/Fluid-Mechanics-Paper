"""Offset / sensitivity error, range limiting and quantization. All pressures in Pa gauge."""
import numpy as np


def draw_calibration(accuracy_Pa, full_scale_Pa, seed):
    """Split the accuracy bound a equally: |b| <= a/2 and |eps*FS| <= a/2,
    so |b + eps*p| <= a for 0 <= p <= FS. Uniform draw is an assumption."""
    u = np.random.default_rng(seed).uniform(-1.0, 1.0, 2)
    return float(u[0] * accuracy_Pa / 2), float(u[1] * accuracy_Pa / 2 / full_scale_Pa)


def apply_calibration(p, offset_Pa, gain_error):
    return (1.0 + gain_error) * p + offset_Pa


def lsb(p_min, p_max, bits):
    return 0.0 if bits is None else (p_max - p_min) / (2 ** bits - 1)


def clip_range(p, p_min, p_max):
    return np.clip(p, p_min, p_max), (p < p_min) | (p > p_max)


def quantize(p, p_min, p_max, bits):
    """bits=None disables quantization. Input must already be inside the range."""
    if bits is None:
        return np.array(p, copy=True)
    d = lsb(p_min, p_max, bits)
    return p_min + d * np.round((p - p_min) / d)
