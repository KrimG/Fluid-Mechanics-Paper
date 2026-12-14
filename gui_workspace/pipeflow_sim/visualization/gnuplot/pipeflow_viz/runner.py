"""Plot preparation, GNUplot execution and numerical validation for Phase 5A."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

from . import checks
from .loader import DataError, load_csv, load_json, raw_columns

VIZ = Path(__file__).resolve().parents[1]          # visualization/gnuplot
DEFAULT_ROOT = VIZ.parents[1]                      # pipeflow_sim project root


# ----------------------------------------------------------------- gnuplot ---
class Gnuplot:
    def __init__(self, exe="gnuplot"):
        self.exe = shutil.which(exe) or exe
        self.version, self.terminals = None, set()
        try:
            self.version = subprocess.run([self.exe, "--version"], capture_output=True, text=True,
                                          timeout=30).stdout.strip()
            t = subprocess.run([self.exe, "-e", "set terminal"], capture_output=True, text=True, timeout=30)
            for ln in (t.stdout + t.stderr).splitlines():
                m = re.match(r"\s+(\w+)\s{2,}", ln)
                if m:
                    self.terminals.add(m.group(1))
        except (OSError, subprocess.TimeoutExpired):
            self.version = None

    @property
    def available(self):
        return self.version is not None

    def term_for(self, fmt):
        pref = {"png": ["pngcairo", "png"], "pdf": ["pdfcairo", "pdf"]}[fmt]
        for t in pref:
            if t in self.terminals:
                return t
        return None

    def run(self, script, variables, cwd=VIZ):
        defs = []
        for k, v in variables.items():
            defs.append(f"{k}='{v}'" if isinstance(v, str) else f"{k}={v!r}")
        cmd = [self.exe, "-e", "; ".join(defs), str(script)]
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=600)
        if r.returncode != 0 or "error" in r.stderr.lower():
            raise DataError(f"gnuplot failed for {Path(script).name}: {r.stderr.strip()[:400]}")
        return r.stderr

    def dump(self, dat, ncols, skip, out, cwd):
        """Make GNUplot itself read `dat` and print the values it would plot (15 significant digits).
        Returns an ndarray (rows x ncols)."""
        fmt = " ".join(["%.15g"] * ncols)
        args = ",".join(f"${i + 1}" for i in range(ncols))
        sk = "skip 1 " if skip else ""
        gp = (f"set table '{Path(out).as_posix()}'; plot '{Path(dat).as_posix()}' {sk}"
              f"using 1:(sprintf('{fmt}',{args})) with table; unset table")
        r = subprocess.run([self.exe, "-e", gp], capture_output=True, text=True, timeout=600)
        if r.returncode != 0 or "error" in r.stderr.lower():
            raise DataError(f"gnuplot table dump failed: {r.stderr.strip()[:300]}")
        rows = []
        for ln in Path(out).read_text().splitlines():
            tok = ln.split()
            if len(tok) == ncols + 1:
                rows.append([float(x) for x in tok[1:]])
        return np.asarray(rows, float)


# ------------------------------------------------------------------ context --
class Ctx:
    def __init__(self, root, cfg, gp, formats, build=None, outdir=None, windows=None, pdf_stride=None):
        self.root, self.cfg, self.gp, self.formats = Path(root), cfg, gp, formats
        self.build = Path(build or VIZ / "build")
        self.outdir = Path(outdir or VIZ / "output")
        (self.outdir / "png").mkdir(parents=True, exist_ok=True)
        (self.outdir / "pdf").mkdir(parents=True, exist_ok=True)
        self.build.mkdir(parents=True, exist_ok=True)
        self.windows = windows or {}
        self.pdf_stride = pdf_stride
        self.tol = cfg["tolerances"]

    def src(self, key):
        return self.root / self.cfg["sources"][key]

    def window(self, pid):
        w = self.windows.get(pid) or self.cfg["plots"][pid].get("time_window_s")
        return float(w[0]), float(w[1])


def _write_dat(path, arr, header=None, blocks=None):
    """Write whitespace-separated data with 15 significant digits.
    blocks: row count per block -> blank line between blocks (splot scans)."""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        if header:
            f.write(header + "\n")
        for i, row in enumerate(arr):
            if blocks and i > 0 and i % blocks == 0:
                f.write("\n")
            f.write(" ".join(f"{v:.15g}" for v in row) + "\n")


def _png_ok(p):
    with open(p, "rb") as f:
        return f.read(8) == b"\x89PNG\r\n\x1a\n" and Path(p).stat().st_size > 5000


def _pdf_ok(p):
    with open(p, "rb") as f:
        return f.read(5) == b"%PDF-" and Path(p).stat().st_size > 2000


def _render(ctx, res, script, name, variables, formats=None):
    """Run one gnuplot script per requested format; record terminal used honestly."""
    for fmt in formats or ctx.formats:
        term = ctx.gp.term_for(fmt)
        if term is None:
            res["notes"].append(f"{fmt.upper()} skipped: no suitable GNUplot terminal available (not tested)")
            continue
        out = ctx.outdir / fmt / f"{name}.{fmt}"
        v = dict(variables)
        v.update(fmt=fmt, out=out.as_posix(), term_name=term)
        if fmt == "png":
            v.update(wpx=ctx.cfg["terminals"]["png"]["size"][0], hpx=ctx.cfg["terminals"]["png"]["size"][1])
        else:
            v.update(win=ctx.cfg["terminals"]["pdf"]["size_in"][0], hin=ctx.cfg["terminals"]["pdf"]["size_in"][1])
        if out.exists():
            out.unlink()
        ctx.gp.run(script, v)
        ok = out.is_file() and (_png_ok(out) if fmt == "png" else _pdf_ok(out))
        res["checks"].append((f"{name}.{fmt} written via '{term}'", ok, f"{out.stat().st_size if out.exists() else 0} bytes"))
        if ok:
            res["outputs"].append(str(out.relative_to(VIZ)).replace("\\", "/"))
            res["terminals_tested"].append(f"{fmt}:{term}")


def _verify_dat(ctx, res, label, dat, expected, skip, abs_cols):
    """GNUplot reads `dat`; compare against independently derived expected values."""
    expected = np.asarray(expected, float)
    got = ctx.gp.dump(dat, expected.shape[1], skip, ctx.build / (Path(dat).stem + ".tbl"), VIZ)
    if got.shape != expected.shape:
        res["checks"].append((f"{label}: gnuplot-read points == source points", False,
                              f"shape {got.shape} vs {expected.shape}"))
        return
    worst_rel, ok_all = 0.0, True
    for j in range(expected.shape[1]):
        ok, r, a = checks.close(got[:, j], expected[:, j], ctx.tol["rel"], abs_cols[j])
        ok_all &= ok
        worst_rel = max(worst_rel, r)
    res["max_rel_err"] = max(res["max_rel_err"], worst_rel)
    res["checks"].append((f"{label}: {expected.shape[0]} gnuplot-read rows x {expected.shape[1]} cols match source "
                          f"(rel {ctx.tol['rel']:g})", ok_all, f"max rel err {worst_rel:.3e}"))


def _new(pid, title, src):
    return dict(id=pid, title=title, source=src, status="PASS", reason="", outputs=[], checks=[],
                notes=[], terminals_tested=[], max_rel_err=0.0)


def _sensor_pos_checks(ctx, res, positions, cfgkey, label):
    j = load_json(ctx.src(cfgkey))
    ref = (j.get("parameters") or j.get("hydraulic") or {}).get("sensors_x")
    if ref is None:
        raise DataError(f"{ctx.src(cfgkey).name}: no sensors_x entry")
    res["checks"].append((f"{label} sensor x {list(positions)} == config sensors_x {ref}",
                          np.allclose(positions, ref, rtol=0, atol=1e-9), ""))
    pp = ctx.root / "output_sensors/placement_positions.csv"
    if pp.is_file():
        cand = set(np.round(load_csv(pp, ["x_m"])["x_m"].to_numpy(float), 6))
        inside = all(round(float(x), 6) in cand for x in positions)
        res["checks"].append((f"{label} sensor x are candidate positions in placement_positions.csv", inside, ""))


def _fail(res, e):
    res["status"], res["reason"] = "SKIPPED", str(e)
    res["outputs"] = []
    return res


# -------------------------------------------------------------------- plots --
def _load_pressure(ctx, res):
    p = ctx.src("pressure_distribution")
    df = load_csv(p, ["time_s", "node", "x_m", "pressure_Pa_gauge"])
    checks.check_finite(df, ["time_s", "node", "x_m", "pressure_Pa_gauge"], p.name)
    t = np.unique(df.time_s.to_numpy(float))
    x = np.unique(df.x_m.to_numpy(float))
    dt, dx = checks.check_regular(t, "time grid"), checks.check_regular(x, "position grid")
    if len(df) != len(t) * len(x):
        raise DataError(f"{p.name}: {len(df)} rows != {len(t)} x {len(x)} (incomplete grid)")
    P = df.sort_values(["time_s", "x_m"]).pressure_Pa_gauge.to_numpy(float).reshape(len(t), len(x))
    res["checks"].append((f"grid {len(x)} nodes (dx={dx:g} m) x {len(t)} time levels (dt={dt:g} s), finite", True, ""))
    return p, t, x, P


def plot1(ctx):
    res = _new("p1_pressure_position", "Pressure versus position", "output/pressure_distribution.csv")
    try:
        p, t, x, P = _load_pressure(ctx, res)
        snaps = ctx.cfg["plots"]["p1_pressure_position"]["snapshot_times_s"]
        idx = []
        for ts in snaps:
            k = int(np.argmin(np.abs(t - ts)))
            if abs(t[k] - ts) > ctx.tol["abs_time_s"]:
                raise DataError(f"snapshot time {ts} s not on the time grid")
            idx.append(k)
        arr = np.column_stack([x] + [P[k] / 1000.0 for k in idx])
        hdr = "x_m " + " ".join(f'"{t[k]:.2f} s"' for k in idx)
        dat = ctx.build / "p1_pressure_position.dat"
        _write_dat(dat, arr, hdr)
        raw = raw_columns(p, ["time_s", "x_m", "pressure_Pa_gauge"])
        cols = [raw["x_m"][np.abs(raw["time_s"] - t[idx[0]]) < 1e-9]]
        cols += [raw["pressure_Pa_gauge"][np.abs(raw["time_s"] - t[k]) < 1e-9] / 1000.0 for k in idx]
        _verify_dat(ctx, res, "P(x) snapshots", dat, np.column_stack(cols), True,
                    [ctx.tol["abs_position_m"]] + [ctx.tol["abs_kPa"]] * len(idx))
        res["notes"].append("Pa -> kPa: divide by 1000; snapshot times (s): " + ", ".join(f"{t[k]:g}" for k in idx))
        _render(ctx, res, "scripts/phase2/p1_pressure_position.gp", "p1_pressure_position",
                dict(dat=dat.as_posix(), nc=arr.shape[1]))
    except DataError as e:
        return _fail(res, e)
    return res


def plot2(ctx):
    res = _new("p2_pressure_time", "Pressure versus time (Phase 2 sensors)", "output/sensor_measurements.csv")
    try:
        p = ctx.src("sensor_measurements")
        df = load_csv(p, ["time_s", "sensor", "x_node_m", "pressure_Pa_gauge"])
        checks.check_finite(df, ["time_s", "x_node_m", "pressure_Pa_gauge"], p.name)
        names = sorted(df.sensor.unique())
        tref, xs, cols = None, [], []
        for s in names:
            d = df[df.sensor == s].sort_values("time_s")
            tt = d.time_s.to_numpy(float)
            if tref is None:
                tref = tt
                dt = checks.check_regular(tt, "sensor time grid")
            elif not np.allclose(tt, tref, rtol=0, atol=1e-12):
                raise DataError(f"sensor {s}: time grid differs from other sensors")
            if d.x_node_m.nunique() != 1:
                raise DataError(f"sensor {s}: position not constant")
            xs.append(float(d.x_node_m.iloc[0]))
            cols.append(d.pressure_Pa_gauge.to_numpy(float) / 1000.0)
        res["checks"].append((f"{len(names)} sensors x {len(tref)} samples, dt={dt:g} s, finite", True, ""))
        _sensor_pos_checks(ctx, res, xs, "phase2_config", "Phase 2")
        arr = np.column_stack([tref] + cols)
        hdr = "time_s " + " ".join(f'"{n} (x = {x:g} m)"' for n, x in zip(names, xs))
        dat = ctx.build / "p2_pressure_time.dat"
        _write_dat(dat, arr, hdr)
        ref = [raw_columns(p, ["time_s"], ("sensor", names[0]))["time_s"]]
        ref += [raw_columns(p, ["pressure_Pa_gauge"], ("sensor", n))["pressure_Pa_gauge"] / 1000.0 for n in names]
        _verify_dat(ctx, res, "sensor histories", dat, np.column_stack(ref), True,
                    [ctx.tol["abs_time_s"]] + [ctx.tol["abs_kPa"]] * len(names))
        w = ctx.window("p2_pressure_time")
        if not (w[0] < w[1] and w[0] >= tref[0] - 1e-12 and w[1] <= tref[-1] + 1e-12):
            raise DataError(f"time window {w} outside data range [{tref[0]}, {tref[-1]}]")
        _render(ctx, res, "scripts/phase2/p2_pressure_time.gp", "p2_pressure_time",
                dict(dat=dat.as_posix(), nc=arr.shape[1], tmin=w[0], tmax=w[1]))
    except DataError as e:
        return _fail(res, e)
    return res


def _stride_idx(n, s):
    idx = list(range(0, n, s))
    if idx[-1] != n - 1:
        idx.append(n - 1)
    return np.asarray(idx)


def plot3(ctx):
    res = _new("p3_pressure_surface", "3D pressure distribution P(x,t)", "output/pressure_distribution.csv")
    try:
        p, t, x, P = _load_pressure(ctx, res)
        raw = raw_columns(p, ["time_s", "x_m", "pressure_Pa_gauge"])
        nt, nx = len(t), len(x)
        rt = raw["time_s"].reshape(nt, nx)
        if not (np.allclose(rt, t[:, None], atol=1e-12) and np.allclose(raw["x_m"].reshape(nt, nx), x[None, :], atol=1e-12)):
            raise DataError("pressure_distribution.csv is not ordered time-major / node-minor")
        Praw = raw["pressure_Pa_gauge"].reshape(nt, nx) / 1000.0
        T, X = np.meshgrid(t, x, indexing="ij")
        absc = [ctx.tol["abs_position_m"], ctx.tol["abs_time_s"], ctx.tol["abs_kPa"]]
        sc = ctx.cfg["plots"]["p3_pressure_surface"]
        v = sc["view"]
        if "png" in ctx.formats:
            full = np.column_stack([X.ravel(), T.ravel(), (P / 1000.0).ravel()])
            dat = ctx.build / "p3_surface_full.dat"
            _write_dat(dat, full, None, blocks=nx)
            exp = np.column_stack([raw["x_m"], raw["time_s"], raw["pressure_Pa_gauge"] / 1000.0])
            _verify_dat(ctx, res, f"PNG full grid {nx}x{nt}", dat, exp, False, absc)
            res["checks"].append((f"PNG uses complete {nx} x {nt} grid (no downsampling)", full.shape[0] == nx * nt,
                                  f"{full.shape[0]} points"))
            _render(ctx, res, "scripts/phase2/p3_pressure_surface.gp", "p3_pressure_surface",
                    dict(dat=dat.as_posix(), v1=v[0], v2=v[1]), formats=["png"])
        if "pdf" in ctx.formats:
            sx, st = ctx.pdf_stride or (sc["pdf_stride_x"], sc["pdf_stride_t"])
            ix, it = _stride_idx(nx, sx), _stride_idx(nt, st)
            Xs, Ts = np.meshgrid(x[ix], t[it], indexing="ij")
            red = np.column_stack([np.repeat(x[ix][None, :], len(it), 0).ravel(),
                                   np.repeat(t[it][:, None], len(ix), 1).ravel(),
                                   (P[np.ix_(it, ix)] / 1000.0).ravel()])
            dat = ctx.build / "p3_surface_pdf.dat"
            _write_dat(dat, red, None, blocks=len(ix))
            exp = np.column_stack([raw["x_m"].reshape(nt, nx)[np.ix_(it, ix)].ravel(),
                                   raw["time_s"].reshape(nt, nx)[np.ix_(it, ix)].ravel(),
                                   Praw[np.ix_(it, ix)].ravel()])
            _verify_dat(ctx, res, f"PDF subset stride x={sx}, t={st} ({len(ix)}x{len(it)}) vs original CSV subset",
                        dat, exp, False, absc)
            res["notes"].append(f"PDF surface downsampled: stride_x={sx} (every {sx*(x[1]-x[0]):g} m), stride_t={st} "
                                f"(every {st*(t[1]-t[0]):g} s), last node/time level always included; "
                                f"{len(ix)}x{len(it)} of {nx}x{nt} points. PNG is the full grid.")
            _render(ctx, res, "scripts/phase2/p3_pressure_surface.gp", "p3_pressure_surface",
                    dict(dat=dat.as_posix(), v1=v[0], v2=v[1]), formats=["pdf"])
    except DataError as e:
        return _fail(res, e)
    return res


def plot4(ctx):
    res = _new("p4_flow_time", "Flow rate versus time", "output/leak_results.csv")
    try:
        p = ctx.src("leak_results")
        names = ["time_s", "Q_inflow_m3s", "Q_valve_m3s", "Q_leak_m3s"]
        df = load_csv(p, names)
        checks.check_finite(df, names, p.name)
        dt = checks.check_regular(df.time_s.to_numpy(float), "time grid")
        res["checks"].append((f"{len(df)} time levels, dt={dt:g} s, finite", True, ""))
        arr = np.column_stack([df.time_s.to_numpy(float)] + [df[c].to_numpy(float) * 1000.0 for c in names[1:]])
        dat = ctx.build / "p4_flow_time.dat"
        _write_dat(dat, arr, "# time_s Q_inflow_Ls Q_valve_Ls Q_leak_Ls")
        raw = raw_columns(p, names)
        exp = np.column_stack([raw["time_s"]] + [raw[c] * 1000.0 for c in names[1:]])
        _verify_dat(ctx, res, "flows (m3/s -> L/s, x1000)", dat, exp, False,
                    [ctx.tol["abs_time_s"]] + [ctx.tol["abs_Ls"]] * 3)
        w = ctx.window("p4_flow_time")
        if not (w[0] < w[1] and w[0] >= arr[0, 0] - 1e-12 and w[1] <= arr[-1, 0] + 1e-12):
            raise DataError(f"time window {w} outside data range")
        res["notes"].append("Reservoir/inlet = Q_inflow_m3s, valve = Q_valve_m3s, leak = Q_leak_m3s (leak_results.csv).")
        _render(ctx, res, "scripts/phase2/p4_flow_time.gp", "p4_flow_time",
                dict(dat=dat.as_posix(), tmin=w[0], tmax=w[1]))
    except DataError as e:
        return _fail(res, e)
    return res


def plot5(ctx):
    res = _new("p5_sensor_comparison", "Five-sensor pressure comparison (Phase 3 measured_Pa)",
               "output_sensors/sensor_diagnostics.csv")
    try:
        p = ctx.src("sensor_diagnostics")
        df = load_csv(p, ["time_s", "sensor", "x_m", "measured_Pa"])
        checks.check_finite(df, ["time_s", "x_m", "measured_Pa"], p.name)
        names = sorted(df.sensor.unique())
        tref, xs, cols = None, [], []
        for s in names:
            d = df[df.sensor == s].sort_values("time_s")
            tt = d.time_s.to_numpy(float)
            if tref is None:
                tref, dt = tt, checks.check_regular(tt, "sensor time grid")
            elif not np.allclose(tt, tref, rtol=0, atol=1e-12):
                raise DataError(f"sensor {s}: time grid differs")
            xs.append(float(d.x_m.iloc[0]))
            cols.append(d.measured_Pa.to_numpy(float) / 1000.0)
        res["checks"].append((f"{len(names)} sensors x {len(tref)} samples, dt={dt:g} s, finite", True, ""))
        _sensor_pos_checks(ctx, res, xs, "phase3_config", "Phase 3")
        arr = np.column_stack([tref] + cols)
        hdr = "time_s " + " ".join(f'"{n} (x = {x:g} m)"' for n, x in zip(names, xs))
        dat = ctx.build / "p5_sensor_comparison.dat"
        _write_dat(dat, arr, hdr)
        ref = [raw_columns(p, ["time_s"], ("sensor", names[0]))["time_s"]]
        ref += [raw_columns(p, ["measured_Pa"], ("sensor", n))["measured_Pa"] / 1000.0 for n in names]
        _verify_dat(ctx, res, "measured_Pa (Pa -> kPa)", dat, np.column_stack(ref), True,
                    [ctx.tol["abs_time_s"]] + [ctx.tol["abs_kPa"]] * len(names))
        w = ctx.window("p5_sensor_comparison")
        if not (w[0] < w[1] and w[0] >= tref[0] - 1e-12 and w[1] <= tref[-1] + 1e-12):
            raise DataError(f"time window {w} outside data range [{tref[0]}, {tref[-1]}]")
        res["notes"].append(f"Time window {w[0]:g}-{w[1]:g} s. Phase 3 scenario (not the Phase 2 scenario).")
        v = dict(dat=dat.as_posix(), nc=arr.shape[1], tmin=w[0], tmax=w[1])
        _render(ctx, res, "scripts/phase3/p5a_sensor_overlay.gp", "p5a_sensor_overlay", v)
        _render(ctx, res, "scripts/phase3/p5b_sensor_stacked.gp", "p5b_sensor_stacked", v)
    except DataError as e:
        return _fail(res, e)
    return res


PLOTS = {"p1": plot1, "p2": plot2, "p3": plot3, "p4": plot4, "p5": plot5}
