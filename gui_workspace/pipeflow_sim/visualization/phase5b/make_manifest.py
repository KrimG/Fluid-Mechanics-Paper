#!/usr/bin/env python3
"""Write / verify the two Phase 5B manifests. Excludes __pycache__, *.pyc, _tmp* and the manifests themselves.

  SHA256SUMS_phase5b_source.txt   code, config, scripts, tests, documentation (changes only with a release)
  SHA256SUMS_phase5b_outputs.txt  output/** and generated build/* files (rewritten after every diagnostics run)

Usage: python make_manifest.py write | write-outputs | verify
"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "SHA256SUMS_phase5b_source.txt"
OUTPUTS = "SHA256SUMS_phase5b_outputs.txt"
NAME = SOURCE                                  # name used by the D1 tests
LEGACY = "SHA256SUMS_phase5b.txt"              # single manifest of releases up to 0.2.0-d2; ignored


def is_output(p):
    rel = p.relative_to(HERE).parts
    return rel[0] == "output" or (rel[0] == "build" and p.name != ".gitkeep")


def files(kind=None):
    """All tracked files; kind = None (all), "source" or "outputs"."""
    fs = sorted(p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts
                and p.suffix != ".pyc" and p.name not in (SOURCE, OUTPUTS, LEGACY) and not p.name.startswith("_tmp"))
    return fs if kind is None else [p for p in fs if is_output(p) == (kind == "outputs")]


def sha(p):
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def _rel(p):
    return f"./{p.relative_to(HERE).as_posix()}"


def _write(kind, name):
    lines = [f"{sha(p)}  {_rel(p)}" for p in files(kind)]
    (HERE / name).write_bytes(("\n".join(lines) + "\n").encode())
    return len(lines)


def write_outputs():
    return _write("outputs", OUTPUTS)


def write():
    return _write("source", SOURCE) + write_outputs()


def verify_one(name, kind, root=HERE):
    """Return (n_listed, missing, mismatched, unlisted) for one manifest."""
    root = Path(root)
    if not (root / name).is_file():
        return 0, [name], [], []
    listed, missing, bad = {}, [], []
    for ln in (root / name).read_text().splitlines():
        if ln.strip():
            h, f = ln.split(None, 1)
            listed[f.strip()] = h
    for f, h in listed.items():
        p = root / f
        if not p.is_file():
            missing.append(f)
        elif sha(p) != h:
            bad.append(f)
    unlisted = [_rel(p) for p in files(kind) if _rel(p) not in listed] if root == HERE else []
    return len(listed), missing, bad, unlisted


def verify(root=HERE):
    """Both manifests combined. For a partial copy (tests) only the manifests present are checked."""
    n, m, b, u = 0, [], [], []
    for name, kind in ((SOURCE, "source"), (OUTPUTS, "outputs")):
        if Path(root) != HERE and not (Path(root) / name).is_file():
            continue
        r = verify_one(name, kind, root)
        n += r[0]
        m += r[1]
        b += r[2]
        u += r[3]
    return n, m, b, u


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        print("written", write())
    elif sys.argv[1:] == ["write-outputs"]:
        print("written", write_outputs())
    elif sys.argv[1:] == ["verify"]:
        failed = False
        for name, kind in ((SOURCE, "source"), (OUTPUTS, "outputs")):
            n, m, b, u = verify_one(name, kind)
            print(f"{kind}: listed={n} missing={len(m)} mismatched={len(b)} unlisted={len(u)}")
            failed |= bool(m or b or u)
        sys.exit(1 if failed else 0)
    else:
        sys.exit(__doc__)
