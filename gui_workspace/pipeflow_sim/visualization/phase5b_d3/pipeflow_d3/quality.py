"""Signal-quality checks on the MEASURED signal and its range/overload flags. No truth inputs."""
import numpy as np


def _runs(flag):
    d = np.diff(np.concatenate([[0], np.asarray(flag, int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


def sample_validity(raw, out_of_range, overload, p_min, p_max, lsb, flat_min):
    """Return (valid_mask, counts). Flagged, range-limit and flat-run samples are invalid."""
    raw = np.asarray(raw, float)
    flagged = np.asarray(out_of_range, bool) | np.asarray(overload, bool)
    at_range = (raw <= p_min + lsb) | (raw >= p_max - lsb)
    flat = np.zeros(raw.size, bool)
    bottom = top = other = 0
    lo, hi = float(np.min(raw)), float(np.max(raw))
    for a, b in _runs(np.abs(np.diff(raw)) <= 0.5 * lsb):
        i0, i1 = a, b + 1                       # samples in the run
        if i1 - i0 + 1 >= flat_min:
            flat[i0:i1 + 1] = True
            if raw[i0] <= lo + lsb:
                bottom += 1
            elif raw[i0] >= hi - lsb:
                top += 1
            else:
                other += 1
    counts = {"n_flagged": int(flagged.sum()), "n_at_range_limit": int(at_range.sum()), "n_flat_samples": int(flat.sum()),
              "n_flat_bottom_runs": bottom, "n_flat_top_runs": top, "n_other_flat_runs": other}
    return ~(flagged | at_range | flat), counts


def spike_mask(raw, t, base_window, k):
    """Isolated samples standing above (or below) BOTH neighbours by more than k x baseline raw std.
    Sharp but sustained fronts are not flagged."""
    raw = np.asarray(raw, float)
    s = float(np.std(raw[(t >= base_window[0] - 1e-12) & (t <= base_window[1] + 1e-12)], ddof=1))
    out = np.zeros(raw.size, bool)
    if s > 0:
        left, right = raw[1:-1] - raw[:-2], raw[1:-1] - raw[2:]
        out[1:-1] = (left * right > 0) & (np.minimum(np.abs(left), np.abs(right)) > k * s)
    return out


def segment_problems(filt_seg, valid_seg, sigma, min_variation_k):
    """List of reasons why a window must not be correlated (empty list = usable)."""
    out = []
    n_bad = int(np.sum(~valid_seg))
    if n_bad:
        out.append(f"{n_bad} invalid sample(s) (flag, range limit, flat run or spike)")
    ptp = float(np.ptp(filt_seg))
    if ptp == 0.0:
        out.append("constant signal")
    elif ptp < min_variation_k * sigma:
        out.append("insufficient signal variation")
    return out
