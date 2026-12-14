"""D2 test suite (unittest). Run from visualization/phase5b:  python -B -m unittest discover -s tests -v"""
import inspect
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
from pipeflow_diagnostics import detection as D, filtering as F, runner_d2  # noqa: E402
from pipeflow_diagnostics.loader import DataError, load_sensors  # noqa: E402

ROOT = P5B.parents[1]
C2 = json.loads((P5B / "config/d2_config.json").read_text())
C1 = json.loads((P5B / "config/d1_config.json").read_text())
CSV, RUNCFG = ROOT / C1["sources"]["diagnostics_csv"], ROOT / C1["sources"]["sensor_run_config"]
BUILD = P5B / "build"
T = np.arange(3201) * 0.005


def ramp(t0, slope, sign=1.0, base=0.0):
    x = np.full_like(T, base)
    m = T > t0
    x[m] = base + sign * slope * (T[m] - t0)
    return x


class TestDetectorSynthetic(unittest.TestCase):
    def test_onset_exact_on_noise_free_ramp(self):
        t0, slope, thr = 1.0123, 2e5, 2000.0
        ev = D.detect_events(T, ramp(t0, slope), thr)
        self.assertEqual(len(ev), 1)
        self.assertAlmostEqual(ev[0]["onset_s"], t0 + thr / slope, places=9)
        self.assertEqual(ev[0]["sign"], "+")

    def test_negative_transient_sign_and_amplitude(self):
        x = ramp(2.0, 1e5, sign=-1.0); x[x < -50e3] = -50e3
        ev = D.detect_events(T, x, 2000.0)
        self.assertEqual(ev[0]["sign"], "-"); self.assertAlmostEqual(ev[0]["peak_amp_Pa"], -50e3)
        self.assertLess(ev[0]["win_amp_Pa"], 0)

    def test_positive_and_negative_both_found_sorted(self):
        x = np.zeros_like(T); x[(T > 1) & (T < 1.5)] = 20e3; x[(T > 3) & (T < 3.5)] = -20e3
        ev = D.detect_events(T, x, 5000.0)
        self.assertEqual([e["sign"] for e in ev], ["+", "-"]); self.assertLess(ev[0]["onset_s"], ev[1]["onset_s"])

    def test_persistence_rejects_short_spike(self):
        x = np.zeros_like(T); x[400] = 1e5; x[800:803] = 1e5
        ev = D.detect_events(T, x, 5000.0, min_samples=3)
        self.assertEqual(len(ev), 1); self.assertAlmostEqual(ev[0]["first_sample_s"], T[800])

    def test_merge_gap(self):
        x = np.zeros_like(T); x[400:410] = 1e5; x[416:426] = 1e5       # gap 0.03 s -> merge
        self.assertEqual(len(D.detect_events(T, x, 5000.0, merge_gap_s=0.05)), 1)
        x[416:426] = 0; x[500:510] = 1e5                               # gap ~0.4 s -> separate
        self.assertEqual(len(D.detect_events(T, x, 5000.0, merge_gap_s=0.05)), 2)

    def test_search_start_excludes_baseline(self):
        x = np.zeros_like(T); x[10:30] = 1e5
        self.assertEqual(len(D.detect_events(T, x, 5000.0, search_from_s=0.5)), 0)

    def test_constant_offset_invariance_after_baseline_subtraction(self):
        rng = np.random.default_rng(C2["synthetic_validation_seed"])
        x = ramp(1.5, 3e5) + rng.normal(0, 1000, T.size)
        outs = []
        for off in (0.0, 400e3, -6e3):
            y = x + off; b = D.baseline_stats(T, y, 0, 0.5)
            outs.append(D.detect_events(T, y - b["mean"], 5 * b["sigma"]))
        for o in outs[1:]:
            self.assertEqual(len(o), len(outs[0]))
            self.assertAlmostEqual(o[0]["onset_s"], outs[0][0]["onset_s"], places=9)

    def test_noisy_ramp_onset_within_tolerance(self):
        rng = np.random.default_rng(C2["synthetic_validation_seed"] + 1)
        errs = []
        for _ in range(40):
            t0 = 1.0 + rng.uniform(0, 0.005); x = ramp(t0, 6e5) + rng.normal(0, 1000, T.size)
            b = D.baseline_stats(T, x, 0, 0.5); ev = D.detect_events(T, x - b["mean"], 5 * b["sigma"])
            errs.append(ev[0]["onset_s"] - (t0 + 5 * b["sigma"] / 6e5))
        self.assertLess(np.sqrt(np.mean(np.square(errs))), 0.004)      # noise 1 kPa / 600 kPa/s = 1.7 ms
        self.assertLess(abs(np.mean(errs)), 0.002)

    def test_no_false_alarms_on_pure_noise(self):
        rng = np.random.default_rng(C2["synthetic_validation_seed"] + 2)
        tt = np.arange(100_000) * 0.005; n = 0
        for _ in range(5):
            x = rng.normal(0, 1000, tt.size); b = D.baseline_stats(tt, x, 0, 0.5)
            n += len(D.detect_events(tt, x - b["mean"], 5 * b["sigma"]))
        self.assertEqual(n, 0)

    def test_matching(self):
        a = [{"sign": "+", "onset_s": 1.0}, {"sign": "-", "onset_s": 2.0}, {"sign": "+", "onset_s": 5.0}]
        b = [{"sign": "+", "onset_s": 1.01}, {"sign": "+", "onset_s": 2.0}, {"sign": "+", "onset_s": 7.0}]
        p, ua, ub = D.match_events(a, b, 0.1)
        self.assertEqual((p, ua, ub), ([(0, 0)], [1, 2], [1, 2]))

    def test_predicted_arrival_formula(self):
        p = C2["prediction"]
        self.assertAlmostEqual(D.predicted_arrival(100, p), 1.9); self.assertAlmostEqual(D.predicted_arrival(900, p), 1.1)

    def test_no_truth_arguments_in_detector_api(self):
        for fn in (D.detect_events, D.baseline_stats, runner_d2.analyse_measured):
            names = " ".join(inspect.signature(fn).parameters)
            for bad in ("true", "truth", "cal", "reference"):
                self.assertNotIn(bad, names)


class TestBaselineGuard(unittest.TestCase):
    fm = (F.design(4, 20.0, 200.0), "zero_phase", "odd")

    def analyse(self, x, t=T, cfg=C2):
        return runner_d2.analyse_measured(t, x, self.fm, C1, cfg)

    def test_zero_sigma_rejected(self):
        for level in (0.0, 4e5):
            with self.subTest(level=level):
                x = np.full_like(T, level); x[T > 1] += 1e5
                b = D.baseline_stats(T, x, 0.0, 0.5)
                with self.assertRaisesRegex(D.BaselineError, "zero"):
                    D.require_usable_baseline(b, abs(level))

    def test_constant_signal_rejected_by_pipeline(self):
        with self.assertRaisesRegex(D.BaselineError, "zero"):
            self.analyse(np.full_like(T, 4e5))

    def test_near_zero_sigma_rejected(self):
        rng = np.random.default_rng(C2["synthetic_validation_seed"] + 3)
        x = 4e5 + rng.normal(0, 1e-8, T.size); x[T > 1] += 1e5
        with self.assertRaisesRegex(D.BaselineError, "zero"):
            D.require_usable_baseline(D.baseline_stats(T, x, 0.0, 0.5), 4e5)

    def test_non_finite_sigma_rejected(self):
        with self.assertRaises(D.BaselineError):
            D.require_usable_baseline({"n": 101, "sigma": float("nan")}, 1.0)

    def test_insufficient_samples_rejected(self):
        rng = np.random.default_rng(C2["synthetic_validation_seed"] + 4)
        x = rng.normal(0, 1000, T.size)
        for hi in (-1.0, 0.0):                         # 0 and 1 sample
            with self.subTest(hi=hi), self.assertRaises(D.BaselineError):
                D.baseline_stats(T, x, 0.0, hi)
        short = dict(C2, baseline_window_s=[0.0, 0.14])  # 29 samples
        with self.assertRaisesRegex(D.BaselineError, "insufficient"):
            self.analyse(x, cfg=short)

    def test_minimum_sample_count_accepted(self):
        x = np.random.default_rng(C2["synthetic_validation_seed"] + 5).normal(0, 1000, T.size)
        b = D.baseline_stats(T, x, 0.0, 0.145)          # exactly 30 samples
        self.assertEqual(b["n"], D.MIN_BASELINE_SAMPLES)
        self.assertIs(D.require_usable_baseline(b, float(np.max(np.abs(x)))), b)

    def test_non_positive_threshold_rejected(self):
        for thr in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(thr=thr), self.assertRaises(D.BaselineError):
                D.detect_events(T, np.zeros_like(T), thr)


class TestRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load_sensors(CSV, RUNCFG)
        sos = F.design(4, 20.0, 200.0); cls.fm = (sos, "zero_phase", "odd")

    def analyse(self, s):
        r = self.ds["data"][s]
        return r, runner_d2.analyse_measured(self.ds["t"], r["measured_Pa"], self.fm, C1, C2)

    def test_first_arrival_close_to_prediction_and_positive(self):
        for s in self.ds["sensors"]:
            r, a = self.analyse(s); tp = D.predicted_arrival(r["x_m"], C2["prediction"])
            m, early = D.first_arrival(a["filt"]["events"], tp, 0.05)
            self.assertEqual(early, []); self.assertEqual(m["sign"], "+")
            self.assertTrue(-0.005 <= m["onset_s"] - tp <= 0.015, f"{s}: {m['onset_s'] - tp}")

    def test_reproducible(self):
        _, a1 = self.analyse("S3"); _, a2 = self.analyse("S3")
        self.assertEqual(a1["filt"]["events"], a2["filt"]["events"]); self.assertEqual(a1["raw"]["thr_Pa"], a2["raw"]["thr_Pa"])

    def test_matches_stored_results(self):
        rows = {r["sensor"]: r for r in json.loads((P5B / "output/reports/d2_results.json").read_text())["rows"]}
        for s in self.ds["sensors"]:
            r, a = self.analyse(s); tp = D.predicted_arrival(r["x_m"], C2["prediction"])
            m, _ = D.first_arrival(a["filt"]["events"], tp, 0.05)
            self.assertAlmostEqual(m["onset_s"], rows[s]["first_onset_filt_s"], places=9)
            self.assertAlmostEqual(a["filt"]["thr_Pa"], rows[s]["thr_filt_Pa"], places=6)

    def test_labels_are_transients_not_leaks(self):
        df = pd.read_csv(P5B / "output/reports/d2_events.csv")
        self.assertEqual(set(df["label"]), {"pressure_transient"})

    def test_nan_in_measured_rejected_before_detection(self):
        tmp = Path(tempfile.mkdtemp(prefix="_tmp_test_d2_", dir=BUILD))
        try:
            df = pd.read_csv(CSV); df.loc[50, "measured_Pa"] = np.nan; df.to_csv(tmp / "d.csv", index=False)
            with self.assertRaises(DataError):
                load_sensors(tmp / "d.csv", RUNCFG)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestOutputsIntegrity(unittest.TestCase):
    def test_manifest_consistent(self):
        n, m, b, u = make_manifest.verify()
        self.assertEqual((m, b, u), ([], [], []))

    def test_manifests_split_without_overlap(self):
        src = {p for p in make_manifest.files("source")}
        out = {p for p in make_manifest.files("outputs")}
        self.assertTrue(src and out)
        self.assertEqual(src & out, set())
        self.assertEqual(src | out, set(make_manifest.files()))
        listed = (P5B / make_manifest.SOURCE).read_text()
        self.assertNotIn("./output/", listed); self.assertNotIn("_vars.gp", listed)

    def test_stored_outputs_have_no_wall_clock_time(self):
        self.assertNotIn("runtime_s", (P5B / "output/reports/d2_results.json").read_text())
        self.assertNotIn("Runtime", (P5B / "output/reports/d2_report.md").read_text())

    def test_no_leftover_tmp(self):
        self.assertEqual(sorted(p.name for p in BUILD.glob("_tmp*")), [])


if __name__ == "__main__":
    unittest.main()
