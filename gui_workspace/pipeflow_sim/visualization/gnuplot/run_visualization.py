#!/usr/bin/env python
"""PIPEFLOW SIM Phase 5A - GNUplot visualization driver.
Usage:  python run_visualization.py [--plots p1 p2 p3 p4 p5] [--formats png pdf] [--window-p5 0 6]
        python run_visualization.py --selftest-damaged     (error-handling test on damaged copies in build/)
Reads Phase 2/3 CSV files read-only; writes only inside visualization/gnuplot/."""
import argparse
import csv
import json
import platform
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeflow_viz import __version__, checks, runner          # noqa: E402
from pipeflow_viz.loader import DataError, load_json           # noqa: E402

VIZ = runner.VIZ


def hash_stage(root, label):
    try:
        r = checks.verify_manifest(root)
    except DataError as e:
        print(f"[HASH] {label}: ERROR {e}")
        return None
    st = "OK" if not r["mismatched"] and not r["missing"] else "FAIL"
    print(f"[HASH] {label}: {r['ok']}/{r['entries']} manifest files match -> {st}")
    return r


def write_reports(ctx, results, pre, post, gp, extra_lines):
    rep = VIZ / "output" / "reports"
    rep.mkdir(parents=True, exist_ok=True)
    reg = [{"id": r["id"], "title": r["title"], "status": r["status"], "source": r["source"],
            "outputs": r["outputs"], "reason": r["reason"]} for r in results]
    for n in ctx.cfg["registry_not_available"]:
        reg.append({"id": n["id"], "title": n["title"], "status": "NOT AVAILABLE — NOT IMPLEMENTED",
                    "source": "-", "outputs": [], "reason": "No supporting Phase 4 dataset/algorithm; nothing generated."})
    (rep / "plot_registry.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(rep / "plot_registry.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "status", "source", "outputs"])
        for r in reg:
            w.writerow([r["id"], r["title"], r["status"], r["source"], ";".join(r["outputs"])])

    L = [f"# Phase 5A numerical validation report", "",
         f"- Generated: {datetime.now().isoformat(timespec='seconds')}",
         f"- Package version: {__version__}; Python {platform.python_version()} on {platform.system()}",
         f"- GNUplot: {gp.version}", f"- Terminals detected: {', '.join(sorted(t for t in gp.terminals if 'cairo' in t or t in ('png','pdf')))}",
         f"- Tolerance: |plotted − source| ≤ abs + {ctx.tol['rel']:g}·|source|; abs = 1e-9 in plotted unit (kPa, L/s, s, m)", ""]
    for r in results:
        L += [f"## {r['id']} — {r['title']}: **{r['status']}**", f"Source: `{r['source']}`", ""]
        if r["reason"]:
            L += [f"**Skipped:** {r['reason']}", ""]
        for name, ok, det in r["checks"]:
            L.append(f"- [{'PASS' if ok else 'FAIL'}] {name} {det}".rstrip())
        for n in r["notes"]:
            L.append(f"- note: {n}")
        L += [f"- max relative error (gnuplot-read vs source CSV): {r['max_rel_err']:.3e}", ""]
    L += ["## Not available (registered, nothing generated)"] + [f"- {n['title']}: NOT AVAILABLE — NOT IMPLEMENTED" for n in ctx.cfg["registry_not_available"]]
    L += [""] + extra_lines
    (rep / "validation_report.md").write_text("\n".join(L), encoding="utf-8")

    S = ["SHA-256 comparison of original project files (manifest SHA256SUMS.txt, not self-hashed)", ""]
    for lab, r in (("BEFORE", pre), ("AFTER", post)):
        if r is None:
            S.append(f"{lab}: manifest unavailable")
        else:
            S.append(f"{lab}: entries={r['entries']} matching={r['ok']} mismatched={len(r['mismatched'])} missing={len(r['missing'])} "
                     f"manifest_lists_itself={r['self_listed']}")
    if pre and post:
        same = pre["digests"] == post["digests"]
        S.append(f"Digest-by-digest BEFORE == AFTER: {'IDENTICAL' if same else 'DIFFERENT'}")
        S.append("")
        S += [f"{d}  {p}" for p, d in sorted(post["digests"].items())]
    (rep / "sha256_comparison.txt").write_text("\n".join(S), encoding="utf-8")


def selftest_damaged(gp, cfg):
    """Damaged COPIES under build/ ; originals untouched. Each case must be skipped with an error and produce no figure."""
    import pandas as pd
    base = VIZ / "build" / "damaged_copy"
    if base.exists():
        shutil.rmtree(base)
    src_root = runner.DEFAULT_ROOT
    for rel in ["output/pressure_distribution.csv", "output/sensor_measurements.csv", "output/leak_results.csv",
                "output_sensors/sensor_diagnostics.csv", "output_sensors/placement_positions.csv",
                "output/config.json", "output_sensors/run_config.json"]:
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_root / rel, base / rel)
    cases = []
    pd_path = base / "output/pressure_distribution.csv"
    orig = pd.read_csv(pd_path)
    d = orig.copy(); d.loc[500, "pressure_Pa_gauge"] = float("nan"); cases.append(("NaN in pressure", "p1", d, pd_path))
    d = orig.copy(); d = d.rename(columns={"pressure_Pa_gauge": "p_bad"}); cases.append(("missing column", "p3", d, pd_path))
    d = orig.copy(); d.loc[d.x_m == 500, "x_m"] = 503.0; cases.append(("irregular position grid", "p1", d, pd_path))
    d = orig.copy(); d = d.iloc[:-7]; cases.append(("truncated rows (incomplete grid)", "p3", d, pd_path))
    out = []
    ok_all = True
    for name, pid, df, path in cases:
        df.to_csv(path, index=False)
        outdir = VIZ / "build" / "selftest_out"
        if outdir.exists():
            shutil.rmtree(outdir)
        ctx = runner.Ctx(base, cfg, gp, ["png"], build=VIZ / "build" / "selftest_tmp", outdir=outdir)
        r = runner.PLOTS[pid](ctx)
        made = list(outdir.rglob("*.png"))
        ok = r["status"] == "SKIPPED" and not made
        ok_all &= ok
        out.append(f"- [{'PASS' if ok else 'FAIL'}] {name} -> {pid}: status={r['status']}, figures={len(made)}; message: {r['reason'][:150]}")
        print(out[-1])
    shutil.rmtree(VIZ / "build" / "selftest_out", ignore_errors=True)
    shutil.copy2(src_root / "output/pressure_distribution.csv", pd_path)  # restore copy only
    (VIZ / "output" / "reports").mkdir(parents=True, exist_ok=True)
    (VIZ / "output" / "reports" / "error_handling_test.md").write_text(
        "# Error-handling test (damaged copies inside build/damaged_copy; originals untouched)\n\n" + "\n".join(out) +
        f"\n\nOverall: {'PASS' if ok_all else 'FAIL'}\n", encoding="utf-8")
    return ok_all


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-root", default=str(runner.DEFAULT_ROOT))
    ap.add_argument("--config", default=str(VIZ / "config" / "plot_config.json"))
    ap.add_argument("--plots", nargs="+", default=list(runner.PLOTS), choices=list(runner.PLOTS))
    ap.add_argument("--formats", nargs="+", default=["png", "pdf"], choices=["png", "pdf"])
    ap.add_argument("--gnuplot", default="gnuplot", help="path to gnuplot executable")
    ap.add_argument("--window-p2", nargs=2, type=float)
    ap.add_argument("--window-p4", nargs=2, type=float)
    ap.add_argument("--window-p5", nargs=2, type=float, help="time window (s), default 0 6")
    ap.add_argument("--pdf-stride", nargs=2, type=int, metavar=("SX", "ST"), help="PDF surface downsampling strides")
    ap.add_argument("--selftest-damaged", action="store_true")
    ap.add_argument("--ignore-hash-failure", action="store_true")
    a = ap.parse_args()

    cfg = load_json(a.config)
    gp = runner.Gnuplot(a.gnuplot)
    if not gp.available:
        print("ERROR: GNUplot not found. Install it and add it to PATH (see README.md), or use --gnuplot <path>.")
        return 2
    print(f"[GNUPLOT] {gp.version}; png->{gp.term_for('png')}, pdf->{gp.term_for('pdf')}")
    if a.selftest_damaged:
        return 0 if selftest_damaged(gp, cfg) else 1

    root = Path(a.project_root)
    pre = hash_stage(root, "BEFORE")
    if (pre is None or pre["mismatched"] or pre["missing"]) and not a.ignore_hash_failure:
        print("ERROR: baseline hash verification failed; refusing to run (use --ignore-hash-failure to override).")
        return 3
    windows = {k: v for k, v in (("p2_pressure_time", a.window_p2), ("p4_flow_time", a.window_p4),
                                 ("p5_sensor_comparison", a.window_p5)) if v}
    ctx = runner.Ctx(root, cfg, gp, a.formats, windows=windows, pdf_stride=a.pdf_stride)
    results = []
    for k in a.plots:
        r = runner.PLOTS[k](ctx)
        results.append(r)
        bad = [c for c in r["checks"] if not c[1]]
        if r["status"] == "PASS" and bad:
            r["status"] = "FAIL"
        print(f"[{r['status']}] {r['id']}: {len(r['outputs'])} file(s), max rel err {r['max_rel_err']:.2e}"
              + (f"  -- {r['reason']}" if r["reason"] else ""))
        for c in bad:
            print("    FAILED CHECK:", c[0], c[2])
    post = hash_stage(root, "AFTER")
    extra = []
    if pre and post:
        extra += ["## SHA-256 verification", f"- Before: {pre['ok']}/{pre['entries']} match; After: {post['ok']}/{post['entries']} match; "
                  f"digests identical: {pre['digests'] == post['digests']}"]
    write_reports(ctx, results, pre, post, gp, extra)
    allok = all(r["status"] == "PASS" for r in results) and post and post["digests"] == pre["digests"]
    print("Reports: output/reports/ ; overall:", "PASS" if allok else "ATTENTION NEEDED")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
