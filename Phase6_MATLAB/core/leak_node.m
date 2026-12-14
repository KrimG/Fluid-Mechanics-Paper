function [H,Qup,Qdn,QL,sup] = leak_node(CP,CM,B,KL,Hext,allow_inflow) %#codegen
%LEAK_NODE  Signed orifice leak node (port of core/leak_model.leak_node). Vectorised.
%   S=CP+CM-2Hext, beta=B*KL, s=2|S|/(beta+sqrt(beta^2+8|S|)), H=Hext+sgn(S)s^2, QL=KL sgn(S) s,
%   Qup=(CP-H)/B, Qdn=(H-CM)/B.  Outflow-only (allow_inflow=false): S<0 -> QL=0, H=(CP+CM)/2.
S = CP + CM - 2.0*Hext; absS = abs(S);
beta = B*KL; root = sqrt(beta*beta + 8.0*absS); denom = beta + root;
s = zeros(size(S)); m = denom > 0.0; s(m) = 2.0*absS(m)./denom(m);
sgn = ones(size(S)); sgn(S < 0.0) = -1.0;
H = Hext + sgn.*s.*s; QL = KL*sgn.*s;
sup = false(size(S));
if ~allow_inflow
    sup = S < 0.0;
    H(sup) = 0.5*(CP(sup) + CM(sup)); QL(sup) = 0.0;
end
Qup = (CP - H)/B; Qdn = (H - CM)/B;
end
