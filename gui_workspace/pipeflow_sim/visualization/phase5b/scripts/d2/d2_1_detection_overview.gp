# D2-1: baseline-subtracted signals, detection thresholds, detected onsets and predicted arrivals.
load 'build/d2_vars.gp'
load 'scripts/common/terminal_d1.gp'
DAT = 'output/tables/d2_timeseries.dat'
set multiplot layout 5,1 title sprintf("D2: pressure-transient detection, threshold = %g sigma (%s)", KSIG, FILTER_LABEL) margins 0.09,0.97,0.07,0.92 spacing 0.0,0.025
set xrange [XLO:XHI]
do for [k=1:5] {
  c = 2 + 3*(k-1)
  set ylabel sprintf("S%d, x=%g m (kPa)", k, XS[k])
  if (k==5) { set xlabel "time (s)"; set format x "%g" } else { unset xlabel; set format x "" }
  if (k==1) { set key top right horizontal samplen 2 } else { unset key }
  set arrow 1 from PRED[k],graph 0 to PRED[k],graph 1 nohead dt 2 lw 1.5 lc rgb '#555555'
  if (ONSF[k] >= 0) { set arrow 2 from ONSF[k],graph 0 to ONSF[k],graph 1 nohead lw 2 lc rgb '#d95f02' } else { unset arrow 2 }
  plot DAT using 1:(column(c))   with lines lc rgb '#d95f02' lw 1.5 title 'filtered, baseline-subtracted', \
       DAT using 1:(column(c+2)) with lines lc rgb '#000000' dt 2 lw 1 title 'simulated true', \
       THR[k]  with lines lc rgb '#1b9e77' dt 3 lw 1.5 title 'threshold +/-', \
       -THR[k] with lines lc rgb '#1b9e77' dt 3 lw 1.5 notitle, \
       1/0 with lines lc rgb '#555555' dt 2 title 'predicted arrival', \
       1/0 with lines lc rgb '#d95f02' lw 2 title 'detected onset'
  unset arrow 1
  unset arrow 2
}
unset multiplot
