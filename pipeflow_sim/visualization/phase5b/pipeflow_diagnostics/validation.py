"""Synthetic numerical validation of the D1 filter. Every check is executed, none are assumed."""
import inspect

import numpy as np
from scipy import signal

from . import filtering as F
from .metrics import lag_subsample


def _chk(name, ok, detail):
    return {"test": name, "passed": bool(ok), "detail": detail}


def run_filter_validation(cfg, fs):
    n_, fc = cfg["filter"]["order"], cfg["filter"]["cutoff_Hz"]
    pad = cfg["filter"]["zero_phase_padtype"]
    sos = F.design(n_, fc, fs)
    out = []

    # V1 stability
    poles = np.concatenate([np.roots(s[3:]) for s in sos])
    out.append(_chk("V1 poles inside unit circle", np.all(np.abs(poles) < 1),
                    f"max |pole| = {np.abs(poles).max():.6f}"))
    # V2 magnitude vs analytic bilinear Butterworth
    f, h = F.response(sos, fs, 4096)
    ref = F.analytic_digital_mag(f, n_, fc, fs)
    err = np.max(np.abs(np.abs(h) - ref))
    out.append(_chk("V2 |H(f)| equals analytic pre-warped Butterworth (<1e-10)", err < 1e-10,
                    f"max abs deviation = {err:.2e}"))
    # V3 DC gain, -3 dB / -6 dB points
    from scipy.signal import sosfreqz
    _, hh = sosfreqz(sos, worN=np.array([0.0, fc]), fs=fs)
    out.append(_chk("V3 DC gain = 1; |H(fc)| = 1/sqrt2 (causal) ; |H(fc)|^2 = 0.5 (zero-phase)",
                    abs(abs(hh[0]) - 1) < 1e-12 and abs(abs(hh[1]) - 2 ** -0.5) < 1e-9,
                    f"|H(0)|={abs(hh[0]):.12f}, |H(fc)|={abs(hh[1]):.9f} ({20*np.log10(abs(hh[1])):.3f} dB), "
                    f"zero-phase {20*np.log10(abs(hh[1])**2):.3f} dB"))
    # V4 constant preserved (both modes)
    c = np.full(3201, 400000.0)
    e = {m: float(np.max(np.abs(F.apply_filter(sos, c, m, pad) - c))) for m in ("zero_phase", "causal")}
    out.append(_chk("V4 constant (400 kPa) preserved (<1e-6 Pa)", max(e.values()) < 1e-6,
                    f"max err zero_phase={e['zero_phase']:.2e} Pa, causal={e['causal']:.2e} Pa"))
    # V5 sinusoids: passband / stopband gain and zero phase
    t = np.arange(3201) / fs
    inter = (t > 1.0) & (t < t[-1] - 1.0)
    det = []
    ok = True
    for f0 in (2.0, 20.0, 60.0):
        x = 1000.0 * np.sin(2 * np.pi * f0 * t)
        y = F.apply_filter(sos, x, "zero_phase", pad)
        g_pred = abs(np.interp(f0, f, np.abs(h))) ** 2
        g_meas = float(np.dot(y[inter], x[inter]) / np.dot(x[inter], x[inter]))
        lag, _ = lag_subsample(x[inter], y[inter], 5)
        good = abs(g_meas - g_pred) < 2e-3 and abs(lag) < 0.02
        ok &= good
        det.append(f"{f0:g} Hz: gain meas {g_meas:.5f} vs pred {g_pred:.5f}, lag {lag*1e3/fs:.4f} ms")
    out.append(_chk("V5 zero-phase sine gain = |H|^2 and zero lag (2, 20, 60 Hz)", ok, "; ".join(det)))
    # V6 causal delay vs analytic phase delay at 2 Hz
    x = np.sin(2 * np.pi * 2.0 * t)
    y = F.apply_filter(sos, x, "causal", pad)
    ph = np.angle(np.interp(2.0, f, np.real(h)) + 1j * np.interp(2.0, f, np.imag(h)))
    tau_ph = -ph / (2 * np.pi * 2.0)
    lag, _ = lag_subsample(x[inter], y[inter], 10)
    meas = lag / fs
    out.append(_chk("V6 causal delay at 2 Hz matches analytic phase delay (<0.2 ms)", abs(meas - tau_ph) < 2e-4,
                    f"measured {meas*1e3:.3f} ms, analytic {tau_ph*1e3:.3f} ms; DC group delay {F.group_delay_dc_s(sos, fs)*1e3:.3f} ms"))
    # V7 white-noise variance gain
    rng = np.random.default_rng(cfg["synthetic_validation_seed"])
    w = rng.normal(0, 1000.0, 400_000)
    res = {}
    ok = True
    for m in ("zero_phase", "causal"):
        y = F.apply_filter(sos, w, m, pad)
        meas = float(np.std(y[2000:-2000]) / 1000.0)
        pred = float(np.sqrt(F.noise_variance_gain(sos, fs, m)))
        res[m] = (meas, pred)
        ok &= abs(meas / pred - 1) < 0.01
    out.append(_chk("V7 white-noise std ratio matches theory (<1 %)", ok,
                    "; ".join(f"{m}: measured {a:.4f}, predicted {b:.4f}" for m, (a, b) in res.items())))
    # V8 time-reversal symmetry of zero-phase filtering
    x = rng.normal(0, 1, 3201) + np.sin(2 * np.pi * 3 * t)
    a = F.apply_filter(sos, x, "zero_phase", pad)[::-1]
    b = F.apply_filter(sos, x[::-1], "zero_phase", pad)
    dd = np.abs(a - b)
    k = int(0.5 * fs)
    d_in, d_edge = float(dd[k:-k].max()), float(dd[:k].max())
    out.append(_chk("V8 zero-phase output is time-reversal symmetric away from record ends (<1e-9, interior > 0.5 s)",
                    d_in < 1e-9,
                    f"interior max diff = {d_in:.2e}; end-region (first/last 0.5 s) max diff = {d_edge:.2e} "
                    f"(unit-variance input; edge-only, from initial-condition handling of sosfiltfilt)"))
    # V9 linearity
    x1, x2 = rng.normal(0, 1, 3201), rng.normal(0, 1, 3201)
    d = float(np.max(np.abs(F.apply_filter(sos, 2 * x1 + 3 * x2, "zero_phase", pad)
                            - 2 * F.apply_filter(sos, x1, "zero_phase", pad) - 3 * F.apply_filter(sos, x2, "zero_phase", pad))))
    out.append(_chk("V9 linearity (<1e-9)", d < 1e-9, f"max deviation = {d:.2e}"))
    # V10 filter takes no truth input
    params = list(inspect.signature(F.apply_filter).parameters)
    out.append(_chk("V10 apply_filter signature has no truth/reference arguments",
                    params == ["sos", "x", "mode", "padtype"], f"parameters = {params}"))
    # V11 edge behaviour: step at t=0 offset (odd padding) -> edge error small for constant+noise
    x = 400000.0 + rng.normal(0, 1000, 3201)
    y = F.apply_filter(sos, x, "zero_phase", pad)
    m0 = t < 0.25
    out.append(_chk("V11 mean level at the first 0.25 s retained (|bias| < 1 kPa; odd padding)",
                    abs(np.mean(y[m0]) - 400000.0) < 1000.0, f"mean offset = {np.mean(y[m0]) - 400000.0:.1f} Pa (white-noise driven)"))
    return out
