# Vars: dat fmt out term_name wpx hpx win hin v1 v2
load 'scripts/common/terminal.gp'
set title 'Phase 2 (MOC): gauge pressure P(x,t)'
set xlabel 'Position x (m)' offset 0,-1
set ylabel 'Time t (s)' offset 2,-1
set zlabel 'Gauge pressure (kPa)' rotate parallel offset -1,0
set view v1,v2
set autoscale xfix
set autoscale yfix
set pm3d depthorder
set palette defined (0 '#313695', 0.25 '#74add1', 0.5 '#ffffbf', 0.75 '#f46d43', 1 '#a50026')
set cblabel 'kPa'
unset key
set ticslevel 0
splot dat using 1:2:3 with pm3d
