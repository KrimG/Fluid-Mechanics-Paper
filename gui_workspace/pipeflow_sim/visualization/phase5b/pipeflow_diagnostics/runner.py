"""D1 orchestration: load -> filter -> metrics -> tables -> (GNUplot) -> validation -> reports."""
import csv
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
from scipy import signal

from . import filtering as F
from . import metrics as M
from . import validation as V
from .loader import array_hash, load_json, load_sensors, sha256_file

P5B = Path(__file__).resolve().parents[1]      # visualization/phase5b
ROOT = P5B.parents[1]                          # pipeflow_sim
OUT = P5B / "output"
BUILD = P5B / "build"


# --------------------------------------------------------------- integrity ---
def tree_hashes():
    """SHA-256 of every file in the project outside visualization/phase5b (and bytecode caches)."""
    res = {}
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        rel = p.relative_to(ROOT)
        if rel.parts[:2] == ("visualization", "phase5b"):
            continue
        res[rel.as_posix()] = sha256_file(p)
    return res


def manifest_check(path):
    bad, n = [], 0
    for ln in Path(path).read_text().splitlines():
        if not ln.strip():
            continue
        h, f = ln.split(None, 1)
        f = f.strip().lstrip("*")
        n += 1
        if sha256_file(ROOT / f) != h:
            bad.append(f)
    return n, bad


# ----------------------------------------------------------------- gnuplot ---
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
        cmd = [self.exe, "-e", f"fmt='{fmt}'; outfile='{outfile.as_posix()}'", str(script)]
        r = subprocess.run(cmd, cwd=str(P5B), capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or "error" in r.stderr.lower():
            raise RuntimeError(f"gnuplot failed for {script.name}: {r.stderr.strip()[:400]}")


FIGURES = [("d1_1_raw_vs_filtered", "D1-1"), ("d1_2_peak_zoom", "D1-2"),
           ("d1_3_error_summary", "D1-3"), ("d1_4_filter_behaviour", "D1-4")]


# ------------------------------------------------------------------ tables ---
def write_dat(path, header, arr, fmt="%.15g"):
    np.savetxt(path, arr, fmt=fmt, header=header, comments="# ")


def run_d1(mode=None, skip_plots=False, config_path=None):
    t0 = time.time()
    cfg = load_json(config_path or P5B / "config" / "d1_config.json")
    mode = mode or cfg["filter"]["default_mode"]
    res = {"module": "D1", "filter_mode": mode, "checks": []}

    # 1. integrity before
    before = tree_hashes()
    n_man, bad_man = manifest_check(ROOT / cfg["sources"]["manifest"])
    res["manifest_before"] = {"files": n_man, "mismatches": bad_man}

    # 2. load
    ds = load_sensors(ROOT / cfg["sources"]["diagnostics_csv"], ROOT / cfg["sources"]["sensor_run_config"])
    t, fs, dt, S = ds["t"], ds["fs_Hz"], ds["dt_s"], ds["sensors"]
    raw_hash_before = {s: array_hash(ds["data"][s]["measured_Pa"]) for s in S}
    fc, order = cfg["filter"]["cutoff_Hz"], cfg["filter"]["order"]
    pad = cfg["filter"]["zero_phase_padtype"]
    sos = F.design(order, fc, fs)
    label = f"{order}th-order Butterworth, {fc:g} Hz, {'zero-phase' if mode == 'zero_phase' else 'causal'}"

    # 3. filter (measured signal only) + noise-free response for scoring
    filt, filt_cal, rows = {}, {}, []
    for s in S:
        d = ds["data"][s]
        filt[s] = F.apply_filter(sos, d["measured_Pa"], mode, pad)
        filt_cal[s] = F.apply_filter(sos, d["calibrated_Pa"], mode, pad)   # scoring only
        rows.append({"sensor": s, **M.sensor_metrics(t, dt, d, filt[s], filt_cal[s], cfg, fs)})
    causal = {s: F.apply_filter(sos, ds["data"][s]["measured_Pa"], "causal") for s in S}
    causal_cal = {s: F.apply_filter(sos, ds["data"][s]["calibrated_Pa"], "causal") for s in S}
    # causal-filter delay for comparison (vs noise-free calibrated reference)
    mi = M.mask(t, t[0] + cfg["edge_exclusion_s"], t[-1] - cfg["edge_exclusion_s"])
    causal_lag_ms = {s: 1e3 * dt * M.lag_subsample(ds["data"][s]["calibrated_Pa"][mi], causal_cal[s][mi],
                                                   cfg["delay_search_samples"])[0] for s in S}

    # 4. checks on raw preservation + truth independence
    raw_after = {s: array_hash(ds["data"][s]["measured_Pa"]) for s in S}
    res["checks"].append(M_check("Raw measured arrays unchanged after filtering (hash)", raw_hash_before == raw_after,
                                 "5/5 sensors identical" if raw_hash_before == raw_after else "MISMATCH"))
    res["checks"].append(M_check("Raw arrays are write-protected in memory",
                                 all(not ds["data"][s]["measured_Pa"].flags.writeable for s in S), "flags.writeable=False"))
    res["checks"].append(M_check("Filter outputs are distinct buffers from raw",
                                 all(not np.shares_memory(filt[s], ds["data"][s]["measured_Pa"]) for s in S), ""))
    res["checks"].append(truth_independence(ds, cfg, sos, mode, pad, filt))
    res["checks"].append(M_check("Time grid: 3201 samples, uniform dt, fs matches run_config",
                                 len(t) == 3201 and ds["dt_uniform_maxdev_s"] < 1e-12,
                                 f"N={len(t)}, dt={dt*1e3:.6f} ms, max deviation {ds['dt_uniform_maxdev_s']:.1e} s, fs={fs:g} Hz"))
    res["checks"].append(M_check("No out-of-range / overload flags in the records",
                                 all(ds["data"][s]["n_out_of_range"] == 0 and ds["data"][s]["n_overload"] == 0 for s in S),
                                 "; ".join(f"{s}: oor={ds['data'][s]['n_out_of_range']}, ovl={ds['data'][s]['n_overload']}" for s in S)))

    # 5. synthetic filter validation
    res["synthetic_validation"] = V.run_filter_validation(cfg, fs)

    # 6. tables for GNUplot
    tab = OUT / "tables"
    cols = [t]
    for s in S:
        d = ds["data"][s]
        cols += [d["measured_Pa"] / 1e3, filt[s] / 1e3, d["true_pressure_Pa"] / 1e3, d["calibrated_Pa"] / 1e3]
    ts = np.column_stack(cols)
    write_dat(tab / "d1_timeseries.dat",
              "time_s " + " ".join(f"{s}_raw_kPa {s}_filt_kPa {s}_true_kPa {s}_cal_kPa" for s in S), ts)
    f, h = F.response(sos, fs, 1024)
    resp = np.column_stack([f, 20 * np.log10(np.abs(h) + 1e-300), 20 * np.log10(np.abs(h) ** 2 + 1e-300)])
    write_dat(tab / "d1_response.dat", "f_Hz causal_dB zero_phase_dB", resp)
    P_raw, P_fil = [], []
    for s in S:
        d = ds["data"][s]
        fr, p1 = signal.welch(d["measured_Pa"] - d["calibrated_Pa"], fs=fs, nperseg=256, detrend="constant")
        _, p2 = signal.welch(filt[s] - filt_cal[s], fs=fs, nperseg=256, detrend="constant")
        P_raw.append(p1); P_fil.append(p2)
    psd = np.column_stack([fr, np.mean(P_raw, 0), np.maximum(np.mean(P_fil, 0), 1e-30)])
    write_dat(tab / "d1_psd.dat", "f_Hz psd_raw_noise_Pa2_per_Hz psd_filtered_residual_Pa2_per_Hz", psd)
    with open(tab / "d1_bars.dat", "w") as fh:
        fh.write("# sensor noise_rms_raw_Pa noise_rms_filt_Pa rmse_true_raw_Pa rmse_true_filt_Pa\n")
        for r in rows:
            fh.write(f"{r['sensor']} {r['noise_rms_raw_Pa']:.15g} {r['noise_rms_filt_Pa']:.15g} "
                     f"{r['rmse_true_raw_Pa']:.15g} {r['rmse_true_filt_Pa']:.15g}\n")
    # peak-zoom windows from FILTERED MEASURED signal only
    tr0, tr1 = cfg["transient_window_s"]; mt = M.mask(t, tr0, tr1); hw = cfg["peak_zoom_half_width_s"]
    pkc = [float(t[int(np.argmax(np.where(mt, filt[s], -np.inf)))]) for s in S]
    xlo, xhi = cfg["plots"]["stacked_window_s"]
    pw, ph = cfg["plots"]["png_size"]; dw, dh = cfg["plots"]["pdf_size_in"]
    arr = lambda name, vals: f"array {name}[{len(vals)}] = [" + ", ".join(f"{v:.9g}" for v in vals) + "]\n"
    (BUILD / "d1_vars.gp").write_text(
        f"FILTER_LABEL = '{label}'\nFC = {fc}\nXLO = {xlo}\nXHI = {xhi}\nPNG_W = {pw}\nPNG_H = {ph}\nPDF_W = {dw}\nPDF_H = {dh}\n"
        + arr("XS", [ds["data"][s]["x_m"] for s in S]) + arr("PKLO", [max(c - hw, t[0]) for c in pkc])
        + arr("PKHI", [min(c + hw, t[-1]) for c in pkc]))

    # 7. read-back check: data files vs in-memory arrays
    rb = np.loadtxt(tab / "d1_timeseries.dat")
    tol = cfg["tolerances"]
    dev = float(np.max(np.abs(rb - ts) - (tol["readback_abs"] + tol["readback_rel"] * np.abs(ts))))
    res["checks"].append(M_check("Plot data file read-back equals arrays (rel 1e-9)", dev <= 0,
                                 f"d1_timeseries.dat: {rb.shape[0]}x{rb.shape[1]} values, worst excess over tolerance {dev:.1e}"))

    # 8. GNUplot
    gp = Gnuplot()
    res["gnuplot"] = {"available": gp.ok, "version": gp.version, "terminals_found": sorted(t_ for t_ in gp.terminals if "cairo" in t_)}
    figs = []
    if skip_plots or not gp.ok:
        res["gnuplot"]["status"] = ("skipped by request" if skip_plots else
                                    "NOT EXECUTED: GNUplot with pngcairo+pdfcairo not available in this environment")
    else:
        for name, tag in FIGURES:
            for fmt in ("png", "pdf"):
                out = OUT / fmt / f"{name}.{fmt}"
                gp.run(P5B / "scripts" / "d1" / f"{name}.gp", fmt, out)
                head = out.read_bytes()[:8]
                ok = out.stat().st_size > 2000 and (head.startswith(b"\x89PNG") if fmt == "png" else head.startswith(b"%PDF"))
                figs.append({"file": f"output/{fmt}/{out.name}", "bytes": out.stat().st_size, "valid_header": ok})
        res["gnuplot"]["status"] = "executed"
    res["figures"] = figs

    # 9. outputs: metrics, summary
    keys = list(rows[0].keys())
    with open(OUT / "reports" / "d1_sensor_metrics.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
    th_var = F.noise_variance_gain(sos, fs, mode)
    avg = lambda k: float(np.mean([r[k] for r in rows]))
    res["filter"] = {"label": label, "order": order, "cutoff_Hz": fc, "fs_Hz": fs, "mode": mode,
                     "theory_noise_std_ratio_white": float(np.sqrt(th_var)),
                     "causal_dc_group_delay_ms": 1e3 * F.group_delay_dc_s(sos, fs),
                     "causal_measured_lag_vs_calibrated_ms": causal_lag_ms}
    res["summary_mean_over_sensors"] = {k: avg(k) for k in
        ["baseline_ratio", "extbaseline_ratio", "noise_ratio", "noise_reduction_pct", "rmse_true_raw_Pa", "rmse_true_filt_Pa",
         "calibration_bias_rms_Pa", "filter_distortion_rms_Pa", "filter_distortion_rms_interior_Pa", "peak_distortion_max_pct_of_surge",
         "lag_filt_vs_raw_ms", "lag_filtcal_vs_cal_ms"]}
    res["sensor_rows"] = rows

    # 10. integrity after
    after = tree_hashes()
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    n_man2, bad_man2 = manifest_check(ROOT / cfg["sources"]["manifest"])
    res["manifest_after"] = {"files": n_man2, "mismatches": bad_man2}
    res["project_tree"] = {"files_hashed": len(before), "changed_outside_phase5b": changed}
    res["runtime_s"] = time.time() - t0
    (OUT / "reports" / "d1_results.json").write_text(json.dumps(res, indent=1, default=float))
    write_report(res)
    return res


def M_check(name, ok, detail):
    return {"test": name, "passed": bool(ok), "detail": detail}


def truth_independence(ds, cfg, sos, mode, pad, filt):
    """Re-filter after replacing every truth/reference column in the source CSV by zeros; output must be bit-identical."""
    import pandas as pd
    src = ROOT / cfg["sources"]["diagnostics_csv"]
    df = pd.read_csv(src)
    for c in ["true_pressure_Pa", "calibrated_Pa", "noise_Pa"]:
        df[c] = 0.0
    tmp = BUILD / "_truth_zeroed.csv"
    df.to_csv(tmp, index=False)
    d2 = load_sensors(tmp, ROOT / cfg["sources"]["sensor_run_config"])
    same = all(np.array_equal(F.apply_filter(sos, d2["data"][s]["measured_Pa"], mode, pad), filt[s]) for s in ds["sensors"])
    tmp.unlink()
    return M_check("Filtered output bit-identical when truth/reference columns are zeroed (no truth leakage)", same, "5/5 sensors")


def write_report(r):
    rows, f = r["sensor_rows"], r["filter"]
    L = []
    a = L.append
    a(f"# D1 report: raw vs filtered pressure\n\nFilter: **{f['label']}** (fs = {f['fs_Hz']:g} Hz). Runtime {r['runtime_s']:.2f} s.\n")
    a("Scope: one scenario, one noise seed (2024). Truth and calibrated columns are used **only for scoring**, never to choose the filter.\n")
    a("## Noise reduction\n\n| Sensor | x (m) | baseline std raw (Pa) | baseline std filt (Pa) | ratio | noise RMS raw | noise RMS filt | ratio |\n|---|---|---|---|---|---|---|---|")
    for q in rows:
        a(f"| {q['sensor']} | {q['x_m']:g} | {q['baseline_std_raw_Pa']:.0f} | {q['baseline_std_filt_Pa']:.0f} | {q['baseline_ratio']:.3f} | "
          f"{q['noise_rms_raw_Pa']:.0f} | {q['noise_rms_filt_Pa']:.0f} | {q['noise_ratio']:.3f} |")
    a(f"\nTheory for white noise (this filter): std ratio {f['theory_noise_std_ratio_white']:.4f}. "
      "Baseline window = 0 to 0.5 s (100 samples, so its ratio is statistically noisy and includes record-start edge effects).\n")
    a("## RMSE against simulated true pressure\n\n| Sensor | raw (Pa) | filtered (Pa) | calibration bias RMS (Pa) | filter distortion RMS (Pa) |\n|---|---|---|---|---|")
    for q in rows:
        a(f"| {q['sensor']} | {q['rmse_true_raw_Pa']:.0f} | {q['rmse_true_filt_Pa']:.0f} | {q['calibration_bias_rms_Pa']:.0f} | {q['filter_distortion_rms_Pa']:.1f} |")
    a("\nThe calibration bias (Phase 3 systematic error) is not removable by filtering and sets the RMSE floor.\n")
    a("## Peak distortion and delay\n\n| Sensor | surge (kPa) | max distortion (Pa) | % of surge | min distortion (Pa) | peak-time shift (ms) | lag filt vs raw (ms) |\n|---|---|---|---|---|---|---|")
    for q in rows:
        a(f"| {q['sensor']} | {q['surge_amp_cal_Pa']/1e3:.1f} | {q['peak_distortion_max_Pa']:.0f} | {q['peak_distortion_max_pct_of_surge']:.3f} | "
          f"{q['peak_distortion_min_Pa']:.0f} | {1e3*q['peak_max_time_shift_filtcal_s']:.1f} | {q['lag_filt_vs_raw_ms']:.3f} |")
    a(f"\nPeak distortion = max(H(calibrated)) - max(calibrated): filter effect only, noise-free. Causal-filter DC group delay would be {f['causal_dc_group_delay_ms']:.1f} ms; zero-phase has none by construction.\n")
    a("## Validation\n")
    for c in r["checks"] + r["synthetic_validation"]:
        a(f"- {'PASS' if c['passed'] else 'FAIL'}: {c['test']} ({c['detail']})")
    a(f"\nGNUplot: {r['gnuplot']['status']}.")
    a(f"\nIntegrity: manifest {r['manifest_after']['files']} files, mismatches before/after = {len(r['manifest_before']['mismatches'])}/{len(r['manifest_after']['mismatches'])}; "
      f"{r['project_tree']['files_hashed']} project files hashed, changed outside phase5b: {len(r['project_tree']['changed_outside_phase5b'])}.")
    (OUT / "reports" / "d1_report.md").write_text("\n".join(L) + "\n")
