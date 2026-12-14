"""D1 test suite (unittest). Run from visualization/phase5b:  python -B -m unittest discover -s tests -v
Read-only with respect to the project: damaged copies live in a temporary folder INSIDE phase5b/build and are removed afterwards."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
P5B = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P5B))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import make_manifest  # noqa: E402
from pipeflow_diagnostics import filtering as F, metrics as M, runner  # noqa: E402
from pipeflow_diagnostics.loader import DataError, array_hash, load_sensors, sha256_file  # noqa: E402

ROOT = P5B.parents[1]
CFG = json.loads((P5B / "config" / "d1_config.json").read_text())
CSV = ROOT / CFG["sources"]["diagnostics_csv"]
RUNCFG = ROOT / CFG["sources"]["sensor_run_config"]
BUILD = P5B / "build"


class TmpMixin(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="_tmp_test_", dir=BUILD))
        self.assertEqual(self.tmp.parent, BUILD)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def damaged(self, mutate):
        df = pd.read_csv(CSV)
        df = mutate(df)
        p = self.tmp / "damaged.csv"
        df.to_csv(p, index=False)
        return p


class TestLoading(TmpMixin):
    def test_clean_load(self):
        ds = load_sensors(CSV, RUNCFG)
        self.assertEqual(ds["sensors"], ["S1", "S2", "S3", "S4", "S5"])
        self.assertEqual(len(ds["t"]), 3201)
        self.assertAlmostEqual(ds["fs_Hz"], 200.0)
        self.assertFalse(ds["data"]["S1"]["measured_Pa"].flags.writeable)

    def test_missing_column(self):
        for col in ("measured_Pa", "time_s", "calibrated_Pa", "sensor"):
            with self.subTest(col=col):
                p = self.damaged(lambda d: d.drop(columns=[col]))
                with self.assertRaises(DataError):
                    load_sensors(p, RUNCFG)

    def test_nan_values(self):
        def m(d):
            d = d.copy(); d.loc[100, "measured_Pa"] = np.nan; return d
        with self.assertRaises(DataError):
            load_sensors(self.damaged(m), RUNCFG)

    def test_inf_values(self):
        def m(d):
            d = d.copy(); d.loc[5, "true_pressure_Pa"] = np.inf; return d
        with self.assertRaises(DataError):
            load_sensors(self.damaged(m), RUNCFG)

    def test_missing_rows_changes_time_grid(self):
        p = self.damaged(lambda d: d.drop(index=d.index[d["sensor"] == "S3"][10]))
        with self.assertRaises(DataError):
            load_sensors(p, RUNCFG)

    def test_sampling_mismatch(self):
        def m(d):
            d = d.copy(); d["time_s"] = d["time_s"] * 2.0; return d
        with self.assertRaises(DataError):
            load_sensors(self.damaged(m), RUNCFG)


class TestFilterBehaviour(unittest.TestCase):
    sos = F.design(4, 20.0, 200.0)

    def test_input_not_modified(self):
        x = np.random.default_rng(1).normal(0, 1, 500); h = array_hash(x)
        F.apply_filter(self.sos, x); F.apply_filter(self.sos, x, "causal")
        self.assertEqual(h, array_hash(x))

    def test_attenuation_points(self):
        _, h = F.response(self.sos, 200.0, 4)
        from scipy.signal import sosfreqz
        _, hh = sosfreqz(self.sos, worN=np.array([20.0]), fs=200.0)
        self.assertAlmostEqual(20 * np.log10(abs(hh[0])), -3.0103, places=3)
        self.assertAlmostEqual(20 * np.log10(abs(hh[0]) ** 2), -6.0206, places=3)

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            F.apply_filter(self.sos, np.zeros(10), "bogus")


class TestReproducibility(unittest.TestCase):
    def test_two_runs_identical(self):
        ds = load_sensors(CSV, RUNCFG); sos = F.design(4, 20.0, 200.0); t, dt = ds["t"], ds["dt_s"]
        outs = []
        for _ in range(2):
            rec = ds["data"]["S2"]
            f = F.apply_filter(sos, rec["measured_Pa"]); fc = F.apply_filter(sos, rec["calibrated_Pa"])
            outs.append((array_hash(f), M.sensor_metrics(t, dt, rec, f, fc, CFG, 200.0)))
        self.assertEqual(outs[0][0], outs[1][0])
        self.assertEqual(outs[0][1], outs[1][1])

    def test_matches_stored_results(self):
        stored = json.loads((P5B / "output/reports/d1_results.json").read_text())["sensor_rows"]
        ds = load_sensors(CSV, RUNCFG); sos = F.design(4, 20.0, 200.0)
        for row in stored:
            rec = ds["data"][row["sensor"]]
            f = F.apply_filter(sos, rec["measured_Pa"]); fc = F.apply_filter(sos, rec["calibrated_Pa"])
            new = M.sensor_metrics(ds["t"], ds["dt_s"], rec, f, fc, CFG, 200.0)
            for k, v in new.items():
                if isinstance(v, float):
                    self.assertAlmostEqual(v, row[k], places=9, msg=f"{row['sensor']}:{k}")


class TestIntegrity(TmpMixin):
    def test_original_manifest_78(self):
        n, bad = runner.manifest_check(ROOT / "SHA256SUMS.txt")
        self.assertEqual((n, bad), (78, []))

    def test_phase5b_manifest_consistent(self):
        n, missing, bad, unlisted = make_manifest.verify()
        self.assertGreater(n, 0)
        self.assertEqual((missing, bad, unlisted), ([], [], []))

    def test_manifest_has_no_pycache(self):
        txt = (P5B / make_manifest.NAME).read_text()
        self.assertNotIn("__pycache__", txt); self.assertNotIn(".pyc", txt)

    def test_damaged_copy_detected(self):
        """Copy a few manifest-listed files into build/, flip one byte, expect mismatch; also delete one, expect missing."""
        src = P5B / make_manifest.NAME
        sub = self.tmp / "copy"; sub.mkdir()
        listed = [ln.split(None, 1) for ln in src.read_text().splitlines()][:6]
        for _, f in listed:
            dst = sub / f.strip(); dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(P5B / f.strip(), dst)
        shutil.copy2(src, sub / make_manifest.NAME)
        # restrict manifest copy to the copied files
        (sub / make_manifest.NAME).write_text("\n".join(f"{h}  {f.strip()}" for h, f in listed) + "\n")
        n, m, b, _ = make_manifest.verify(sub)
        self.assertEqual((n, m, b), (6, [], []))
        victim = sub / listed[1][1].strip(); data = bytearray(victim.read_bytes()); data[0] ^= 0xFF; victim.write_bytes(bytes(data))
        (sub / listed[2][1].strip()).unlink()
        n, m, b, _ = make_manifest.verify(sub)
        self.assertEqual(len(b), 1); self.assertEqual(len(m), 1)

    def test_damaged_csv_hash_differs(self):
        p = self.tmp / "copy.csv"; shutil.copy2(CSV, p)
        h0 = sha256_file(p); data = bytearray(p.read_bytes()); data[len(data) // 2] ^= 0x01; p.write_bytes(bytes(data))
        self.assertNotEqual(h0, sha256_file(p))
        self.assertEqual(h0, sha256_file(CSV))     # original untouched

    def test_no_pycache_in_phase5b_tree_listing(self):
        self.assertTrue(all("__pycache__" not in p.parts for p in make_manifest.files()))


class TestCleanup(unittest.TestCase):
    def test_no_leftover_tmp_dirs(self):
        self.assertEqual(sorted(p.name for p in BUILD.glob("_tmp_test_*")), [])


if __name__ == "__main__":
    unittest.main()
