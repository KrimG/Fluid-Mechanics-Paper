function r = analyse_peak(lags, rho, dt, exclusion_s)
%ANALYSE_PEAK  D3 best positive peak, 3-point parabolic refinement, strongest competitor (port of correlation.analyse_peak).
[peak,j] = max(rho,[],'omitnan'); if isnan(peak), error('pipeflow:ncc','no usable lag'); end
at_edge = (j==1) || (j==numel(rho)) || ~(isfinite(rho(j-1)) && isfinite(rho(j+1)));
frac = 0;
if ~at_edge
    den = rho(j-1)-2*rho(j)+rho(j+1);
    if den < 0, frac = min(max(0.5*(rho(j-1)-rho(j+1))/den,-0.5),0.5); end
end
outside = rho; outside(abs(lags-lags(j))*dt <= exclusion_s+1e-12) = NaN;
if any(isfinite(outside)), [second,m] = max(outside,[],'omitnan'); sl = lags(m)*dt; else, second = NaN; sl = NaN; end
r = struct('lag_s',(lags(j)+frac)*dt,'peak_corr',peak,'at_edge',at_edge,'second_corr',second,'second_lag_s',sl);
end
