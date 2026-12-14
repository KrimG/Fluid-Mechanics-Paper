# D2-3: first-arrival onset minus predicted arrival, and signed amplitude (filtered vs true).
load 'build/d2_vars.gp'
load 'scripts/common/terminal_d1.gp'
BAR = 'output/tables/d2_summary_bars.dat'
set style data histograms
set style histogram clustered gap 1
set style fill solid 0.9 border -1
set boxwidth 0.9
set multiplot layout 1,2 title sprintf("D2: first arrival, threshold = %g sigma", KSIG)
set title "detected onset minus predicted arrival"
set ylabel "ms"
set yrange [0:*]
plot BAR using 2:xtic(1) title 'filtered' lc rgb '#d95f02', '' using 3 title 'raw' lc rgb '#9db4cf', '' using 4 title 'true' lc rgb '#555555'
set title "signed amplitude within 0.5 s after onset"
set ylabel "kPa"
set yrange [0:*]
plot BAR using 5:xtic(1) title 'filtered' lc rgb '#d95f02', '' using 6 title 'true' lc rgb '#555555'
unset multiplot
