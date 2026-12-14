"""Run the existing scripts in a workspace copy and locate their results."""
import json, os, queue, shutil, subprocess, sys, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "pipeflow_sim"
WORK = ROOT / "gui_workspace" / "pipeflow_sim"
V = "visualization/"
MATLAB_DIR = ROOT / "Phase6_MATLAB"
SIMSCAPE_DIR = ROOT / "Phase7_Simscape"
GNUPLOT_DIR = SIM / "visualization" / "gnuplot"

def executable(name):
    """Resolve an external executable without assuming it is installed."""
    return shutil.which(name)

def engine_status():
    return {
        "Python": sys.executable,
        "GNUplot": executable("gnuplot") or "Not found on PATH",
        "MATLAB": executable("matlab") or "Not found on PATH",
        "Simulink": "Available through MATLAB" if executable("matlab") else "MATLAB not found",
        "Simscape": "Available through MATLAB" if executable("matlab") else "MATLAB not found",
    }
# label: (command, optional flags)
WORKFLOWS = {
    "Hydraulic solver": (["main.py"], ["--no-plots", "--skip-tests"]),
    "Sensor simulation": (["run_sensors.py"], ["--skip-tests"]),
    "Phase 4 localization": (["run_phase4.py"], ["--skip-validation"]),
    "D1 diagnostics": ([V + "phase5b/run_diagnostics.py", "d1"], ["--causal"]),
    "D2 diagnostics": ([V + "phase5b/run_diagnostics.py", "d2"], ["--causal"]),
    "D3": ([V + "phase5b_d3/run_d3.py"], ["--skip-plots"]),
    "D4 delays": ([V + "phase5b_d4/run_d4.py"], ["--skip-plots"]),
    "D5 echo localization": ([V + "phase5b_d5/run_d5.py"], []),
    "D5 correction 1": ([V + "phase5b_d5_corr1/run_corr1.py"], []),
}

def data_root():
    return WORK if WORK.exists() else SIM

def files(*suffixes):
    base = data_root()
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("*") if p.suffix.lower() in suffixes)

def sensor_defaults():
    return json.loads((SIM / "config/sensors_default.json").read_text(encoding="utf-8"))

def sensor_config(positions, noise, seed):
    """Validate input and return a modified copy of the default sensor config."""
    cfg = sensor_defaults()
    xs = [float(v) for v in positions.split(",")]
    if len(xs) != len(cfg["positions_m"]) or xs != sorted(set(xs)) or xs[0] < 0:
        raise ValueError(f"Enter {len(cfg['positions_m'])} increasing, non-negative positions in metres.")
    if float(noise) < 0 or int(seed) < 0:
        raise ValueError("Noise and seed cannot be negative.")
    cfg.update(positions_m=xs, seed=int(seed))
    cfg["spec"]["noise_std_Pa"] = float(noise)
    return cfg

class Runner:
    def __init__(self):
        self.q, self.proc, self.busy, self.cancelled = queue.Queue(), None, False, False

    def start(self, name, flags=(), extra=()):
        if self.busy:
            return False
        self.busy, self.cancelled, self.proc = True, False, None
        threading.Thread(target=self._run, args=(name, [*flags, *extra]), daemon=True).start()
        return True

    def _run(self, name, args):
        status = "failed"
        try:
            if not WORK.exists():
                self.q.put(("log", "Creating workspace copy (first run only)...\n"))
                tmp = WORK.with_name("_copying")
                shutil.rmtree(tmp, ignore_errors=True)
                shutil.copytree(SIM, tmp, ignore=shutil.ignore_patterns("__pycache__"))
                tmp.rename(WORK)
            if not self.cancelled:
                self.proc = subprocess.Popen(
                    [sys.executable.replace("pythonw", "python"), "-u", *WORKFLOWS[name][0], *args],
                    cwd=WORK, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace", env={**os.environ, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"},
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if self.cancelled:
                    self.proc.terminate()
                for line in self.proc.stdout:
                    self.q.put(("log", line))
                code = self.proc.wait()
                status = "completed" if code == 0 else f"failed (exit code {code})"
        except Exception as e:
            self.q.put(("log", f"ERROR: {e}\n"))
        self.busy = False
        if status.startswith("failed") and name[:2] in ("D3", "D4"):
            self.q.put(("log", "Hint: D3/D4 compare against the shipped baseline. If you re-ran earlier steps, delete the gui_workspace folder and retry.\n"))
        self.q.put(("done", f"{name}: {'cancelled' if self.cancelled else status}"))

    def start_command(self, label, command, cwd):
        """Run a detected external engine without blocking Tk's event loop."""
        if self.busy:
            return False
        self.busy, self.cancelled, self.proc = True, False, None
        threading.Thread(target=self._run_command, args=(label, list(command), Path(cwd)), daemon=True).start()
        return True

    def _run_command(self, label, command, cwd):
        status = "failed"
        try:
            self.q.put(("log", f"[{label}] Working directory: {cwd}\\n$ {' '.join(map(str, command))}\\n"))
            self.proc = subprocess.Popen(
                command, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if self.cancelled:
                self.proc.terminate()
            for line in self.proc.stdout:
                self.q.put(("log", line))
            code = self.proc.wait()
            if self.proc.stdout:
                self.proc.stdout.close()
            status = "completed" if code == 0 else f"failed (exit code {code})"
        except FileNotFoundError as e:
            self.q.put(("log", f"ENGINE NOT FOUND: {e}\\n"))
        except Exception as e:
            self.q.put(("log", f"ERROR: {e}\\n"))
        finally:
            self.busy = False
            self.q.put(("done", f"{label}: {'cancelled' if self.cancelled else status}"))

    def cancel(self):
        self.cancelled = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()   # only the process started here
