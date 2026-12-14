# Vars: dat nc tmin tmax fmt out term_name wpx hpx win hin
load 'scripts/common/terminal.gp'
set multiplot layout (nc-1),1 title 'Phase 3 sensor model (measured\_Pa, Phase 3 scenario): stacked sensor panels' margins 0.09,0.97,0.10,0.92 spacing 0,0.02
set xrange [tmin:tmax]
set key top left box opaque
set ylabel 'P (kPa)'
unset xlabel
set format x ''
do for [i=2:nc] {
  if (i==nc) { set format x '%g'; set xlabel 'Time (s)' }
  plot dat using 1:i with lines ls (i-1) title columnheader(i)
}
unset multiplot
