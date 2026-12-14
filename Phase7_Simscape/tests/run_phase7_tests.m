function T = run_phase7_tests()
%RUN_PHASE7_TESTS  Phase 7 automated tests. Statuses: PASS / FAIL / BLOCKED (never silently skipped).
%   Run from anywhere:  T = run_phase7_tests();    Results: output/phase7_test_results.csv, MAT, CSV series, PNGs.
here = fileparts(mfilename('fullpath')); root7 = fileparts(here); addpath(fullfile(root7,'simscape'));
[~,root6] = p7_paths(); cfg = jsondecode(fileread(fullfile(root7,'config','phase7_default_config.json'))); tol = cfg.tolerances;
out = fullfile(root7,'output'); if ~isfolder(out), mkdir(out); end
rows = {}; p0 = load_config(fullfile(root6,'config','default_config.json')); g = []; 
hasSim = license('test','Simulink') && license('test','Simscape');
% ---- T01 geometry (no Simscape needed)
try
    g = phase7_geometry(p0); e = [];
    chk = [abs(g.edges(end)-1000)<1e-9, abs(g.D-0.2)<1e-12, g.n_segments*g.Lseg==1000, ...
           isequal(g.sensors_x,[100 300 500 700 900]), abs(g.x_leak-400)<1e-12, ...
           isequal(g.sensor_edge_index,[3 7 11 15 19]), g.leak_edge_index==9, g.moc_cols(g.leak_edge_index)==p0.j_leak+1, ...
           abs(g.volume-pi*0.2^2/4*1000)<1e-9];
    rows = rec(rows,'T01','Geometry dims/positions',tf(all(chk)),sprintf('checks=%s',mat2str(chk)));
catch ME, rows = rec(rows,'T01','Geometry dims/positions','FAIL',ME.message); end
% ---- T02/T03 library + model construction + compile
built = false;
if ~hasSim
    rows = rec(rows,'T02','Component library build (ssc_build)','BLOCKED','Simulink/Simscape license missing');
    rows = rec(rows,'T03','Model construction + compile','BLOCKED','Simulink/Simscape license missing');
else
    try, p7_ensure_library(); rows = rec(rows,'T02','Component library build (ssc_build)','PASS','Phase7_lib.slx built');
    catch ME, rows = rec(rows,'T02','Component library build (ssc_build)','FAIL',strrep(getReport(ME,'extended','Hyperlinks','off'),newline,' | ')); end
    try
        p = hydraulic_parameters(p0); info = p7_build_network(p,'p7_construct'); %#ok<NASGU>
        set_param('p7_construct','SimulationCommand','update'); close_system('p7_construct',0); built = true;
        rows = rec(rows,'T03','Model construction + compile','PASS','built; diagram update (compile) succeeded, no unresolved connections');
    catch ME, rows = rec(rows,'T03','Model construction + compile','FAIL',ME.message); try, close_system('p7_construct',0); catch, end, end
end
% ---- scenario runs
spec = {'A_noleak_static',struct('leak_enabled',false,'valve_closure_time',NaN);
        'B_leak_static',  struct('leak_enabled',true,'valve_closure_time',NaN);
        'C_noleak_valve', struct('leak_enabled',false);
        'D_leak_valve',   struct()};
R = struct(); err = struct();
for k = 1:size(spec,1)
    lab = spec{k,1};
    if ~built, err.(lab) = 'BLOCKED: model construction/compile failed or unavailable'; continue; end
    try, R.(lab) = p7_run_case(lab,spec{k,2}); catch ME, err.(lab) = ['FAIL: ' ME.message]; end
end
% ---- T05 case A
rows = case_row(rows,'T05','No-leak static (Test A)','A_noleak_static',R,err,@(r) static_checks(r,tol));
rows = case_row(rows,'T06','Default leak static (Test B)','B_leak_static',R,err,@(r) leak_checks(r,tol));
rows = case_row(rows,'T07','Valve transient (Test C)','C_noleak_valve',R,err,@(r) valve_checks(r,tol));
rows = case_row(rows,'T08','Leak transient (Test D)','D_leak_valve',R,err,@(r) leakT_checks(r,tol));
% ---- T09 sensors
labs = fieldnames(R);
if isempty(labs), rows = rec(rows,'T09','Five sensor outputs valid','BLOCKED','no scenario ran');
else
    ok = true; d = '';
    for i = 1:numel(labs), r = R.(labs{i}); v = size(r.P_sensors,2)==5 && all(isfinite(r.P_sensors),'all') && numel(r.t)>10;
        ok = ok && v; d = [d sprintf('%s:%d ',labs{i},v)]; end %#ok<AGROW>
    rows = rec(rows,'T09','Five sensor outputs valid',tf(ok),d);
end
% ---- T10 mass balance, T11 stability
if isempty(labs)
    rows = rec(rows,'T10','Mass balance','BLOCKED','no scenario ran'); rows = rec(rows,'T11','Numerical stability','BLOCKED','no scenario ran');
else
    ok = true; d = ''; ok2 = true; d2 = '';
    for i = 1:numel(labs), r = R.(labs{i}); mb = p7_mass_balance(r); ok = ok && mb.rel <= tol.mass_balance_rel;
        d = [d sprintf('%s rel=%.2e ',labs{i},mb.rel)]; %#ok<AGROW>
        fin = all(isfinite(r.P_nodes),'all') && all(isfinite(r.Q_seg),'all') && all(isfinite([r.Q_in;r.Q_valve;r.Q_leak;r.tau]));
        sv = isempty(r.stop_event) || strcmpi(r.stop_event,'ReachedStopTime'); ok2 = ok2 && fin && sv;
        d2 = [d2 sprintf('%s finite=%d stop=%s ',labs{i},fin,r.stop_event)]; end %#ok<AGROW>
    rows = rec(rows,'T10',sprintf('Mass balance (tol %.0e rel)',tol.mass_balance_rel),tf(ok),d);
    rows = rec(rows,'T11','Numerical stability / convergence',tf(ok2),d2);
end
% ---- T12 Phase 6 comparison report (report-only for transients)
if isfield(R,'D_leak_valve')
    try
        C = p7_compare(R.D_leak_valve,R.D_leak_valve.p); writetable(C.T,fullfile(out,'phase7_vs_phase6_comparison.csv'));
        writetable(C.arrival,fullfile(out,'phase7_vs_phase6_arrival.csv'));
        okc = all(isfinite(C.T.max_abs_err)); 
        rows = rec(rows,'T12','Phase 6 comparison report (report-only, transient)',tf(okc), ...
            sprintf('written; dH_valve Simscape=%.2f m, MOC=%.2f m, Joukowsky=%.2f m',C.Hvalve_rise.simscape_m,C.Hvalve_rise.moc_m,C.Hvalve_rise.joukowsky_m));
        save(fullfile(out,'phase7_comparison.mat'),'C');
    catch ME, rows = rec(rows,'T12','Phase 6 comparison report','FAIL',ME.message); end
else, rows = rec(rows,'T12','Phase 6 comparison report','BLOCKED','case D did not run'); end
% ---- T13 3D visualization
if isfield(R,'D_leak_valve') && ~isempty(g)
    try
        r = R.D_leak_valve; f = phase7_scene(g,r,0.6,'Visible','off');
        pf = findobj(f,'Tag',sprintf('p7_pipe_s%g',50)); pt = findobj(f,'Tag','p7_pipe_s1');
        xs = arrayfun(@(h) [min(h.XData,[],'all') max(h.XData,[],'all')],pt,'UniformOutput',false); xs = vertcat(xs{:});
        rad = max(arrayfun(@(h) max(abs(h.YData),[],'all'),pt));
        okg = numel(pf)==g.n_segments && numel(pt)==g.n_segments && abs(min(xs(:,1)))<1e-9 && abs(max(xs(:,2))-g.L)<1e-9 && abs(rad-g.D/2)<1e-12 ...
              && ~isempty(findobj(f,'Tag','p7_leak')) && ~isempty(findobj(f,'Tag','p7_valve')) && ~isempty(findobj(f,'Tag','p7_reservoir'));
        close(f); files = phase7_make_figures(g,r,fullfile(out,'figures'));
        rows = rec(rows,'T13','3D visualization (geometry + results)',tf(okg && all(isfile(files))),sprintf('%d PNG written; pipe x-extent and true-scale radius checked',numel(files)));
    catch ME, rows = rec(rows,'T13','3D visualization (geometry + results)','FAIL',ME.message); end
else, rows = rec(rows,'T13','3D visualization (geometry + results)','BLOCKED','case D or geometry unavailable'); end
% ---- outputs
T = cell2table(rows,'VariableNames',{'id','test','status','detail'}); disp(T);
writetable(T,fullfile(out,'phase7_test_results.csv')); save(fullfile(out,'phase7_results.mat'),'R','err','T','tol');
fn = fieldnames(R);
for i = 1:numel(fn)
    r = R.(fn{i}); moc_t = (0:round(r.p.t_end/r.p.dt))'*r.p.dt; I = @(y) interp1(r.t,y,moc_t,'linear');
    S = array2table([moc_t I(r.Q_in) I(r.Q_valve) I(r.Q_leak) I(r.tau) I(r.P_sensors)],'VariableNames', ...
        [{'t_s','Q_in_m3s','Q_valve_m3s','Q_leak_m3s','tau'} cellstr(strcat('P_',g.sensor_names,'_Pa'))]);
    writetable(S,fullfile(out,sprintf('phase7_%s.csv',fn{i})));
end
fprintf('\nPASS=%d FAIL=%d BLOCKED=%d\n',sum(T.status=="PASS"),sum(T.status=="FAIL"),sum(T.status=="BLOCKED"));
end
function s = tf(c), if c, s = 'PASS'; else, s = 'FAIL'; end, end
function rows = rec(rows,id,name,status,detail), rows(end+1,:) = {id,name,status,detail}; end
function rows = case_row(rows,id,name,lab,R,err,fcn)
if isfield(err,lab), st = 'FAIL'; if startsWith(err.(lab),'BLOCKED'), st = 'BLOCKED'; end, rows = rec(rows,id,name,st,err.(lab)); return; end
try, [ok,d] = fcn(R.(lab)); rows = rec(rows,id,name,tf(ok),d); catch ME, rows = rec(rows,id,name,'FAIL',ME.message); end
end
function [ok,d] = static_checks(r,tol)
C = p7_compare(r,r.p); Q2 = r.st.Q2; drift = max(abs(r.H_nodes-r.H_nodes(1,:)),[],'all');
cons = max(abs(r.Q_in-r.Q_valve-r.Q_leak))/Q2; H = C.T.max_abs_err(1); Qr = C.T.max_rel_err(4);
ok = H<=tol.static_H_abs_m && Qr<=tol.static_Q_rel && drift<=tol.static_H_abs_m && cons<=tol.static_Q_rel;
d = sprintf('maxdH_vs_P6=%.2e m, Q_in rel=%.2e, drift=%.2e m, flow-balance=%.2e',H,Qr,drift,cons);
end
function [ok,d] = leak_checks(r,tol)
[ok0,d0] = static_checks(r,tol); g = r.g; QL = r.Q_leak(end); j = g.leak_edge_index;
dq = (r.Q_seg(end,j-1)-r.Q_seg(end,j)); rel = abs(QL-r.st.Q_leak)/r.st.Q_leak; rel2 = abs(dq-QL)/QL;
ok = ok0 && QL>0 && rel<=tol.static_Q_rel && rel2<=tol.static_Q_rel;
d = sprintf('%s | Q_leak=%.4e (P6 %.4e, rel %.1e), up-down seg flow diff rel %.1e',d0,QL,r.st.Q_leak,rel,rel2);
end
function [ok,d] = valve_checks(r,tol)
tc = r.p.valve_closure_time; mono = all(diff(r.tau)<=1e-9); post = r.t>=tc+0.05; closed = max(abs(r.Q_valve(post)))<1e-6; fin = abs(r.tau(end))<1e-9;
rise = max(r.H_nodes(:,end))-r.H_nodes(1,end); jk = r.p.a*r.p.V0/r.p.g; w = tol.joukowsky_window;
okj = rise>=w(1)*jk && rise<=w(2)*jk; ok = mono && closed && fin && okj;
d = sprintf('tau monotone=%d, Q_valve closed=%d, rise=%.2f m vs Joukowsky %.2f m (window %.1f-%.1f)',mono,closed,rise,jk,w(1),w(2));
end
function [ok,d] = leakT_checks(r,tol)
C = p7_compare(r,r.p); ta = C.arrival.t_arrival_Simscape_s; ordered = all(diff(ta)<0) && all(isfinite(ta));
vary = (max(r.Q_leak)-min(r.Q_leak))>0; nonneg = min(r.Q_leak)>=-1e-9; Hl = r.H_nodes(:,r.g.leak_edge_index);
ok = ordered && vary && nonneg && all(isfinite(Hl));
d = sprintf('arrival S1..S5 [s]=%s ordered=%d, Q_leak range %.3e..%.3e, nonneg=%d',mat2str(ta',4),ordered,min(r.Q_leak),max(r.Q_leak),nonneg);
end
