function [Hi,Qi] = moc_interior(CP,CM,B) %#codegen
%MOC_INTERIOR  Interior nodes Python 1..N-1:  H=(CP+CM)/2, Q=(CP-CM)/(2B).
%   Node Python i uses CP(i) and CM(i+1) in MATLAB indexing. Returns N-1 values.
N = numel(CP);
Hi = 0.5*(CP(1:N-1) + CM(2:N));
Qi = (CP(1:N-1) - CM(2:N))/(2.0*B);
end
