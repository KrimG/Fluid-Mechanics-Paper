"""D4 orchestration. Reads D3 (and D2/Phase 3 metadata) read-only; writes only inside phase5b_d4 (or a given out_dir).

D4 evaluates propagation DELAYS. It does not localise leaks and makes no claim that delays determine a leak position.
"""
import csv
import hashlib
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import delay_metrics as M, delay_validation as V, time_delay_estimation as T, wave_speed_estimation as W

D4 = Path(__file__).resolve().parents[1]
VIS = D4.parent
ROOT = D4.parents[1]                      # pipeflow_sim
D3 = VIS / "phase5b_d3"

PAIR_FIELDS = [
    "pair", "sensor_a", "sensor_b", "x_a_m", "x_b_m", "separation_m", "d3_validity",
    "d3_lag_kind", "d3_lag_compared_s", "d3_peak_corr",
    "d4_interp_status", "d4_grid_lag_s", "d4_interp_lag_s", "d4_subsample_offset_s", "d4_subsample_offset_samples",
    "d4_peak_corr_grid", "d4_peak_corr_interp", "d3_d4_difference_s", "d3_d4_agree",
    "accepted_delay_s", "accepted_abs_delay_s", "theoretical_signed_lag_s", "theoretical_delay_s",
    "delay_error_s", "delay_abs_error_s", "delay_rel_error", "delay_error_samples",
    "sign_agrees_with_reference_direction",
    "apparent_speed_mps", "d4_interp_speed_mps", "speed_error_mps", "speed_rel_error",
    "sens_half_width_s", "sens_delay_lower_s", "sens_delay_upper_s", "sens_speed_lower_mps", "sens_speed_upper_mps",
    "reference_in_half_sample_envelope",
    "d2_onset_difference_s", "d3_onset_difference_s", "xcorr_minus_d2_onset_s", "d2_comparison_within_tol",
    "validation_status", "note"]

LIMITATIONS = [
    "A valid correlation does not guarantee that the matched feature is the direct wave: reservoir reflections and other "
    "wave components may contaminate the result.",
    "The 1000 m/s reference wave speed is a declared simulation parameter, not an independent experimental measurement.",
    "The half-sample envelope is a deterministic timing-resolution sensitivity estimate, not a statistical confidence interval.",
    "Overlapping sensor pairs share sensors and are nested; they are dependent observations and no independence is assumed.",
    "D4 does not localise leaks, and the propagation delays computed here do not independently determine a leak position.",
    "Consistency within a simulation does not establish real-world experimental validity.",
    "D3 already applies the same three-point parabolic refinement to the same correlation curves, so the D3/D4 agreement "
    "check verifies hand-off and re-derivation of the interpolation; it is not an independent estimate of the delay.",
    "D2 onset times and D3 onset differences come from the same threshold detector; their agreement is a consistency "
    "check, not independent evidence.",
]


# ------------------------------------------------------------------ helpers ---
def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def tree_hashes(root=ROOT, exclude=D4):
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc" and exclude not in p.parents}


def check_manifest(manifest, root):
    """Return (n_listed, missing, mismatched) for a 'sha256  path' manifest whose paths are relative to root."""
    n, missing, bad = 0, [], []
    for ln in Path(manifest).read_text().splitlines():
        if not ln.strip():
            continue
        h, f = ln.split(None, 1)
        f = f.strip().lstrip("*")
        n += 1
        p = Path(root) / f
        if not p.is_file():
            missing.append(f)
        elif sha256_file(p) != h:
            bad.append(f)
    return n, missing, bad


def _num(v):
    """float or None (for NaN/empty)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _f(v):
    return None if v is None else float(v)


# ------------------------------------------------------------------- inputs ---
def read_pairs(path):
    df = pd.read_csv(path)
    need = ["pair", "sensor_a", "sensor_b", "separation_m", "lag_s", "candidate_lag_s", "onset_difference_s",
            "speed_mps", "peak_corr", "validity", "explanation"]
    miss = [c for c in need if c not in df.columns]
    if miss:
        raise ValueError(f"D3 pairs file lacks columns {miss}")
    out = []
    for r in df.to_dict("records"):
        out.append({"pair": str(r["pair"]), "sensor_a": str(r["sensor_a"]), "sensor_b": str(r["sensor_b"]),
                    "separation_m": float(r["separation_m"]), "lag_s": _num(r["lag_s"]),
                    "candidate_lag_s": _num(r["candidate_lag_s"]), "onset_difference_s": _num(r["onset_difference_s"]),
                    "speed_mps": _num(r["speed_mps"]), "peak_corr": _num(r["peak_corr"]),
                    "validity": str(r["validity"]), "explanation": "" if pd.isna(r["explanation"]) else str(r["explanation"])})
    return out


def read_curves(path):
    df = pd.read_csv(path)
    if list(df.columns) != ["pair", "lag_s", "corr"]:
        raise ValueError(f"unexpected D3 curve columns {list(df.columns)}")
    out = {}
    for name, g in df.groupby("pair", sort=False):
        out[str(name)] = (g["lag_s"].to_numpy(float), g["corr"].to_numpy(float))      # empty corr -> NaN
    return out


def read_positions(path):
    df = pd.read_csv(path)
    return {str(s): float(x) for s, x in zip(df["sensor"], df["x_m"])}


def read_d2_onsets(path):
    """Earliest detected onset on the D2 filtered signal, per sensor (D2 onset detector output, kept separate)."""
    df = pd.read_csv(path)
    f = df[df["signal"] == "filt"]
    return {str(s): float(g["onset_s"].min()) for s, g in f.groupby("sensor")}


# ----------------------------------------------------------------- analysis ---
def analyse_pairs(pairs, curves, positions, d2_onsets, dt, ref_speed, direction, tol, frac=0.5):
    """One row per D3 pair. D3's accepted lag is authoritative; D4 never promotes an inconclusive/rejected pair."""
    rows = []
    for p in pairs:
        a, b, name = p["sensor_a"], p["sensor_b"], p["pair"]
        xa, xb = positions[a], positions[b]
        sep = abs(xb - xa)
        if abs(sep - p["separation_m"]) > 1e-9:
            raise ValueError(f"{name}: separation in D3 pairs ({p['separation_m']}) differs from sensor positions ({sep})")
        if p["validity"] not in ("valid", "inconclusive", "rejected"):
            raise ValueError(f"{name}: unknown D3 validity {p['validity']!r}")
        valid = p["validity"] == "valid"
        if valid and p["lag_s"] is None:
            raise ValueError(f"{name}: D3 marks the pair valid but gives no lag")
        r = {k: None for k in PAIR_FIELDS}
        theo = M.theoretical_delay(sep, ref_speed)
        theo_signed = M.signed_theoretical_lag(xa, xb, ref_speed, direction)
        r.update(pair=name, sensor_a=a, sensor_b=b, x_a_m=xa, x_b_m=xb, separation_m=sep, d3_validity=p["validity"],
                 theoretical_signed_lag_s=theo_signed, theoretical_delay_s=theo, d3_peak_corr=p["peak_corr"],
                 d3_onset_difference_s=p["onset_difference_s"])
        compared = p["lag_s"] if valid else p["candidate_lag_s"]
        r["d3_lag_kind"] = "accepted" if valid else ("candidate" if compared is not None else None)
        r["d3_lag_compared_s"] = compared
        # --- D4 sub-sample interpolation of the D3 curve
        if name in curves:
            try:
                pk = T.parabolic_peak(*curves[name])
            except T.CurveError:
                r["d4_interp_status"] = "invalid_curve"
            else:
                r.update(d4_interp_status=pk["status"], d4_grid_lag_s=pk["grid_lag_s"], d4_interp_lag_s=pk["lag_s"],
                         d4_subsample_offset_s=pk["offset_s"], d4_subsample_offset_samples=M.seconds_to_samples(pk["offset_s"], dt),
                         d4_peak_corr_grid=pk["peak_corr_grid"], d4_peak_corr_interp=pk["peak_corr_interp"])
                if compared is not None:
                    r["d3_d4_difference_s"] = pk["lag_s"] - compared
                    r["d3_d4_agree"] = bool(abs(r["d3_d4_difference_s"]) <= tol["d3_d4_agreement_s"])
        else:
            r["d4_interp_status"] = "no_d3_curve"
        # --- D2 onset difference: separate quantity, never an accepted delay
        if a in d2_onsets and b in d2_onsets:
            r["d2_onset_difference_s"] = d2_onsets[b] - d2_onsets[a]
        # --- accepted-delay quantities (valid pairs only)
        if valid:
            lag = p["lag_s"]
            e = M.delay_errors(lag, theo, theo_signed)
            se = M.speed_errors(M.apparent_speed(sep, lag), ref_speed)
            sn = M.timing_sensitivity(lag, dt, sep, ref_speed, frac)
            r.update(accepted_delay_s=lag, accepted_abs_delay_s=abs(lag), delay_error_s=e["error_s"],
                     delay_abs_error_s=e["abs_error_s"], delay_rel_error=e["rel_error"],
                     delay_error_samples=M.seconds_to_samples(e["error_s"], dt), sign_agrees_with_reference_direction=e["sign_agrees"],
                     apparent_speed_mps=M.apparent_speed(sep, lag), speed_error_mps=se["error_mps"], speed_rel_error=se["rel_error"],
                     sens_half_width_s=sn["half_width_s"], sens_delay_lower_s=sn["delay_lower_s"], sens_delay_upper_s=sn["delay_upper_s"],
                     sens_speed_lower_mps=sn["speed_lower_mps"], sens_speed_upper_mps=sn["speed_upper_mps"],
                     reference_in_half_sample_envelope=sn["reference_delay_inside"])
            if r["d4_interp_lag_s"] is not None:
                r["d4_interp_speed_mps"] = M.apparent_speed(sep, r["d4_interp_lag_s"])
            if r["d2_onset_difference_s"] is not None:
                r["xcorr_minus_d2_onset_s"] = lag - r["d2_onset_difference_s"]
                r["d2_comparison_within_tol"] = bool(abs(r["xcorr_minus_d2_onset_s"]) <= tol["d2_comparison_s"])
            why = []
            if r["d3_d4_agree"] is not True:
                why.append("D3/D4 delays disagree or D4 curve unusable")
            if r["sign_agrees_with_reference_direction"] is not True:
                why.append("lag sign disagrees with declared propagation direction")
            if not r["reference_in_half_sample_envelope"]:
                why.append("reference delay outside half-sample envelope")
            if r["d2_comparison_within_tol"] is False:
                why.append("cross-correlation delay and D2 onset difference differ by more than the flag threshold")
            r["validation_status"] = "valid_review" if why else "valid_consistent"
            r["note"] = "; ".join(why) or "all D4 checks passed"
        else:
            r["validation_status"] = f"{p['validity']}_preserved"
            r["note"] = ("D3 " + p["validity"] + "; no accepted delay, speed or error is computed. "
                         + (f"D3 explanation: {p['explanation']}" if p["explanation"] else ""))
        rows.append(r)
    return rows


def _stats(v):
    v = np.asarray(v, float)
    if v.size == 0:
        return {"n": 0}
    return {"n": int(v.size), "mean": float(v.mean()), "median": float(np.median(v)), "min": float(v.min()),
            "max": float(v.max()), "max_abs": float(np.abs(v).max()), "rms": float(np.sqrt(np.mean(v ** 2)))}


def build_summary(rows, ref_speed, dt, direction, tol, frac, label):
    val = [r for r in rows if r["d3_validity"] == "valid"]
    fit = W.through_origin_speed([r["separation_m"] for r in val], [r["accepted_abs_delay_s"] for r in val]) if val else None
    interp = [r for r in rows if r["d4_interp_status"] == "interpolated"]
    diffs = [abs(r["d3_d4_difference_s"]) for r in rows if r["d3_d4_difference_s"] is not None]
    ms = lambda key: _stats([1e3 * r[key] for r in val])
    return {
        "module": "D4",
        "dataset": "existing Phase 3 simulated measurements, via D3 outputs",
        "scope": "propagation-delay evaluation only; no leak localisation",
        "lag_sign_convention": "lag = t_B - t_A; negative: B receives the corresponding wave earlier than A",
        "reference": {"wave_speed_mps": ref_speed, "propagation_direction": direction,
                      "nature": "declared simulation parameter, not an independent measurement"},
        "timing": {"sampling_interval_s": dt, "sampling_frequency_Hz": 1.0 / dt, "sensitivity_fraction_of_sample": frac,
                   "sensitivity_half_width_s": frac * dt, "sensitivity_label": label},
        "counts": {"pairs": len(rows), "valid": len(val),
                   "inconclusive": sum(r["d3_validity"] == "inconclusive" for r in rows),
                   "rejected": sum(r["d3_validity"] == "rejected" for r in rows)},
        "tolerances": tol,
        "interpolation": {"n_curves_interpolated": len(interp),
                          "status_counts": {k: sum(r["d4_interp_status"] == k for r in rows)
                                            for k in sorted({r["d4_interp_status"] for r in rows})},
                          "max_abs_subsample_offset_samples": max((abs(r["d4_subsample_offset_samples"]) for r in interp), default=None),
                          "max_abs_d3_d4_difference_s": max(diffs, default=None),
                          "pairs_d3_d4_disagree": [r["pair"] for r in rows if r["d3_d4_agree"] is False]},
        "accepted_delay_range_s": {"min_abs": min((r["accepted_abs_delay_s"] for r in val), default=None),
                                   "max_abs": max((r["accepted_abs_delay_s"] for r in val), default=None)},
        "delay_error_valid_pairs": {"delay_error_ms": ms("delay_error_s"),
                                    "relative_error": _stats([r["delay_rel_error"] for r in val]),
                                    "delay_error_samples": _stats([r["delay_error_samples"] for r in val]),
                                    "definition": "delay error = |accepted lag| - theoretical delay; positive means a longer measured delay",
                                    "note": "descriptive statistics over dependent pairs"},
        "apparent_speed_valid_pairs": {"pooled": W.pooled_summary([r["apparent_speed_mps"] for r in val]),
                                       "through_origin_fit": fit,
                                       "speed_error_mps": _stats([r["speed_error_mps"] for r in val]),
                                       "note": "descriptive; overlapping pairs are dependent; no confidence interval is attached"},
        "timing_sensitivity": {"label": label,
                               "n_reference_inside_envelope": sum(bool(r["reference_in_half_sample_envelope"]) for r in val),
                               "n_valid": len(val),
                               "pairs_reference_outside": [r["pair"] for r in val if not r["reference_in_half_sample_envelope"]]},
        "d2_comparison": {"note": "D2 onset differences are a separate quantity from cross-correlation delays",
                          "xcorr_minus_d2_ms": _stats([1e3 * r["xcorr_minus_d2_onset_s"] for r in val if r["xcorr_minus_d2_onset_s"] is not None]),
                          "flag_threshold_s": tol["d2_comparison_s"],
                          "pairs_above_threshold": [r["pair"] for r in val if r["d2_comparison_within_tol"] is False]},
        "inconclusive_pairs_preserved": [{"pair": r["pair"], "d3_candidate_lag_s": r["d3_lag_compared_s"],
                                          "d4_interp_lag_s": r["d4_interp_lag_s"], "note": r["note"]}
                                         for r in rows if r["d3_validity"] != "valid"],
        "limitations": LIMITATIONS,
    }


# ------------------------------------------------------------------ outputs ---
def _write_csv(path, rows, fields):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _dump_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, allow_nan=False) + "\n", newline="\n")


def _nan(v):
    return "nan" if v is None else f"{v:.12g}"


def write_plot_tables(tdir, rows, curves, dt, ref_speed, png_size, pdf_size):
    """GNUplot inputs. Valid pairs only; the inconclusive pairs are deliberately not plotted as measurements."""
    val = [r for r in rows if r["d3_validity"] == "valid"]
    tdir = Path(tdir)
    with open(tdir / "d4_curves_valid.dat", "w", newline="") as fh:
        fh.write("# D4: D3 normalised cross-correlation curves of the D3-valid pairs. columns: lag_s corr. One block per pair, "
                 "in the order of NAMES in d4_vars.gp\n")
        for r in val:
            lags, rho = curves[r["pair"]]
            fh.write(f"# pair {r['pair']}\n")
            for x, y in zip(lags, rho):
                if np.isfinite(y):
                    fh.write(f"{x:.9g} {y:.9g}\n")
            fh.write("\n\n")
    with open(tdir / "d4_peaks.dat", "w", newline="") as fh:
        fh.write("# pair_index pair d4_interp_lag_s d4_peak_corr_interp\n")
        for i, r in enumerate(val):
            fh.write(f"{i} {r['pair']} {_nan(r['d4_interp_lag_s'])} {_nan(r['d4_peak_corr_interp'])}\n")
    with open(tdir / "d4_delay_pairs.dat", "w", newline="") as fh:
        fh.write("# pair separation_m theoretical_delay_ms measured_abs_delay_ms delay_error_ms half_sample_ms\n")
        for r in val:
            fh.write(f"{r['pair']} {r['separation_m']:.12g} {1e3 * r['theoretical_delay_s']:.12g} "
                     f"{1e3 * r['accepted_abs_delay_s']:.12g} {1e3 * r['delay_error_s']:.12g} {1e3 * r['sens_half_width_s']:.12g}\n")
    with open(tdir / "d4_speed_pairs.dat", "w", newline="") as fh:
        fh.write("# pair apparent_speed_mps speed_lower_mps speed_upper_mps (half-sample sensitivity, not a confidence interval)\n")
        for r in val:
            fh.write(f"{r['pair']} {r['apparent_speed_mps']:.12g} {_nan(r['sens_speed_lower_mps'])} {_nan(r['sens_speed_upper_mps'])}\n")
    with open(tdir / "d4_error_pairs.dat", "w", newline="") as fh:
        fh.write("# pair delay_error_ms xcorr_minus_d2_onset_ms half_sample_ms\n")
        for r in val:
            d2 = None if r["xcorr_minus_d2_onset_s"] is None else 1e3 * r["xcorr_minus_d2_onset_s"]
            fh.write(f"{r['pair']} {1e3 * r['delay_error_s']:.12g} {_nan(d2)} {1e3 * r['sens_half_width_s']:.12g}\n")
    names = ", ".join(f'"{r["pair"]}"' for r in val)
    n = max(len(val), 1)
    (tdir / "d4_vars.gp").write_text(
        f"DT_MS = {1e3 * dt:.12g}\nHALF_MS = {0.5e3 * dt:.12g}\nREF_SPEED = {ref_speed:.12g}\nN_VALID = {len(val)}\n"
        f"array NAMES[{n}] = [{names or chr(34) + chr(34)}]\nPNG_W = {png_size[0]}\nPNG_H = {png_size[1]}\n"
        f"PDF_W = {pdf_size[0]}\nPDF_H = {pdf_size[1]}\n", newline="\n")


class Gnuplot:
    def __init__(self):
        self.exe = shutil.which("gnuplot")
        self.version, self.terminals = None, set()
        if self.exe:
            try:
                self.version = subprocess.run([self.exe, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
                t = subprocess.run([self.exe, "-e", "set terminal"], capture_output=True, text=True, timeout=30)
                for ln in (t.stdout + t.stderr).splitlines():
                    m = re.match(r"\s+(\w+)\s{2,}", ln)
                    if m:
                        self.terminals.add(m.group(1))
            except (OSError, subprocess.TimeoutExpired):
                self.version = None

    @property
    def ok(self):
        return self.version is not None and "pngcairo" in self.terminals and "pdfcairo" in self.terminals

    def run(self, script, fmt, outfile):
        cmd = [self.exe, "-e", f"fmt='{fmt}'; outfile='{Path(outfile).as_posix()}'", str(script)]
        r = subprocess.run(cmd, cwd=str(D4), capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or "error" in r.stderr.lower():
            raise RuntimeError(f"gnuplot failed for {Path(script).name}: {r.stderr.strip()[:400]}")


FIGURES = ["d4_1_correlation_vs_lag", "d4_2_measured_vs_theoretical", "d4_3_wave_speed", "d4_4_delay_error"]


# ---------------------------------------------------------------------- run ---
def run_d4(out_dir=None, config_path=None, skip_plots=False):
    cfg = load_json(config_path or D4 / "config" / "d4_config.json")
    out = Path(out_dir) if out_dir else D4 / "output"
    for sub in ("reports", "tables"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    src = {k: (D4 / v if isinstance(v, str) else [D4 / x for x in v]) for k, v in cfg["sources"].items()}
    log = ["D4 run log (no timestamps: output is reproducible)",
           f"python {sys.version.split()[0]} | numpy {np.__version__} | pandas {pd.__version__}"]
    checks = []

    # 1. protect everything outside D4
    before = tree_hashes()
    log.append(f"protected files hashed before run: {len(before)}")

    # 2. manifests of earlier phases
    cfg3 = load_json(src["d3_config"])
    d1 = load_json(D3 / cfg3["sources"]["d1_config"])
    spec = load_json(ROOT / d1["sources"]["sensor_run_config"])["spec"]
    spec_mm = importlib.util.spec_from_file_location("make_manifest_d3_ro", D3 / "make_manifest_d3.py")
    mm = importlib.util.module_from_spec(spec_mm)
    spec_mm.loader.exec_module(mm)
    n3, m3, b3, u3 = mm.verify()
    n12 = [check_manifest(m, m.parent) for m in src["d1d2_manifests"]]
    nroot, mroot, broot = check_manifest(ROOT / d1["sources"]["manifest"], ROOT)
    checks.append({"check": "D3 source and output manifests verify (incl. no unlisted files)",
                   "status": "pass" if not (m3 or b3 or u3) else "fail",
                   "detail": f"{n3} listed, missing={len(m3)}, mismatched={len(b3)}, unlisted={len(u3)}"})
    checks.append({"check": "D1/D2 manifests verify", "status": "pass" if not any(m or b for _, m, b in n12) else "fail",
                   "detail": f"{sum(n for n, _, _ in n12)} listed, problems={sum(len(m) + len(b) for _, m, b in n12)}"})
    checks.append({"check": "Phase 1-4 baseline manifest verifies", "status": "pass" if not (mroot or broot) else "fail",
                   "detail": f"{nroot} listed, missing={len(mroot)}, mismatched={len(broot)}"})
    log.append(f"manifests: D3 {n3} listed (problems {len(m3) + len(b3) + len(u3)}); D1/D2 "
               f"{sum(n for n, _, _ in n12)}; baseline {nroot}")

    # 3. inputs
    pairs = read_pairs(src["d3_pairs"])
    curves = read_curves(src["d3_curves"])
    positions = read_positions(src["d3_sensor_quality"])
    d2_onsets = read_d2_onsets(src["d2_events"])
    dt = 1.0 / float(spec["fs_Hz"])
    ref = float(cfg3["geometry"]["wave_speed_mps"])
    direction = int(cfg["reference"]["propagation_direction"])
    tol = cfg["tolerances"]
    frac = float(cfg["sensitivity"]["fraction_of_sample"])
    label = cfg["sensitivity"]["label"]
    log.append(f"inputs: {len(pairs)} D3 pairs, {len(curves)} curves, {len(positions)} sensors, D2 onsets for {sorted(d2_onsets)}")
    log.append(f"dt = {dt:g} s (fs {1 / dt:g} Hz, from Phase 3 run_config); reference wave speed {ref:g} m/s (declared); direction {direction:+d}")

    # 4. analysis and checks
    rows = analyse_pairs(pairs, curves, positions, d2_onsets, dt, ref, direction, tol, frac)
    steps = {k: float(np.median(np.abs(np.diff(v[0])))) for k, v in curves.items()}
    d3_speed = {p["pair"]: p["speed_mps"] for p in pairs}
    checks += V.run_checks(rows, pairs, d3_speed, len(positions), steps, dt, tol)
    summary = build_summary(rows, ref, dt, direction, tol, frac, label)

    # 5. outputs, tables, plots
    _write_csv(out / "reports" / "d4_pairs.csv", rows, PAIR_FIELDS)
    write_plot_tables(out / "tables", rows, curves, dt, ref, cfg["plots"]["png_size"], cfg["plots"]["pdf_size_in"])
    gp = Gnuplot()
    gpres = {"available": gp.ok, "version": gp.version}
    figs = []
    if skip_plots:
        gpres["status"] = "skipped by request"
    elif not gp.ok:
        gpres["status"] = "NOT EXECUTED: GNUplot with pngcairo+pdfcairo not available in this environment"
    elif out.resolve() != (D4 / "output").resolve():
        gpres["status"] = "skipped: scripts read D4/output, but a different output directory was requested"
    else:
        for name in FIGURES:
            for fmt in ("png", "pdf"):
                f = out / fmt / f"{name}.{fmt}"
                gp.run(D4 / "scripts" / f"{name}.gp", fmt, f)
                head = f.read_bytes()[:8]
                ok = f.stat().st_size > 2000 and (head.startswith(b"\x89PNG") if fmt == "png" else head.startswith(b"%PDF"))
                figs.append({"file": f"output/{fmt}/{f.name}", "bytes": f.stat().st_size, "valid_header": ok})
        gpres["status"] = "executed"
    log.append(f"gnuplot: {gpres['status']}")

    # 6. integrity after
    after = tree_hashes()
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    checks.append({"check": "no file outside phase5b_d4 changed during the run", "status": "pass" if not changed else "fail",
                   "detail": f"{len(after)} files compared; changed: {changed or 'none'}"})
    summary["gnuplot"], summary["figures"] = gpres, figs
    summary["inputs_sha256"] = {k: sha256_file(src[k]) for k in ("d3_config", "d3_pairs", "d3_curves", "d3_sensor_quality", "d3_results", "d2_events")}
    summary["inputs_sha256"]["d4_config"] = sha256_file(config_path or D4 / "config" / "d4_config.json")
    n_fail = sum(c["status"] == "fail" for c in checks)
    report = {"module": "D4", "overall": "pass" if n_fail == 0 else "fail", "n_fail": n_fail,
              "n_pass": sum(c["status"] == "pass" for c in checks), "n_info": sum(c["status"] == "info" for c in checks),
              "checks": checks, "gnuplot": gpres,
              "integrity": {"files_outside_d4_hashed": len(after), "files_outside_d4_changed_during_run": changed}}
    for c in checks:
        log.append(f"[{c['status'].upper():4}] {c['check']}: {c['detail']}")
    log.append(f"overall: {report['overall']} ({report['n_pass']} pass, {n_fail} fail, {report['n_info']} info)")
    _dump_json(out / "reports" / "d4_summary.json", summary)
    _dump_json(out / "reports" / "d4_validation_report.json", report)
    (out / "reports" / "d4_run_log.txt").write_text("\n".join(log) + "\n", newline="\n")
    return {"rows": rows, "summary": summary, "report": report}
