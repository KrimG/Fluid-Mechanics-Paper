"""Read-only loading of Phase 3 sensor data. Raw arrays are returned write-protected."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED = ["time_s", "sensor", "x_m", "true_pressure_Pa", "calibrated_Pa", "noise_Pa",
            "measured_Pa", "out_of_range", "overload"]


class DataError(RuntimeError):
    pass


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def array_hash(a):
    return hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_sensors(csv_path, run_config_path):
    df = pd.read_csv(csv_path)
    miss = [c for c in REQUIRED if c not in df.columns]
    if miss:
        raise DataError(f"missing columns: {miss}")
    spec = load_json(run_config_path)["spec"]
    fs_cfg = float(spec["fs_Hz"])
    sensors = list(dict.fromkeys(df["sensor"]))
    out = {"sensors": sensors, "fs_Hz": fs_cfg, "data": {}}
    t_ref = None
    for s in sensors:
        d = df[df["sensor"] == s].sort_values("time_s")
        t = d["time_s"].to_numpy(float)
        if t_ref is None:
            t_ref = t
        if len(t) != len(t_ref) or not np.allclose(t, t_ref, rtol=0, atol=1e-12):
            raise DataError(f"time grid of {s} differs")
        rec = {"x_m": float(d["x_m"].iloc[0])}
        for c in ["true_pressure_Pa", "calibrated_Pa", "noise_Pa", "measured_Pa"]:
            a = d[c].to_numpy(float)
            if not np.all(np.isfinite(a)):
                raise DataError(f"non-finite values in {s}:{c}")
            a.setflags(write=False)
            rec[c] = a
        rec["n_out_of_range"] = int(d["out_of_range"].astype(str).str.lower().eq("true").sum())
        rec["n_overload"] = int(d["overload"].astype(str).str.lower().eq("true").sum())
        out["data"][s] = rec
    t_ref.setflags(write=False)
    dt = np.diff(t_ref)
    out["t"] = t_ref
    out["dt_s"] = float(dt.mean())
    out["dt_uniform_maxdev_s"] = float(np.abs(dt - dt.mean()).max())
    if abs(1.0 / out["dt_s"] - fs_cfg) > 1e-6:
        raise DataError("sampling rate in CSV disagrees with run_config fs_Hz")
    return out
