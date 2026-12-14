function T = compare_matlab_simulink(cfg)
%COMPARE_MATLAB_SIMULINK  MATLAB moc_solver vs executed Simulink model (same config). Tolerances declared a priori.
root = fileparts(fileparts(mfilename('fullpath'))); addpath(genpath(root));
if nargin<1 || isempty(cfg), cfg = fullfile(root,'config','default_config.json'); end
p = load_config(cfg); a = moc_solver(p); b = run_pipeflow_simulink(cfg,true);
assert(isequal(size(a.H),size(b.H)),'array dimensions differ: %s vs %s',mat2str(size(a.H)),mat2str(size(b.H)));
f = {'H','Qa','Qb','Q_leak','tau'}; atol = [1e-9 1e-12 1e-12 1e-12 1e-12];
T = table(); for k = 1:numel(f)
    d = a.(f{k}) - b.(f{k}); ref = a.(f{k}); mx = max(abs(d),[],'all'); rel = mx/max(max(abs(ref),[],'all'),eps);
    T = [T; table(string(f{k}),mx,rel,sqrt(mean(d.^2,'all')),mx<=atol(k)+1e-9*max(abs(ref),[],'all'),'VariableNames',{'field','max_abs_err','max_rel_err','rmse','pass'})]; %#ok<AGROW>
end
disp(T); writetable(T,fullfile(root,'output','matlab_vs_simulink.csv'));
end
