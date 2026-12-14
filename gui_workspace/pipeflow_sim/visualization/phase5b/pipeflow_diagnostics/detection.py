"""D2 transient detection. Works on ONE signal at a time; contains no truth inputs.
Detections are PRESSURE TRANSIENTS only. They are never confirmed leaks."""
import numpy as np

# Validity limits for a baseline used to set a threshold. They only REJECT unusable input; they never alter
# sigma or the threshold of accepted input.
MIN_BASELINE_SAMPLES = 30        # the configured 0-0.5 s window at 5 ms holds 101
SIGMA_ABS_FLOOR_PA = 1e-6
SIGMA_REL_FLOOR = 1e-9           # relative to max |signal| in the window (round-off of a flat signal)


class BaselineError(ValueError):
    pass


def baseline_stats(t, x, lo, hi, method="std"):
    m = (t >= lo - 1e-12) & (t <= hi + 1e-12)
    b = x[m]
    if b.size < 2:
        raise BaselineError(f"baseline window [{lo}, {hi}] s holds {b.size} sample(s); sigma is undefined")
    mean = float(np.mean(b))
    sd = float(np.std(b, ddof=1))
    mad = float(1.4826 * np.median(np.abs(b - np.median(b))))
    return {"mean": mean, "std": sd, "mad": mad, "sigma": sd if method == "std" else mad, "n": int(m.sum())}


def require_usable_baseline(stats, x_abs_max):
    """Raise BaselineError if stats cannot support a k*sigma threshold. Returns stats unchanged."""
    n, sigma = stats["n"], stats["sigma"]
    if n < MIN_BASELINE_SAMPLES:
        raise BaselineError(f"insufficient baseline samples: {n} < {MIN_BASELINE_SAMPLES}")
    floor = max(SIGMA_ABS_FLOOR_PA, SIGMA_REL_FLOOR * x_abs_max)
    if not np.isfinite(sigma) or sigma <= floor:
        raise BaselineError(f"baseline sigma {sigma:.3g} Pa is zero, near zero or non-finite (floor {floor:.3g} Pa)")
    return stats


def _runs(flag):
    d = np.diff(np.concatenate([[0], flag.astype(int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def detect_events(t, xbs, thr, min_samples=3, merge_gap_s=0.05, search_from_s=0.5, amp_window_s=0.5):
    """xbs: baseline-subtracted signal; thr > 0 in the same unit. Returns events sorted by onset.
    Positive and negative excursions are detected separately; same-sign runs closer than merge_gap_s are merged."""
    if not (np.isfinite(thr) and thr > 0):
        raise BaselineError(f"detection threshold must be finite and positive, got {thr}")
    dt = float(t[1] - t[0])
    allowed = t >= search_from_s - 1e-12
    events = []
    for sgn in (+1, -1):
        runs = [(a, b) for a, b in _runs((sgn * xbs > thr) & allowed) if b - a + 1 >= min_samples]
        merged = []
        for a, b in runs:
            if merged and t[a] - t[merged[-1][1]] <= merge_gap_s + 1e-12:
                merged[-1] = (merged[-1][0], b)
            else:
                merged.append((a, b))
        for a, b in merged:
            y = sgn * xbs
            if a > 0 and y[a - 1] < thr and y[a] > y[a - 1]:
                t_on = t[a - 1] + dt * (thr - y[a - 1]) / (y[a] - y[a - 1])   # linear crossing
            else:
                t_on = t[a]
            k = a + int(np.argmax(y[a:b + 1]))
            w = (t[a:b + 1] <= t_on + amp_window_s + 1e-12)
            kw = a + int(np.argmax(np.where(w, y[a:b + 1], -np.inf)))
            events.append({"sign": "+" if sgn > 0 else "-", "onset_s": float(t_on), "first_sample_s": float(t[a]),
                           "end_s": float(t[b]), "duration_s": float(t[b] - t_on),
                           "peak_time_s": float(t[k]), "peak_amp_Pa": float(xbs[k]),
                           "win_amp_Pa": float(xbs[kw]), "win_amp_time_s": float(t[kw]), "n_samples": int(b - a + 1)})
    events.sort(key=lambda e: e["onset_s"])
    for i, e in enumerate(events, 1):
        e["event_id"] = i
    return events


def match_events(ev_a, ev_b, tol_s):
    """Greedy nearest-onset, same-sign matching of ev_a (e.g. measured) to ev_b (reference).
    Returns (pairs [(ia, ib)], unmatched_a, unmatched_b)."""
    cand = sorted(((abs(a["onset_s"] - b["onset_s"]), i, j) for i, a in enumerate(ev_a) for j, b in enumerate(ev_b)
                   if a["sign"] == b["sign"] and abs(a["onset_s"] - b["onset_s"]) <= tol_s))
    ua, ub, pairs = set(range(len(ev_a))), set(range(len(ev_b))), []
    for _, i, j in cand:
        if i in ua and j in ub:
            pairs.append((i, j)); ua.discard(i); ub.discard(j)
    return sorted(pairs), sorted(ua), sorted(ub)


def predicted_arrival(x_m, p):
    return p["t_closure_start_s"] + (p["length_m"] - x_m) / p["wave_speed_mps"]


def first_arrival(events, t_pred, guard_s):
    """First event whose onset is not earlier than t_pred - guard; also the list of earlier ('pre-arrival') events."""
    early = [e for e in events if e["onset_s"] < t_pred - guard_s]
    main = [e for e in events if e["onset_s"] >= t_pred - guard_s]
    return (main[0] if main else None), early
