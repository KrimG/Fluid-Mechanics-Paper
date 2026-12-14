function s = default_sensor_spec()
%DEFAULT_SENSOR_SPEC  Simulation SURROGATE spec (config/sensors_default.json). Rated for air, NOT a water-rig sensor.
s = struct('p_min_Pa',0,'p_max_Pa',1e6,'p_overload_Pa',1.5e6,'accuracy_pct_fs',1.5,'repeatability_pct_fs',0.3, ...
    'tempco_pct_fs_per_K',0.05,'delta_T_K',0,'noise_std_Pa',1000,'tau_s',0.001,'bits',16,'fs_Hz',200);
end
