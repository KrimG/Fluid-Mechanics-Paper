function res = main(varargin)
%MAIN  Phase 6 entry point: run the MATLAB MOC simulation, write CSV/MAT, run validation T1-T7, make figures.
%   res = main()                              default placeholder case, writes ./output
%   res = main('outdir','out','plots',false,'tests',false,'config','config/default_config.json')
here = fileparts(mfilename('fullpath')); addpath(genpath(here));
ip = inputParser; ip.addParameter('outdir',fullfile(here,'output')); ip.addParameter('plots',true);
ip.addParameter('tests',true); ip.addParameter('config',fullfile(here,'config','default_config.json')); ip.parse(varargin{:});
o = ip.Results; p = load_config(o.config);
fprintf('[main] N=%d dx=%g m dt=%.3f ms Courant=%g leak node j=%d (x=%g m) Re0=%.0f\n',p.N,p.dx,p.dt*1e3,p.courant,p.j_leak,p.x_leak_snapped,p.Re0);
res = moc_solver(p); st = res.steady;
fprintf('[main] steady: H_res=%.4f m H_leak=%.4f m Q_leak=%.4e m3/s Cv0=%.4e\n',st.H_res,st.H_leak,st.Q_leak,st.Cv0);
fprintf('[main] transient: H_max(valve)=%.3f m H_min=%.3f m (vapour %.2f m) NaN/Inf=%d\n',max(res.H(:,end)),min(res.flags.H_min),p.H_vap,res.flags.nan_or_inf);
write_results(res,o.outdir);
if o.tests
    [rows,aux] = validation(p,res); writetable(rows,fullfile(o.outdir,'validation_results.csv')); save(fullfile(o.outdir,'validation_aux.mat'),'aux');
    disp(rows(:,{'test','status'})); nfail = sum(strcmp(rows.status,'FAIL'));
    fprintf('[main] validation: %d PASS, %d FAIL, %d INFO\n',sum(strcmp(rows.status,'PASS')),nfail,sum(strcmp(rows.status,'INFO')));
    if nfail>0, warning('pipeflow:validation','%d validation rows FAILED (criteria are never altered)',nfail); end
end
if o.plots, make_figures(res,o.outdir); end
end
