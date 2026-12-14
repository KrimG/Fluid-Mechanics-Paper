function res = moc_solver(p, st, reservoir_head, tau_fn)
%MOC_SOLVER  Method of Characteristics time marching, Courant=1, discharge form
%   (port of core/moc_solver.py; NO plotting, NO file output).
%   res = moc_solver(p)                      steady state computed internally
%   res = moc_solver(p, st, resfun, taufn)   optional steady state, reservoir head f(t), valve opening f(t)
%
% INDEXING (MATLAB 1-based): column k = Python node i = k-1; row n = Python time level n-1.
%   H(n,k) head; Qa(n,k) flow arriving at node; Qb(n,k) flow leaving node.
%   Qa==Qb except at the leak node: Qa(:,j+1)-Qb(:,j+1) = Q_leak.   Q>0 towards the valve.
validate_parameters(p);
if nargin<2 || isempty(st), st = steady_state(p); end
N = p.N; j = p.j_leak; B = p.B; R = p.R; dt = p.dt;
n_steps = round_half_even(p.t_end/dt); nt = n_steps + 1;
if nargin<3 || isempty(reservoir_head), H0res = st.H_res; reservoir_head = @(t) H0res; end
if nargin<4 || isempty(tau_fn)
    tau_fn = @(t) valve_opening(t, p.valve_closure_start, p.valve_closure_time);
end
H = zeros(nt,N+1); Qa = H; Qb = H;
Q_leak = zeros(nt,1); H_leak = nan(nt,1); tau = ones(nt,1); H_res = zeros(nt,1);
f_valve = false(nt,1); f_sup = false(nt,1);
H(1,:) = st.H; Qa(1,:) = st.Qa; Qb(1,:) = st.Qb;
Q_leak(1) = st.Q_leak; if p.leak_enabled, H_leak(1) = st.H(j+1); end
H_res(1) = st.H(1); tau(1) = tau_fn(0.0); Cv0 = st.Cv0;
for n = 2:nt
    t = (n-1)*dt;
    [CP,CM] = moc_characteristics(H(n-1,:), Qa(n-1,:), Qb(n-1,:), B, R);
    Hn = H(n,:); Qan = Qa(n,:); Qbn = Qb(n,:);
    [Hi,Qi] = moc_interior(CP,CM,B);
    Hn(2:N) = Hi; Qan(2:N) = Qi; Qbn(2:N) = Qi;
    if p.leak_enabled
        [hL,qu,qd,qL,sup] = leak_node(CP(j), CM(j+1), B, p.K_L, p.H_ext, p.leak_inflow_allowed);
        Hn(j+1) = hL; Qan(j+1) = qu; Qbn(j+1) = qd;
        Q_leak(n) = qL; H_leak(n) = hL; f_sup(n) = sup;
    end
    [h0,q0] = reservoir_boundary(reservoir_head(t), CM(1), B);
    Hn(1) = h0; Qan(1) = q0; Qbn(1) = q0; H_res(n) = h0;
    tau(n) = tau_fn(t); Cv = Cv0*tau(n)^2;
    [hN,qN,viol] = valve_boundary(CP(N), B, Cv);
    Hn(N+1) = hN; Qan(N+1) = qN; Qbn(N+1) = qN; f_valve(n) = viol;
    H(n,:) = Hn; Qa(n,:) = Qan; Qb(n,:) = Qbn;
end
Hmin = min(H,[],2);
flags = struct('valve_CP_nonpositive',f_valve,'leak_inflow_suppressed',f_sup, ...
    'head_below_vapour',Hmin<p.H_vap,'mach_exceeded',(max(abs(Qb),[],2)/p.A/p.a)>p.mach_flag, ...
    'H_min',Hmin,'nan_or_inf',~(all(isfinite(H(:))) && all(isfinite(Qa(:))) && all(isfinite(Qb(:)))), ...
    'courant',p.courant);
res = struct('p',p,'t',((0:nt-1)*dt).','x',p.x,'H',H,'Qa',Qa,'Qb',Qb,'Q_leak',Q_leak, ...
    'H_leak',H_leak,'tau',tau,'H_res',H_res,'steady',st,'flags',flags);
res.P = p.rho*p.g*H;
res.V_up = Qa/p.A; res.V_dn = Qb/p.A;
res.Q_in = Qb(:,1); res.Q_valve = Qa(:,end);
res.Q_leak_up = Qa(:,j+1); res.Q_leak_dn = Qb(:,j+1);
end
