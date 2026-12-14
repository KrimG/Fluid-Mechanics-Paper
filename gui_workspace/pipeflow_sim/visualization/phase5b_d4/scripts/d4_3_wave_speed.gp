# D4-3: apparent wave speed (separation / |accepted delay|) by pair. Bars show the half-sample sensitivity range,
# NOT a confidence interval. Valid pairs only; overlapping pairs are dependent.
load 'output/tables/d4_vars.gp'
load 'scripts/common/terminal_d4.gp'
D = 'output/tables/d4_speed_pairs.dat'
set title "D4-3: apparent wave speed by pair (D3-valid pairs)"
set xlabel "sensor pair"
set ylabel "apparent speed (m/s)"
set xrange [-0.5:N_VALID-0.5]
set key top right
set label 1 "reference 1000 m/s is a declared simulation parameter; error bars: half-sample sensitivity" at graph 0.02, graph 0.05
plot D using 0:2:3:4:xtic(1) with yerrorbars pt 7 ps 1.6 lc rgb '#d95f02' title 'apparent speed', \
     REF_SPEED with lines lw 2 lc rgb '#555555' title 'reference (declared)'
