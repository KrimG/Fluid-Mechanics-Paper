function [lags, rho] = ncc_curve(lead, follow, i0, n, max_lag_n, follow_valid)
%NCC_CURVE  D3 normalised cross-correlation. i0 is 1-based start index of the template window.
%   Lag sign for ordered pair (A,B): lag = t_B - t_A. NOT a leak position.
lead = lead(:); follow = follow(:); tmpl = lead(i0:i0+n-1);
lags = (-max_lag_n:max_lag_n).'; rho = nan(size(lags));
for j = 1:numel(lags)
    a = i0 + lags(j);
    if a >= 1 && a+n-1 <= numel(follow) && all(follow_valid(a:a+n-1)), rho(j) = pearson(tmpl, follow(a:a+n-1)); end
end
end
function r = pearson(u,v)
u = u-mean(u); v = v-mean(v); den = sqrt((u'*u)*(v'*v)); if den>0, r = (u'*v)/den; else, r = 0; end
end
