"""D5 Stage 0 tests.  From visualization/phase5b_d5:  python -B -m unittest discover -s tests -v
Synthetic* = generated signals with known answers. Actual* = the real simulation. Integrity* = files / protection."""
import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
D5 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D5))

import numpy as np  # noqa: E402

import make_manifest_d5  # noqa: E402
from pipeflow_d5 import oracle_signature as O, runner_d5 as R  # noqa: E402

_CACHE = {}


def actual():
    if "r" not in _CACHE:
        _CACHE["r"] = R.compute(R.load_config())
    return _CACHE["r"]


def ramp(t, t0, T, A):
    return A * np.clip((t - t0) / T, 0, 1)


class SyntheticFit(unittest.TestCase):
    t = np.arange(0, 6, 0.005)

    def test_recovers_known_shift_and_gain(self):
        d = ramp(self.t, 1.0, 0.5, 300000.0)
        e = -0.0065 * np.interp(self.t - 0.2037, self.t, d)
        f = O.fit_echo(self.t, e, d, (1.2, 2.0), 0.0, 1.5, 0.001)
        self.assertAlmostEqual(f["s"], 0.2037, delta=2e-4)
        self.assertAlmostEqual(f["g"], 0.0065, delta=1e-6)

    def test_pure_noise_does_not_crash(self):
        rng = np.random.default_rng(1)
        d = ramp(self.t, 1.0, 0.5, 3e5)
        f = O.fit_echo(self.t, rng.normal(0, 1, len(self.t)), d, (1.2, 2.0), 0.0, 1.5, 0.001)
        self.assertTrue(np.isfinite(f["s"]))

    def test_nan_inf_rejected(self):
        d = ramp(self.t, 1.0, 0.5, 3e5)
        for bad in (np.nan, np.inf):
            e = d.copy()
            e[10] = bad
            with self.assertRaises(ValueError):
                O.fit_echo(self.t, e, d, (1.2, 2.0), 0.0, 1.5, 0.001)
            with self.assertRaises(ValueError):
                O.remove_pre_event_mean(self.t, e, (0, 0.9))

    def test_shape_and_window_errors(self):
        d = ramp(self.t, 1.0, 0.5, 3e5)
        with self.assertRaises(ValueError):
            O.fit_echo(self.t, d[:-1], d, (1.2, 2.0), 0.0, 1.5, 0.001)
        with self.assertRaises(ValueError):
            O.fit_echo(self.t, d, d, (1.2, 1.21), 0.0, 1.5, 0.001)
        with self.assertRaises(ValueError):
            O.remove_pre_event_mean(self.t, d, (100, 101))
        with self.assertRaises(ValueError):
            O.remove_pre_event_mean(np.array([]), np.array([]), (0, 1))

    def test_nonlinear_echo_biases_scaled_copy_fit_early(self):
        """Echo whose reflection shrinks with amplitude is read EARLY by the scaled-copy fit (the Stage 0 failure mode)."""
        d = ramp(self.t, 1.0, 0.5, 3e5)
        dsh = np.interp(self.t - 0.2, self.t, d)
        e = -0.0068 * dsh * (1 - 0.15 * dsh / 3e5)
        f = O.fit_echo(self.t, e, d, (1.2, 2.0), 0.0, 1.5, 0.001)
        self.assertLess(f["s"], 0.2 - 0.005)


class SyntheticGeometryAndGate(unittest.TestCase):
    def test_window_lengths(self):
        w = {x: O.echo_window(x, 400.0, 1000.0, 1000.0, 1.0, 0.05, 0.8) for x in (500.0, 700.0, 900.0)}
        self.assertAlmostEqual(w[500.0][1] - w[500.0][0], 0.85, places=9)
        self.assertAlmostEqual(w[700.0][1] - w[700.0][0], 0.65, places=9)
        self.assertAlmostEqual(w[900.0][1] - w[900.0][0], 0.25, places=9)

    def test_upstream_sensor_has_no_echo(self):
        with self.assertRaises(ValueError):
            O.echo_window(300.0, 400.0, 1000.0, 1000.0, 1.0, 0.05, 0.8)

    def test_expected_delay_formula(self):
        self.assertAlmostEqual(O.expected_times(500.0, 400.0, 1000.0, 1000.0, 1.0, 0.5)["echo_delay_theory"], 0.2)

    def test_gate_logic(self):
        ok = [dict(sensor=s, amp_rel_err=0.1, delay_err_s=0.004) for s in ("S3", "S4", "S5")]
        self.assertTrue(O.apply_gate(ok, 0.2, 0.005, ["S3", "S4", "S5"])[0])
        bad = copy.deepcopy(ok)
        bad[1]["delay_err_s"] = 0.0051
        self.assertFalse(O.apply_gate(bad, 0.2, 0.005, ["S3", "S4", "S5"])[0])
        bad = copy.deepcopy(ok)
        bad[0]["amp_rel_err"] = -0.2001
        self.assertFalse(O.apply_gate(bad, 0.2, 0.005, ["S3", "S4", "S5"])[0])

    def test_gate_nan_and_missing_fail(self):
        nanrows = [dict(sensor=s, amp_rel_err=float("nan"), delay_err_s=0.0) for s in ("S3", "S4", "S5")]
        self.assertFalse(O.apply_gate(nanrows, 0.2, 0.005, ["S3", "S4", "S5"])[0])
        self.assertFalse(O.apply_gate(nanrows[:2], 0.2, 0.005, ["S3", "S4", "S5"])[0])


class ActualOracle(unittest.TestCase):
    def test_integrity_checks_all_ok(self):
        bad = [c for c in actual()["checks"] if not c[1]]
        self.assertEqual(bad, [])

    def test_linear_theory_values(self):
        th = actual()["theory"]
        self.assertAlmostEqual(th["R_L_linear"], -0.00685, delta=5e-6)
        self.assertAlmostEqual(th["amp_theory_Pa"], 2050.0, delta=2.0)
        self.assertAlmostEqual(th["joukowsky_step_Pa"], 299460.0, delta=1.0)

    def test_no_echo_before_expected_onset(self):
        r = actual()
        t = r["t"]
        for row in r["rows"]:
            e = r["wave"][row["sensor"]][0]
            on = row["window_start_s"] + 0.05
            self.assertLess(np.abs(e[t < on - 0.01]).max(), 1e-6)

    def test_pre_registered_thresholds_unchanged(self):
        g = R.load_config()["gate"]
        self.assertEqual((g["amplitude_rel_tol"], g["delay_abs_tol_s"]), (0.20, 0.005))
        self.assertEqual(g["must_pass_all_of"], ["S3", "S4", "S5"])

    def test_gate_verdict_matches_rows(self):
        r = actual()
        passed, _ = O.apply_gate(r["rows"], 0.2, 0.005, ["S3", "S4", "S5"])
        self.assertEqual(passed, r["passed"])

    def test_recorded_stage0_outcome(self):
        """Stage 0 outcome as observed: amplitude passes, delay fails at S3/S4. A change here must be reviewed, not hidden."""
        r = actual()
        self.assertFalse(r["passed"])
        by = {x["sensor"]: x for x in r["rows"]}
        self.assertTrue(all(by[s]["amplitude_pass"] for s in by))
        self.assertFalse(by["S3"]["delay_pass"])
        self.assertFalse(by["S4"]["delay_pass"])

    def test_nonlinearity_diagnostic_decreasing(self):
        s3 = [x["ratio_to_linear"] for x in actual()["shape"] if x["sensor"] == "S3"]
        self.assertTrue(all(b < a for a, b in zip(s3, s3[1:])))

    def test_oracle_module_not_imported_by_blind_code(self):
        # no blind-side module exists in Stage 0; guard that nothing outside the runner imports the oracle
        for p in (D5 / "pipeflow_d5").glob("*.py"):
            if p.name not in ("runner_d5.py", "oracle_signature.py", "__init__.py"):
                self.assertNotIn("oracle_signature", p.read_text(), p.name)


class Determinism(unittest.TestCase):
    def test_two_runs_byte_identical(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            R.run_d5(outdir=a)
            R.run_d5(outdir=b)
            fa = sorted(p.relative_to(a) for p in Path(a).rglob("*") if p.is_file())
            self.assertGreaterEqual(len(fa), 6)
            for rel in fa:
                self.assertEqual(hashlib.sha256((Path(a) / rel).read_bytes()).hexdigest(),
                                 hashlib.sha256((Path(b) / rel).read_bytes()).hexdigest(), str(rel))


class Integrity(unittest.TestCase):
    def test_d5_manifests_verify(self):
        n, m, b, u = make_manifest_d5.verify()
        self.assertEqual((m, b, u), ([], [], []), (m, b, u))

    def test_d1_to_d4_manifests_intact(self):
        for rel in R.load_config()["sources"]["d1_d4_manifests"]:
            mf = (D5 / rel).resolve()
            root = mf.parent
            for ln in mf.read_text().splitlines():
                if ln.strip():
                    h, f = ln.split(None, 1)
                    self.assertEqual(hashlib.sha256((root / f.strip()).read_bytes()).hexdigest(), h, f"{mf.name}: {f}")

    def test_published_outputs_match_a_fresh_run(self):
        with tempfile.TemporaryDirectory() as a:
            R.run_d5(outdir=a)
            for p in Path(a).rglob("*"):
                if p.is_file():
                    q = D5 / "output" / p.relative_to(a)
                    self.assertTrue(q.is_file(), q)
                    self.assertEqual(p.read_bytes(), q.read_bytes(), str(q))


if __name__ == "__main__":
    unittest.main()
