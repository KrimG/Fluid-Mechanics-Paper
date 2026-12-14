function [CP,CM] = moc_characteristics(Hp,Qap,Qbp,B,R) %#codegen
%MOC_CHARACTERISTICS  C+ / C- values from the previous time level (vectorised, 1-based).
%   CP(m) = C+ arriving at Python node m   (m = 1..N)  : H(m-1)+B Qb(m-1)-R Qb(m-1)|Qb(m-1)|
%   CM(m) = C- arriving at Python node m-1 (m = 1..N)  : H(m)  -B Qa(m)  +R Qa(m)|Qa(m)|
%   (arrays Hp,Qap,Qbp have N+1 entries, MATLAB index k = Python node k-1)
CP = Hp(1:end-1) + B*Qbp(1:end-1) - R*Qbp(1:end-1).*abs(Qbp(1:end-1));
CM = Hp(2:end)   - B*Qap(2:end)   + R*Qap(2:end).*abs(Qap(2:end));
end
