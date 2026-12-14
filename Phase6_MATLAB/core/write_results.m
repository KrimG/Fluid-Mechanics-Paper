function write_results(res, outdir, stride)
%WRITE_RESULTS  CSV + MAT serialisation only (port of core/output_io.write_all). No physics here.
if nargin<3, stride = 10; end
if ~exist(outdir,'dir'), mkdir(outdir); end
p = res.p; [nt,nx] = size(res.H); sel = (1:stride:nt).'; ns = numel(sel);
T = repelem(res.t(sel),nx,1); X = repmat(res.x(:),ns,1); NODE = repmat((0:nx-1).',ns,1);
Hs = res.H(sel,:).'; Ps = res.P(sel,:).';
writetable(table(T,NODE,X,Hs(:),Ps(:),'VariableNames',{'time_s','node','x_m','head_m','pressure_Pa_gauge'}),fullfile(outdir,'pressure_distribution.csv'));
Qas = res.Qa(sel,:).'; Qbs = res.Qb(sel,:).';
writetable(table(T,NODE,X,Qas(:),Qbs(:),'VariableNames',{'time_s','node','x_m','Q_up_m3s','Q_down_m3s'}),fullfile(outdir,'flow_distribution.csv'));
sens = table();
for k = 1:numel(p.sensors_x)
    i = round_half_even(p.sensors_x(k)/p.dx);
    sens = [sens; table(res.t, repmat(string(sprintf('S%d',k)),nt,1), repmat(p.sensors_x(k),nt,1), repmat(i,nt,1), res.H(:,i+1), res.P(:,i+1), ...
        'VariableNames',{'time_s','sensor','x_requested_m','node','head_m','pressure_Pa_gauge'})]; %#ok<AGROW>
end
writetable(sens,fullfile(outdir,'sensor_measurements.csv'));
writetable(table(res.t,res.tau,res.H_res,res.Q_in,res.H(:,end),res.Q_valve,res.H_leak,res.Q_leak,res.Q_leak_up,res.Q_leak_dn, ...
    res.Q_leak_up-res.Q_leak_dn-res.Q_leak,res.flags.valve_CP_nonpositive,res.flags.leak_inflow_suppressed,res.flags.head_below_vapour, ...
    res.flags.mach_exceeded,res.flags.H_min,'VariableNames',{'time_s','valve_opening','H_reservoir_m','Q_inflow_m3s','H_valve_m','Q_valve_m3s', ...
    'H_leak_m','Q_leak_m3s','Q_leak_up_m3s','Q_leak_down_m3s','node_residual_m3s','valve_CP_nonpositive','leak_inflow_suppressed','head_below_vapour','mach_exceeded','H_min_m'}), ...
    fullfile(outdir,'leak_results.csv'));
save(fullfile(outdir,'matlab_moc_result.mat'),'res','-v7.3');
end
