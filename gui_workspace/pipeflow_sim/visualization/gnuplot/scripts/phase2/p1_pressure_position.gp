# Vars: dat nc fmt out term_name wpx hpx win hin
load 'scripts/common/terminal.gp'
set title 'Phase 2 (MOC, leak at 400 m): gauge pressure along the pipeline'
set xlabel 'Pipeline position x (m)'
set ylabel 'Gauge pressure (kPa)'
set xrange [0:1000]
set key outside right top title 'Time'
plot for [i=2:nc] dat using 1:i with lines ls (i-1) title columnheader(i)
