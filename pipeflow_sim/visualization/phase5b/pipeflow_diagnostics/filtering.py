"""Butterworth low-pass filtering. Operates on a measured signal ONLY (no truth inputs)."""
import numpy as np
from scipy import signal


def design(order, cutoff_hz, fs_hz):
    return signal.butter(order, cutoff_hz, btype="low", fs=fs_hz, output="sos")


def apply_filter(sos, x, mode="zero_phase", padtype="odd"):
    """Return a NEW array; input is never modified."""
    x = np.asarray(x, dtype=float)
    if mode == "zero_phase":
        return signal.sosfiltfilt(sos, x, padtype=padtype)
    if mode == "causal":
        zi = signal.sosfilt_zi(sos) * x[0]
        y, _ = signal.sosfilt(sos, x, zi=zi)
        return y
    raise ValueError(f"unknown mode {mode}")


def response(sos, fs_hz, n=2048):
    f, h = signal.sosfreqz(sos, worN=n, fs=fs_hz)
    return f, h


def analytic_digital_mag(f, order, cutoff_hz, fs_hz):
    """|H| of the bilinear-transform Butterworth (frequency pre-warped at cutoff)."""
    r = np.tan(np.pi * np.asarray(f) / fs_hz) / np.tan(np.pi * cutoff_hz / fs_hz)
    return 1.0 / np.sqrt(1.0 + r ** (2 * order))


def noise_variance_gain(sos, fs_hz, mode):
    """Variance ratio out/in for white noise: mean of |G|^2 over 0..Nyquist (G=H or |H|^2)."""
    f, h = response(sos, fs_hz, n=16384)
    g2 = np.abs(h) ** 2 if mode == "causal" else np.abs(h) ** 4
    return float(np.trapezoid(g2, f) / (fs_hz / 2.0))


def group_delay_dc_s(sos, fs_hz):
    """Causal-filter group delay near DC (analytic from the SOS cascade, seconds)."""
    w = np.array([1e-4, 2e-4])  # rad/sample
    _, h = signal.sosfreqz(sos, worN=w)
    ph = np.unwrap(np.angle(h))
    return float(-(ph[1] - ph[0]) / (w[1] - w[0]) / fs_hz)
