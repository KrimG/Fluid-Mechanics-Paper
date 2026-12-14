function r = round_half_even(x)
%ROUND_HALF_EVEN  Python round() semantics (banker's rounding); MATLAB round() is half-away-from-zero.
r = round(x);
tie = abs(x-fix(x))==0.5;
r(tie) = 2*round(x(tie)/2);
end
