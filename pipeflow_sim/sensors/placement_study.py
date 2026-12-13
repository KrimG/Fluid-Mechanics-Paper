"""Leak-signature visibility against sensor position. EVALUATION ONLY: it subtracts a no-leak run
and uses the true leak position, neither of which a localization algorithm receives."""
import numpy as np
import pandas as pd
from core.hydraulic_parameters import HydraulicParameters
from core.moc_solver import run_moc


def study(spec, positions=range(50, 1000, 50), closures=(0.5, 0.1), t0=1.0):
    rows = []
    for Tc in closures:
        p = HydraulicParameters(valve_closure_time=Tc, valve_closure_start=t0, t_end=t0 + 2.0)
        a, b = run_moc(p), run_moc(p.replace(leak_enabled=False))
        for x in positions:
            i = int(round(x / p.dx))
            sig = p.rho * 9.81 * ((a.H[:, i] - a.H[0, i]) - (b.H[:, i] - b.H[0, i]))
            direct = np.abs(b.H[:, i] - b.H[0, i]) > 0.1 * p.a * p.V0 / 9.81
            amp = np.abs(sig).max()
            t_d = a.t[np.argmax(direct)]
            t_s = a.t[np.argmax(np.abs(sig) > 0.1 * amp)]
            lag = t_s - t_d
            echo = max(0.0, 2.0 * (i * p.dx - p.x_leak_snapped) / p.a)   # 0 upstream of the leak
            rows.append(dict(closure_s=Tc, x_m=i * p.dx, dist_to_leak_m=i * p.dx - p.x_leak_snapped,
                             dist_to_nearest_boundary_m=min(i * p.dx, p.L - i * p.dx), t_direct_s=t_d,
                             t_signature_s=t_s, lag_s=lag, signature_max_Pa=amp,
                             signature_to_noise_std=amp / spec.noise_std_Pa if spec.noise_std_Pa else np.inf,
                             echo_delay_theory_s=echo, separate_echo=echo > 0,
                             echo_overlaps_front=0 < echo < Tc))
    return pd.DataFrame(rows)


def layout_table(tab, layouts):
    rows = []
    for name, xs in layouts.items():
        for Tc, g in tab.groupby("closure_s"):
            s = g.set_index("x_m").loc[[float(x) for x in xs]]
            rows.append(dict(layout=name, closure_s=Tc, positions_m=";".join(map(str, xs)),
                             min_spacing_m=np.diff(sorted(xs)).min(),
                             direct_arrival_spread_s=np.ptp(s.t_direct_s), signature_arrival_spread_s=np.ptp(s.t_signature_s),
                             min_signature_to_noise=s.signature_to_noise_std.min(),
                             sensors_with_separate_echo=int(s.separate_echo.sum())))
    return pd.DataFrame(rows)


LAYOUTS = {"uniform5": (100, 300, 500, 700, 900), "downstream_pair": (500, 900),
           "upstream_pair": (100, 300), "wide_pair": (100, 900)}
