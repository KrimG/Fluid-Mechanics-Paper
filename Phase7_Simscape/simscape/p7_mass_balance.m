function mb = p7_mass_balance(r)
%P7_MASS_BALANCE  Integral mass balance: int(Q_in - Q_valve - Q_leak)dt  vs  change of stored (compressed) volume.
p = r.p; g = r.g; n = g.n_segments; C = g.A*g.Lseg/(p.rho*p.a^2); P = r.P_nodes;
Vst = C*sum(0.5*(P(:,1:n)+P(:,2:n+1)),2); dV = Vst(end)-Vst(1);
net = trapz(r.t, r.Q_in - r.Q_valve - r.Q_leak); tot = trapz(r.t,abs(r.Q_in));
mb = struct('dV_stored_m3',dV,'net_inflow_m3',net,'residual_m3',net-dV,'total_through_m3',tot,'rel',abs(net-dV)/max(tot,eps));
end
