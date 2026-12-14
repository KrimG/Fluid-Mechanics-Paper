"""Export sensor-chain, D2, D3/D4 and D5 (corrected echo estimator) reference vectors from the UNMODIFIED Python project.
Usage: python export_detection_reference.py <Phase5>/pipeflow_sim <out_dir>"""
import sys, os, json
import numpy as np
from scipy.io import savemat
src, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, src)
sys.path.insert(0, os.path.join(src, "visualization", "phase5b_d5_corr1"))
sys.path.insert(0, os.path.join(src, "visualization", "phase5b"))
sys.path.insert(0, os.path.join(src, "visualization", "phase5b_d3"))
sys.path.insert(0, os.path.join(src, "visualization", "phase5b_d4"))
from pipeflow_d5corr.simulate import true_pressure, SensorChain, XS, SPEC
from pipeflow_d5corr.estimator import EchoScanner, shape
from pipeflow_diagnostics.detection import baseline_stats, detect_events
from pipeflow_d3.correlation import feature, ncc_curve, analyse_peak
from pipeflow_d4.time_delay_estimation import parabolic_peak
from sensors.pressure_sensor import measure
from sensors import sensor_calibration as cal
from sensors.sensor_noise import gaussian_noise
os.makedirs(out, exist_ok=True)

t, P = true_pressure(400.0, 0.005, True, 4.0)
t0, P0 = true_pressure(400.0, 0.005, False, 4.0)
# ---- sensor chain with explicit python draws (MATLAB cannot reproduce numpy PCG64 streams)
seed = 2024
calib = np.array([cal.draw_calibration(SPEC.accuracy_Pa, SPEC.full_scale, [seed, k, 1]) for k in range(5)])
noise = np.array([gaussian_noise(len(t), SPEC.noise_std_Pa, [seed, k, 2]) for k in range(5)])
meas = np.array([measure(t, P[k], SPEC, calib[k, 0], calib[k, 1], [seed, k, 2], 0.0)["measured_Pa"].to_numpy() for k in range(5)])
dyn = np.array([measure(t, P[k], SPEC, calib[k, 0], calib[k, 1], [seed, k, 2], 0.0)["dynamic_output_Pa"].to_numpy() for k in range(5)])
savemat(os.path.join(out, "ref_sensor_chain.mat"), dict(t=t, P=P, calib=calib, noise=noise, measured=meas, dynamic=dyn,
        spec=np.array([SPEC.p_min_Pa, SPEC.p_max_Pa, SPEC.noise_std_Pa, SPEC.tau_s, SPEC.bits, SPEC.fs_Hz, SPEC.accuracy_Pa, SPEC.full_scale])))
# ---- D5 corrected estimator, noise-free (deterministic) and noisy via the chain
chain = SensorChain(seed)
rec_t = chain.record(t, P, 1000.0, 11); rec_r = chain.record(t0, P0, 1000.0, 12, n_average=10)
res = {}
for tag, (a, b) in dict(noisefree=(P, P0), noisy=(rec_t, rec_r)).items():
    sc = EchoScanner(t, a, b, np.array(XS), 1000.0, 1000.0, 1.0)
    e = sc.estimate()
    res[tag] = dict(x_hat=e["x_hat"], gain_Pa=e["gain_Pa"], statistic=e["statistic"], P0_Pa=e["P0_Pa"], cost=e["cost"])
savemat(os.path.join(out, "ref_d5_echo.mat"), dict(t=t, P_test=P, P_ref=P0, rec_test=rec_t, rec_ref=rec_r, xs=np.array(XS),
        nf_xhat=res["noisefree"]["x_hat"], nf_gain=res["noisefree"]["gain_Pa"], nf_stat=res["noisefree"]["statistic"], nf_cost=res["noisefree"]["cost"],
        ny_xhat=res["noisy"]["x_hat"], ny_gain=res["noisy"]["gain_Pa"], ny_stat=res["noisy"]["statistic"], ny_cost=res["noisy"]["cost"]))
# ---- D2 events on one noisy record (S3), baseline 0-0.5 s, 5 sigma
x = rec_t[2]
bs = baseline_stats(t, x, 0.0, 0.5, "std"); xbs = x - bs["mean"]
ev = detect_events(t, xbs, 5.0 * bs["sigma"], 3, 0.05, 0.5, 0.5)
evm = np.array([[e["onset_s"], e["peak_time_s"], e["peak_amp_Pa"], e["end_s"], 1.0 if e["sign"] == "+" else -1.0] for e in ev]) if ev else np.zeros((0, 5))
savemat(os.path.join(out, "ref_d2.mat"), dict(t=t, x=x, base_mean=bs["mean"], base_std=bs["std"], base_mad=bs["mad"], events=evm))
# ---- D3 correlation + D4 parabola (noise-free S4 -> S5 derivative features)
dt = float(t[1] - t[0]); fa, fb = feature(P[3], dt), feature(P[4], dt)
i0 = int(round(1.2 / dt)); n = 60; mlag = 40
lags, rho = ncc_curve(fa, fb, i0, n, mlag, np.ones(len(t), bool))
pk = analyse_peak(lags, rho, dt, 0.1)
pp = parabolic_peak(lags * dt, rho)
savemat(os.path.join(out, "ref_d3d4.mat"), dict(t=t, fa=fa, fb=fb, i0=i0 + 1, n=n, mlag=mlag, lags=lags, rho=rho,
        lag_s=pk["lag_s"], peak_corr=pk["peak_corr"], second_corr=pk["second_corr"], pp_lag=pp["lag_s"], pp_status=pp["status"], dt=dt))
print("sensor/D2/D3/D4/D5 reference exported; D5 noise-free x_hat =", res["noisefree"]["x_hat"], " noisy =", res["noisy"]["x_hat"], " events:", len(ev))
