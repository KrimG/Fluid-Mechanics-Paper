function [H,Q,viol] = valve_boundary(CP, B, Cv) %#codegen
%VALVE_BOUNDARY  x=L, valve to atmosphere: Q^2 = Cv*H, H = CP - B*Q. Stable positive root
%   Q = 2 Cv CP / (B Cv + sqrt((B Cv)^2 + 4 Cv CP)).  CP<=0 -> Q=0 and violation flag.
viol = false;
if Cv <= 0.0
    H = CP; Q = 0.0;
elseif CP <= 0.0
    H = CP; Q = 0.0; viol = true;
else
    bc = B*Cv;
    Q = 2.0*Cv*CP/(bc + sqrt(bc*bc + 4.0*Cv*CP));
    H = CP - B*Q;
end
end
