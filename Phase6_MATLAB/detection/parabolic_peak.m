function out = parabolic_peak(lags, rho)
%PARABOLIC_PEAK  D4 three-point parabolic sub-sample peak (port of time_delay_estimation.parabolic_peak).
%   status: 'interpolated' | 'boundary' | 'degenerate'. D3 remains authoritative for pair validity.
lags = lags(:); rho = rho(:);
if numel(lags)<3 || ~all(isfinite(lags)) || any(isinf(rho)) || ~any(isfinite(rho)), error('pipeflow:curve','curve cannot be interpreted'); end
d = diff(lags);
if all(d>0), x = lags; y = rho; elseif all(d<0), x = flipud(lags); y = flipud(rho); else, error('pipeflow:curve','lag axis must be strictly monotonic'); end
[~,j] = max(y,[],'omitnan');
out = struct('status','','grid_index',j-1,'grid_lag_s',x(j),'lag_s',x(j),'peak_corr_grid',y(j),'offset_s',0,'interpolated',false);
if j==1 || j==numel(x) || ~(isfinite(y(j-1)) && isfinite(y(j+1))), out.status = 'boundary'; return; end
x0=x(j-1);x1=x(j);x2=x(j+1); y0=y(j-1);y1=y(j);y2=y(j+1); u0=x0-x1; u2=x2-x1; det_=u0*u2*(u2-u0);
b = ((y0-y1)*u2^2 - (y2-y1)*u0^2)/det_; a = (u0*(y2-y1) - u2*(y0-y1))/det_;
if ~(a<0), out.status = 'degenerate'; return; end
xv = x1 + (-b/(2*a));
if ~(x0<=xv && xv<=x2), out.status = 'degenerate'; return; end
out.status = 'interpolated'; out.lag_s = xv; out.offset_s = xv-x(j); out.interpolated = true;
end
