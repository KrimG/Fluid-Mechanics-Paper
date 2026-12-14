# Common terminal setup for Phase 5B D4.  Expects: fmt ('png'|'pdf'), outfile, and output/tables/d4_vars.gp loaded.
set encoding utf8
if (fmt eq 'png') { set terminal pngcairo size PNG_W,PNG_H enhanced font 'Arial,14' } else { set terminal pdfcairo size PDF_W,PDF_H enhanced font 'Arial,10' }
set output outfile
set grid lc rgb '#dddddd'
set border lc rgb '#555555'
