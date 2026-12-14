function d = sensor_measure(t, p_true, spec, offset_Pa, gain_error, noise, clock_offset_s)
%SENSOR_MEASURE  response -> calibration -> sampling -> noise -> range -> quantization (port of pressure_sensor.measure).
%   noise: vector of additive noise [Pa] (length = number of samples). It is an INPUT because numpy's PCG64
%   stream cannot be reproduced by MATLAB; supply Python's draws for cross-platform comparison, or use
%   sensor_noise() for an independent MATLAB stream.
if nargin<7, clock_offset_s = 0; end
tm = ((0:floor(t(end)*spec.fs_Hz + 1e-9))/spec.fs_Hz).';
[tr_inst, dyn] = sample_response(t, p_true, tm + clock_offset_s, spec.tau_s);
true_label = interp1(t(:), p_true(:), tm);
temp_off = spec.tempco_pct_fs_per_K/100*(spec.p_max_Pa-spec.p_min_Pa)*spec.delta_T_K;
calibrated = (1+gain_error)*dyn + (offset_Pa + temp_off);
noisy = calibrated + noise(:);
limited = min(max(noisy,spec.p_min_Pa),spec.p_max_Pa); out = (noisy<spec.p_min_Pa)|(noisy>spec.p_max_Pa);
if isempty(spec.bits), meas = limited; else
    dl = (spec.p_max_Pa-spec.p_min_Pa)/(2^spec.bits-1);
    meas = spec.p_min_Pa + dl*round_half_even((limited-spec.p_min_Pa)/dl);
end
d = struct('time_s',tm,'true_pressure_Pa',true_label,'dynamic_output_Pa',dyn,'calibrated_Pa',calibrated, ...
    'noise_Pa',noise(:),'range_limited_Pa',limited,'measured_Pa',meas,'error_Pa',meas-true_label, ...
    'out_of_range',out,'overload',tr_inst>spec.p_overload_Pa);
end
