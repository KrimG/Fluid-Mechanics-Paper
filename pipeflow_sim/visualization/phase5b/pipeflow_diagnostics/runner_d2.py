"""D2 orchestration: filter (D1 settings) -> baseline -> detect -> compare with true and predicted -> tables/plots/reports."""
import csv
import json
import time

import numpy as np

from . import detection as D
from . import filtering as F
from .loader import array_hash, load_json, load_sensors
from .runner import (BUILD, OUT, P5B, ROOT, Gnuplot, M_check, manifest_check, tree_hashes, write_dat)

FIGS = [("d2_1_detection_overview", "D2-1"), ("d2_2_arrival_zoom", "D2-2"), ("d2_3_onset_summary", "D2-3")]


def analyse_measured(t, raw, filt_sos_mode, d1, cfg):
    """MEASURED-signal-only analysis for one sensor. No truth arguments exist here by design."""
    sos, mode, pad = filt_sos_mode
    filt = F.apply_filter(sos, raw, mode, pad)
    b0, b1 = cfg["baseline_window_s"]; k = cfg["threshold"]["k_sigma"]; meth = cfg["threshold"]["sigma_method"]
    out = {"filt": filt}
    for tag, x in (("filt", filt), ("raw", raw)):
        b = D.baseline_stats(t, x, b0, b1, meth)
        D.require_usable_baseline(b, float(np.max(np.abs(x[(t >= b0 - 1e-12) & (t <= b1 + 1e-12)]))))
        thr = k * b["sigma"]
        ev = D.detect_events(t, x - b["mean"], thr, cfg["min_samples"], cfg["merge_gap_s"], b1, cfg["amplitude_window_s"])
        out[tag] = {"baseline": b, "thr_Pa": thr, "events": ev, "bs": x - b["mean"]}
    return out


def run_d2(skip_plots=False):
    t0 = time.time()
    cfg = load_json(P5B / "config" / "d2_config.json")
    d1 = load_json(P5B / cfg["sources"]["d1_config"])
    res = {"module": "D2", "checks": []}
    before = tree_hashes()
    n_man, bad_man = manifest_check(ROOT / d1["sources"]["manifest"])
    res["manifest_before"] = {"files": n_man, "mismatches": bad_man}

    ds = load_sensors(ROOT / d1["sources"]["diagnostics_csv"], ROOT / d1["sources"]["sensor_run_config"])
    t, fs, dt, S = ds["t"], ds["fs_Hz"], ds["dt_s"], ds["sensors"]
    fcfg = d1["filter"]
    sos = F.design(fcfg["order"], fcfg["cutoff_Hz"], fs)
    fm = (sos, fcfg["default_mode"], fcfg["zero_phase_padtype"])
    raw_h = {s: array_hash(ds["data"][s]["measured_Pa"]) for s in S}
    k0, pred_cfg = cfg["threshold"]["k_sigma"], cfg["prediction"]
    b0, b1 = cfg["baseline_window_s"]

    A, T, rows, ev_rows, sens_rows = {}, {}, [], [], []
    for s in S:
        r = ds["data"][s]
        a = analyse_measured(t, r["measured_Pa"], fm, d1, cfg); A[s] = a
        # --- scoring reference: same detector, SAME absolute threshold as the filtered measured signal
        tb = D.baseline_stats(t, r["true_pressure_Pa"], b0, b1, "std")
        tbs = r["true_pressure_Pa"] - tb["mean"]
        thr = a["filt"]["thr_Pa"]
        ev_t = D.detect_events(t, tbs, thr, cfg["min_samples"], cfg["merge_gap_s"], b1, cfg["amplitude_window_s"])
        T[s] = {"events": ev_t, "bs": tbs, "baseline": tb}
        tp = D.predicted_arrival(r["x_m"], pred_cfg)
        row = {"sensor": s, "x_m": r["x_m"], "t_pred_s": tp, "sigma_filt_Pa": a["filt"]["baseline"]["sigma"],
               "sigma_raw_Pa": a["raw"]["baseline"]["sigma"], "sigma_filt_mad_Pa": a["filt"]["baseline"]["mad"],
               "thr_filt_Pa": thr, "thr_raw_Pa": a["raw"]["thr_Pa"], "true_baseline_std_Pa": tb["std"]}
        for tag, evs in (("filt", a["filt"]["events"]), ("raw", a["raw"]["events"]), ("true", ev_t)):
            main, early = D.first_arrival(evs, tp, pred_cfg["early_guard_s"])
            row[f"n_events_{tag}"] = len(evs)
            row[f"n_early_{tag}"] = len(early)
            row[f"first_sign_{tag}"] = main["sign"] if main else ""
            row[f"first_onset_{tag}_s"] = main["onset_s"] if main else float("nan")
            row[f"first_amp_{tag}_Pa"] = main["win_amp_Pa"] if main else float("nan")
            row[f"onset_minus_pred_{tag}_ms"] = 1e3 * (main["onset_s"] - tp) if main else float("nan")
            for e in evs:
                ev_rows.append({"sensor": s, "x_m": r["x_m"], "signal": tag, "label": "pressure_transient", **e})
        row["onset_filt_minus_true_ms"] = row["onset_minus_pred_filt_ms"] - row["onset_minus_pred_true_ms"]
        row["onset_raw_minus_true_ms"] = row["onset_minus_pred_raw_ms"] - row["onset_minus_pred_true_ms"]
        pairs, ua, ub = D.match_events(a["filt"]["events"], ev_t, cfg["match_tolerance_s"])
        row.update({"match_TP": len(pairs), "match_FP": len(ua), "match_FN": len(ub),
                    "match_onset_diff_rms_ms": float(1e3 * np.sqrt(np.mean([(a["filt"]["events"][i]["onset_s"] - ev_t[j]["onset_s"]) ** 2 for i, j in pairs]))) if pairs else float("nan"),
                    "match_amp_ratio_mean": float(np.mean([a["filt"]["events"][i]["peak_amp_Pa"] / ev_t[j]["peak_amp_Pa"] for i, j in pairs])) if pairs else float("nan")})
        # quiet-window exceedances: after baseline and before predicted arrival - guard
        qm = (t > b1) & (t < tp - pred_cfg["early_guard_s"])
        row["quiet_window_samples"] = int(qm.sum())
        row["quiet_window_exceed_filt"] = int(np.sum(np.abs(a["filt"]["bs"][qm]) > thr))
        row["quiet_window_exceed_raw"] = int(np.sum(np.abs(a["raw"]["bs"][qm]) > a["raw"]["thr_Pa"]))
        rows.append(row)
        # sensitivity to k (diagnostic only; NOT used to choose k)
        for kk in cfg["sensitivity_k"]:
            th = kk * a["filt"]["baseline"]["sigma"]
            e1 = D.detect_events(t, a["filt"]["bs"], th, cfg["min_samples"], cfg["merge_gap_s"], b1, cfg["amplitude_window_s"])
            e2 = D.detect_events(t, tbs, th, cfg["min_samples"], cfg["merge_gap_s"], b1, cfg["amplitude_window_s"])
            m1, _ = D.first_arrival(e1, tp, pred_cfg["early_guard_s"]); m2, _ = D.first_arrival(e2, tp, pred_cfg["early_guard_s"])
            sens_rows.append({"sensor": s, "k_sigma": kk, "thr_Pa": th,
                              "onset_minus_pred_filt_ms": 1e3 * (m1["onset_s"] - tp) if m1 else float("nan"),
                              "onset_minus_pred_true_ms": 1e3 * (m2["onset_s"] - tp) if m2 else float("nan"),
                              "n_early_filt": len([e for e in e1 if e["onset_s"] < tp - pred_cfg["early_guard_s"]])})

    # ---------------- checks
    raw_after = {s: array_hash(ds["data"][s]["measured_Pa"]) for s in S}
    res["checks"] += [
        M_check("Raw measured arrays unchanged (hash)", raw_h == raw_after, "5/5"),
        M_check("Every sensor has a detected first arrival in all three signals (filtered, raw, true)",
                all(r[f"first_sign_{x}"] != "" for r in rows for x in ("filt", "raw", "true")), ""),
        M_check("No pre-arrival (early) detections on filtered measured signal",
                all(r["n_early_filt"] == 0 for r in rows), ", ".join(f"{r['sensor']}:{r['n_early_filt']}" for r in rows)),
        truth_independence_d2(ds, d1, cfg, fm, A),
    ]
    # ---------------- tables for GNUplot
    tab = OUT / "tables"
    cols = [t]
    for s in S:
        cols += [A[s]["filt"]["bs"] / 1e3, A[s]["raw"]["bs"] / 1e3, T[s]["bs"] / 1e3]
    ts = np.column_stack(cols)
    write_dat(tab / "d2_timeseries.dat", "time_s " + " ".join(f"{s}_filt_bs_kPa {s}_raw_bs_kPa {s}_true_bs_kPa" for s in S), ts)
    with open(tab / "d2_summary_bars.dat", "w") as fh:
        fh.write("# sensor onset_minus_pred_filt_ms onset_minus_pred_raw_ms onset_minus_pred_true_ms amp_filt_kPa amp_true_kPa\n")
        for r in rows:
            fh.write(f"{r['sensor']} {r['onset_minus_pred_filt_ms']:.15g} {r['onset_minus_pred_raw_ms']:.15g} {r['onset_minus_pred_true_ms']:.15g} "
                     f"{r['first_amp_filt_Pa']/1e3:.15g} {r['first_amp_true_Pa']/1e3:.15g}\n")
    rb = np.loadtxt(tab / "d2_timeseries.dat")
    dev = float(np.max(np.abs(rb - ts) - (1e-9 + 1e-9 * np.abs(ts))))
    res["checks"].append(M_check("Plot data read-back equals arrays (rel 1e-9)", dev <= 0, f"d2_timeseries.dat {rb.shape}"))
    fmt_arr = lambda name, v: f"array {name}[{len(v)}] = [" + ", ".join(f"{x:.9g}" for x in v) + "]\n"
    z0, z1 = cfg["plots"]["zoom_before_s"], cfg["plots"]["zoom_after_s"]
    p = d1["plots"]; xlo, xhi = cfg["plots"]["stacked_window_s"]
    (BUILD / "d2_vars.gp").write_text(
        f"FILTER_LABEL = '{fcfg['order']}th-order Butterworth, {fcfg['cutoff_Hz']:g} Hz, zero-phase'\nKSIG = {k0}\n"
        f"XLO = {xlo}\nXHI = {xhi}\nPNG_W = {p['png_size'][0]}\nPNG_H = {p['png_size'][1]}\nPDF_W = {p['pdf_size_in'][0]}\nPDF_H = {p['pdf_size_in'][1]}\n"
        + fmt_arr("XS", [r["x_m"] for r in rows]) + fmt_arr("THR", [r["thr_filt_Pa"] / 1e3 for r in rows])
        + fmt_arr("PRED", [r["t_pred_s"] for r in rows])
        + fmt_arr("ONSF", [-1 if np.isnan(r["first_onset_filt_s"]) else r["first_onset_filt_s"] for r in rows])
        + fmt_arr("ONST", [-1 if np.isnan(r["first_onset_true_s"]) else r["first_onset_true_s"] for r in rows])
        + fmt_arr("ZLO", [max(r["t_pred_s"] - z0, 0) for r in rows]) + fmt_arr("ZHI", [r["t_pred_s"] + z1 for r in rows]))

    # ---------------- GNUplot
    gp = Gnuplot()
    res["gnuplot"] = {"available": gp.ok, "version": gp.version}
    figs = []
    if skip_plots or not gp.ok:
        res["gnuplot"]["status"] = "skipped by request" if skip_plots else "NOT EXECUTED: GNUplot with pngcairo+pdfcairo not available in this environment"
    else:
        for name, _ in FIGS:
            for fmt in ("png", "pdf"):
                out = OUT / fmt / f"{name}.{fmt}"
                gp.run(P5B / "scripts" / "d2" / f"{name}.gp", fmt, out)
                head = out.read_bytes()[:8]
                ok = out.stat().st_size > 2000 and (head.startswith(b"\x89PNG") if fmt == "png" else head.startswith(b"%PDF"))
                figs.append({"file": f"output/{fmt}/{out.name}", "bytes": out.stat().st_size, "valid_header": ok})
        res["gnuplot"]["status"] = "executed"
    res["figures"] = figs

    # ---------------- outputs
    def dump(path, rs):
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rs[0].keys())); w.writeheader(); w.writerows(rs)
    dump(OUT / "reports" / "d2_summary.csv", rows)
    dump(OUT / "reports" / "d2_events.csv", ev_rows)
    dump(OUT / "reports" / "d2_sensitivity.csv", sens_rows)
    res["rows"], res["sensitivity"] = rows, sens_rows
    after = tree_hashes()
    res["project_tree"] = {"files_hashed": len(before), "changed_outside_phase5b": sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))}
    n2, b2 = manifest_check(ROOT / d1["sources"]["manifest"])
    res["manifest_after"] = {"files": n2, "mismatches": b2}
    res["runtime_s"] = time.time() - t0
    stored = {k: v for k, v in res.items() if k != "runtime_s"}     # wall-clock time is console-only
    (OUT / "reports" / "d2_results.json").write_text(json.dumps(stored, indent=1, default=float))
    write_report(res, cfg)
    return res


def truth_independence_d2(ds, d1, cfg, fm, A):
    import pandas as pd
    df = pd.read_csv(ROOT / d1["sources"]["diagnostics_csv"])
    for c in ["true_pressure_Pa", "calibrated_Pa", "noise_Pa"]:
        df[c] = 0.0
    tmp = BUILD / "_tmp_truth_zeroed_d2.csv"
    df.to_csv(tmp, index=False)
    d2 = load_sensors(tmp, ROOT / d1["sources"]["sensor_run_config"]); tmp.unlink()
    same = True
    for s in ds["sensors"]:
        a = analyse_measured(d2["t"], d2["data"][s]["measured_Pa"], fm, d1, cfg)
        for tag in ("filt", "raw"):
            same &= (a[tag]["events"] == A[s][tag]["events"]) and a[tag]["thr_Pa"] == A[s][tag]["thr_Pa"]
    return M_check("Measured-signal detections identical when truth/reference columns are zeroed (no truth leakage)", same, "filtered and raw, 5 sensors")


def write_report(r, cfg):
    rows = r["rows"]; k = cfg["threshold"]["k_sigma"]; L = []; a = L.append
    a(f"# D2 report: pressure-transient detection\n\nDetector: baseline (0-0.5 s) subtraction, threshold = {k:g} sigma of the baseline, "
      f"min {cfg['min_samples']} consecutive samples, same-sign merge gap {cfg['merge_gap_s']} s. Primary signal: D1 zero-phase filtered measurement.\n")
    a("All detections are **pressure transients**, not confirmed leaks. One scenario, one noise seed (2024). Truth is used only to score; the reference detector uses the same absolute threshold as the filtered measured signal.\n")
    a("## First arrival vs prediction `t_pred = 1.0 + (1000 - x)/1000`\n")
    a("| Sensor | x (m) | sigma (Pa) | thr (Pa) | t_pred (s) | onset filt (s) | filt - pred (ms) | raw - pred (ms) | true - pred (ms) | filt - true (ms) | sign | amp filt (kPa) | amp true (kPa) |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for q in rows:
        a(f"| {q['sensor']} | {q['x_m']:g} | {q['sigma_filt_Pa']:.0f} | {q['thr_filt_Pa']:.0f} | {q['t_pred_s']:.3f} | {q['first_onset_filt_s']:.4f} | {q['onset_minus_pred_filt_ms']:.1f} | "
          f"{q['onset_minus_pred_raw_ms']:.1f} | {q['onset_minus_pred_true_ms']:.1f} | {q['onset_filt_minus_true_ms']:.1f} | {q['first_sign_filt']} | {q['first_amp_filt_Pa']/1e3:.1f} | {q['first_amp_true_Pa']/1e3:.1f} |")
    rng = lambda key: f"{min(q[key] for q in rows):+.1f} to {max(q[key] for q in rows):+.1f} ms"
    a("\n### Timing definitions\n")
    a("- `t_pred` is the arrival of the START of the valve closure (linear, 0.5 s, beginning at t = 1.0 s), travelling from the valve at x = 1000 m at 1000 m/s.")
    a("- Onset is the linearly interpolated time at which the signal crosses the k-sigma threshold, not the start of the wave. Amplitude is the signed extreme within 0.5 s after onset (baseline-subtracted).")
    a(f"- At k = {k:g}: true minus predicted {rng('onset_minus_pred_true_ms')}; raw minus predicted {rng('onset_minus_pred_raw_ms')}; "
      f"filtered minus predicted {rng('onset_minus_pred_filt_ms')}; filtered minus true {rng('onset_filt_minus_true_ms')}.")
    a("- The true signal crosses after `t_pred` because the ramp needs time to reach the threshold. The zero-phase filter is non-causal and spreads the ramp both ways in time, "
      "so a filtered onset can be earlier than the true-signal onset and, at low k (see the sensitivity table), earlier than `t_pred`.")
    a("- These are offline onset times. They are not real-time detection latencies: zero-phase filtering uses future samples.")
    a("- The sampling interval is 5 ms (5 m of wave travel); sub-sample onset values come from interpolation and do not imply that accuracy.\n")
    a("## Event counts and matching (filtered measured vs same detector on true pressure)\n\n| Sensor | events filt | events raw | events true | matched | extra (FP) | missed (FN) | onset diff RMS (ms) | early filt | quiet exceed filt / raw |\n|---|---|---|---|---|---|---|---|---|---|")
    for q in rows:
        a(f"| {q['sensor']} | {q['n_events_filt']} | {q['n_events_raw']} | {q['n_events_true']} | {q['match_TP']} | {q['match_FP']} | {q['match_FN']} | {q['match_onset_diff_rms_ms']:.1f} | {q['n_early_filt']} | {q['quiet_window_exceed_filt']} / {q['quiet_window_exceed_raw']} (of {q['quiet_window_samples']}) |")
    a("\nLater events are rarely isolated: the elevated post-closure pressure and its reflections form long events, so event counts depend on threshold, merge gap and the persistent ripple. Only the first arrival is validated here against a prediction.\n")
    a("## Sensitivity to k (diagnostic only; k = 5 was fixed beforehand)\n\n| k | " + " | ".join(r_["sensor"] for r_ in rows) + " |\n|---|" + "---|" * len(rows))
    for kk in cfg["sensitivity_k"]:
        vals = [next(x for x in r["sensitivity"] if x["sensor"] == q["sensor"] and x["k_sigma"] == kk) for q in rows]
        a(f"| {kk:g} | " + " | ".join(f"{v['onset_minus_pred_filt_ms']:.1f} (early {v['n_early_filt']})" for v in vals) + " |")
    a("\nValues are filtered-signal onset minus prediction in ms.\n")
    a("## Checks\n")
    for c in r["checks"]:
        a(f"- {'PASS' if c['passed'] else 'FAIL'}: {c['test']} ({c['detail']})")
    a(f"\nGNUplot: {r['gnuplot']['status']}.\n\nIntegrity: manifest {r['manifest_after']['files']} files, mismatches before/after {len(r['manifest_before']['mismatches'])}/{len(r['manifest_after']['mismatches'])}; "
      f"changed outside phase5b: {len(r['project_tree']['changed_outside_phase5b'])}.")
    (OUT / "reports" / "d2_report.md").write_text("\n".join(L) + "\n")
