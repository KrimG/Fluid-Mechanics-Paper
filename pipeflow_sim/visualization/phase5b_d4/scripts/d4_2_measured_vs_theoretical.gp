# D4-2: measured |delay| versus theoretical delay (separation / declared reference speed), valid pairs only.
load 'output/tables/d4_vars.gp'
load 'scripts/common/terminal_d4.gp'
D = 'output/tables/d4_delay_pairs.dat'
set title "D4-2: measured vs theoretical delay (D3-valid pairs)"
set xlabel "theoretical delay = separation / reference speed (ms)"
set ylabel "measured |delay| (ms)"
set key top left
set label 1 "dashed: half-sample timing-resolution sensitivity (not a confidence interval). Reference speed is a declared simulation parameter." at graph 0.02, graph 0.05
plot x with lines lw 2 lc rgb '#555555' title 'measured = theoretical', \
     x + HALF_MS with lines dt 2 lc rgb '#888888' title '+/- half sample', \
     x - HALF_MS with lines dt 2 lc rgb '#888888' notitle, \
     D using 3:4 with points pt 7 ps 1.6 lc rgb '#d95f02' title 'D3-valid pairs', \
     D using 3:4:1 with labels offset 1,-1 notitle
