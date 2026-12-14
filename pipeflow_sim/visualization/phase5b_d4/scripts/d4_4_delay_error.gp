# D4-4: delay error by pair. Series 1: |accepted lag| - theoretical delay. Series 2: cross-correlation lag minus D2 onset
# difference (a separate quantity). Dashed lines: +/- half sample. Valid pairs only.
load 'output/tables/d4_vars.gp'
load 'scripts/common/terminal_d4.gp'
D = 'output/tables/d4_error_pairs.dat'
set title "D4-4: delay error by pair (D3-valid pairs)"
set xlabel "sensor pair"
set ylabel "error (ms)"
set style data histograms
set style histogram clustered gap 1
set style fill solid 0.9 border -1
set boxwidth 0.9
set key top right
set label 1 "dashed: +/- half sample (deterministic sensitivity, not a confidence interval)" at graph 0.02, graph 0.05
plot D using 2:xtic(1) title 'measured - theoretical delay' lc rgb '#d95f02', \
     '' using 3 title 'xcorr lag - D2 onset difference' lc rgb '#9db4cf', \
     HALF_MS with lines dt 2 lc rgb '#555555' title '+/- half sample', \
     -HALF_MS with lines dt 2 lc rgb '#555555' notitle
