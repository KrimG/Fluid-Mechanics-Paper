"""D3 orchestration. Reads the Phase 3 measured signals and flags; writes only inside phase5b_d3/output."""
import csv
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D3 = Path(__file__).resolve().parents[1]
P5B = D3.parent / "phase5b"
ROOT = D3.parents[1]
if str(P5B) not in sys.path:
    sys.path.insert(0, str(P5B))

from pipeflow_diagnostics import detection as D, filtering as F  # noqa: E402  (read-only reuse of D1/D2)
from pipeflow_diagnostics.loader import load_json, sha256_file  # noqa: E402

from . import correlation as C, quality as Q  # noqa: E402


def load_measured(csv_path, run_config_path):
    """Read ONLY time, sensor, position, measured pressure and the two instrument flags."""
    cols = ["time_s", "sensor", "x_m", "measured_Pa", "out_of_range", "overload"]
    df = pd.read_csv(csv_path, usecols=cols)
    spec = load_json(run_config_path)["spec"]
    data, t_ref = {}, None
    for s, d in df.groupby("sensor", sort=False):
        d = d.sort_values("time_s")
        t = d["time_s"].to_numpy(float)
        t_ref = t if t_ref is None else t_ref
        if t.shape != t_ref.shape or not np.allclose(t, t_ref, rtol=0, atol=1e-12):
            raise C.SignalError(f"time grid of {s} differs")
        flag = {c: d[c].astype(str).str.lower().eq("true").to_numpy() for c in ("out_of_range", "overload")}
        data[s] = {"x_m": float(d["x_m"].iloc[0]), "raw": d["measured_Pa"].to_numpy(float), **flag}
    if abs(1.0 / np.diff(t_ref).mean() - float(spec["fs_Hz"])) > 1e-6:
        raise C.SignalError("sampling rate disagrees with run_config")
    return t_ref, data, spec


def prepare_sensor(t, raw, out_of_range, overload, spec, cfg, d1):
    """Per-sensor filtering, validity mask, baseline and data-driven onset. Never raises for bad signal content."""
    C.check_arrays(t, raw)
    dt = float(t[1] - t[0])
    fc, oc, qc = d1["filter"], cfg["onset"], cfg["quality"]
    sos = F.design(fc["order"], fc["cutoff_Hz"], 1.0 / dt)
    filt = F.apply_filter(sos, raw, fc["default_mode"], fc["zero_phase_padtype"])
    lsb = (spec["p_max_Pa"] - spec["p_min_Pa"]) / (2 ** spec["bits"] - 1)
    valid, counts = Q.sample_validity(raw, out_of_range, overload, spec["p_min_Pa"], spec["p_max_Pa"], lsb,
                                      qc["flat_run_min_samples"])
    spikes = Q.spike_mask(raw, t, oc["baseline_window_s"], qc["spike_k_sigma"])
    counts["n_spike_samples"] = int(spikes.sum())
    valid &= ~spikes
    out = {"filt": filt, "feat": C.feature(filt, dt), "valid": valid, "counts": counts, "onset": None, "sigma": 0.0,
           "problem": ""}
    lo, hi = oc["baseline_window_s"]
    mask = (t >= lo - 1e-12) & (t <= hi + 1e-12)
    if mask.sum() < qc["min_baseline_samples"]:
        out["problem"] = "insufficient baseline samples"
        return out
    b = D.baseline_stats(t, filt, lo, hi)
    out["sigma"] = b["sigma"]
    if np.ptp(raw) == 0:
        out["problem"] = "constant signal"
    elif not np.isfinite(b["sigma"]) or b["sigma"] <= max(1e-6, 1e-9 * float(np.max(np.abs(filt[mask])))):
        out["problem"] = "baseline sigma zero or near zero"
    else:
        ev = D.detect_events(t, filt - b["mean"], oc["k_sigma"] * b["sigma"], oc["min_samples"], oc["merge_gap_s"], hi,
                             oc["amplitude_window_s"])
        if ev:
            out["onset"] = ev[0]["onset_s"]
        else:
            out["problem"] = "no transient above threshold"
    return out


def correlate_pair(t, name_a, pa, xa, name_b, pb, xb, cfg):
    """Diagnose one ordered pair (A, B). Returns (row, curve or None). lag = t_B - t_A."""
    dt = float(t[1] - t[0])
    g, w, cc, qc = cfg["geometry"], cfg["window"], cfg["correlation"], cfg["quality"]
    nan = float("nan")
    row = {"pair": f"{name_a}-{name_b}", "sensor_a": name_a, "sensor_b": name_b, "separation_m": abs(xb - xa),
           "reference": "", "ref_window_start_s": nan, "ref_window_end_s": nan, "matched_window_start_s": nan,
           "matched_window_end_s": nan, "lag_s": nan, "candidate_lag_s": nan, "onset_difference_s": nan,
           "speed_mps": nan, "speed_resolution_mps": nan, "peak_corr": nan, "second_corr": nan, "second_lag_s": nan,
           "quality_a": "ok", "quality_b": "ok", "clipping_status": "none found", "reflection_status": "not assessed",
           "validity": "rejected", "explanation": ""}
    for key, p in (("quality_a", pa), ("quality_b", pb)):
        if p["problem"]:
            row[key] = p["problem"]
    if pa["counts"]["n_flagged"] + pa["counts"]["n_at_range_limit"] + pa["counts"]["n_flat_samples"] \
            + pb["counts"]["n_flagged"] + pb["counts"]["n_at_range_limit"] + pb["counts"]["n_flat_samples"]:
        row["clipping_status"] = "flagged, range-limit or flat samples present in record"
    if pa["problem"] or pb["problem"]:
        row["explanation"] = f"{name_a}: {pa['problem'] or 'ok'}; {name_b}: {pb['problem'] or 'ok'}"
        return row, None
    a_leads = pa["onset"] <= pb["onset"]
    lead, follow = (pa, pb) if a_leads else (pb, pa)
    sign = 1.0 if a_leads else -1.0
    row["reference"] = name_a if a_leads else name_b
    row["onset_difference_s"] = pb["onset"] - pa["onset"]
    # Window length: stop before the first reservoir reflection (2x/a after direct arrival) at the sensor nearer x=0.
    clean = 2.0 * min(xa, xb) / g["wave_speed_mps"]
    post = min(w["max_post_s"], clean - w["reflection_guard_s"])
    if post < w["min_post_s"] - 1e-12:
        row["reflection_status"] = "contaminated"
        row["explanation"] = f"reflection-free time {clean:.3f} s is too short"
        return row, None
    n = int(round((w["pre_s"] + post) / dt)) + 1
    i0 = int(round((lead["onset"] - w["pre_s"]) / dt))
    j0 = int(round((follow["onset"] - w["pre_s"]) / dt))
    if min(i0, j0) < 0 or max(i0, j0) + n > t.size:
        row["explanation"] = "insufficient time window in record"
        return row, None
    probs = {}
    for name, p, k in ((name_a, pa, i0 if a_leads else j0), (name_b, pb, j0 if a_leads else i0)):
        probs[name] = Q.segment_problems(p["filt"][k:k + n], p["valid"][k:k + n], p["sigma"], qc["min_variation_k_sigma"])
    if any(probs.values()):
        for key, name in (("quality_a", name_a), ("quality_b", name_b)):
            row[key] = "; ".join(probs[name]) or "ok"
        row["explanation"] = "analysis window failed signal-quality checks"
        return row, None
    lags, rho = C.ncc_curve(lead["feat"], follow["feat"], i0, n, int(round(cc["max_lag_s"] / dt)), follow["valid"])
    try:
        pk = C.analyse_peak(lags, rho, dt, cc["ambiguity_exclusion_s"])
    except C.SignalError as e:
        row["explanation"] = str(e)
        return row, None
    lag = sign * pk["lag_s"]
    row.update({"ref_window_start_s": float(t[i0]), "ref_window_end_s": float(t[i0 + n - 1]),
                "matched_window_start_s": float(t[i0] + pk["lag_s"]), "matched_window_end_s": float(t[i0 + n - 1] + pk["lag_s"]),
                "candidate_lag_s": lag, "peak_corr": pk["peak_corr"], "second_corr": pk["second_corr"],
                "second_lag_s": sign * pk["second_lag_s"]})
    why = []
    if clean - w["reflection_guard_s"] < g["source_duration_s"]:
        row["reflection_status"] = "contaminated"
        why.append(f"reflection reaches the nearer-reservoir sensor {clean:.2f} s after arrival, before the "
                   f"{g['source_duration_s']:g} s closure ramp is complete")
    else:
        row["reflection_status"] = "no boundary reflection expected in window"
    if pk["at_edge"]:
        why.append("peak at the edge of the usable lag range")
    if pk["peak_corr"] < cc["min_peak_corr"]:
        why.append(f"weak correlation ({pk['peak_corr']:.3f} < {cc['min_peak_corr']:g})")
    if np.isfinite(pk["second_corr"]) and pk["second_corr"] >= cc["ambiguity_ratio"] * pk["peak_corr"]:
        why.append("ambiguous: a second peak or plateau is nearly as strong")
    if abs(lag) < cc["min_lag_samples"] * dt:
        why.append("lag below time resolution; speed undefined")
    elif np.sign(lag) != np.sign(row["onset_difference_s"]):
        why.append("lag sign disagrees with onset order")
    if why:
        row["validity"], row["explanation"] = "inconclusive", "; ".join(why)
    else:
        row["validity"], row["lag_s"] = "valid", lag
        row["speed_mps"] = row["separation_m"] / abs(lag)
        row["speed_resolution_mps"] = row["speed_mps"] * dt / abs(lag)      # effect of +/- one sample
        row["explanation"] = "passed all checks"
    return row, (lags * sign * dt, rho)


def analyse(t, data, spec, cfg, d1):
    prep = {s: prepare_sensor(t, r["raw"], r["out_of_range"], r["overload"], spec, cfg, d1) for s, r in data.items()}
    rows, curves = [], {}
    for a, b in itertools.combinations(list(data), 2):
        row, curve = correlate_pair(t, a, prep[a], data[a]["x_m"], b, prep[b], data[b]["x_m"], cfg)
        rows.append(row)
        if curve:
            curves[row["pair"]] = curve
    return prep, rows, curves


def closure(rows, dt, tol_samples):
    """Triple consistency lag_AC = lag_AB + lag_BC over VALID pairs only."""
    lag = {(r["sensor_a"], r["sensor_b"]): r["lag_s"] for r in rows if r["validity"] == "valid"}
    names = list(dict.fromkeys(x for r in rows for x in (r["sensor_a"], r["sensor_b"])))
    out = []
    for a, b, c in itertools.combinations(names, 3):
        if (a, b) in lag and (b, c) in lag and (a, c) in lag:
            res = lag[a, c] - lag[a, b] - lag[b, c]
            out.append({"triple": f"{a}-{b}-{c}", "residual_ms": 1e3 * res,
                        "consistent": bool(abs(res) <= tol_samples * dt + 1e-12)})
    return out


def tree_hashes():
    return {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in sorted(ROOT.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and D3 not in p.parents}


def _dump(path, rows, fields=None):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields or list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run_d3():
    cfg = load_json(D3 / "config" / "d3_config.json")
    d1 = load_json(D3 / cfg["sources"]["d1_config"])
    before = tree_hashes()
    man = [ln.split(None, 1) for ln in (ROOT / d1["sources"]["manifest"]).read_text().splitlines() if ln.strip()]
    t, data, spec = load_measured(ROOT / d1["sources"]["diagnostics_csv"], ROOT / d1["sources"]["sensor_run_config"])
    prep, rows, curves = analyse(t, data, spec, cfg, d1)
    a_wave = cfg["geometry"]["wave_speed_mps"]
    sensors = []
    for s, p in prep.items():
        x = data[s]["x_m"]
        on = p["onset"]
        sensors.append({"sensor": s, "x_m": x, "onset_s": on, "direct_only_until_s": on + 2 * x / a_wave if on else None,
                        "baseline_sigma_Pa": p["sigma"], **p["counts"], "problem": p["problem"] or "none"})
    triples = closure(rows, float(t[1] - t[0]), cfg["closure_tolerance_samples"])
    rep = D3 / "output" / "reports"
    _dump(rep / "d3_pairs.csv", rows)
    _dump(rep / "d3_sensor_quality.csv", sensors)
    _dump(rep / "d3_closure.csv", triples, ["triple", "residual_ms", "consistent"])
    _dump(rep / "d3_curves.csv", [{"pair": k, "lag_s": f"{x:.6f}", "corr": "" if np.isnan(r) else f"{r:.9f}"}
                                  for k, (lg, rh) in curves.items() for x, r in zip(lg, rh)], ["pair", "lag_s", "corr"])
    after = tree_hashes()
    integrity = {"baseline_manifest_files": len(man),
                 "baseline_mismatches": [f for h, f in man if sha256_file(ROOT / f.strip().lstrip("*")) != h],
                 "files_outside_d3_changed_during_run": sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))}
    clean = lambda o: None if isinstance(o, float) and not np.isfinite(o) else o
    res = {"module": "D3", "dataset": "existing Phase 3 simulated measurements",
           "pairs": [{k: clean(v) for k, v in r.items()} for r in rows], "sensors": sensors,
           "closure": triples, "integrity": integrity}
    (rep / "d3_results.json").write_text(json.dumps(res, indent=1, allow_nan=False) + "\n", newline="\n")
    return res
