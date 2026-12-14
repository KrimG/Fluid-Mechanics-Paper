function ev = detect_events(t, xbs, thr, min_samples, merge_gap_s, search_from_s, amp_window_s)
%DETECT_EVENTS  D2 threshold-based transient arrival detection (port of detection.detect_events).
%   Original thresholds are inputs; nothing is tuned here. Detections are pressure transients, NOT confirmed leaks.
t = t(:); xbs = xbs(:);
if ~(isfinite(thr) && thr > 0), error('pipeflow:thr','threshold must be finite and positive'); end
dt = t(2)-t(1); allowed = t >= search_from_s-1e-12; ev = struct('sign',{},'onset_s',{},'end_s',{},'peak_time_s',{},'peak_amp_Pa',{},'win_amp_Pa',{},'n_samples',{});
for sgn = [1 -1]
    runs = find_runs((sgn*xbs > thr) & allowed);
    runs = runs((runs(:,2)-runs(:,1)+1) >= min_samples,:);
    merged = zeros(0,2);
    for r = 1:size(runs,1)
        a = runs(r,1); b = runs(r,2);
        if ~isempty(merged) && t(a)-t(merged(end,2)) <= merge_gap_s+1e-12, merged(end,2) = b; else, merged(end+1,:) = [a b]; end %#ok<AGROW>
    end
    y = sgn*xbs;
    for r = 1:size(merged,1)
        a = merged(r,1); b = merged(r,2);
        if a > 1 && y(a-1) < thr && y(a) > y(a-1), t_on = t(a-1) + dt*(thr-y(a-1))/(y(a)-y(a-1)); else, t_on = t(a); end
        [~,kk] = max(y(a:b)); k = a+kk-1;
        w = t(a:b) <= t_on + amp_window_s + 1e-12; yy = y(a:b); yy(~w) = -inf; [~,kw] = max(yy); kw = a+kw-1;
        e.sign = sgn; e.onset_s = t_on; e.end_s = t(b); e.peak_time_s = t(k); e.peak_amp_Pa = xbs(k); e.win_amp_Pa = xbs(kw); e.n_samples = b-a+1;
        ev(end+1) = e; %#ok<AGROW>
    end
end
[~,o] = sort([ev.onset_s]); ev = ev(o);
end
function runs = find_runs(flag)
d = diff([0; double(flag(:)); 0]); runs = [find(d==1), find(d==-1)-1];
if isempty(runs), runs = zeros(0,2); end
end
