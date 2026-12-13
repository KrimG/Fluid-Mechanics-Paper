"""
PIPEFLOW SIM - Phase 4 controlled baseline (no GUI, no GNUplot).
  python run_phase4.py [--input output_sensors/sensor_observable.csv] [--outdir output_phase4]
                       [--skip-validation]
Exit code 1 if any validation row is FAIL.
"""
import argparse, json, os, platform, sys, time
import numpy as np
import pandas as pd
import scipy
from sensors.phase4.data_loader import load_priors, load_observable
from sensors.phase4.forward_model import build_library
from sensors.phase4.leak_localization import Localizer
from sensors.phase4 import localization_validation as val


def flat(r):
    d = {k: v for k, v in r.items() if k not in ("profile", "ci", "minima", "gain_hat", "offset_hat_Pa")}
    d["ci_95"] = ";".join(f"{a:.2f}:{b:.2f}" for a, b in r["ci"])
    d["local_minima_x_dJ"] = ";".join(f"{a:.1f}:{b:.2f}" for a, b in r["minima"])
    d["gain_hat"] = ";".join(f"{v:.5f}" for v in r["gain_hat"])
    d["offset_hat_Pa"] = ";".join(f"{v:.0f}" for v in r["offset_hat_Pa"])
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="output_sensors/sensor_observable.csv")
    ap.add_argument("--config", default="config/phase4_default.json")
    ap.add_argument("--validation-config", default="config/phase4_validation.json")
    ap.add_argument("--outdir", default="output_phase4")
    ap.add_argument("--skip-validation", action="store_true",
                    help="estimate only; the detection threshold is still calibrated on no-leak simulations")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.outdir, exist_ok=True)
    out = lambda n: os.path.join(a.outdir, n)
    priors = load_priors(a.config)
    t, xs, y, names = load_observable(a.input, priors["sensor"]["fs_Hz"], priors["record_s"])
    print(f"[phase4] building candidate library for sensors at {xs.tolist()} m ...", flush=True)
    loc = Localizer(priors, build_library(priors, xs, t), xs, t)
    loc.threshold, _ = val.calibrate_threshold(loc, priors, a.validation_config)
    print(f"[phase4] detection threshold = {loc.threshold:.2f}  ({time.time()-t0:.0f} s)", flush=True)

    r = loc.estimate(y)                                  # observable data only
    pd.DataFrame([flat(r)]).to_csv(out("leak_localization_results.csv"), index=False)
    pd.DataFrame({"x_m": r["profile"][0], "delta_J": r["profile"][1]}).to_csv(out("cost_profile.csv"), index=False)
    print(f"[phase4] input data: status={r['status']} x_hat={r['x_hat_m']:.1f} m 95%={r['ci']} "
          f"d(Cd=0.62)={r['d_hat_mm_at_Cd']:.2f} mm corr(x,k)={r['corr_x_k']:.2f} fit={r['fit_ratio']:.3f}")
    with open(out("run_config.json"), "w") as fh:
        json.dump(dict(input=a.input, priors=priors, validation=json.load(open(a.validation_config)),
                       detection_threshold=loc.threshold,
                       software=dict(python=platform.python_version(), numpy=np.__version__,
                                     scipy=scipy.__version__, pandas=pd.__version__)), fh, indent=2)
    if a.skip_validation:
        return 0
    trials, metrics, rows = val.run_baseline(loc, priors, a.validation_config)
    supplied = val.evaluate_supplied(r) if a.input == ap.get_default("input") else []
    checks = pd.DataFrame(val.unit_checks() + rows + supplied)
    trials.to_csv(out("validation_trials.csv"), index=False)
    metrics.to_csv(out("localization_metrics.csv"), index=False)
    checks.to_csv(out("phase4_validation_results.csv"), index=False)
    try:
        from sensors.phase4.plots import make_all
        make_all(a.outdir)
    except ImportError as e:
        print("[phase4] plots skipped:", e)
    print(checks[["test", "quantity", "value", "status"]].to_string(index=False))
    print(metrics.round(2).to_string(index=False))
    print(f"[phase4] total {time.time()-t0:.0f} s")
    return int((checks.status == "FAIL").any())


if __name__ == "__main__":
    sys.exit(main())
