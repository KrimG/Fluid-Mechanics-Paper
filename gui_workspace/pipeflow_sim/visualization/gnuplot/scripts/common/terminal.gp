# Required variables: fmt ('png'|'pdf'), out, term_name (e.g. pngcairo, pdfcairo, png, pdf)
# Optional: wpx hpx (png) or win hin (pdf)
if (fmt eq 'png') {
  set terminal @term_name size wpx,hpx enhanced font 'sans,16'
} else {
  if (term_name eq 'pdfcairo') { set terminal pdfcairo size win,hin enhanced font 'sans,10' }
  else { set terminal pdf size win,hin enhanced font 'Helvetica,10' }
}
set output out
set encoding utf8
set border lw 1.2
set grid lc rgb '#c8c8c8' lw 0.6
set key box opaque
set style line 1 lc rgb '#1f77b4' lw 2
set style line 2 lc rgb '#d62728' lw 2
set style line 3 lc rgb '#2ca02c' lw 2
set style line 4 lc rgb '#ff7f0e' lw 2
set style line 5 lc rgb '#9467bd' lw 2
set style line 6 lc rgb '#8c564b' lw 2
set style line 7 lc rgb '#17becf' lw 2
set style line 8 lc rgb '#7f7f7f' lw 2
