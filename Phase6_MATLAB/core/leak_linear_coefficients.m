function [zeta,RL,TL] = leak_linear_coefficients(B,QL0,hL0)
%LEAK_LINEAR_COEFFICIENTS  Linear small-amplitude leak theory (NOT the hydraulic leak, NOT the D5 echo law).
%   GL=QL0/(2 hL0), zeta=B GL/2, RL=-zeta/(1+zeta), TL=1/(1+zeta).
GL = QL0/(2.0*hL0); zeta = B*GL/2.0; RL = -zeta/(1.0+zeta); TL = 1.0/(1.0+zeta);
end
