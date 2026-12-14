# Vars: dat nc tmin tmax fmt out term_name wpx hpx win hin
load 'scripts/common/terminal.gp'
set title 'Phase 3 sensor model (measured\_Pa, leak scenario of Phase 3): five-sensor overlay'
set xlabel 'Time (s)'
set ylabel 'Gauge pressure (kPa)'
set xrange [tmin:tmax]
set key outside right top title 'Sensor'
plot for [i=2:nc] dat using 1:i with lines ls (i-1) title columnheader(i)
