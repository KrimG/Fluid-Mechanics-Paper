# D1-3: noise and RMSE summary per sensor.
load 'build/d1_vars.gp'
load 'scripts/common/terminal_d1.gp'
BAR = 'output/tables/d1_bars.dat'
set style data histograms
set style histogram clustered gap 1
set style fill solid 0.9 border -1
set boxwidth 0.9
set multiplot layout 1,2 title sprintf("D1: error summary (%s)", FILTER_LABEL)
set ylabel "RMS (Pa)"
set yrange [0:*]
set title "noise component (vs noise-free calibrated signal)"
plot BAR using 2:xtic(1) title 'raw' lc rgb '#9db4cf', '' using 3 title 'filtered' lc rgb '#d95f02'
set title "RMSE vs simulated true pressure (includes calibration bias)"
plot BAR using 4:xtic(1) title 'raw' lc rgb '#9db4cf', '' using 5 title 'filtered' lc rgb '#d95f02'
unset multiplot
