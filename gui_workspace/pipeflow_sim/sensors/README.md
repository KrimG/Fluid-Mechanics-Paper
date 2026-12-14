# Phase 3: virtual pressure sensors

    python run_sensors.py                                   # baseline grid, 200 Hz, tests
    python run_sensors.py --reaches 1000 --fs 1000 --outdir output_sensors_1k
    python run_sensors.py --config config/my_sensor.json

Run from `pipeflow_sim/`. No new dependencies. Exit code 1 if any sensor test FAILs.
Debugging: run from the project root (imports are `core...`/`sensors...`); a rate warning means
fs differs from the solver rate a/dx.

## Sensor: SIMULATION SURROGATE ONLY
Figures come from Festo SPAN-P10R (8035533) data sheet and operating instructions 8035566.
That sensor is rated for **compressed air and inert gases only**. Do not use it on a water rig.
Provenance of every number is in `config/sensors_default.json`. Noise, response time, DAQ
resolution and sampling rate are assumptions.

## Chain
response (tau dp_d/dt + p_d = p) -> p_c = (1+eps) p_d + b + b_T -> sample -> + N(0, sigma^2)
-> range limit -> quantize. Offset b and eps are drawn once per sensor: |b|, |eps FS| <= accuracy/2
(uniform draw and equal split are assumptions).

## Outputs
* `sensor_observable.csv`  time, sensor, position, measured pressure. The ONLY input for Phase 4.
* `sensor_diagnostics.csv` ground truth, every stage, error budget, flags.
* `sensor_truth_table.csv`, `sensor_metrics.csv`, `placement_*.csv`, `sensor_validation_results.csv`, `run_config.json`

`measured_Pa` equals `quantized_Pa`. The range flag refers to the signal at the sensor output
(with noise); the overload flag refers to true pressure.

## Limitations
No anti-alias filter; no temperature drift in time; no hysteresis, nonlinearity, mounting or
tapping-line dynamics; noise is white and independent of fs; the solver rate limits real bandwidth.
The placement study uses a no-leak run and the true leak position, for evaluation only.
