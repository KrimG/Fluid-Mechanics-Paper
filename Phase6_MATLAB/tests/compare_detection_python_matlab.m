function T = compare_detection_python_matlab(datadir, outdir)
%COMPARE_DETECTION_PYTHON_MATLAB  Sensor chain, D2, D3/D4 and D5 (corrected estimator) vs Python reference vectors.
%   Noise/calibration draws are Python's (exported) because MATLAB cannot reproduce numpy PCG64 streams.
%   Original D5 Stage 0 results are NOT recomputed; they remain in the Python reports unchanged.
root = fileparts(fileparts(mfilename('fullpath'))); addpath(genpath(root));
if nargin<1 || isempty(datadir), datadir = fullfile(root,'python_reference','data'); end
if nargin<2 || isempty(outdir), outdir = fullfile(root,'output'); end
rows = {};
% ---- sensor chain
S = load(fullfile(datadir,'ref_sensor_chain.mat')); spec = default_sensor_spec(); lsb = 1e6/(2^16-1); maxd = 0; maxq = 0; flips = 0;
for k = 1:5
    d = sensor_measure(S.t(:),S.P(k,:).',spec,S.calib(k,1),S.calib(k,2),S.noise(k,:).',0);
    maxd = max(maxd,max(abs(d.dynamic_output_Pa - S.dynamic(k,:).'))); e = abs(d.measured_Pa - S.measured(k,:).');
    maxq = max(maxq,max(e)); flips = flips + sum(e > 0.5*lsb);
end
rows(end+1,:) = {'sensor','dynamic_output_Pa',maxd,1e-6,maxd<=1e-6};
rows(end+1,:) = {'sensor','measured_Pa (16-bit quantised; <=1 LSB allowed at rounding ties)',maxq,lsb*(1+1e-9),maxq<=lsb*(1+1e-9)};
rows(end+1,:) = {'sensor','n samples differing by > 0.5 LSB',flips,0,flips==0};
% ---- D5 corrected estimator
E = load(fullfile(datadir,'ref_d5_echo.mat'));
for tag = {'nf','ny'}
    if strcmp(tag{1},'nf'), a = E.P_test; b = E.P_ref; else, a = E.rec_test; b = E.rec_ref; end
    est = echo_scanner(E.t,a,b,E.xs,1000,1000,1.0);
    rows(end+1,:) = {'D5 corrected',[tag{1} ' x_hat [m]'],abs(est.x_hat - E.([tag{1} '_xhat'])),0,est.x_hat == E.([tag{1} '_xhat'])}; %#ok<AGROW>
    rc = max(abs(est.cost(:)-E.([tag{1} '_cost'])(:)))/max(abs(E.([tag{1} '_cost'])(:)));
    rows(end+1,:) = {'D5 corrected',[tag{1} ' cost curve max rel err'],rc,1e-9,rc<=1e-9}; %#ok<AGROW>
    rows(end+1,:) = {'D5 corrected',[tag{1} ' gain_Pa abs err'],abs(est.gain_Pa-E.([tag{1} '_gain'])),1e-6*max(1,abs(E.([tag{1} '_gain']))),abs(est.gain_Pa-E.([tag{1} '_gain']))<=1e-6*max(1,abs(E.([tag{1} '_gain'])))}; %#ok<AGROW>
end
% ---- D2
D = load(fullfile(datadir,'ref_d2.mat')); b = baseline_stats(D.t,D.x,0,0.5,'std');
rows(end+1,:) = {'D2','baseline mean/std abs err',max(abs(b.mean-D.base_mean),abs(b.std-D.base_std)),1e-9,max(abs(b.mean-D.base_mean),abs(b.std-D.base_std))<=1e-9};
ev = detect_events(D.t,D.x-b.mean,5*b.sigma,3,0.05,0.5,0.5); ref = D.events;
okn = numel(ev) == size(ref,1); rows(end+1,:) = {'D2','number of events (exact)',numel(ev),size(ref,1),okn};
if okn && ~isempty(ev), eo = max(abs([ev.onset_s].' - ref(:,1))); rows(end+1,:) = {'D2','event onset max abs err [s]',eo,1e-9,eo<=1e-9}; end
% ---- D3 / D4
C = load(fullfile(datadir,'ref_d3d4.mat')); [lags,rho] = ncc_curve(C.fa,C.fb,double(C.i0),double(C.n),double(C.mlag),true(numel(C.t),1));
e = max(abs(rho-C.rho(:)),[],'omitnan'); rows(end+1,:) = {'D3','ncc curve max abs err',e,1e-12,e<=1e-12};
pk = analyse_peak(lags,rho,C.dt,0.1); rows(end+1,:) = {'D3','peak lag_s abs err',abs(pk.lag_s-C.lag_s),1e-12,abs(pk.lag_s-C.lag_s)<=1e-12};
pp = parabolic_peak(lags*C.dt,rho); rows(end+1,:) = {'D4','parabolic lag_s abs err',abs(pp.lag_s-C.pp_lag),1e-12,abs(pp.lag_s-C.pp_lag)<=1e-12};
T = cell2table(rows,'VariableNames',{'component','quantity','error','tolerance','pass'});
writetable(T,fullfile(outdir,'python_vs_matlab_detection.csv'));
fprintf('Detection comparison: %d/%d pass\n',sum(T.pass),height(T));
end
