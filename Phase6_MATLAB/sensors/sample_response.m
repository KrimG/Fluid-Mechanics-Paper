function [true_t, dyn] = sample_response(t, p, tm, tau)
%SAMPLE_RESPONSE  First-order sensor response at sample instants (port of sensors/sensor_sampling.py).
%   Input is piecewise linear between solver time levels. Returns true pressure at tm and dynamic output at tm.
t = t(:); p = p(:); tm = min(max(tm(:),t(1)),t(end)); true_t = interp1(t,p,tm,'linear');
if tau <= 0, dyn = true_t; return; end
y = p; 
for k = 2:numel(p)
    h = t(k)-t(k-1); al = exp(-h/tau);
    y(k) = al*y(k-1) + (1-al)*p(k-1) + (p(k)-p(k-1))/h*(h - tau*(1-al));
end
% k = searchsorted(t, tm+1e-12, 'right') - 1, clipped to [0, len-2]   (0-based) -> 1-based below
k0 = arrayfun(@(v) find(t <= v, 1, 'last'), tm + 1e-12) - 1;   % number of t<=v, minus 1 (0-based)
k0 = min(max(k0,0), numel(t)-2); k1 = k0 + 1;                  % 1-based index = k0+1
s = tm - t(k1); m = (p(k1+1)-p(k1))./(t(k1+1)-t(k1)); al = exp(-s/tau);
dyn = al.*y(k1) + (1-al).*p(k1) + m.*(s - tau*(1-al));
end
