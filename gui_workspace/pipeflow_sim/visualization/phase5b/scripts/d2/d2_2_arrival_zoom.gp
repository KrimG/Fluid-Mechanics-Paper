# D2-2: zoom around the predicted arrival at each sensor.
load 'build/d2_vars.gp'
load 'scripts/common/terminal_d1.gp'
DAT = 'output/tables/d2_timeseries.dat'
set multiplot layout 2,3 title "D2: first-arrival region (raw, filtered, true; baseline-subtracted)" margins 0.07,0.97,0.08,0.92 spacing 0.07,0.10
set format x "%g"
set xlabel "time (s)"; set ylabel "pressure change (kPa)"
do for [k=1:5] {
  c = 2 + 3*(k-1)
  set xrange [ZLO[k]:ZHI[k]]
  set title sprintf("S%d, x=%g m", k, XS[k])
  if (k==1) { set key top left samplen 2 } else { unset key }
  set arrow 1 from PRED[k],graph 0 to PRED[k],graph 1 nohead dt 2 lw 1.5 lc rgb '#555555'
  if (ONSF[k] >= 0) { set arrow 2 from ONSF[k],graph 0 to ONSF[k],graph 1 nohead lw 2 lc rgb '#d95f02' } else { unset arrow 2 }
  if (ONST[k] >= 0) { set arrow 3 from ONST[k],graph 0 to ONST[k],graph 1 nohead lw 2 dt 3 lc rgb '#000000' } else { unset arrow 3 }
  plot DAT using 1:(column(c+1)) with lines lc rgb '#9db4cf' lw 1 title 'raw', \
       DAT using 1:(column(c))   with lines lc rgb '#d95f02' lw 2 title 'filtered', \
       DAT using 1:(column(c+2)) with lines lc rgb '#000000' dt 2 lw 1.5 title 'true', \
       THR[k]  with lines lc rgb '#1b9e77' dt 3 lw 1.5 title 'threshold', \
       -THR[k] with lines lc rgb '#1b9e77' dt 3 lw 1.5 notitle
  unset arrow 1
  unset arrow 2
  unset arrow 3
}
unset multiplot
