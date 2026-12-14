# D4-1: D3 normalised cross-correlation versus lag for the D3-valid pairs, with the D4 parabolic sub-sample peak.
# Run from visualization/phase5b_d4:  gnuplot -e "fmt='png'; outfile='output/png/d4_1_correlation_vs_lag.png'" scripts/d4_1_correlation_vs_lag.gp
load 'output/tables/d4_vars.gp'
load 'scripts/common/terminal_d4.gp'
CUR = 'output/tables/d4_curves_valid.dat'
PK  = 'output/tables/d4_peaks.dat'
set title "D4-1: cross-correlation versus lag (D3-valid pairs)"
set xlabel "lag t_B - t_A (s)   [negative: B receives earlier]"
set ylabel "normalised correlation"
set key outside right
set xrange [-1.0:1.0]
set label 1 "dots: D4 three-point parabolic peak. Inconclusive S1 pairs are not plotted." at graph 0.02, graph 0.05
plot for [i=0:N_VALID-1] CUR index i using 1:2 with lines lw 2 title NAMES[i+1], \
     PK using 3:4 with points pt 7 ps 1.4 lc rgb '#000000' title 'D4 interpolated peak'
