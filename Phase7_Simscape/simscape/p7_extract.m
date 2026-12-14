function r = p7_extract(out, g, p)
%P7_EXTRACT  Read Simscape log (simlog_p7) into plain arrays. Heads in m, pressures Pa (gauge), flows m^3/s.
sl = []; try, sl = out.get('simlog_p7'); catch, end
if isempty(sl), sl = evalin('base','simlog_p7'); end
n = g.n_segments;
[t,~] = unique(sl.Seg_01.q.series.time); nt = numel(t);
assert(abs(t(1))<1e-12 && t(end)>=p.t_end*(1-1e-9),'Phase7:log','Simscape log truncated (t=%.4g..%.4g s, expected 0..%.4g); check SimscapeLogLimitData',t(1),t(end),p.t_end);
Pn = zeros(nt,n+1); Qs = zeros(nt,n);
for k = 1:n
    nm = sprintf('Seg_%02d',k);
    Qs(:,k) = ser(sl.(nm).q,'m^3/s',t); Pn(:,k) = ser(sl.(nm).pA,'Pa',t);
end
Pn(:,n+1) = ser(sl.(sprintf('Seg_%02d',n)).pB,'Pa',t);
r = struct('p',p,'g',g,'t',t,'P_nodes',Pn,'H_nodes',Pn/(p.rho*p.g),'Q_seg',Qs);
r.Q_in = ser(sl.Res.qr,'m^3/s',t); r.Q_valve = ser(sl.Valve.qV,'m^3/s',t); r.tau = ser(sl.Valve.tauv,'1',t);
if p.leak_enabled, r.Q_leak = ser(sl.Leak.qL,'m^3/s',t); else, r.Q_leak = zeros(nt,1); end
r.P_sensors = Pn(:,g.sensor_edge_index); r.H_sensors = r.H_nodes(:,g.sensor_edge_index);
end
function v = ser(node,unit,t)
s = node.series; v = s.values(unit); tt = s.time; v = v(:); [tt,iu] = unique(tt); v = v(iu);
if numel(tt)~=numel(t) || any(tt~=t), v = interp1(tt,v,t,'linear'); end
end
