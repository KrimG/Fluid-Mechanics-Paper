"""CSV loading. Inputs are opened read-only; nothing is ever written next to them."""
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd


class DataError(Exception):
    """Raised when a source dataset is missing or invalid. The plot is skipped."""


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise DataError(f"cannot read JSON {path}: {e}")


def load_csv(path, required):
    p = Path(path)
    if not p.is_file():
        raise DataError(f"missing file: {p}")
    try:
        df = pd.read_csv(p)
    except Exception as e:  # noqa: BLE001
        raise DataError(f"cannot parse {p}: {e}")
    miss = [c for c in required if c not in df.columns]
    if miss:
        raise DataError(f"{p.name}: missing columns {miss}; found {list(df.columns)}")
    if len(df) == 0:
        raise DataError(f"{p.name}: no rows")
    return df


def raw_columns(path, cols, where=None):
    """Independent reader (csv module, no pandas) used as the reference for validation.
    where: optional (column, string_value) row filter. Returns dict col -> float ndarray."""
    out = {c: [] for c in cols}
    with open(path, "r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if where is not None and row[where[0]] != where[1]:
                continue
            for c in cols:
                out[c].append(float(row[c]))
    return {c: np.asarray(v, dtype=float) for c, v in out.items()}
