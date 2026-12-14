function mdl = build_pipeflow_simulink(cfg, mdl, outdir)
%BUILD_PIPEFLOW_SIMULINK  Programmatically build the native Simulink model pipeflow_simulink.slx.
%   mdl = build_pipeflow_simulink()                         default config, writes simulink/pipeflow_simulink.slx
%   mdl = build_pipeflow_simulink(cfgFile, 'name', outdir)
%
% The model is a FIXED-STEP DISCRETE system (Courant = 1): one Simulink step = one MOC time step dt = dx/a.
% Per-step arithmetic lives in MATLAB Function blocks that call the SAME core/*.m functions as moc_solver.m
% (moc_characteristics, moc_interior, leak_node, reservoir_boundary, valve_boundary, valve_opening), so the
% scientific logic is single-sourced and traceable. Parameters are embedded as literals at build time;
% re-run this script after changing the configuration.
%
% Signal conventions (column vectors, MATLAB 1-based; element k = Python node k-1):
%   x = [H; Qa; Qb]  (3(N+1) x 1) state at time level k, held by Unit Delay 'State Memory'.
% Requires: MATLAB + Simulink (R2019b+ recommended). No other toolboxes. (MATLAB Coder is NOT required;
% MATLAB Function blocks run in the interpreter-free Simulink engine but need a supported C/C++ compiler
% only if 'Simulation target' code generation is used: run `mex -setup` once if Simulink asks.)
here = fileparts(mfilename('fullpath')); root = fileparts(here); addpath(genpath(root));
if nargin<1 || isempty(cfg), cfg = fullfile(root,'config','default_config.json'); end
if nargin<2 || isempty(mdl), mdl = 'pipeflow_simulink'; end
if nargin<3 || isempty(outdir), outdir = here; end
p = load_config(cfg); validate_parameters(p); st = steady_state(p);
N = p.N; j = p.j_leak; nsteps = round_half_even(p.t_end/p.dt);
lit = @(v) sprintf('%.17g',v);
if bdIsLoaded(mdl), close_system(mdl,0); end
new_system(mdl); open_system(mdl);
set_param(mdl,'SolverType','Fixed-step','Solver','FixedStepDiscrete','FixedStep',lit(p.dt), ...
    'StartTime','0','StopTime',lit(nsteps*p.dt),'SaveTime','on','TimeSaveName','tout','SaveOutput','off', ...
    'ReturnWorkspaceOutputs','on','SaveState','off','SignalLogging','off');
set_param(mdl,'InitFcn',sprintf(['pf_p = load_config(''%s'');\n' ...
    'pf_st = steady_state(pf_p);\npf_x0 = [pf_st.H(:); pf_st.Qa(:); pf_st.Qb(:)];'], strrep(cfg,'\','/')));
set_param(mdl,'Description',['Pipe-flow MOC (Courant=1) discrete model. SIMULATION ONLY; hydraulic values are ' ...
    'placeholders, not measured data. Reference implementation: Python pipeflow_sim. See docs/MODEL_ARCHITECTURE.md']);

%% 1 Hydraulic Parameters
sp = mkSub(mdl,'Hydraulic Parameters',{},{'Cv0','H_res0'},[30 30 190 110]);
addC(sp,'Cv0 const','pf_st.Cv0',[40 30 150 50]); addC(sp,'H_res0 const','pf_st.H_res',[40 80 150 100]);
add_line(sp,'Cv0 const/1','Cv0/1'); add_line(sp,'H_res0 const/1','H_res0/1');
addC(sp,'Parameters (doc)',sprintf('%s',lit(p.B)),[40 130 150 150]);
set_param([sp '/Parameters (doc)'],'Description',sprintf('B=%s R=%s dt=%s dx=%s N=%d j_leak=%d K_L=%s',lit(p.B),lit(p.R),lit(p.dt),lit(p.dx),N,j,lit(p.K_L)));

%% 2 Initial Steady State  (state memory initialised from the steady profile)
ss = mkSub(mdl,'Initial Steady State',{'x_next'},{'x_prev'},[30 150 190 210]);
add_block('simulink/Discrete/Unit Delay',[ss '/State Memory'],'InitialCondition','pf_x0','SampleTime',lit(p.dt),'Position',[100 40 160 80]);
add_line(ss,'x_next/1','State Memory/1'); add_line(ss,'State Memory/1','x_prev/1');

%% 3 Pipe MOC computation (characteristics + interior nodes)
codeMOC = sprintf(['function [CP,CM,Hint,Qint] = pipe_moc(x_prev) %%#codegen\n' ...
 '%% C+/C- from previous level, then interior nodes (Python 1..N-1). Calls core/moc_characteristics, core/moc_interior.\n' ...
 'N = %d; B = %s; R = %s;\n' ...
 'Hp = x_prev(1:N+1); Qap = x_prev(N+2:2*N+2); Qbp = x_prev(2*N+3:3*N+3);\n' ...
 '[CP,CM] = moc_characteristics(Hp,Qap,Qbp,B,R);\n' ...
 '[Hint,Qint] = moc_interior(CP,CM,B);\n'],N,lit(p.B),lit(p.R));
pm = mkSub(mdl,'Pipe MOC',{'x_prev'},{'CP','CM','Hint','Qint'},[260 150 420 250]);
addMF(pm,'pipe_moc',codeMOC); wire(pm,{'x_prev'},'pipe_moc',{'CP','CM','Hint','Qint'});

%% 4 Reservoir boundary
codeRes = sprintf(['function [H0,Q0] = reservoir_bc(CM,Href) %%#codegen\n' ...
 '[H0,Q0] = reservoir_boundary(Href, CM(1), %s);\n'], lit(p.B));
rb = mkSub(mdl,'Reservoir Boundary',{'CM','H_res0'},{'H0','Q0'},[470 40 630 100]);
addMF(rb,'reservoir_bc',codeRes); wire(rb,{'CM','H_res0'},'reservoir_bc',{'H0','Q0'});

%% 5 Valve boundary (+ valve closure law)
codeVal = sprintf(['function [Hv,Qv,viol,tau] = valve_bc(CP,t,Cv0) %%#codegen\n' ...
 '%% t = time of the level being computed = t_k + dt.\n' ...
 'tau = valve_opening(t + %s, %s, %s);\n' ...
 '[Hv,Qv,viol] = valve_boundary(CP(%d), %s, Cv0*tau^2);\n'], lit(p.dt), lit(p.valve_closure_start), lit(p.valve_closure_time), N, lit(p.B));
vb = mkSub(mdl,'Valve Boundary',{'CP','Cv0'},{'Hv','Qv','viol','tau'},[470 120 630 200]);
add_block('simulink/Sources/Digital Clock',[vb '/Clock'],'SampleTime',lit(p.dt),'Position',[30 160 80 190]);
addMF(vb,'valve_bc',codeVal);
add_line(vb,'CP/1','valve_bc/1'); add_line(vb,'Clock/1','valve_bc/2'); add_line(vb,'Cv0/1','valve_bc/3');
ports = {'Hv','Qv','viol','tau'};

for k = 1:4
    add_line(vb, sprintf('valve_bc/%d',k), ...
        sprintf('%s/1', ports{k}));
end

%% 6 Leak boundary (nonlinear orifice)
codeLeak = sprintf(['function [Hl,Qup,Qdn,QL,sup] = leak_bc(CP,CM) %%#codegen\n' ...
 'LEAK_ON = %s;\n' ...
 'if LEAK_ON\n  [Hl,Qup,Qdn,QL,sup] = leak_node(CP(%d),CM(%d),%s,%s,%s,%s);\n' ...
 'else\n  Hl = 0.5*(CP(%d)+CM(%d)); Qup = (CP(%d)-Hl)/%s; Qdn = (Hl-CM(%d))/%s; QL = 0; sup = false;\nend\n'], ...
 tf(p.leak_enabled), j, j+1, lit(p.B), lit(p.K_L), lit(p.H_ext), tf(p.leak_inflow_allowed), j, j+1, j, lit(p.B), j+1, lit(p.B));
lb = mkSub(mdl,'Leak Boundary',{'CP','CM'},{'Hl','Qup','Qdn','QL','sup'},[470 220 630 320]);
addMF(lb,'leak_bc',codeLeak); wire(lb,{'CP','CM'},'leak_bc',{'Hl','Qup','Qdn','QL','sup'});

%% 6b State assembly (interior + boundaries -> next state)
codeAsm = sprintf(['function x_next = assemble_state(Hint,Qint,Hl,Qup,Qdn,H0,Q0,Hv,Qv) %%#codegen\n' ...
 'N = %d; j = %d;\n' ...
 'H = zeros(N+1,1); Qa = zeros(N+1,1); Qb = zeros(N+1,1);\n' ...
 'H(2:N) = Hint; Qa(2:N) = Qint; Qb(2:N) = Qint;\n' ...
 'H(j+1) = Hl; Qa(j+1) = Qup; Qb(j+1) = Qdn;\n' ...
 'H(1) = H0; Qa(1) = Q0; Qb(1) = Q0;\n' ...
 'H(N+1) = Hv; Qa(N+1) = Qv; Qb(N+1) = Qv;\n' ...
 'x_next = [H; Qa; Qb];\n'],N,j);
as = mkSub(mdl,'State Assembly',{'Hint','Qint','Hl','Qup','Qdn','H0','Q0','Hv','Qv'},{'x_next'},[690 150 850 250]);
addMF(as,'assemble_state',codeAsm); wire(as,{'Hint','Qint','Hl','Qup','Qdn','H0','Q0','Hv','Qv'},'assemble_state',{'x_next'});

%% 7 Sensor outputs (ideal, noise-free pressure at sensor nodes [Pa gauge])
idx = arrayfun(@(xs) round_half_even(xs/p.dx)+1, p.sensors_x);
codeSen = sprintf(['function P = sensors(x_prev) %%#codegen\n' ...
 'idx = [%s]; P = %s*%s*x_prev(idx(:));\n'], num2str(idx), lit(p.rho), lit(p.g));
so = mkSub(mdl,'Sensor Outputs',{'x_prev'},{'P_sensors'},[260 300 420 360]);
addMF(so,'sensors',codeSen); wire(so,{'x_prev'},'sensors',{'P_sensors'});

%% 8 Result logging
rl = mkSub(mdl,'Result Logging',{'x_prev','P_sensors','QL_next','tau_next'},{},[900 150 1060 260]);
add_block('simulink/Discrete/Unit Delay',[rl '/QL delay'],'InitialCondition','pf_st.Q_leak','SampleTime',lit(p.dt),'Position',[60 160 110 190]);
add_block('simulink/Discrete/Unit Delay',[rl '/tau delay'],'InitialCondition','1','SampleTime',lit(p.dt),'Position',[60 220 110 250]);
names = {'pf_state','pf_pressure','pf_QL','pf_tau'};
for k=1:4
    add_block('simulink/Sinks/To Workspace',[rl '/' names{k}],'VariableName',names{k},'SaveFormat','Array','SampleTime',lit(p.dt),'MaxDataPoints','inf','Position',[220 20+60*(k-1) 300 50+60*(k-1)]);
end
add_line(rl,'x_prev/1','pf_state/1'); add_line(rl,'P_sensors/1','pf_pressure/1');
add_line(rl,'QL_next/1','QL delay/1'); add_line(rl,'QL delay/1','pf_QL/1');
add_line(rl,'tau_next/1','tau delay/1'); add_line(rl,'tau delay/1','pf_tau/1');

%% top-level wiring
L = @(a,b) add_line(mdl,a,b,'autorouting','on');
L('Initial Steady State/1','Pipe MOC/1'); L('Initial Steady State/1','Sensor Outputs/1'); L('Initial Steady State/1','Result Logging/1');
L('Pipe MOC/1','Valve Boundary/1'); L('Pipe MOC/1','Leak Boundary/1'); L('Pipe MOC/2','Leak Boundary/2'); L('Pipe MOC/2','Reservoir Boundary/1');
L('Hydraulic Parameters/2','Reservoir Boundary/2'); L('Hydraulic Parameters/1','Valve Boundary/2');
L('Pipe MOC/3','State Assembly/1'); L('Pipe MOC/4','State Assembly/2');
L('Leak Boundary/1','State Assembly/3'); L('Leak Boundary/2','State Assembly/4'); L('Leak Boundary/3','State Assembly/5');
L('Reservoir Boundary/1','State Assembly/6'); L('Reservoir Boundary/2','State Assembly/7');
L('Valve Boundary/1','State Assembly/8'); L('Valve Boundary/2','State Assembly/9');
L('State Assembly/1','Initial Steady State/1');
L('Sensor Outputs/1','Result Logging/2'); L('Leak Boundary/4','Result Logging/3'); L('Valve Boundary/4','Result Logging/4');
add_block('simulink/Sinks/Terminator',[mdl '/Term_viol'],'Position',[700 330 720 350]); add_block('simulink/Sinks/Terminator',[mdl '/Term_sup'],'Position',[700 370 720 390]);
L('Valve Boundary/3','Term_viol/1'); L('Leak Boundary/5','Term_sup/1');
if ~exist(outdir,'dir'), mkdir(outdir); end
save_system(mdl,fullfile(outdir,[mdl '.slx']));
fprintf('[build] saved %s\n',fullfile(outdir,[mdl '.slx']));
end

%% ---------------- helpers ----------------
function s = tf(b), if b, s = 'true'; else, s = 'false'; end, end

function sub = mkSub(mdl,name,ins,outs,pos)
sub = [mdl '/' name];
add_block('simulink/Ports & Subsystems/Subsystem',sub,'Position',pos);
Simulink.SubSystem.deleteContents(sub);
for k=1:numel(ins),  add_block('simulink/Sources/In1',[sub '/' ins{k}],'Position',[20 30+50*(k-1) 50 44+50*(k-1)]); end
for k=1:numel(outs), add_block('simulink/Sinks/Out1',[sub '/' outs{k}],'Position',[400 30+50*(k-1) 430 44+50*(k-1)]); end
end

function addC(sub,name,val,pos), add_block('simulink/Sources/Constant',[sub '/' name],'Value',val,'Position',pos); end

function addMF(sub,fname,code)
blk = [sub '/' fname];
add_block('simulink/User-Defined Functions/MATLAB Function',blk,'Position',[150 30 330 130]);
rt = sfroot; ch = rt.find('-isa','Stateflow.EMChart','Path',blk);
ch.Script = code;
end

function wire(sub,ins,fname,outs)
for k=1:numel(ins),  add_line(sub,sprintf('%s/1',ins{k}),sprintf('%s/%d',fname,k)); end
for k=1:numel(outs), add_line(sub,sprintf('%s/%d',fname,k),sprintf('%s/1',outs{k})); end
end
