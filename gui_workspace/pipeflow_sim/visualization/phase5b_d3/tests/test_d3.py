"""D3 tests.  From visualization/phase5b_d3:  python -B -m unittest discover -s tests -v
Synthetic* = generated signals with known delays. ActualData* = the existing Phase 3 dataset. Integrity* = files."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
D3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D3))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import make_manifest_d3  # noqa: E402
from pipeflow_d3 import correlation as C, quality as Q, runner_d3 as R  # noqa: E402

CFG = json.loads((D3 / "config/d3_config.json").read_text())
C1 = json.loads((D3 / CFG["sources"]["d1_config"]).read_text())
SPEC = {"p_min_Pa": 0.0, "p_max_Pa": 1e6, "bits": 16, "fs_Hz": 200.0}
T = np.arange(3201) * 0.005
SEED = CFG["synthetic_seed"]


def ramp(t_on, dur=0.5, amp=300e3):
    return amp * np.clip((T - t_on) / dur, 0.0, 1.0)


def noisy(x, seed, sd=300.0, base=400e3):
    return base + x + np.random.default_rng(SEED + seed).normal(0, sd, T.size)


def prep(raw, flags=None):
    f = np.zeros(T.size, bool) if flags is None else flags
    return R.prepare_sensor(T, raw, f, np.zeros(T.size, bool), SPEC, CFG, C1)


def pair(a, b, xa=700.0, xb=900.0):
    return R.correlate_pair(T, "A", prep(a), xa, "B", prep(b), xb, CFG)[0]


class SyntheticLag(unittest.TestCase):
    def check(self, lag, sd=300.0, tol=0.005):
        r = pair(noisy(ramp(2.0), 1, sd), noisy(ramp(2.0 + lag), 2, sd))
        self.assertEqual(r["validity"], "valid", r["explanation"])
        self.assertAlmostEqual(r["lag_s"], lag, delta=tol)
        return r

    def test_known_lag_recovered(self):
        r = self.check(0.2)
        self.assertAlmostEqual(r["speed_mps"], 1000.0, delta=30)

    def test_sub_sample_lag(self):
        self.check(0.1975, tol=0.003)

    def test_positive_lag_means_b_later(self):
        r = self.check(0.4)
        self.assertGreater(r["lag_s"], 0)
        self.assertEqual(r["reference"], "A")

    def test_negative_lag_means_b_earlier(self):
        r = self.check(-0.4)
        self.assertLess(r["lag_s"], 0)
        self.assertEqual(r["reference"], "B")

    def test_swapping_pair_flips_sign(self):
        a, b = noisy(ramp(2.0), 1), noisy(ramp(2.3), 2)
        self.assertAlmostEqual(pair(a, b)["lag_s"], -pair(b, a)["lag_s"], places=12)

    def test_noisy_signals(self):
        self.check(0.2, sd=3000.0, tol=0.02)

    def test_weak_correlation_not_accepted(self):
        burst = np.where(T > 2.2, 60e3 * np.sin(2 * np.pi * 7.0 * (T - 2.2)), 0.0)
        r = pair(noisy(ramp(2.0), 1), noisy(burst, 2))
        self.assertEqual(r["validity"], "inconclusive")
        self.assertIn("weak", r["explanation"])
        self.assertTrue(np.isnan(r["lag_s"]) and np.isnan(r["speed_mps"]))

    def test_ambiguous_peaks(self):
        a = noisy(ramp(1.5, 0.1), 1)
        b = noisy(ramp(1.55, 0.1, 150e3) + ramp(2.48, 0.1, 150e3), 2)
        r = pair(a, b)
        self.assertEqual(r["validity"], "inconclusive", r)
        self.assertIn("ambiguous", r["explanation"])

    def test_five_sensor_consistency(self):
        xs = {f"P{i}": x for i, x in enumerate((300.0, 450.0, 600.0, 750.0, 900.0), 1)}
        data = {s: {"x_m": x, "raw": noisy(ramp(1.0 + (1000 - x) / 1000), i), "out_of_range": np.zeros(T.size, bool),
                    "overload": np.zeros(T.size, bool)} for i, (s, x) in enumerate(xs.items())}
        _, rows, _ = R.analyse(T, data, SPEC, CFG, C1)
        self.assertEqual(len(rows), 10)
        for r in rows:
            self.assertEqual(r["validity"], "valid", r["explanation"])
            self.assertAlmostEqual(r["lag_s"], -r["separation_m"] / 1000.0, delta=0.005)
        tri = R.closure(rows, 0.005, CFG["closure_tolerance_samples"])
        self.assertEqual(len(tri), 10)
        self.assertTrue(all(x["consistent"] for x in tri))


class SyntheticRejection(unittest.TestCase):
    good = staticmethod(lambda: noisy(ramp(2.0), 1))

    def rejected(self, b, text, **kw):
        r = pair(self.good(), b, **kw)
        self.assertEqual(r["validity"], "rejected", r)
        self.assertIn(text, (r["explanation"] + r["quality_b"]))
        self.assertTrue(np.isnan(r["lag_s"]))

    def test_constant_signal(self):
        self.rejected(np.full_like(T, 4e5), "constant")

    def test_flat_baseline_without_transient(self):
        self.rejected(noisy(np.zeros_like(T), 3), "no transient")

    def test_flat_bottom_waveform(self):
        b = noisy(ramp(2.2) - ramp(3.0), 2)
        b[360:400] = b[:].min() - 100.0                    # stuck samples before the onset window end
        b[440:460] = b[440]                                # stuck samples inside the window
        p = prep(b)
        self.assertGreaterEqual(p["counts"]["n_flat_bottom_runs"], 1)
        self.rejected(b, "invalid sample")

    def test_clipped_at_range_limit(self):
        b = np.minimum(noisy(ramp(2.2, amp=900e3), 2), SPEC["p_max_Pa"])
        self.assertGreater(prep(b)["counts"]["n_at_range_limit"], 100)
        self.rejected(b, "invalid sample")

    def test_instrument_flags_respected(self):
        flags = np.zeros(T.size, bool); flags[450:455] = True
        r = R.correlate_pair(T, "A", prep(self.good()), 700.0, "B", prep(noisy(ramp(2.2), 2), flags), 900.0, CFG)[0]
        self.assertEqual(r["validity"], "rejected")
        self.assertIn("invalid sample", r["quality_b"])

    def test_isolated_spike_rejected_but_sharp_front_is_not(self):
        sharp = noisy(ramp(2.2, 0.05), 2)
        self.assertEqual(prep(sharp)["counts"]["n_spike_samples"], 0)
        b = noisy(ramp(2.2), 2); b[450] += 50e3
        self.assertEqual(prep(b)["counts"]["n_spike_samples"], 1)
        self.rejected(b, "invalid sample")

    def test_insufficient_variation(self):
        self.assertIn("insufficient signal variation", Q.segment_problems(np.linspace(0, 1, 50), np.ones(50, bool), 1.0, 5.0))

    def test_insufficient_reflection_free_time(self):
        self.rejected(noisy(ramp(2.2), 2), "too short", xa=50.0)

    def test_window_outside_record(self):
        r = pair(noisy(ramp(15.7, 0.1), 1), noisy(ramp(15.8, 0.1), 2))
        self.assertEqual(r["validity"], "rejected")
        self.assertIn("insufficient time window", r["explanation"])

    def test_overlapping_reflection_is_inconclusive(self):
        r = pair(noisy(ramp(2.0), 1), noisy(ramp(2.2), 2), xa=100.0)
        self.assertEqual((r["reflection_status"], r["validity"]), ("contaminated", "inconclusive"))

    def test_invalid_input_arrays(self):
        bad_t = T.copy(); bad_t[5] += 0.001
        nan = self.good(); nan[3] = np.nan
        for t, x in ((T, nan), (T, self.good()[:-1]), (bad_t, self.good()), (T.reshape(-1, 1), self.good()),
                     (T[:2], self.good()[:2])):
            with self.assertRaises(C.SignalError):
                C.check_arrays(t, x)


class ActualDataPhase3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.csv = R.ROOT / C1["sources"]["diagnostics_csv"]
        cls.runcfg = R.ROOT / C1["sources"]["sensor_run_config"]
        cls.t, cls.data, cls.spec = R.load_measured(cls.csv, cls.runcfg)
        cls.rows = R.analyse(cls.t, cls.data, cls.spec, CFG, C1)[1]

    def test_ten_pairs_each_with_status_and_reason(self):
        self.assertEqual(len(self.rows), 10)
        for r in self.rows:
            self.assertIn(r["validity"], ("valid", "inconclusive", "rejected"))
            self.assertTrue(r["explanation"])
            if r["validity"] != "valid":
                self.assertTrue(np.isnan(r["lag_s"]) and np.isnan(r["speed_mps"]))

    def test_reproducible(self):
        again = R.analyse(self.t, self.data, self.spec, CFG, C1)[1]
        self.assertEqual(repr(self.rows), repr(again))

    def test_matches_stored_results(self):
        stored = json.loads((D3 / "output/reports/d3_results.json").read_text())["pairs"]
        for r, s in zip(self.rows, stored):
            self.assertEqual((r["pair"], r["validity"]), (s["pair"], s["validity"]))
            if s["candidate_lag_s"] is not None:
                self.assertAlmostEqual(r["candidate_lag_s"], s["candidate_lag_s"], places=8)

    def test_truth_columns_do_not_affect_results(self):
        df = pd.read_csv(self.csv)
        for c in ("true_pressure_Pa", "dynamic_output_Pa", "calibrated_Pa", "noise_Pa"):
            df[c] = 0.0
        with tempfile.TemporaryDirectory() as tmp:
            df.to_csv(Path(tmp) / "z.csv", index=False)
            t, data, spec = R.load_measured(Path(tmp) / "z.csv", self.runcfg)
        self.assertEqual(repr(self.rows), repr(R.analyse(t, data, spec, CFG, C1)[1]))

    def test_no_leak_or_truth_inputs_in_code_or_config(self):
        text = "".join((D3 / f).read_text() for f in ("pipeflow_d3/correlation.py", "pipeflow_d3/quality.py",
                                                     "pipeflow_d3/runner_d3.py", "config/d3_config.json"))
        for word in ("x_leak", "d_leak", "true_pressure", "calibrated_Pa", "truth_table"):
            self.assertNotIn(word, text)


class IntegrityFiles(unittest.TestCase):
    def test_original_manifest_78(self):
        lines = (R.ROOT / "SHA256SUMS.txt").read_text().split("\n")
        items = [ln.split(None, 1) for ln in lines if ln.strip()]
        self.assertEqual(len(items), 78)
        self.assertEqual([f for h, f in items if R.sha256_file(R.ROOT / f.strip().lstrip("*")) != h], [])

    def test_d3_manifests(self):
        n, missing, bad, unlisted = make_manifest_d3.verify()
        self.assertGreater(n, 0)
        self.assertEqual((missing, bad, unlisted), ([], [], []))


if __name__ == "__main__":
    unittest.main()
