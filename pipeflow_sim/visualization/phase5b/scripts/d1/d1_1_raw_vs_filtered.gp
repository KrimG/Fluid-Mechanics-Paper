# D1-1: raw vs filtered vs simulated true pressure, five sensors stacked.
load 'build/d1_vars.gp'
load 'scripts/common/terminal_d1.gp'
DAT = 'output/tables/d1_timeseries.dat'
set multiplot layout 5,1 title sprintf("D1: raw vs filtered pressure (%s)", FILTER_LABEL) margins 0.09,0.97,0.07,0.92 spacing 0.0,0.025
set xrange [XLO:XHI]
do for [k=1:5] {
  c = 2 + 4*(k-1)
  set ylabel sprintf("S%d, x=%g m (kPa)", k, XS[k])
  if (k==5) { set xlabel "time (s)"; set format x "%g" } else { unset xlabel; set format x "" }
  if (k==1) { set key top right horizontal samplen 2 } else { unset key }
  plot DAT using 1:(column(c))   with lines lc rgb '#9db4cf' lw 1 title 'raw measured', \
       DAT using 1:(column(c+1)) with lines lc rgb '#d95f02' lw 2 title 'filtered', \
       DAT using 1:(column(c+2)) with lines lc rgb '#000000' dt 2 lw 1.5 title 'simulated true'
}
unset multiplot
