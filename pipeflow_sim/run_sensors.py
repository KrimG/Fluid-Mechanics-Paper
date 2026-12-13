"""
PIPEFLOW SIM - Phase 3 driver (virtual pressure sensors).
  python run_sensors.py [--config config/sensors_default.json] [--outdir output_sensors]
                        [--reaches 200] [--fs HZ] [--skip-tests]
"""
import argparse, json, os, sys
from dataclasses import replace
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc
from sensors.sensor_array import load_config, run_array, OBSERVABLE
from sensors.sensor_metrics import metrics
from sensors import placement_study, sensor_validation

PRE_EVENT_S = 1.0   # valve starts to close here, giving a steady baseline record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/sensors_default.json")
    ap.add_argument("--outdir", default="output_sensors")
    ap.add_argument("--reaches", type=int, default=200)
    ap.add_argument("--fs", type=float)
    ap.add_argument("--skip-tests", action="store_true")
    a = ap.parse_args()
    c = load_config(a.config)
    spec = replace(c["spec"], fs_Hz=a.fs) if a.fs else c["spec"]
    print("[sensors] WARNING:", c.get("warning", ""))
    p = HydraulicParameters(N=a.reaches, valve_closure_start=PRE_EVENT_S, t_end=15.0 + PRE_EVENT_S)
    res = run_moc(p)
    diag, info = run_array(res, spec, c["positions_m"], c["seed"], c["clock_offsets_s"])
    os.makedirs(a.outdir, exist_ok=True)
    out = lambda n: os.path.join(a.outdir, n)
    diag[OBSERVABLE].to_csv(out("sensor_observable.csv"), index=False, float_format="%.10g")
    diag.to_csv(out("sensor_diagnostics.csv"), index=False, float_format="%.10g")
    info.to_csv(out("sensor_truth_table.csv"), index=False)
    m = metrics(diag, spec, PRE_EVENT_S)
    m.to_csv(out("sensor_metrics.csv"), index=False)
    tab = placement_study.study(spec)
    tab.to_csv(out("placement_positions.csv"), index=False)
    placement_study.layout_table(tab, placement_study.LAYOUTS).to_csv(out("placement_layouts.csv"), index=False)
    with open(out("run_config.json"), "w") as fh:
        json.dump(dict(config=a.config, spec=spec.to_dict(), hydraulic=p.to_dict(), seed=c["seed"],
                       positions_m=c["positions_m"], clock_offsets_s=c["clock_offsets_s"]), fh, indent=2)
    print(m[["sensor", "x_m", "rmse_Pa", "rmse_after_baseline_Pa", "max_abs_error_Pa", "snr_raw_dB",
             "snr_after_baseline_dB"]].to_string(index=False))
    nfail = 0
    if not a.skip_tests:
        v = sensor_validation.run_all()
        v.to_csv(out("sensor_validation_results.csv"), index=False)
        print(v[["test", "quantity", "value", "status"]].to_string(index=False))
        print(v.status.value_counts().to_string())
        nfail = int((v.status == "FAIL").sum())
    sys.exit(1 if nfail else 0)


if __name__ == "__main__":
    main()
