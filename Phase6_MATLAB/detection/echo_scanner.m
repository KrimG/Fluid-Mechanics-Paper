function est = echo_scanner(t, record, reference, x_s, L, a, t_vs, pre, lead, grid, sensors)
%ECHO_SCANNER  D5 CORRECTED (orifice-law) echo estimator, port of pipeflow_d5corr/estimator.EchoScanner.estimate.
%   NOT the Stage 0 estimator (Stage 0 failed its 5 ms criterion; that history is kept in the Python reports and
%   is not recomputed or rewritten here). record/reference: (n_sensors x n_samples). No leak truth is used.
if nargin<8 || isempty(pre), pre = [0.0 0.9]; end
if nargin<9 || isempty(lead), lead = 0.05; end
if nargin<10 || isempty(grid), grid = (25.0:1.0:975.0).'; end
grid = grid(:); t = t(:).'; x_s = x_s(:).'; ns = numel(x_s);
assert(isequal(size(record),size(reference)) && size(record,1)==ns && size(record,2)==numel(t),'record/reference must be (n_sensors x n_samples)');
assert(all(isfinite(record(:))) && all(isfinite(reference(:))),'NaN or Infinity in input');
pm = (t >= pre(1)) & (t <= pre(2)); assert(sum(pm)>=5,'pre-event window too short');
P_pre = mean(record(:,pm),2); assert(all(P_pre>0),'steady gauge pressure must be positive');
d = reference - mean(reference(:,pm),2); e = (record - P_pre) - d;
sigma = sqrt(mean(e(:,pm).^2,'all'));
[xs_sorted,o] = sort(x_s);
% Match numpy.interp exactly: linear interpolation inside the sensor span and
% constant endpoint values outside it.  Force column vectors to avoid
% MATLAB interp1 orientation-dependent output shapes.
P0 = interp_clamped(xs_sorted(:), P_pre(o(:)), grid(:));
te = zeros(ns,numel(grid)); tt = te; ee = zeros(ns,1);
for k = 1:ns
    win = (t >= t_vs + (L-x_s(k))/a - lead) & (t < t_vs + (L+x_s(k))/a); assert(sum(win)>=5,'sensor window < 5 samples');
    tw = t(win); ek = e(k,win).';
    s = 2.0*max(x_s(k)-grid,0)/a; c = 2.0*(L-grid)/a;
    first = shp(interp_clamped(t, d(k,:), tw - s), P0);
    copy  = shp(interp_clamped(t, d(k,:), tw - c), P0);
    T = -(first + copy);
    te(k,:) = (T*ek).'; tt(k,:) = sum(T.*T,2).'; ee(k) = ek.'*ek;
end
if nargin<11 || isempty(sensors), sensors = 1:ns; end
TE = sum(te(sensors,:),1).'; TT = sum(tt(sensors,:),1).'; EE = sum(ee(sensors));
g = zeros(size(TT)); m = TT>0; g(m) = max(TE(m),0)./TT(m);
cost = EE - g.*max(TE,0); [~,i] = min(cost);
est = struct('x_hat',grid(i),'gain_Pa',g(i),'statistic',(EE-cost(i))/max(sigma,1.0)^2,'P0_Pa',P0(i),'cost',cost,'grid',grid);
end
function y = shp(dp,P0), y = sqrt(max(1.0 + dp./P0,0)) - 1.0; end
function V = interp_clamped(x, v, xq)
%INTERP_CLAMPED Shape-preserving equivalent of numpy.interp.
% x and v are sample vectors; xq may be any-shaped query array.
% Values outside the sampled interval are clamped to the nearest endpoint.
x = x(:); v = v(:);
assert(numel(x) == numel(v) && numel(x) >= 2, ...
    'interp_clamped:InvalidSamples', 'x and v must be equal-length vectors.');
assert(all(diff(x) > 0), ...
    'interp_clamped:NonMonotonicX', 'Sample coordinates must be strictly increasing.');
qsize = size(xq); q = xq(:);
y = interp1(x, v, q, 'linear', 'extrap');
y(q <= x(1)) = v(1);
y(q >= x(end)) = v(end);
V = reshape(y, qsize);
end
