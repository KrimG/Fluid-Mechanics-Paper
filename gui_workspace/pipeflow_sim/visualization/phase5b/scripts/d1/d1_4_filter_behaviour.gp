# D1-4: filter magnitude response and noise PSD before/after.
load 'build/d1_vars.gp'
load 'scripts/common/terminal_d1.gp'
set multiplot layout 1,2 title sprintf("D1: filter behaviour (%s)", FILTER_LABEL)
set xlabel "frequency (Hz)"
set xrange [0:100]
set title "magnitude response"
set ylabel "gain (dB)"
set yrange [-80:5]
set arrow 1 from FC,graph 0 to FC,graph 1 nohead dt 3 lc rgb '#555555'
plot 'output/tables/d1_response.dat' using 1:2 with lines lw 2 lc rgb '#1b9e77' title 'causal  |H|', \
     'output/tables/d1_response.dat' using 1:3 with lines lw 2 lc rgb '#d95f02' title 'zero-phase  |H|^2', \
     -3.0103 with lines dt 2 lc rgb '#888888' title '-3 dB', \
     -6.0206 with lines dt 4 lc rgb '#888888' title '-6 dB'
unset arrow 1
set title "noise PSD (simulated noise component)"
set ylabel "PSD (Pa^2/Hz)"
set logscale y
set yrange [*:*]
plot 'output/tables/d1_psd.dat' using 1:2 with lines lw 2 lc rgb '#9db4cf' title 'raw noise', \
     'output/tables/d1_psd.dat' using 1:3 with lines lw 2 lc rgb '#d95f02' title 'residual after filter'
unset logscale y
unset multiplot
