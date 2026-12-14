"""Non-destructive smoke tests for the Phase 8 GUI integration."""
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backend as be


class Phase8IntegrationTests(unittest.TestCase):
    def test_phase_directories_and_entrypoints(self):
        self.assertTrue(be.SIM.is_dir())
        self.assertTrue(be.MATLAB_DIR.joinpath("main.m").is_file())
        self.assertTrue(be.MATLAB_DIR.joinpath("simulink", "pipeflow_simulink.slx").is_file())
        self.assertTrue(be.SIMSCAPE_DIR.joinpath("tests", "run_phase7_tests.m").is_file())

    def test_shipped_visual_outputs_exist(self):
        gp = list((be.GNUPLOT_DIR / "output" / "png").glob("*.png"))
        p7 = list((be.SIMSCAPE_DIR / "output" / "figures").glob("*.png"))
        self.assertGreaterEqual(len(gp), 1)
        self.assertGreaterEqual(len(p7), 4)

    def test_engine_status_is_nonempty(self):
        status = be.engine_status()
        for name in ("Python", "GNUplot", "MATLAB", "Simulink", "Simscape"):
            self.assertTrue(status[name])

    def test_async_command_runner(self):
        runner = be.Runner()
        self.assertTrue(runner.start_command(
            "Phase8 smoke test",
            [sys.executable, "-c", "print('EXTERNAL_RUNNER_OK')"],
            Path(__file__).resolve().parent,
        ))
        deadline = time.time() + 15
        messages = []
        while time.time() < deadline:
            try:
                messages.append(runner.q.get(timeout=0.1))
            except Exception:
                pass
            if not runner.busy and any(k == "done" for k, _ in messages):
                break
        self.assertTrue(any("EXTERNAL_RUNNER_OK" in msg for kind, msg in messages if kind == "log"))
        self.assertTrue(any("completed" in msg for kind, msg in messages if kind == "done"))


if __name__ == "__main__":
    unittest.main()
