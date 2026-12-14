"""diag1 tests. From visualization/phase5b_d5_diag1:  python -B -m unittest discover -s tests -v"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D))

import make_manifest_diag1  # noqa: E402
import run_diag1  # noqa: E402


class Diag1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.res, cls.step, cls.size = run_diag1.run(tmp, figures=False)

    def test_hypothesis_criteria(self):
        pub = json.loads((D / "output/reports/diag1_results.json").read_text())
        for k in ("H1_bias_vanishes_with_small_step", "H2_bias_independent_of_leak_size",
                  "H3_orifice_law_explains_waveform", "hypothesis_supported"):
            self.assertTrue(self.res[k])
            self.assertEqual(self.res[k], pub[k])

    def test_base_case_reproduces_stage0(self):
        s3 = [r for r in self.step if r["V0"] == 0.3 and r["sensor"] == "S3"][0]
        self.assertAlmostEqual(s3["delay_err_s"], -0.014, delta=2e-4)

    def test_manifests(self):
        self.assertEqual(make_manifest_diag1.verify()[1:], ([], [], []))


if __name__ == "__main__":
    unittest.main()
