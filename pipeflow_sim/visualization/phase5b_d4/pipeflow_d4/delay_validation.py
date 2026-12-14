"""Automated validation checks on D4 pair rows. Each returns {"check", "status", "detail"}; status is
"pass", "fail" or "info" (informational numbers that are not a pass/fail criterion)."""
import math

import numpy as np


def _c(name, ok, detail):
    return {"check": name, "status": "pass" if ok else "fail", "detail": detail}


def _i(name, detail):
    return {"check": name, "status": "info", "detail": detail}


def _valid(rows):
    return [r for r in rows if r["d3_validity"] == "valid"]


def check_pair_count(rows, n_sensors):
    want = n_sensors * (n_sensors - 1) // 2
    names = [r["pair"] for r in rows]
    return _c("pair count and uniqueness", len(rows) == want and len(set(names)) == want,
              f"{len(rows)} rows, expected {want} for {n_sensors} sensors")


def check_d3_d4_agreement(rows, tol_s):
    """D4 parabolic peak vs the D3 lag it is compared with (accepted for valid pairs, candidate otherwise)."""
    bad, worst = [], 0.0
    for r in rows:
        d = r["d3_d4_difference_s"]
        if d is None:
            if r["d4_interp_status"] == "invalid_curve":
                bad.append(r["pair"])
            continue
        worst = max(worst, abs(d))
        if abs(d) > tol_s:
            bad.append(r["pair"])
    return _c("D3/D4 delay agreement within tolerance", not bad,
              f"tolerance {tol_s:g} s; max |D4 - D3| = {worst:.3e} s; disagreeing/uninterpretable: {bad or 'none'}")


def check_inconclusive_preserved(d3_pairs, rows):
    by = {r["pair"]: r for r in rows}
    bad = []
    for p in d3_pairs:
        r = by.get(p["pair"])
        if r is None:
            bad.append(p["pair"])
            continue
        if r["d3_validity"] != p["validity"]:
            bad.append(p["pair"])
        if p["validity"] != "valid" and any(r[k] is not None for k in (
                "accepted_delay_s", "accepted_abs_delay_s", "apparent_speed_mps", "delay_error_s",
                "sens_delay_lower_s", "reference_in_half_sample_envelope")):
            bad.append(p["pair"])
        if p["validity"] != "valid" and r["validation_status"] not in ("inconclusive_preserved", "rejected_preserved"):
            bad.append(p["pair"])
    return _c("D3 inconclusive/rejected pairs preserved (no accepted delay, speed or error)", not bad,
              f"violations: {sorted(set(bad)) or 'none'}")


def check_delay_conversion(rows, d3_speed_by_pair, rel_tol):
    """D4 apparent speed (separation / |accepted delay|) must equal D3's own speed_mps."""
    bad, worst = [], 0.0
    for r in _valid(rows):
        s3 = d3_speed_by_pair.get(r["pair"])
        if s3 is None or not math.isfinite(s3):
            bad.append(r["pair"])
            continue
        rel = abs(r["apparent_speed_mps"] - s3) / s3
        worst = max(worst, rel)
        if rel > rel_tol:
            bad.append(r["pair"])
    return _c("apparent speed equals D3 speed (delay conversion)", not bad,
              f"max relative difference {worst:.2e} (tolerance {rel_tol:g}); failing: {bad or 'none'}")


def check_sign_convention(rows):
    bad = [r["pair"] for r in _valid(rows) if r["sign_agrees_with_reference_direction"] is not True]
    return _c("accepted lag sign agrees with declared propagation direction (lag = t_B - t_A)", not bad,
              f"disagreeing pairs: {bad or 'none'}")


def check_grid_spacing(curve_steps, dt_s):
    """Median lag-grid step of every D3 curve equals the Phase 3 sampling interval."""
    bad = [k for k, s in curve_steps.items() if abs(s - dt_s) > 1e-6 * dt_s]
    return _c("D3 curve lag step equals Phase 3 sampling interval", not bad,
              f"dt = {dt_s:g} s over {len(curve_steps)} curves; mismatches: {bad or 'none'}")


def check_finite_outputs(rows):
    bad = sorted({r["pair"] for r in rows for v in r.values() if isinstance(v, float) and not math.isfinite(v)})
    return _c("no NaN/inf in D4 pair rows", not bad, f"pairs with non-finite values: {bad or 'none'}")


def check_d2_separation(rows, d3_onset_tol_s):
    """D2 onset differences are carried in their own columns and are never used as accepted delays."""
    bad = []
    worst = 0.0
    for r in rows:
        if r["d2_onset_difference_s"] is None or r["d3_onset_difference_s"] is None:
            continue
        worst = max(worst, abs(r["d2_onset_difference_s"] - r["d3_onset_difference_s"]))
        if abs(r["d2_onset_difference_s"] - r["d3_onset_difference_s"]) > d3_onset_tol_s:
            bad.append(r["pair"])
    return _c("D2 onset differences reproduce D3's onset_difference_s (same detector; consistency of hand-off)", not bad,
              f"max |D2 - D3 onset difference| = {worst:.2e} s; mismatches: {bad or 'none'}. "
              "This is NOT an independent check.")


def info_d2_vs_xcorr(rows, tol_s):
    v = [r for r in _valid(rows) if r["xcorr_minus_d2_onset_s"] is not None]
    if not v:
        return _i("cross-correlation delay minus D2 onset difference (valid pairs)", "no valid pairs")
    d = [abs(r["xcorr_minus_d2_onset_s"]) for r in v]
    out = [r["pair"] for r in v if not r["d2_comparison_within_tol"]]
    return _i("cross-correlation delay minus D2 onset difference (valid pairs)",
              f"n={len(v)}; max |diff| = {max(d) * 1e3:.3f} ms; flag threshold {tol_s * 1e3:g} ms; "
              f"pairs above threshold: {out or 'none'}")


def info_envelope(rows):
    v = _valid(rows)
    n_in = sum(1 for r in v if r["reference_in_half_sample_envelope"])
    out = [r["pair"] for r in v if not r["reference_in_half_sample_envelope"]]
    return _i("reference delay inside half-sample sensitivity envelope (valid pairs)",
              f"{n_in}/{len(v)} inside; outside: {out or 'none'}. Deterministic timing-resolution check, not a "
              "statistical test.")


def run_checks(rows, d3_pairs, d3_speed_by_pair, n_sensors, curve_steps, dt_s, tol):
    return [check_pair_count(rows, n_sensors),
            check_d3_d4_agreement(rows, tol["d3_d4_agreement_s"]),
            check_inconclusive_preserved(d3_pairs, rows),
            check_delay_conversion(rows, d3_speed_by_pair, tol["speed_match_rel"]),
            check_sign_convention(rows),
            check_grid_spacing(curve_steps, dt_s),
            check_finite_outputs(rows),
            check_d2_separation(rows, tol["d2_d3_onset_match_s"]),
            info_d2_vs_xcorr(rows, tol["d2_comparison_s"]),
            info_envelope(rows)]
