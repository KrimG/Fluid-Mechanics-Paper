function res = run_pipeflow_simulink(cfg, rebuild)
%RUN_PIPEFLOW_SIMULINK  Execute pipeflow_simulink.slx and return a struct comparable to moc_solver output.
here = fileparts(mfilename('fullpath')); root = fileparts(here); addpath(genpath(root));
if nargin<1 || isempty(cfg), cfg = fullfile(root,'config','default_config.json'); end
if nargin<2, rebuild = true; end
mdl = 'pipeflow_simulink';
if rebuild || ~exist(fullfile(here,[mdl '.slx']),'file'), build_pipeflow_simulink(cfg,mdl,here); else, load_system(fullfile(here,[mdl '.slx'])); end
out = sim(mdl);
p = load_config(cfg); N = p.N; nt = numel(out.tout);
X = to_2d(out.pf_state,nt); res = struct('p',p,'t',out.tout(:),'H',X(:,1:N+1),'Qa',X(:,N+2:2*N+2),'Qb',X(:,2*N+3:end));
res.P = to_2d(out.pf_pressure,nt); res.Q_leak = out.pf_QL(:); res.tau = out.pf_tau(:); res.x = p.x;
close_system(mdl,0);
end
function A = to_2d(a,nt)
if ndims(a)==3, A = reshape(a,[],nt).'; elseif size(a,1)==nt, A = a; else, A = a.'; end
end
