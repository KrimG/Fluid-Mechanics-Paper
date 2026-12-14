"""Numerical / integrity checks."""
import hashlib
from pathlib import Path

import numpy as np

from .loader import DataError


def close(plotted, source, rel, abs_):
    """Pass criterion |plotted-source| <= abs + rel*|source|. Returns (ok, max_rel_err, max_abs_err)."""
    plotted = np.asarray(plotted, float)
    source = np.asarray(source, float)
    if plotted.shape != source.shape:
        return False, np.inf, np.inf
    d = np.abs(plotted - source)
    ok = bool(np.all(d <= abs_ + rel * np.abs(source)))
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(np.abs(source) > 0, d / np.abs(source), 0.0)
    return ok, float(r.max() if r.size else 0), float(d.max() if d.size else 0)


def check_finite(df, cols, name):
    for c in cols:
        bad = int((~np.isfinite(df[c].to_numpy(dtype=float))).sum())
        if bad:
            raise DataError(f"{name}: column '{c}' has {bad} missing/non-finite values")


def check_regular(values, name, rel=1e-9):
    v = np.asarray(values, float)
    if v.size < 3:
        raise DataError(f"{name}: too few points")
    d = np.diff(v)
    if np.any(d <= 0):
        raise DataError(f"{name}: not strictly increasing")
    if np.max(np.abs(d - d.mean())) > rel * abs(d.mean()) * 1e3 + 1e-12:
        raise DataError(f"{name}: irregular spacing (min {d.min():.6g}, max {d.max():.6g})")
    return float(d.mean())


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_manifest(manifest):
    entries = {}
    for ln in Path(manifest).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        digest, rel = ln.split(None, 1)
        entries[rel.strip().lstrip("*").removeprefix("./")] = digest.lower()
    return entries


def verify_manifest(root, manifest_name="SHA256SUMS.txt"):
    """Verify every file listed in the manifest. The manifest itself is not hashed.
    Returns dict(entries, ok, mismatched, missing, digests)."""
    root = Path(root)
    man = root / manifest_name
    if not man.is_file():
        raise DataError(f"manifest missing: {man}")
    ent = parse_manifest(man)
    digests, mism, miss = {}, [], []
    for rel, exp in ent.items():
        p = root / rel
        if not p.is_file():
            miss.append(rel)
            continue
        d = sha256_file(p)
        digests[rel] = d
        if d != exp:
            mism.append(rel)
    return {"entries": len(ent), "ok": len(ent) - len(mism) - len(miss), "mismatched": mism,
            "missing": miss, "digests": digests, "self_listed": manifest_name in ent}
