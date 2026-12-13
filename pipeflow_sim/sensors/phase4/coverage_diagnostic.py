"""Validation-side diagnostic (uses truth): coverage of the 95 % set on fresh seeds, 180 trials per grid.
Run after run_phase4.py:  PYTHONPATH=. python sensors/phase4/coverage_diagnostic.py  (about 4 min)"""
import numpy as np, pandas as pd, warnings, time
from sensors.phase4.data_loader import load_priors, load_observable
from sensors.phase4.forward_model import build_library
from sensors.phase4.leak_localization import Localizer
from sensors.phase4 import localization_validation as V
t0=time.time()
T=pd.read_csv('output_phase4/validation_trials.csv'); L=T[T.case=='leak']
m=L[~L.ci_covers]
print("uncovered cases in the official run:"); print(m[['x_true_m','x_hat_m','error_m','std_x_local_m','ci','fit_ratio']].to_string(index=False))
pr=load_priors('config/phase4_default.json')
t,xs,y,_=load_observable('output_sensors/sensor_observable.csv',200.,6.)
loc=Localizer(pr,build_library(pr,xs,t),xs,t); import json; loc.threshold=json.load(open('output_phase4/run_config.json'))['detection_threshold']
v,spec=V._setup('config/phase4_validation.json')
def study(label,N,positions,n,base):
    out=[]
    for ip,x in enumerate(positions):
        res=V._solve(N,pr,x,0.005)
        for k in range(n):
            r=loc.estimate(V._data(res,spec,list(xs),base+1000*ip+k,pr))
            px,dJ=r['profile']
            out.append((any(a<=x<=b for a,b in r['ci']), r['x_hat_m']-x, (r['x_hat_m']-x)/r['std_x_local_m']))
    a=np.array(out,float)
    print(f"{label}: n={len(a)} coverage={a[:,0].mean():.3f} bias={a[:,1].mean():+.2f} m std={a[:,1].std():.2f} m  std(error/local std)={a[:,2].std():.2f}")
study("same grid N=200, leak on node ",200,[135,265,435,580,710,870],30,700000)
study("fine grid N=1000, off node    ",1000,[137,263,437,581,712,868],30,800000)
