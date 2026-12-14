"""D4 tests.  From visualization/phase5b_d4:  python -B -m unittest discover -s tests -v
Synthetic* = generated curves/rows with known answers. Actual* = the existing Phase 3 data through D3. Integrity* = files."""
import copy
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
D4 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D4))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import make_manifest_d4  # noqa: E402
from pipeflow_d4 import (delay_metrics as M, delay_validation as V, runner_d4 as R,  # noqa: E402
                         time_delay_estimation as T, wave_speed_estimation as W)

CFG = json.loads((D4 / "config/d4_config.json").read_text())
TOL = CFG["tolerances"]
DT = 0.005
TMP = ACTUAL = None


def setUpModule():
    global TMP, ACTUAL
    TMP = Path(tempfile.mkdtemp(prefix="d4test_"))
    ACTUAL = R.run_d4(out_dir=TMP / "run1", skip_plots=True)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def tree(p):
    return {f.relative_to(p).as_posix(): R.sha256_file(f) for f in sorted(Path(p).rglob("*")) if f.is_file()}


def parab(v, step=DT, n=81, depth=1e3, top=0.99):
    x = (np.arange(n) - n // 2) * step
    return x, top - depth * (x - v) ** 2


# ---------------------------------------------------------------- synthetic ---
class SyntheticInterpolation(unittest.TestCase):
    def test_exact_parabola_subsample(self):
        for v in (0.0123, -0.0021, 0.0, 0.0024, -0.0049):
            x, y = parab(v)
            r = T.parabolic_peak(x, y)
            self.assertEqual(r["status"], "interpolated")
            self.assertAlmostEqual(r["lag_s"], v, delta=1e-12)
            self.assertAlmostEqual(r["peak_corr_interp"], 0.99, delta=1e-12)
            self.assertGreaterEqual(r["peak_corr_interp"], r["peak_corr_grid"] - 1e-15)

    def test_gaussian_peak_recovered_below_a_tenth_of_a_sample(self):
        x = np.arange(-100, 101) * DT
        for v in (0.0137, -0.0092):
            y = np.exp(-0.5 * ((x - v) / 0.05) ** 2)
            self.assertAlmostEqual(T.parabolic_peak(x, y)["lag_s"], v, delta=0.1 * DT)

    def test_positive_and_negative_lag_signs(self):
        for v in (0.2037, -0.2037):
            x = np.arange(-200, 201) * DT
            y = 0.99 - 1e3 * (x - v) ** 2
            r = T.parabolic_peak(x, y)
            self.assertAlmostEqual(r["lag_s"], v, delta=1e-12)
            self.assertEqual(np.sign(r["lag_s"]), np.sign(v))

    def test_descending_grid_equals_ascending(self):
        x, y = parab(-0.0031)
        a, b = T.parabolic_peak(x, y), T.parabolic_peak(x[::-1], y[::-1])
        self.assertEqual(a["lag_s"], b["lag_s"])
        self.assertEqual(a["status"], b["status"])

    def test_nonuniform_grid_exact(self):
        v = 0.0112
        x = np.array([0.0, 0.003, 0.010, 0.020, 0.027, 0.041])
        y = 1.0 - 100.0 * (x - v) ** 2
        self.assertAlmostEqual(T.parabolic_peak(x, y)["lag_s"], v, delta=1e-12)

    def test_boundary_maxima_are_not_refined(self):
        x = np.arange(7) * DT
        for y in (np.array([9, 5, 4, 3, 2, 1, 0.]), np.array([0, 1, 2, 3, 4, 5, 9.])):
            r = T.parabolic_peak(x, y)
            self.assertEqual(r["status"], "boundary")
            self.assertFalse(r["interpolated"])
            self.assertEqual(r["lag_s"], r["grid_lag_s"])

    def test_peak_next_to_excluded_lag_is_boundary(self):
        x = np.arange(7) * DT
        y = np.array([0, np.nan, 5, 9, 4, 1, 0.])
        self.assertEqual(T.parabolic_peak(x, y)["status"], "interpolated")
        y = np.array([0, 1, 4, 9, np.nan, 1, 0.])
        self.assertEqual(T.parabolic_peak(x, y)["status"], "boundary")

    def test_vertex_inside_neighbour_interval(self):
        x = np.arange(9) * DT
        for y in (np.array([0, 1, 2, 5, 5, 2, 1, 0, 0.]), np.array([0, 1, 2, 3, 9, 8.99, 1, 0, 0.])):
            r = T.parabolic_peak(x, y)
            j = r["grid_index"]
            self.assertTrue(x[j - 1] <= r["lag_s"] <= x[j + 1])
            self.assertLessEqual(abs(r["offset_s"]), DT / 2 + 1e-15)

    def test_non_concave_points_rejected(self):
        with self.assertRaises(T.CurveError):
            T.parabola_vertex(0.0, 1.0, 1.0, 1.0, 2.0, 1.0)
        with self.assertRaises(T.CurveError):
            T.parabola_vertex(0.0, 0.0, 1.0, 1.0, 2.0, 4.0)

    def test_invalid_curves_rejected(self):
        ok = np.arange(5.0)
        bad = [(ok, ok[:4]), (ok[:2], ok[:2]), (np.array([0, 1, np.nan, 3, 4.]), ok), (ok, np.array([0, 1, np.inf, 3, 4.])),
               (ok, np.full(5, np.nan)), (np.array([0, 1, 1, 2, 3.]), ok), (np.array([0, 2, 1, 3, 4.]), ok),
               (ok.reshape(5, 1), ok.reshape(5, 1))]
        for lags, rho in bad:
            with self.assertRaises(T.CurveError, msg=str((lags, rho))):
                T.parabolic_peak(lags, rho)


class SyntheticMetrics(unittest.TestCase):
    def test_delay_conversion(self):
        self.assertAlmostEqual(M.seconds_to_samples(0.0025, DT), 0.5)
        self.assertAlmostEqual(M.seconds_to_samples(-0.01, DT), -2.0)
        with self.assertRaises(ValueError):
            M.seconds_to_samples(1.0, 0.0)

    def test_theoretical_delay(self):
        self.assertAlmostEqual(M.theoretical_delay(200, 1000), 0.2)
        self.assertAlmostEqual(M.theoretical_delay(800, 1000), 0.8)
        for args in ((0, 1000), (-5, 1000), (200, 0), (200, -1), (float("nan"), 1000), (200, float("inf"))):
            with self.assertRaises(ValueError):
                M.theoretical_delay(*args)

    def test_signed_theoretical_lag(self):
        self.assertAlmostEqual(M.signed_theoretical_lag(300, 500, 1000, -1), -0.2)   # B nearer the valve: earlier
        self.assertAlmostEqual(M.signed_theoretical_lag(500, 300, 1000, -1), 0.2)
        self.assertAlmostEqual(M.signed_theoretical_lag(300, 500, 1000, +1), 0.2)
        with self.assertRaises(ValueError):
            M.signed_theoretical_lag(300, 500, 1000, 0)

    def test_apparent_speed(self):
        self.assertAlmostEqual(M.apparent_speed(200, -0.2), 1000.0)
        self.assertAlmostEqual(M.apparent_speed(200, 0.2), 1000.0)
        self.assertAlmostEqual(M.apparent_speed(400, -0.4004), 400 / 0.4004)
        for d in (0.0, float("nan")):
            with self.assertRaises(ValueError):
                M.apparent_speed(200, d)

    def test_delay_errors(self):
        e = M.delay_errors(-0.2015, 0.2, -0.2)
        self.assertAlmostEqual(e["error_s"], 0.0015)
        self.assertAlmostEqual(e["abs_error_s"], 0.0015)
        self.assertAlmostEqual(e["rel_error"], 0.0075)
        self.assertTrue(e["sign_agrees"])
        e = M.delay_errors(-0.1985, 0.2, -0.2)
        self.assertAlmostEqual(e["error_s"], -0.0015)
        self.assertAlmostEqual(e["abs_error_s"], 0.0015)
        self.assertAlmostEqual(e["rel_error"], -0.0075)
        self.assertFalse(M.delay_errors(0.2, 0.2, -0.2)["sign_agrees"])
        self.assertIsNone(M.delay_errors(-0.2, 0.2)["sign_agrees"])
        with self.assertRaises(ValueError):
            M.delay_errors(-0.2, 0.0)

    def test_speed_errors(self):
        e = M.speed_errors(1005.0, 1000.0)
        self.assertAlmostEqual(e["error_mps"], 5.0)
        self.assertAlmostEqual(e["rel_error"], 0.005)

    def test_timing_sensitivity(self):
        s = M.timing_sensitivity(-0.2, DT, 200, 1000)
        self.assertAlmostEqual(s["half_width_s"], 0.0025)
        self.assertAlmostEqual(s["delay_lower_s"], 0.1975)
        self.assertAlmostEqual(s["delay_upper_s"], 0.2025)
        self.assertAlmostEqual(s["speed_lower_mps"], 200 / 0.2025)
        self.assertAlmostEqual(s["speed_upper_mps"], 200 / 0.1975)
        self.assertTrue(s["reference_delay_inside"])
        self.assertFalse(M.timing_sensitivity(-0.204, DT, 200, 1000)["reference_delay_inside"])
        self.assertTrue(M.timing_sensitivity(0.2025, DT, 200, 1000)["reference_delay_inside"])     # boundary inclusive
        u = M.timing_sensitivity(0.002, DT, 200, 1000)
        self.assertIsNone(u["speed_upper_mps"])
        self.assertEqual(u["delay_lower_s"], 0.0)
        self.assertEqual(M.timing_sensitivity(0.2, 0.01, 200, 1000)["half_width_s"], 0.005)

    def test_wave_speed_summaries(self):
        sep = np.array([200.0, 400.0, 600.0])
        f = W.through_origin_speed(sep, -sep / 1000.0)
        self.assertAlmostEqual(f["speed_mps"], 1000.0)
        self.assertAlmostEqual(f["rms_delay_residual_s"], 0.0, places=12)
        p = W.pooled_summary([990.0, 1000.0, 1010.0, None])
        self.assertEqual(p["n"], 3)
        self.assertAlmostEqual(p["mean_mps"], 1000.0)
        self.assertAlmostEqual(p["std_mps"], 10.0)
        self.assertEqual(W.pooled_summary([])["n"], 0)
        with self.assertRaises(ValueError):
            W.pooled_summary([1000.0, -1.0])
        with self.assertRaises(ValueError):
            W.through_origin_speed([200.0], [0.0])


def synth_pair(lag, validity="valid", cand=None, xa=700.0, xb=900.0):
    cand = lag if cand is None else cand
    return {"pair": "A-B", "sensor_a": "A", "sensor_b": "B", "separation_m": abs(xb - xa),
            "lag_s": lag if validity == "valid" else None, "candidate_lag_s": cand, "onset_difference_s": cand,
            "speed_mps": abs(xb - xa) / abs(lag) if validity == "valid" else None, "peak_corr": 0.99,
            "validity": validity, "explanation": "synthetic"}


def synth_rows(pair, curve_peak, d2=None, tol=None):
    x = np.arange(-200, 201) * DT
    curves = {"A-B": (x, 0.99 - 1e3 * (x - curve_peak) ** 2)}
    d2 = {"A": 1.0, "B": 1.0 + curve_peak} if d2 is None else d2
    return R.analyse_pairs([pair], curves, {"A": 700.0, "B": 900.0}, d2, DT, 1000.0, -1, tol or TOL)


class SyntheticPipeline(unittest.TestCase):
    def test_agreement_and_disagreement(self):
        r = synth_rows(synth_pair(-0.2003), -0.2003)[0]
        self.assertTrue(r["d3_d4_agree"])
        self.assertLess(abs(r["d3_d4_difference_s"]), 1e-9)
        self.assertEqual(r["validation_status"], "valid_consistent")
        r = synth_rows(synth_pair(-0.2003 - 0.002), -0.2003)[0]      # D3 lag 2 ms away from the curve peak
        self.assertFalse(r["d3_d4_agree"])
        self.assertEqual(r["validation_status"], "valid_review")
        self.assertEqual(V.check_d3_d4_agreement([r], TOL["d3_d4_agreement_s"])["status"], "fail")

    def test_tolerance_is_configurable(self):
        pair = synth_pair(-0.2003 - 0.0004)                              # 0.4 ms apart
        loose = synth_rows(pair, -0.2003, tol=dict(TOL, d3_d4_agreement_s=1e-3))[0]
        tight = synth_rows(pair, -0.2003, tol=dict(TOL, d3_d4_agreement_s=1e-4))[0]
        self.assertTrue(loose["d3_d4_agree"])
        self.assertFalse(tight["d3_d4_agree"])

    def test_inconclusive_pair_is_not_promoted_even_with_a_perfect_candidate(self):
        p = synth_pair(-0.2, validity="inconclusive", cand=-0.2)
        r = synth_rows(p, -0.2)[0]
        self.assertEqual(r["validation_status"], "inconclusive_preserved")
        for k in ("accepted_delay_s", "accepted_abs_delay_s", "apparent_speed_mps", "delay_error_s", "delay_rel_error",
                  "speed_error_mps", "sens_delay_lower_s", "sens_speed_lower_mps", "reference_in_half_sample_envelope",
                  "xcorr_minus_d2_onset_s"):
            self.assertIsNone(r[k], k)
        self.assertEqual(r["d3_lag_kind"], "candidate")
        self.assertTrue(r["d3_d4_agree"])                                 # interpolation still reported, for transparency
        self.assertEqual(V.check_inconclusive_preserved([p], [r])["status"], "pass")
        r["accepted_delay_s"] = -0.2                                      # a promotion must be caught
        self.assertEqual(V.check_inconclusive_preserved([p], [r])["status"], "fail")

    def test_sign_convention_violation_is_flagged(self):
        r = synth_rows(synth_pair(+0.2), +0.2)[0]                         # B later, but declared direction says B earlier
        self.assertFalse(r["sign_agrees_with_reference_direction"])
        self.assertEqual(r["validation_status"], "valid_review")
        self.assertEqual(V.check_sign_convention([r])["status"], "fail")

    def test_delay_conversion_check_detects_a_wrong_speed(self):
        r = synth_rows(synth_pair(-0.2003), -0.2003)[0]
        self.assertEqual(V.check_delay_conversion([r], {"A-B": r["apparent_speed_mps"]}, 1e-9)["status"], "pass")
        self.assertEqual(V.check_delay_conversion([r], {"A-B": r["apparent_speed_mps"] * 1.01}, 1e-9)["status"], "fail")

    def test_d2_onset_difference_is_kept_separate(self):
        r = synth_rows(synth_pair(-0.2003), -0.2003, d2={"A": 1.0, "B": 0.7990})[0]
        self.assertAlmostEqual(r["d2_onset_difference_s"], -0.201, places=12)
        self.assertAlmostEqual(r["accepted_delay_s"], -0.2003, places=12)  # not replaced by the onset difference
        self.assertAlmostEqual(r["xcorr_minus_d2_onset_s"], 0.0007, places=12)
        self.assertTrue(r["d2_comparison_within_tol"])
        r = synth_rows(synth_pair(-0.2003), -0.2003, d2={"A": 1.0, "B": 0.7})[0]
        self.assertFalse(r["d2_comparison_within_tol"])
        self.assertEqual(r["validation_status"], "valid_review")

    def test_corrupt_d3_input_is_rejected(self):
        x = np.arange(-20, 21) * DT
        curves = {"A-B": (x, 0.99 - 1e3 * x ** 2)}
        pos = {"A": 700.0, "B": 900.0}
        go = lambda p: R.analyse_pairs([p], curves, pos, {}, DT, 1000.0, -1, TOL)
        with self.assertRaises(ValueError):
            go(dict(synth_pair(-0.2), validity="maybe"))
        with self.assertRaises(ValueError):
            go(dict(synth_pair(-0.2), lag_s=None))                        # "valid" without a lag
        with self.assertRaises(ValueError):
            go(dict(synth_pair(-0.2), separation_m=123.0))

    def test_missing_or_unusable_curve_is_reported(self):
        p = synth_pair(-0.2)
        r = R.analyse_pairs([p], {}, {"A": 700.0, "B": 900.0}, {}, DT, 1000.0, -1, TOL)[0]
        self.assertEqual(r["d4_interp_status"], "no_d3_curve")
        self.assertIsNone(r["d3_d4_agree"])
        self.assertEqual(r["validation_status"], "valid_review")          # cannot be called consistent without D4 evidence
        bad = {"A-B": (np.array([0.0, 1.0]), np.array([0.0, 1.0]))}
        r = R.analyse_pairs([p], bad, {"A": 700.0, "B": 900.0}, {}, DT, 1000.0, -1, TOL)[0]
        self.assertEqual(r["d4_interp_status"], "invalid_curve")


# ------------------------------------------------------------------- actual ---
class ActualData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["pair"]: r for r in ACTUAL["rows"]}
        cls.d3 = pd.read_csv(R.D3 / "output/reports/d3_pairs.csv").set_index("pair")
        cls.valid = [r for r in ACTUAL["rows"] if r["d3_validity"] == "valid"]
        cls.inconc = [r for r in ACTUAL["rows"] if r["d3_validity"] != "valid"]

    def test_pair_counts(self):
        self.assertEqual(len(self.rows), 10)
        self.assertEqual((len(self.valid), len(self.inconc)), (6, 4))
        self.assertEqual(ACTUAL["summary"]["counts"], {"pairs": 10, "valid": 6, "inconclusive": 4, "rejected": 0})

    def test_the_four_s1_pairs_remain_inconclusive(self):
        self.assertEqual(sorted(r["pair"] for r in self.inconc), ["S1-S2", "S1-S3", "S1-S4", "S1-S5"])
        for r in self.inconc:
            self.assertEqual(r["d3_validity"], "inconclusive")
            self.assertEqual(r["validation_status"], "inconclusive_preserved")
            for k in ("accepted_delay_s", "apparent_speed_mps", "delay_error_s", "sens_delay_lower_s", "reference_in_half_sample_envelope"):
                self.assertIsNone(r[k])

    def test_accepted_delays_are_d3s_unchanged(self):
        for r in self.valid:
            self.assertEqual(r["accepted_delay_s"], float(self.d3.loc[r["pair"], "lag_s"]))
            self.assertLess(r["accepted_delay_s"], 0)                      # B receives earlier than A for every valid pair

    def test_documented_d3_ranges(self):
        lags = [abs(r["accepted_delay_s"]) for r in self.valid]
        speeds = [r["apparent_speed_mps"] for r in self.valid]
        corr = [r["d3_peak_corr"] for r in self.valid]
        self.assertTrue(0.198 <= min(lags) and max(lags) <= 0.601, (min(lags), max(lags)))
        self.assertTrue(996.0 <= min(speeds) and max(speeds) <= 1006.0, (min(speeds), max(speeds)))
        self.assertTrue(0.98 <= min(corr) and max(corr) <= 0.999, (min(corr), max(corr)))

    def test_d3_d4_agreement(self):
        for r in ACTUAL["rows"]:
            self.assertEqual(r["d4_interp_status"], "interpolated", r["pair"])
            self.assertLessEqual(abs(r["d3_d4_difference_s"]), TOL["d3_d4_agreement_s"])
            self.assertLess(abs(r["d3_d4_difference_s"]), 1e-6, r["pair"])   # same algorithm, same curve: should be ~identical
            self.assertTrue(r["d3_d4_agree"])
            self.assertLessEqual(abs(r["d4_subsample_offset_samples"]), 0.5 + 1e-12)

    def test_theoretical_delay_and_speed(self):
        for r in ACTUAL["rows"]:
            self.assertAlmostEqual(r["theoretical_delay_s"], r["separation_m"] / 1000.0, places=12)
            self.assertAlmostEqual(r["theoretical_signed_lag_s"], -r["separation_m"] / 1000.0, places=12)
        for r in self.valid:
            self.assertAlmostEqual(r["apparent_speed_mps"], r["separation_m"] / abs(r["accepted_delay_s"]), places=9)
            self.assertAlmostEqual(r["apparent_speed_mps"], float(self.d3.loc[r["pair"], "speed_mps"]), places=6)
            self.assertAlmostEqual(r["delay_error_s"], abs(r["accepted_delay_s"]) - r["theoretical_delay_s"], places=12)
            self.assertAlmostEqual(r["delay_rel_error"], r["delay_error_s"] / r["theoretical_delay_s"], places=12)
            self.assertAlmostEqual(r["speed_error_mps"], r["apparent_speed_mps"] - 1000.0, places=9)

    def test_sensitivity_envelope(self):
        for r in self.valid:
            self.assertAlmostEqual(r["sens_half_width_s"], 0.0025, places=12)
            self.assertAlmostEqual(r["sens_delay_upper_s"] - r["sens_delay_lower_s"], 0.005, places=12)
            self.assertLess(r["sens_speed_lower_mps"], r["apparent_speed_mps"])
            self.assertGreater(r["sens_speed_upper_mps"], r["apparent_speed_mps"])
            self.assertEqual(r["reference_in_half_sample_envelope"], abs(r["delay_error_s"]) <= 0.0025 + 1e-12)
        self.assertEqual(ACTUAL["summary"]["timing_sensitivity"]["n_reference_inside_envelope"], 6)
        self.assertIn("NOT a statistical confidence interval", ACTUAL["summary"]["timing_sensitivity"]["label"])

    def test_d2_comparison_is_separate_and_recomputed_independently(self):
        ev = pd.read_csv(R.VIS / "phase5b/output/reports/d2_events.csv")
        first = ev[ev["signal"] == "filt"].groupby("sensor")["onset_s"].min()
        for r in ACTUAL["rows"]:
            self.assertAlmostEqual(r["d2_onset_difference_s"], first[r["sensor_b"]] - first[r["sensor_a"]], places=12)
            self.assertAlmostEqual(r["d2_onset_difference_s"], r["d3_onset_difference_s"], places=9)
        for r in self.valid:
            self.assertAlmostEqual(r["xcorr_minus_d2_onset_s"], r["accepted_delay_s"] - r["d2_onset_difference_s"], places=12)
            self.assertNotEqual(r["accepted_delay_s"], r["d2_onset_difference_s"])
        self.assertEqual(ACTUAL["summary"]["d2_comparison"]["pairs_above_threshold"], [])

    def test_all_validation_checks_pass(self):
        rep = ACTUAL["report"]
        self.assertEqual(rep["overall"], "pass", [c for c in rep["checks"] if c["status"] == "fail"])
        self.assertEqual(rep["n_fail"], 0)
        names = " | ".join(c["check"] for c in rep["checks"])
        for must in ("D3 source and output manifests", "D1/D2 manifests", "inconclusive", "D3/D4 delay agreement", "no file outside"):
            self.assertIn(must, names)

    def test_limitations_are_stated(self):
        text = " ".join(ACTUAL["summary"]["limitations"]).lower()
        for must in ("direct wave", "reflections", "declared simulation parameter", "not a statistical confidence interval",
                     "dependent observations", "does not localise leaks", "real-world experimental validity",
                     "not an independent estimate"):
            self.assertIn(must, text)

    def test_gnuplot_status_is_honest(self):
        gp = ACTUAL["summary"]["gnuplot"]
        if shutil.which("gnuplot") is None:
            self.assertTrue(gp["status"].startswith("skipped") or gp["status"].startswith("NOT EXECUTED"))
            self.assertFalse(gp["available"])
        self.assertEqual(ACTUAL["summary"]["figures"], [])                 # no figure is claimed in a skip_plots run


# -------------------------------------------------------------- outputs/schema ---
class OutputSchema(unittest.TestCase):
    def test_files_and_schema(self):
        rep = TMP / "run1/reports"
        for f in ("d4_pairs.csv", "d4_summary.json", "d4_validation_report.json", "d4_run_log.txt"):
            self.assertTrue((rep / f).is_file(), f)
        self.assertEqual(list(pd.read_csv(rep / "d4_pairs.csv").columns), R.PAIR_FIELDS)
        s = json.loads((rep / "d4_summary.json").read_text())
        for k in ("module", "scope", "lag_sign_convention", "reference", "timing", "counts", "tolerances", "interpolation",
                  "delay_error_valid_pairs", "apparent_speed_valid_pairs", "timing_sensitivity", "d2_comparison",
                  "inconclusive_pairs_preserved", "limitations", "gnuplot", "figures", "inputs_sha256"):
            self.assertIn(k, s)
        v = json.loads((rep / "d4_validation_report.json").read_text())
        for k in ("module", "overall", "n_pass", "n_fail", "n_info", "checks", "gnuplot", "integrity"):
            self.assertIn(k, v)
        for c in v["checks"]:
            self.assertIn(c["status"], ("pass", "fail", "info"))
        self.assertEqual(s["tolerances"]["d3_d4_agreement_s"], 0.001)
        self.assertEqual(s["timing"]["sensitivity_fraction_of_sample"], 0.5)
        self.assertEqual(s["reference"]["wave_speed_mps"], 1000.0)
        self.assertIn("lag = t_B - t_A", s["lag_sign_convention"])

    def test_json_has_no_nan_tokens(self):
        for f in ("d4_summary.json", "d4_validation_report.json"):
            def refuse(token):
                raise AssertionError(f"{f}: non-standard JSON constant {token}")
            json.loads((TMP / "run1/reports" / f).read_text(), parse_constant=refuse)

    def test_log_has_no_timestamp_and_names_gnuplot_status(self):
        log = (TMP / "run1/reports/d4_run_log.txt").read_text()
        self.assertIn("gnuplot:", log)
        self.assertNotRegex(log, r"\d{4}-\d{2}-\d{2}")

    def test_plot_tables_and_scripts_reference_existing_data(self):
        t = TMP / "run1/tables"
        for f in ("d4_curves_valid.dat", "d4_peaks.dat", "d4_delay_pairs.dat", "d4_speed_pairs.dat", "d4_error_pairs.dat", "d4_vars.gp"):
            self.assertTrue((t / f).is_file(), f)
        self.assertIn("N_VALID = 6", (t / "d4_vars.gp").read_text())
        self.assertEqual(len([ln for ln in (t / "d4_delay_pairs.dat").read_text().splitlines() if not ln.startswith("#")]), 6)
        blocks = [b for b in (t / "d4_curves_valid.dat").read_text().split("\n\n\n") if b.strip()]
        self.assertEqual(len(blocks), 6)
        scripts = sorted((D4 / "scripts").glob("d4_*.gp"))
        self.assertEqual([s.stem for s in scripts], R.FIGURES)
        for s in scripts:
            refs = set(re.findall(r"output/tables/[\w.]+", s.read_text()))
            self.assertTrue(refs, s.name)
            for ref in refs:
                self.assertTrue((t / Path(ref).name).is_file(), f"{s.name} -> {ref}")
        for s in scripts:
            self.assertIn("terminal_d4.gp", s.read_text())

    def test_plotted_values_come_from_the_pair_table(self):
        rows = {r["pair"]: r for r in ACTUAL["rows"]}
        for ln in (TMP / "run1/tables/d4_speed_pairs.dat").read_text().splitlines():
            if ln.startswith("#"):
                continue
            name, sp, lo, hi = ln.split()
            self.assertAlmostEqual(float(sp), rows[name]["apparent_speed_mps"], places=6)
            self.assertAlmostEqual(float(lo), rows[name]["sens_speed_lower_mps"], places=6)
            self.assertAlmostEqual(float(hi), rows[name]["sens_speed_upper_mps"], places=6)


class Reproducibility(unittest.TestCase):
    def test_second_run_is_byte_identical(self):
        R.run_d4(out_dir=TMP / "run2", skip_plots=True)
        a, b = tree(TMP / "run1"), tree(TMP / "run2")
        self.assertEqual(sorted(a), sorted(b))
        self.assertEqual(a, b)

    def test_committed_outputs_match_a_fresh_run(self):
        """The shipped outputs were made with plotting enabled, the fresh run with plotting skipped, so only the
        plot-mode fields (gnuplot status, figures list, the 'gnuplot:' log line) may differ; everything else must be identical."""
        shipped = D4 / "output"
        if not (shipped / "reports/d4_pairs.csv").is_file():
            self.skipTest("run_d4.py has not been run yet")
        fresh = TMP / "run1"
        for rel in ["reports/d4_pairs.csv"] + sorted(f"tables/{p.name}" for p in (fresh / "tables").iterdir()):
            self.assertEqual(R.sha256_file(shipped / rel), R.sha256_file(fresh / rel), rel)
        # The number of files OUTSIDE D4 that the run hashes depends on which unrelated phases (e.g. D5) are installed,
        # so that count is masked everywhere it is echoed. Whether any outside file changed (the 'changed: none' part,
        # integrity.files_outside_d4_changed_during_run and the check status) is still compared exactly.
        mask = lambda s: re.sub(r"\b\d+ files compared", "N files compared",
                                re.sub(r"(protected files hashed before run:) \d+", r"\1 N", s))
        for name in ("d4_summary.json", "d4_validation_report.json"):
            a = json.loads((shipped / "reports" / name).read_text())
            b = json.loads((fresh / "reports" / name).read_text())
            for d in (a, b):
                d.pop("gnuplot", None)
                d.pop("figures", None)
                (d.get("integrity") or {}).pop("files_outside_d4_hashed", None)
            a, b = (json.loads(mask(json.dumps(d))) for d in (a, b))
            self.assertEqual(a, b, name)
        log = lambda p: [mask(ln) for ln in p.read_text().splitlines() if not ln.startswith("gnuplot:")]
        self.assertEqual(log(shipped / "reports/d4_run_log.txt"), log(fresh / "reports/d4_run_log.txt"))


class Integrity(unittest.TestCase):
    def test_run_leaves_every_other_file_unchanged(self):
        before = R.tree_hashes()
        R.run_d4(out_dir=TMP / "run3", skip_plots=True)
        self.assertEqual(R.tree_hashes(), before)
        self.assertEqual(ACTUAL["report"]["integrity"]["files_outside_d4_changed_during_run"], [])

    def test_d3_manifests_still_verify(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("mm3_test", R.D3 / "make_manifest_d3.py")
        mm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mm)
        n, missing, bad, unlisted = mm.verify()
        self.assertEqual((missing, bad, unlisted), ([], [], []))
        self.assertEqual(n, 16)

    def test_d4_manifests_verify(self):
        for name, kind in ((make_manifest_d4.SOURCE, "source"), (make_manifest_d4.OUTPUTS, "outputs")):
            if not (D4 / name).is_file():
                self.skipTest("manifests not written yet")
            n, missing, bad, unlisted = make_manifest_d4.verify_one(name, kind)
            self.assertEqual((missing, bad, unlisted), ([], [], []), name)
            self.assertGreater(n, 0)

    def test_manifest_detects_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text("x")
            (Path(d) / make_manifest_d4.SOURCE).write_text(f"{make_manifest_d4.sha(Path(d) / 'a.txt')}  ./a.txt\n")
            self.assertEqual(make_manifest_d4.verify_one(make_manifest_d4.SOURCE, "source", d)[1:3], ([], []))
            (Path(d) / "a.txt").write_text("y")
            self.assertEqual(make_manifest_d4.verify_one(make_manifest_d4.SOURCE, "source", d)[2], ["./a.txt"])

    def test_config_defaults(self):
        self.assertEqual(TOL["d3_d4_agreement_s"], 0.001)
        self.assertEqual(CFG["sensitivity"]["fraction_of_sample"], 0.5)
        self.assertEqual(CFG["reference"]["propagation_direction"], -1)


if __name__ == "__main__":
    unittest.main()
