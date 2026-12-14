function b = baseline_stats(t, x, lo, hi, method)
%BASELINE_STATS  D2 baseline mean/std(ddof=1)/MAD (port of detection.baseline_stats).
if nargin<5, method = 'std'; end
t = t(:); x = x(:); m = (t >= lo-1e-12) & (t <= hi+1e-12); v = x(m);
if numel(v) < 2, error('pipeflow:baseline','baseline window holds %d sample(s); sigma undefined',numel(v)); end
b.mean = mean(v); b.std = std(v,0); b.mad = 1.4826*median(abs(v-median(v)));
if strcmp(method,'std'), b.sigma = b.std; else, b.sigma = b.mad; end
b.n = sum(m);
end
