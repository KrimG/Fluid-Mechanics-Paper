function st = steady_state(p, mode, Q1_in, H_end_in)
%STEADY_STATE  Initial steady state (port of core/steady_state.py).
%   st = steady_state(p)                         valve-side parametrization (default)
%   st = steady_state(p,'inlet',Q1,H_end)        inlet-side root solve (independent cross-check)
% Arrays are 1-based: MATLAB index k = Python node i + 1.
if nargin<2 || strcmp(mode,'valve')
    Q2 = p.Q2; H_end = p.H_end;
    if p.leak_enabled
        H_L = H_end + (p.N-p.j_leak)*p.R*Q2*Q2;
        h_L = H_L - p.H_ext;
        if h_L <= 0, error('pipeflow:steady','leak head not above H_ext: no outflow leak in steady state'); end
        Q_L = p.K_L*sqrt(h_L);
    else
        Q_L = 0.0;
    end
    Q1 = Q2 + Q_L;
    st = build_profile(p,Q1,Q2,H_end,Q_L);
elseif strcmp(mode,'inlet')
    Q1 = Q1_in; H_end = H_end_in;
    if ~p.leak_enabled
        q = p; q.V0 = Q1/p.A; q.H_end = H_end;
        st = steady_state(hydraulic_parameters(q)); return
    end
    k = p.N - p.j_leak;
    F = @(HL) HL - H_end - k*p.R*(Q1 - p.K_L*sqrt(HL-p.H_ext))^2;
    lo = p.H_ext; hi = p.H_ext + (Q1/p.K_L)^2;
    if F(lo)*F(hi) > 0, error('pipeflow:steady','no bracketed root: inputs inconsistent'); end
    HL = fzero(F,[lo hi],optimset('TolX',1e-14));   % brentq equivalent (fzero is bracketed Brent)
    Q_L = p.K_L*sqrt(HL-p.H_ext);
    st = build_profile(p,Q1,Q1-Q_L,H_end,Q_L);
else
    error('unknown mode');
end
end

function st = build_profile(p,Q1,Q2,H_end,Q_L)
N = p.N; j = p.j_leak; R = p.R;
H = zeros(1,N+1); Qa = zeros(1,N+1); Qb = zeros(1,N+1);
if p.leak_enabled
    H(N+1) = H_end;
    for i = N-1:-1:j, H(i+1) = H(i+2) + R*Q2*Q2; end     % downstream of (and incl.) leak node
    for i = j-1:-1:0, H(i+1) = H(i+2) + R*Q1*Q1; end     % upstream of the leak
    Qa(:) = Q2; Qb(:) = Q2;
    Qa(1:j+1) = Q1;                                      % nodes 0..j receive Q1
    Qb(1:j)   = Q1;                                      % nodes 0..j-1 send Q1
    Hleak = H(j+1);
else
    H(N+1) = H_end;
    for i = N-1:-1:0, H(i+1) = H(i+2) + R*Q2*Q2; end
    Qa(:) = Q2; Qb(:) = Q2; Hleak = NaN;
end
st = struct('H',H,'Qa',Qa,'Qb',Qb,'Q1',Q1,'Q2',Q2,'H_leak',Hleak,'Q_leak',Q_L,'H_res',H(1),'Cv0',Q2*Q2/H_end);
end
