function [rows, aux] = validation(p, res_main)
%VALIDATION  The seven numerical tests (T1-T7, T7b) of core/validation.py, same declared criteria.
%   Criteria are declared in the 'criterion' field BEFORE judging and are NOT altered to make results pass.
%   rows: table with test, quantity, expected, simulated, abs_error, rel_error, criterion, status, note.
if nargin < 2 || isempty(res_main), res_main = moc_solver(p); end
R = {}; aux = struct();
[r1, rs] = test1(p); R = [R; r1];
d = steady_state(p,'inlet',rs.steady.Q1,p.H_end).H_leak - rs.steady.H_leak;
R{end} = row('T1','inlet-side vs valve-side H_leak difference [m] (independent root solve)',0,d,'|diff| < 1e-9',abs(d)<1e-9,'',false);
R = [R; test2(p)];
[r3, aux.t3] = test3(p); R = [R; r3];
R = [R; test4(p,res_main)];
[r5, aux.t5] = test5(p); R = [R; r5];
[r6, aux.t6] = test6(p,res_main); R = [R; r6];
[r7, aux.t7] = test7(p,[100 200 400],500.0,3.0,0.1,0.05,'T7',false); R = [R; r7];
[r7b, aux.t7b] = test7(p,[100 200 400],500.0,3.0,0.1,0.3,'T7b',true); R = [R; r7b];
rows = struct2table(vertcat(R{:}));
end

function r = row(test,quantity,expected,simulated,criterion,passed,note,info)
if nargin<7, note = ''; end
if nargin<8, info = false; end
e = simulated - expected;
if expected ~= 0 && isfinite(e), rel = abs(e/expected); else, rel = NaN; end
if info, status = 'INFO'; elseif passed, status = 'PASS'; else, status = 'FAIL'; end
r = struct('test',test,'quantity',quantity,'expected',expected,'simulated',simulated, ...
    'abs_error',abs(e),'rel_error',rel,'criterion',criterion,'status',status,'note',note);
end

function k = first_true0(mask)   % numpy argmax(bool) semantics, 0-based
k = find(mask(:),1) - 1; if isempty(k), k = 0; end
end

function [rows,r] = test1(p)
q = p; q.valve_closure_time = NaN; q.t_end = 10.0; q = hydraulic_parameters(q);
r = moc_solver(q); T = 'T1'; ns = size(r.H,1)-1;
dH = max(abs(r.H - r.H(1,:)),[],'all'); dQa = max(abs(r.Qa - r.Qa(1,:)),[],'all');
dQb = max(abs(r.Qb - r.Qb(1,:)),[],'all'); dL = max(abs(r.Q_leak - r.Q_leak(1)));
c = 'max drift < 1e-9 m / 1e-12 m3/s';
res0 = r.steady.Q1 - r.steady.Q2 - r.steady.Q_leak;
rows = {row(T,sprintf('max |H(t)-H(0)| over %d steps, all nodes [m]',ns),0,dH,c,dH<1e-9);
        row(T,'max |Q_up(t)-Q_up(0)| [m3/s]',0,dQa,c,dQa<1e-12);
        row(T,'max |Q_dn(t)-Q_dn(0)| [m3/s]',0,dQb,c,dQb<1e-12);
        row(T,'max |Q_leak(t)-Q_leak(0)| [m3/s]',0,dL,c,dL<1e-12);
        row(T,'steady flow reach 1 - reach 2 - Q_leak [m3/s]',0,res0,'|res| < 1e-15',abs(res0)<1e-15);
        row(T,'placeholder (replaced by inlet-side cross-check)',0,0,'',true)};
end

function rows = test2(p)
q = p; q.f = 0.0; q.leak_enabled = false; q.valve_closure_time = 0.0; q.t_end = 4.0*p.L/p.a + 5*p.dt;
q = hydraulic_parameters(q); r = moc_solver(q); N = q.N; G = q.g;
Hv = r.H(:,N+1); H0 = r.H(1,N+1); dPth = q.rho*q.a*q.V0; dPsim = q.rho*G*(Hv(2)-H0);
T = 'T2'; plateau = Hv(2:2*N+1) - H0; perr = max(abs(q.rho*G*plateau - dPth));
flip = first_true0(Hv(2:end) < H0) + 1;
back = first_true0((Hv > H0) & ((0:numel(Hv)-1)' > flip));
dHth = q.a*q.V0/G;
rows = {row(T,'dP at valve, step 1 [Pa]  (theory rho*a*V0)',dPth,dPsim,'rel err < 1e-9',abs(dPsim-dPth)/dPth<1e-9);
    row(T,'max |dP(n) - rho a V0| over n=1..2N [Pa]',0,perr,'< 1e-6 Pa',perr<1e-6);
    row(T,'dH at valve [m]  (theory a V0/g)',dHth,Hv(2)-H0,'rel err < 1e-9',abs((Hv(2)-H0)-dHth)<1e-9*dHth);
    row(T,'step at which valve head first drops below H0 (theory 2N+1)',2*N+1,flip,'exact',flip==2*N+1);
    row(T,'step at which valve head returns above H0 (theory 4N+1: period 4L/a)',4*N+1,back,'exact',back==4*N+1)};
end

function [rows,aux] = test3(p)
q = p; q.f = 0.0; q.leak_enabled = false; q.valve_closure_time = 0.0; q.t_end = 1.2*p.L/p.a;
q = hydraulic_parameters(q); r = moc_solver(q); N = q.N;
dHJ = q.a*q.V0/q.g; ks = 1:9; idx = floor(ks*N/10); n_det = zeros(size(idx));
for m = 1:numel(idx), n_det(m) = first_true0((r.H(:,idx(m)+1) - r.H(1,idx(m)+1)) > 0.5*dHJ); end
n_exp = 1 + (N - idx); d = q.L - r.x(idx+1); t_det = n_det*q.dt;
c = polyfit(d,t_det,1); a_est = 1.0/c(1); icpt = c(2); T = 'T3';
rows = {row(T,sprintf('max |arrival step - expected| over x=%g..%g m (expected = 1+(N-i))',r.x(idx(1)+1),r.x(idx(end)+1)),0,max(abs(n_det-n_exp)),'= 0 steps',max(abs(n_det-n_exp))==0);
    row(T,'wave speed from linear fit of arrival time vs distance [m/s]',q.a,a_est,'rel err < 1e-6',abs(a_est-q.a)/q.a<1e-6);
    row(T,'fit intercept [s] (= dt: closure takes effect at step 1)',q.dt,icpt,'|err| < 1e-9 s',abs(icpt-q.dt)<1e-9)};
aux = struct('x',r.x(idx+1),'n_det',n_det,'n_exp',n_exp);
end

function rows = test4(p,r)
j = p.j_leak; resid = r.Qa(:,j+1) - r.Qb(:,j+1) - r.Q_leak; mx = max(abs(resid)); T = 'T4';
rows = {row(T,'max |Q_up - Q_dn - Q_leak| in full transient run [m3/s]',0,mx,'< 1e-15 m3/s (flows ~3e-4)',mx<1e-15, ...
    sprintf('relative to max Q_leak (%.3e): %.2e',max(abs(r.Q_leak)),mx/max(abs(r.Q_leak))))};
rng(12345,'twister'); n = 20000;                       % NOTE: MATLAB RNG differs from numpy PCG64 (documented)
CP = -40 + 130*rand(n,1); CM = -40 + 130*rand(n,1);
for allow = [false true]
    [~,qu,qd,qL,sup] = leak_node(CP,CM,p.B,p.K_L,p.H_ext,allow);
    H = leak_node(CP,CM,p.B,p.K_L,p.H_ext,allow);
    rn = max(abs(qu-qd-qL)); ns = sum(CP+CM-2*p.H_ext < 0);
    rows{end+1,1} = row(T,sprintf('random node test (n=%d, %d with S<0, allow_inflow=%d): max |Q_up-Q_dn-Q_L| [m3/s]',n,ns,allow),0,rn,'< 1e-15 m3/s',rn<1e-15); %#ok<AGROW>
    act = ~sup; h = H - p.H_ext;
    orf = max(abs(qL(act) - p.K_L*sign(h(act)).*sqrt(abs(h(act)))));
    rows{end+1,1} = row(T,sprintf('random node test: orifice-law residual (allow_inflow=%d) [m3/s]',allow),0,orf,'< 1e-15 m3/s',orf<1e-15); %#ok<AGROW>
end
end

function c = reflection_case(p,d_leak,dH)
q = p; q.f = 0.0; q.d_leak = d_leak; q.H_end = 50.0; q.valve_closure_time = NaN; q.t_end = 300*p.dt;
q = hydraulic_parameters(q); st = steady_state(q); H0 = st.H_res;
r = moc_solver(q,st,@(t) H0 + dH*(t>0.0));
j = q.j_leak; iu = j-20; idn = j+40;
dHi = median(r.H(71:100,iu+1)) - H0;
refl = median(r.H(111:150,iu+1)) - H0 - dHi;
trans = median(r.H(131:200,idn+1)) - H0;
[zeta,Rth,Tth] = leak_linear_coefficients(q.B,st.Q_leak,st.H_leak-q.H_ext);
c = struct('d',d_leak,'dH',dH,'R_th',Rth,'T_th',Tth,'R_sim',refl/dHi,'T_sim',trans/dHi,'zeta',zeta);
end

function [rows,cases] = test5(p)
T = 'T5'; rows = {}; cases = {};
for d = [0.005 0.015]
    for dH = [0.05 5.0]
        c = reflection_case(p,d,dH); cases{end+1} = c; small = dH <= 0.05; %#ok<AGROW>
        lab = sprintf('leak %g mm, step %g m (f=0, H_end=50 m, zeta=%.4g)',d*1e3,dH,c.zeta);
        rows{end+1,1} = row(T,['R_L: ' lab],c.R_th,c.R_sim,'small step: rel err < 1%; large step: info only',abs(c.R_sim-c.R_th)/abs(c.R_th)<0.01,'',~small); %#ok<AGROW>
        rows{end+1,1} = row(T,['T_L: ' lab],c.T_th,c.T_sim,'small step: rel err < 0.1%; large step: info only',abs(c.T_sim-c.T_th)/c.T_th<1e-3,'',~small); %#ok<AGROW>
        rows{end+1,1} = row(T,['1+R-T consistency: ' lab],0,1+c.R_sim-c.T_sim,'|.| < 1e-9 (small step)',abs(1+c.R_sim-c.T_sim)<1e-9,'',~small); %#ok<AGROW>
    end
end
end

function m = mass_balance(r)
p = r.p; w = ones(1,p.N+1); w(1) = 0.5; w(end) = 0.5;
S = (p.g*p.A/p.a^2)*p.dx*sum(r.H.*w,2);
net = r.Qb(:,1) - r.Qa(:,end) - r.Q_leak;
cum = cumtrapz(r.t,net); dS = S - S(1);
m = struct('S',S,'cum',cum,'dS',dS,'resid',cum-dS,'net',net);
end

function [rows,aux] = test6(p,res_main)
T = 'T6'; names = {'main (f=0.02, 5 mm leak, Tc=0.5 s)','diagnostic: f=0, leak','diagnostic: f=0.02, no leak','diagnostic: f=0, no leak'};
ov = {struct(),struct('f',0.0),struct('leak_enabled',false),struct('f',0.0,'leak_enabled',false)};
rows = {}; aux = struct();
for k = 1:4
    if k==1, r = res_main; else, q = p; fn = fieldnames(ov{k}); for m = 1:numel(fn), q.(fn{m}) = ov{k}.(fn{m}); end, r = moc_solver(hydraulic_parameters(q)); end
    m = mass_balance(r); aux.(sprintf('case%d',k)) = m;
    mr = max(abs(m.resid)); ms = max(abs(m.dS)); main = (k==1);
    rows{end+1,1} = row(T,['max |cum(Qin-Qout-QL)dt - dStorage| [m3], ' names{k}],0,mr,'main case: residual < 1e-3 of max |dStorage| (declared criterion)', ...
        (~main) || (mr/ms < 1e-3), sprintf('max |dStorage| = %.3e m3; ratio = %.2e',ms,mr/ms), ~main); %#ok<AGROW>
end
end

function t = interp_cross(t,y,level,t_from)
ay = abs(y); lv = abs(level); k0 = find(t >= t_from,1);  % searchsorted(left), 1-based
t0 = NaN;
for k = max(k0,2):numel(t)
    if ay(k) >= lv, t0 = t(k-1) + (lv-ay(k-1))/(ay(k)-ay(k-1))*(t(k)-t(k-1)); break; end
end
t = t0;
end

function [rows,out] = test7(p,Ns,xs,t_end,Tc,V0,tag,info_only)
q0 = p; q0.V0 = V0; out = struct(); T = tag;
for N = Ns
    q = q0; q.N = N; q.valve_closure_time = Tc; q.t_end = t_end; q.f = 0.02; q = hydraulic_parameters(q);
    ql = q; qn = q; qn.leak_enabled = false; qn = hydraulic_parameters(qn);
    rl = moc_solver(ql); rn = moc_solver(qn); i = round_half_even(xs/q.dx);
    dl = rl.H(:,i+1) - rl.H(1,i+1); dn = rn.H(:,i+1) - rn.H(1,i+1); diff_ = dl - dn; t = rl.t;
    tpd = (p.L-xs)/p.a + Tc + 0.05; tpr = (p.L + xs - 2*p.x_leak)/p.a + Tc + 0.05;
    pld = interp1(t,dn,tpd); plr = interp1(t,diff_,tpr);
    tdir = interp_cross(t,dn,0.5*pld,0.3); tleak = interp_cross(t,diff_,0.5*plr,0.55);
    dtlag = tleak - tdir; xL = xs - q.a*dtlag/2.0;
    out.(sprintf('N%d',N)) = struct('t',t,'H',rl.H(:,i+1),'diff',diff_,'dn',dn,'t_dir',tdir,'t_leak',tleak,'xL',xL,'dt',q.dt,'dx',q.dx,'plateau_r',plr);
end
ref = out.(sprintf('N%d',max(Ns))); rows = {};
th_dir = (p.L-xs)/p.a + 0.5*Tc; th_leak = (p.L + xs - 2*p.x_leak)/p.a + 0.5*Tc;
for N = Ns
    o = out.(sprintf('N%d',N));
    rows{end+1,1} = row(T,sprintf('V0=%g N=%d (dx=%.2f m, dt=%.2f ms): 50%% arrival of direct front at x=500 m [s]',V0,N,o.dx,o.dt*1e3),th_dir,o.t_dir,'|err| <= dt',abs(o.t_dir-th_dir)<=o.dt+1e-12,'theory = (L-x_s)/a + Tc/2',info_only); %#ok<AGROW>
    rows{end+1,1} = row(T,sprintf('N=%d: 50%% arrival of leak reflection at x=500 m [s]',N),th_leak,o.t_leak,'|err| <= dt',abs(o.t_leak-th_leak)<=o.dt+1e-12,'theory = (L+x_s-2x_L)/a + Tc/2',info_only); %#ok<AGROW>
    rows{end+1,1} = row(T,sprintf('V0=%g N=%d: leak position from reflection lag, x_L = x_s - a*lag/2 [m]',V0,N),p.x_leak,o.xL,'|err| <= dx/2',abs(o.xL-p.x_leak)<=o.dx/2+1e-9,'',info_only); %#ok<AGROW>
    rows{end+1,1} = row(T,sprintf('V0=%g N=%d: leak-reflection plateau amplitude at x=500 m [m]',V0,N),ref.plateau_r,o.plateau_r,'info (vs N=400)',true,'',true); %#ok<AGROW>
end
Href = ref.H(1:(max(Ns)/100):end); errs = zeros(1,numel(Ns)-1);
for m = 1:numel(Ns)-1
    N = Ns(m); Hn = out.(sprintf('N%d',N)).H(1:(N/100):end); nmin = min(numel(Href),numel(Hn));
    e = abs(Hn(1:nmin) - Href(1:nmin)); errs(m) = max(e);
    rows{end+1,1} = row(T,sprintf('V0=%g N=%d vs N=400: max |dH| of head trace at x=500 m on common times [m]',V0,N),0,errs(m),'info',true,sprintf('rms = %.3e m',sqrt(mean(e.^2))),true); %#ok<AGROW>
end
ok = errs(1) >= errs(2);
rows{end+1,1} = row(T,sprintf('V0=%g: error decreases with refinement (max|dH| N=100 >= N=200)',V0),1.0,double(ok),'N=100 error >= N=200 error',ok,sprintf('ratio e100/e200 = %.2f',errs(1)/errs(2)),info_only);
end
