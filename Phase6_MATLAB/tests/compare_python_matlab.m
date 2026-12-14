function T = compare_python_matlab(datadir, outdir)
%COMPARE_PYTHON_MATLAB  Run MATLAB on the SAME configurations as the exported Python reference and compare.
%   T = compare_python_matlab()   uses python_reference/data (created by export_reference.py)
% Exact comparisons: array dimensions, configuration (j_leak), flag arrays.
% Numerical tolerance (declared a priori, never tuned): |err| <= atol + rtol*max|ref|, rtol=1e-9;
%   atol: H 1e-9 m, Q 1e-12 m3/s, tau 1e-12.
root = fileparts(fileparts(mfilename('fullpath'))); addpath(genpath(root));
if nargin<1 || isempty(datadir), datadir = fullfile(root,'python_reference','data'); end
if nargin<2 || isempty(outdir), outdir = fullfile(root,'output'); end
if ~exist(outdir,'dir'), mkdir(outdir); end
idx = jsondecode(fileread(fullfile(datadir,'ref_index.json'))); cases = fieldnames(idx);
fields = {'H','Qa','Qb','Q_leak','H_leak','tau','H_res'}; atol = struct('H',1e-9,'Qa',1e-12,'Qb',1e-12,'Q_leak',1e-12,'H_leak',1e-9,'tau',1e-12,'H_res',1e-9);
T = table();
for c = 1:numel(cases)
    name = cases{c}; ov = idx.(name).overrides; p = hydraulic_parameters();
    if ~isempty(ov), fn = fieldnames(ov); for k=1:numel(fn), p.(fn{k}) = ov.(fn{k}); end, end
    p = hydraulic_parameters(p); ref = load(fullfile(datadir,sprintf('ref_%s.mat',name))); r = moc_solver(p);
    % exact checks
    exactDims = isequal(size(r.H),size(ref.H)); exactJ = (p.j_leak == ref.derived(7));
    d = ref.derived(:).'; mine = [p.A p.dx p.dt p.B p.R p.K_L p.j_leak p.H_vap p.Re0];
    T = [T; mkrow(name,'derived_params',max(abs(mine-d)./max(abs(d),eps)),max(abs(mine-d)),sqrt(mean((mine-d).^2)),1e-12,exactDims && exactJ)]; %#ok<AGROW>
    sm = [r.steady.Q1 r.steady.Q2 r.steady.H_leak r.steady.Q_leak r.steady.H_res r.steady.Cv0]; sr = ref.steady_scalars(:).';
    ok = ~any(isnan(sr)) ; e = abs(sm-sr); e(isnan(sr)&isnan(sm)) = 0;
    T = [T; mkrow(name,'steady_scalars',max(e./max(abs(sr),eps)),max(e),sqrt(mean(e.^2)),1e-12,ok || all(e==0))]; %#ok<AGROW>
    for k = 1:numel(fields)
        a = r.(fields{k}); b = ref.(fields{k}); a = a(:,:); b = b(:,:);
        if size(b,1)==1 && size(a,2)==1, b = b.'; end
        e = abs(a-b); e(isnan(a)&isnan(b)) = 0; mx = max(e,[],'all'); sc = max(abs(b(isfinite(b))),[],'all'); if isempty(sc), sc = 1; end
        T = [T; mkrow(name,fields{k},mx/max(sc,eps),mx,sqrt(mean(e.^2,'all')),atol.(fields{k}) + 1e-9*sc,isequal(size(a),size(b)))]; %#ok<AGROW>
    end
    for fl = {'flag_valve','flag_sup','flag_vap'}
        mine = {r.flags.valve_CP_nonpositive, r.flags.leak_inflow_suppressed, r.flags.head_below_vapour}; map = {'flag_valve','flag_sup','flag_vap'};
        T = [T; mkrow(name,fl{1},0,double(sum(xor(logical(ref.(fl{1})(:)),mine{strcmp(map,fl{1})}))),0,0,true)]; %#ok<AGROW>
    end
end
T.status = repmat("PASS",height(T),1);
for k = 1:height(T), if ~(T.exact_ok(k) && T.max_abs_err(k) <= T.tol(k)), T.status(k) = "FAIL"; end, end
writetable(T,fullfile(outdir,'python_vs_matlab_comparison.csv'));
fprintf('Python vs MATLAB: %d PASS, %d FAIL of %d rows\n',sum(T.status=="PASS"),sum(T.status=="FAIL"),height(T));
end
function r = mkrow(c,q,rel,mx,rm,tol,ok)
r = table(string(c),string(q),rel,mx,rm,tol,logical(ok),'VariableNames',{'case_name','quantity','max_rel_err','max_abs_err','rmse','tol','exact_ok'});
end
