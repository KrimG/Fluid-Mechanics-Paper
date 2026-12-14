function tau = valve_opening(t, t_start, Tc) %#codegen
%VALVE_OPENING  Relative opening tau(t). Tc=NaN: no movement (Python None); Tc<=0: instantaneous
%   (tau=0 for t>t_start); otherwise linear 1 -> 0 over Tc.  Port of boundary_conditions.valve_opening.
if isnan(Tc) || t <= t_start
    tau = 1.0;
elseif Tc <= 0.0
    tau = 0.0;
else
    tau = max(0.0, 1.0 - (t - t_start)/Tc);
end
end
