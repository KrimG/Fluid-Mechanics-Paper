"""Delay conversions, theoretical delay, apparent speed, error metrics and the timing-resolution sensitivity envelope.

Conventions
  lag (signed)            lag = t_B - t_A, as in D3.
  theoretical delay       sensor_separation / reference_wave_speed   (>= 0). The reference speed is a DECLARED
                          simulation parameter, not an independent measurement.
  theoretical signed lag  direction * (x_B - x_A) / reference_wave_speed, direction = +1 if the wave travels toward
                          increasing x, -1 toward decreasing x (declared scenario geometry).
  delay error             |accepted lag| - theoretical delay.  Positive: measured delay is LONGER than the reference
                          (apparent speed below the reference).
  relative delay error    delay error / theoretical delay.
Sensitivity envelope: |lag| +/- dt/2. A deterministic timing-resolution sensitivity estimate. NOT a confidence interval.
"""
import math


def _pos(v, name):
    v = float(v)
    if not math.isfinite(v) or v <= 0:
        raise ValueError(f"{name} must be finite and > 0, got {v!r}")
    return v


def _fin(v, name):
    v = float(v)
    if not math.isfinite(v):
        raise ValueError(f"{name} must be finite, got {v!r}")
    return v


def seconds_to_samples(t_s, dt_s):
    return _fin(t_s, "time") / _pos(dt_s, "dt")


def theoretical_delay(separation_m, reference_speed_mps):
    return _pos(separation_m, "separation") / _pos(reference_speed_mps, "reference speed")


def signed_theoretical_lag(x_a_m, x_b_m, reference_speed_mps, direction):
    if direction not in (-1, 1):
        raise ValueError("direction must be +1 or -1")
    return direction * (_fin(x_b_m, "x_b") - _fin(x_a_m, "x_a")) / _pos(reference_speed_mps, "reference speed")


def apparent_speed(separation_m, delay_s):
    d = abs(_fin(delay_s, "delay"))
    if d == 0:
        raise ValueError("apparent speed is undefined for zero delay")
    return _pos(separation_m, "separation") / d


def delay_errors(accepted_lag_s, theoretical_delay_s, theoretical_signed_lag_s=None):
    th = _pos(theoretical_delay_s, "theoretical delay")
    err = abs(_fin(accepted_lag_s, "accepted lag")) - th
    out = {"error_s": err, "abs_error_s": abs(err), "rel_error": err / th, "sign_agrees": None}
    if theoretical_signed_lag_s is not None:
        s = _fin(theoretical_signed_lag_s, "theoretical signed lag")
        out["sign_agrees"] = bool(s != 0 and accepted_lag_s != 0 and (s > 0) == (accepted_lag_s > 0))
    return out


def speed_errors(apparent_mps, reference_mps):
    ref = _pos(reference_mps, "reference speed")
    e = _fin(apparent_mps, "apparent speed") - ref
    return {"error_mps": e, "rel_error": e / ref}


def timing_sensitivity(accepted_lag_s, dt_s, separation_m, reference_speed_mps, fraction=0.5):
    """Half-sample (fraction * dt) sensitivity envelope on the delay and on the apparent speed.

    speed_upper is None when |lag| <= half-width (envelope reaches zero delay: unbounded).
    """
    dt = _pos(dt_s, "dt")
    sep = _pos(separation_m, "separation")
    ref = _pos(reference_speed_mps, "reference speed")
    lag = abs(_fin(accepted_lag_s, "accepted lag"))
    h = float(fraction) * dt
    if h <= 0:
        raise ValueError("fraction must be > 0")
    lo, hi = max(lag - h, 0.0), lag + h
    th = sep / ref
    return {"half_width_s": h, "delay_lower_s": lo, "delay_upper_s": hi,
            "speed_lower_mps": sep / hi, "speed_upper_mps": (sep / lo) if lo > 0 else None,
            "reference_delay_inside": bool(lo - 1e-12 <= th <= hi + 1e-12)}
