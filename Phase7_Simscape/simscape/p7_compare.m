function C = p7_compare(r, p)
%P7_COMPARE  Simscape result r vs Phase 6 moc_solver(p). Simscape series are linearly interpolated onto the MOC
%   time grid (dt = p.dt). Reports max abs, max rel (vs max|ref|), RMSE. No pass/fail here.
[~,~] = p7_paths(); moc = moc_solver(p); g = r.g; t = moc.t; cols = g.moc_cols;
I = @(y) interp1(r.t,y,t,'linear');
f = {'H_nodes [m]',     I(r.H_nodes),   moc.H(:,cols);
     'H_sensors [m]',   I(r.H_sensors), moc.H(:,(g.sensor_edge_index-1)*g.moc_stride+1);
     'Q_seg [m3/s]',    I(r.Q_seg),     moc.Qb(:,cols(1:g.n_segments));
     'Q_in [m3/s]',     I(r.Q_in),      moc.Q_in;
     'Q_valve [m3/s]',  I(r.Q_valve),   moc.Q_valve;
     'Q_leak [m3/s]',   I(r.Q_leak),    moc.Q_leak;
     'tau [-]',         I(r.tau),       moc.tau};
nm = strings(0,1); mx = []; rl = []; rm = [];
for k = 1:size(f,1)
    d = f{k,2}-f{k,3}; ref = f{k,3}; nm(end+1,1) = string(f{k,1}); %#ok<AGROW>
    mx(end+1,1) = max(abs(d),[],'all'); rl(end+1,1) = mx(end)/max(max(abs(ref),[],'all'),eps); rm(end+1,1) = sqrt(mean(d.^2,'all')); %#ok<AGROW>
end
C.T = table(nm,mx,rl,rm,'VariableNames',{'quantity','max_abs_err','max_rel_err','rmse'});
% sensor arrival times (first time |dH| exceeds a fraction of its own maximum)
cfg = jsondecode(fileread(fullfile(fileparts(fileparts(mfilename('fullpath'))),'config','phase7_default_config.json')));
fr = cfg.tolerances.arrival_threshold_fraction; ns = numel(g.sensors_x);
ta7 = nan(ns,1); taM = nan(ns,1); Hs7 = f{2,2}; HsM = f{2,3};
for s = 1:ns
    ta7(s) = arrival(t,Hs7(:,s),fr); taM(s) = arrival(t,HsM(:,s),fr);
end
C.arrival = table(string(g.sensor_names(:)),g.sensors_x(:),taM,ta7,ta7-taM,'VariableNames',{'sensor','x_m','t_arrival_MOC_s','t_arrival_Simscape_s','delta_s'});
C.grid = struct('moc_dt_s',p.dt,'moc_reaches',p.N,'simscape_segments',g.n_segments,'simscape_steps',numel(r.t),'t_end_s',p.t_end);
C.Hvalve_rise = struct('simscape_m',max(r.H_nodes(:,end))-r.H_nodes(1,end),'moc_m',max(moc.H(:,end))-moc.H(1,end), ...
    'joukowsky_m',p.a*p.V0/p.g);
end
function ta = arrival(t,h,fr)
d = abs(h-h(1)); thr = fr*max(d); i = find(d>thr,1); if isempty(i) || thr==0, ta = NaN; else, ta = t(i); end
end
