function [H,Q] = reservoir_boundary(H_res, CM, B) %#codegen
%RESERVOIR_BOUNDARY  x=0: H = H_res(t), Q = (H - C_M)/B  (C- characteristic).
H = H_res; Q = (H_res - CM)/B;
end
