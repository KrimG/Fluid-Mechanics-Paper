function info = p7_build_network(p, mdl, st)
%P7_BUILD_NETWORK  Build the Simscape pipe network (custom Phase7 components) from Phase 6 parameters.
%   Reservoir -> 20 x PipeSegment -> Valve, Leak branch at x_leak. Initial conditions = Phase 6 steady state.
%   All coefficients are DERIVED from Phase 6 (no tuning): K_leak=p.K_L, Kq_valve=sqrt(Cv0), p_res=rho*g*H_res.
[root7,~] = p7_paths(); g = phase7_geometry(p);
if nargin<3 || isempty(st), st = steady_state(p); end
n = g.n_segments; Lseg = g.Lseg; fmt = @(x) num2str(x,'%.17g');
if bdIsLoaded(mdl), close_system(mdl,0); end
new_system(mdl);
set_param(mdl,'SolverType','Variable-step','Solver','ode23t','StartTime','0','StopTime',fmt(p.t_end), ...
    'MaxStep',fmt(p.dt),'RelTol','1e-6','ReturnWorkspaceOutputs','on');
bPipe = p7_libblock('Phase7.PipeSegment'); bRes = p7_libblock('Phase7.Reservoir');
bVal = p7_libblock('Phase7.Valve'); bLeak = p7_libblock('Phase7.Leak');
bSolv = 'nesl_utility/Solver Configuration'; load_system('nesl_utility');
Res = [mdl '/Res']; add_block(bRes,Res,'Position',[40 100 100 140]);
set_param(Res,'p_res',fmt(p.rho*p.g*st.H(1)));
Seg = cell(1,n);
for k = 1:n
    Seg{k} = sprintf('%s/Seg_%02d',mdl,k);
    add_block(bPipe,Seg{k},'Position',[120+80*(k-1) 100 180+80*(k-1) 140]);
    set_param(Seg{k},'L',fmt(Lseg),'D',fmt(p.D),'rho',fmt(p.rho),'wave',fmt(p.a),'f',fmt(p.f));
    q0 = st.Qb(g.moc_cols(k));                      % flow leaving the segment's start node
    set_param(Seg{k},'q_specify','on','q_priority','High','q',fmt(q0));
    if k >= 2, set_param(Seg{k},'pA_specify','on','pA_priority','High','pA',fmt(p.rho*p.g*st.H(g.moc_cols(k)))); end
    if k == n, set_param(Seg{k},'pB_specify','on','pB_priority','High','pB',fmt(p.rho*p.g*st.H(g.moc_cols(n+1)))); end
end
Val = [mdl '/Valve']; add_block(bVal,Val,'Position',[120+80*n 100 180+80*n 140]);
tc = p.valve_closure_time; closing = ~isnan(tc);
if closing && tc <= 0, error('Phase7:valve','instantaneous closure (Tc<=0) not supported by Phase 7 model'); end
set_param(Val,'Kq',fmt(sqrt(st.Cv0)),'rho',fmt(p.rho),'g',fmt(p.g),'t_start',fmt(p.valve_closure_start), ...
    'Tc',fmt(ifelse(closing,tc,1)),'closing',fmt(double(closing)));
Sol = [mdl '/Solver']; add_block(bSolv,Sol,'Position',[40 30 100 70]);
% Simscape logging params exist only once a Simscape block is in the model
set_param(mdl,'SimscapeLogType','all','SimscapeLogName','simlog_p7','SimscapeLogLimitData','off');
% --- connections ---
hP = @(b) get_param(b,'PortHandles');
join = @(h1,h2) p7_join(mdl,h1,h2);
join(hP(Res).RConn(1), hP(Seg{1}).LConn(1));
for k = 1:n-1, join(hP(Seg{k}).RConn(1), hP(Seg{k+1}).LConn(1)); end
join(hP(Seg{n}).RConn(1), hP(Val).LConn(1));
pS = [hP(Sol).LConn hP(Sol).RConn]; join(pS(1), hP(Res).RConn(1));
if p.leak_enabled
    Lk = [mdl '/Leak']; add_block(bLeak,Lk,'Position',[120+80*(g.leak_edge_index-2) 200 180+80*(g.leak_edge_index-2) 240]);
    set_param(Lk,'Kq',fmt(p.K_L),'rho',fmt(p.rho),'g',fmt(p.g));
    join(hP(Lk).LConn(1), hP(Seg{g.leak_edge_index-1}).RConn(1));
end
info = struct('model',mdl,'g',g,'st',st,'p',p);
end
function y = ifelse(c,a,b), if c, y = a; else, y = b; end, end
