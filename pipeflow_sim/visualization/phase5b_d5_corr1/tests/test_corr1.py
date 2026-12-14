"""corr1 tests. From visualization/phase5b_d5_corr1:  python -B -m unittest discover -s tests -v"""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
C1 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(C1))
sys.path.insert(0, str(C1.parent / "phase5b_d5"))

import numpy as np  # noqa: E402

import make_manifest_corr1  # noqa: E402
from pipeflow_d5corr import compare, estimator as E, runner as R, simulate as S  # noqa: E402

XS = np.array(S.XS)
PUB = C1 / "output" / "reports" / "corr1_results.json"


def synthetic(x_r, gain=2000.0, P0=4e5, copy_sign=1.0):
    """Records built directly from the estimator's stated physics (independent of the MOC solver)."""
    t = np.arange(801) * 0.005
    ref = np.array([P0 + 3e5 * np.clip((t - 1 - (1000 - x) / 1000) / 0.5, 0, 1) for x in XS])
    rec = ref.copy()
    for k, x in enumerate(XS):
        for delay, sign in ((2 * max(x - x_r, 0) / 1000, 1.0), (2 * (1000 - x_r) / 1000, copy_sign)):
            dp = np.interp(t - delay, t, ref[k] - P0)
            rec[k] -= sign * gain * E.shape(dp, P0)
    return t, rec, ref


def scan(t, rec, ref):
    return E.EchoScanner(t, rec, ref, XS, 1000.0, 1000.0, 1.0)


class Synthetic(unittest.TestCase):
    def test_recovers_position_and_gain(self):
        for x_r in (180.0, 420.0, 780.0):
            r = scan(*synthetic(x_r)).estimate()
            self.assertAlmostEqual(r["x_hat"], x_r, delta=1.0)
            self.assertAlmostEqual(r["gain_Pa"], 2000.0, delta=20.0)

    def test_healthy_record_gives_zero_gain_and_statistic(self):
        t, _, ref = synthetic(400.0)
        r = scan(t, ref, ref).estimate()
        self.assertEqual((r["gain_Pa"], r["statistic"]), (0.0, 0.0))

    def test_fit_delay_recovers_known_delay(self):
        t = np.arange(801) * 0.005
        d = 3e5 * np.clip((t - 1) / 0.5, 0, 1)
        e = -2000 * E.shape(np.interp(t - 0.2037, t, d), 4e5)
        f = E.fit_delay(t, e, d, (1.2, 2.0), lambda s: np.full_like(s, 4e5))
        self.assertAlmostEqual(f["s"], 0.2037, delta=5e-4)

    def test_bad_input_rejected(self):
        t, rec, ref = synthetic(400.0)
        bad = rec.copy()
        bad[0, 3] = np.nan
        for args in ((t, bad, ref), (t, rec[:4], ref), (t[:100], rec[:, :100], ref[:, :100]), (t, rec - 1e6, ref)):
            with self.assertRaises(ValueError):
                scan(*args)

    def test_leak_diameter_inverts_orifice_constant(self):
        p = S.params()
        P0 = p.rho * 9.81 * 40.0
        gain = p.B * p.K_L / 2 * np.sqrt(p.rho * 9.81 * P0)
        self.assertAlmostEqual(E.leak_diameter(gain, P0, p.rho, p.B, p.Cd_leak), p.d_leak, places=9)


class Separation(unittest.TestCase):
    def test_estimator_has_no_solver_or_truth_access(self):
        src = (C1 / "pipeflow_d5corr" / "estimator.py").read_text()
        for word in ("moc_solver", "run_moc", "x_leak", "oracle", "simulate", "open("):
            self.assertNotIn(word, src)

    def test_development_case_not_in_heldout(self):
        c = R.load_config()
        self.assertNotIn(c["development_x_leak_m"], c["heldout_x_leak_m"])


class Compare(unittest.TestCase):
    def test_float_tolerance_but_strict_elsewhere(self):
        a = dict(x=1.0, n=3, ok=True, s="a", l=[1.0])
        self.assertEqual(compare.differences(a, dict(a, x=1.0 + 1e-9)), [])
        for b in (dict(a, x=1.01), dict(a, n=4), dict(a, n=3.0), dict(a, ok=1), dict(a, s="b"), dict(a, l=[1.0, 2.0])):
            self.assertNotEqual(compare.differences(a, b), [], b)


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub = json.loads(PUB.read_text())
        cls.cfg = R.load_config()
        cls.chain = S.SensorChain(cls.cfg["monte_carlo"]["seed_sensor_calibration"])

    def test_deterministic_parts_reproduce(self):
        pos = [self.cfg["development_x_leak_m"]] + self.cfg["heldout_x_leak_m"]
        for name, rows in (("oracle_window", R.oracle_window_test(self.cfg, pos)),
                           ("noise_free", R.noise_free(self.cfg, pos, self.chain))):
            self.assertEqual(compare.differences(json.loads(json.dumps(rows)), self.pub[name]), [], name)

    def test_threshold_and_one_heldout_position_reproduce(self):
        mc = self.cfg["monte_carlo"]
        _, s = R.trials(self.cfg, self.chain, 400.0, mc["null_calibration_trials"], mc["seed_calibration"], leak=False)
        thr = float(np.quantile(s, mc["threshold_quantile"]))
        self.assertAlmostEqual(thr, self.pub["primary_pooled"]["threshold"], delta=1e-6 * thr)
        j = self.cfg["heldout_x_leak_m"].index(650.0)
        xh, st = R.trials(self.cfg, self.chain, 650.0, mc["trials_per_position"], mc["seed_leak_eval"] + j)
        row = dict(x_leak_m=650.0, **R.summarise(xh, st, 650.0, thr))
        self.assertEqual(compare.differences(row, self.pub["primary_per_position"][j]), [])

    def test_recorded_verdict(self):
        """Recorded outcome, including the failed criterion B. A change must be reviewed, not hidden."""
        v = self.pub["verdict"]
        self.assertEqual(v, dict(A_oracle_window_delay_and_amplitude=True, B_noise_free_position=False,
                                 C_median_error=True, C_p90_error=True, C_detection=True, C_false_alarm=True,
                                 all_pass=False))


class Stage0Portable(unittest.TestCase):
    def test_stage0_published_outputs_match_within_float_tolerance(self):
        from pipeflow_d5 import runner_d5
        pub = runner_d5.D5 / "output"
        with tempfile.TemporaryDirectory() as tmp:
            runner_d5.run_d5(outdir=tmp)
            for p in Path(tmp).rglob("*.json"):
                new, old = json.loads(p.read_text()), json.loads((pub / p.relative_to(tmp)).read_text())
                if p.name == "d5_validation_report.json":   # detail strings embed round-off values
                    new, old = ([(c["check"], c["ok"]) for c in j["checks"]] for j in (new, old))
                self.assertEqual(compare.differences(new, old, rel=1e-6, abs_=1e-6), [], p.name)
            for p in Path(tmp).rglob("*.csv"):
                new, old = (list(csv.reader(q.read_text().splitlines())) for q in (p, pub / p.relative_to(tmp)))
                self.assertEqual((len(new), new[0]), (len(old), old[0]))
                for rn, ro in zip(new[1:], old[1:]):
                    self.assertEqual(len(rn), len(ro))
                    for a, b in zip(rn, ro):
                        try:
                            self.assertAlmostEqual(float(a), float(b), delta=1e-6 * max(1.0, abs(float(b))))
                        except ValueError:
                            self.assertEqual(a, b)


class Integrity(unittest.TestCase):
    def test_manifests(self):
        self.assertEqual(make_manifest_corr1.verify()[1:], ([], [], []))


if __name__ == "__main__":
    unittest.main()
