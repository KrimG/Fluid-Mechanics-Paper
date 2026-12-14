# D1-2: zoom around the largest filtered peak of each sensor (window chosen from the filtered MEASURED signal only).
load 'build/d1_vars.gp'
load 'scripts/common/terminal_d1.gp'
DAT = 'output/tables/d1_timeseries.dat'
set multiplot layout 2,3 title "D1: peak region, raw vs filtered vs noise-free calibrated vs simulated true" margins 0.07,0.97,0.08,0.92 spacing 0.07,0.10
set format x "%g"
set xlabel "time (s)"; set ylabel "pressure (kPa)"
do for [k=1:5] {
  c = 2 + 4*(k-1)
  set xrange [PKLO[k]:PKHI[k]]
  set title sprintf("S%d, x=%g m", k, XS[k])
  if (k==1) { set key bottom right samplen 2 } else { unset key }
  plot DAT using 1:(column(c))   with lines lc rgb '#9db4cf' lw 1 title 'raw', \
       DAT using 1:(column(c+1)) with lines lc rgb '#d95f02' lw 2 title 'filtered', \
       DAT using 1:(column(c+3)) with lines lc rgb '#1b9e77' dt 3 lw 2 title 'calibrated (noise-free)', \
       DAT using 1:(column(c+2)) with lines lc rgb '#000000' dt 2 lw 1.5 title 'true'
}
unset multiplot
