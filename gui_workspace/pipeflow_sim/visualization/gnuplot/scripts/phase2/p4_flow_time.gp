# Vars: dat tmin tmax fmt out term_name wpx hpx win hin
load 'scripts/common/terminal.gp'
set title 'Phase 2 (MOC, leak at 400 m): flow rates'
set xlabel 'Time (s)'
set ylabel 'Flow rate (L/s)'
set xrange [tmin:tmax]
set key outside right top
plot dat using 1:2 with lines ls 1 title 'Reservoir / inlet Q_{in}', \
     dat using 1:3 with lines ls 2 title 'Valve Q_{valve}', \
     dat using 1:4 with lines ls 3 title 'Leak Q_{leak}'
