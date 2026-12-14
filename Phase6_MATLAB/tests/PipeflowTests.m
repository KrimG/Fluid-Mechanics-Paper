classdef PipeflowTests < matlab.unittest.TestCase
%PIPEFLOWTESTS  Phase 6 regression tests. Run:  results = runtests('PipeflowTests');   (from Phase6_MATLAB/tests)
%   Python-reference tests need python_reference/data (run export_reference.py once); Simulink tests need Simulink.
properties
    root
    p
end
methods (TestClassSetup)
    function setup(t)
        t.root = fileparts(fileparts(mfilename('fullpath'))); addpath(genpath(t.root)); t.p = hydraulic_parameters();
    end
end
methods (Test)
    function t01_parameters(t)
        p = t.p; t.verifyEqual(p.A,pi*0.2^2/4,'RelTol',1e-15); t.verifyEqual(p.dx,5); t.verifyEqual(p.dt,0.005,'RelTol',1e-15);
        t.verifyEqual(p.B,1000/(9.81*p.A),'RelTol',1e-15); t.verifyEqual(p.R,0.02*5/(2*9.81*0.2*p.A^2),'RelTol',1e-15);
        t.verifyEqual(p.courant,1,'AbsTol',1e-15); t.verifyEqual(p.j_leak,80);
    end
    function t01b_round_half_even(t), t.verifyEqual(round_half_even([0.5 1.5 2.5 -0.5 2.4 2.6]),[0 2 2 0 2 3]); end
    function t02_steady_state(t)
        st = steady_state(t.p); t.verifyEqual(st.Q1-st.Q2-st.Q_leak,0,'AbsTol',1e-15);
        s2 = steady_state(t.p,'inlet',st.Q1,t.p.H_end); t.verifyEqual(s2.H_leak,st.H_leak,'AbsTol',1e-9);
        t.verifyEqual(st.Cv0*t.p.H_end,st.Q2^2,'RelTol',1e-14);
    end
    function t03_reservoir(t), [H,Q] = reservoir_boundary(50,40,2); t.verifyEqual(H,50); t.verifyEqual(Q,5); end
    function t04_valve(t)
        [H,Q,v] = valve_boundary(60,3,0.01); t.verifyFalse(v); t.verifyEqual(Q^2,0.01*H,'RelTol',1e-12); t.verifyEqual(H,60-3*Q,'AbsTol',1e-12);
        [~,Q0,v0] = valve_boundary(-1,3,0.01); t.verifyTrue(v0); t.verifyEqual(Q0,0);
        [~,Qc] = valve_boundary(60,3,0); t.verifyEqual(Qc,0);
        t.verifyEqual(valve_opening(0.25,0,0.5),0.5,'AbsTol',1e-15); t.verifyEqual(valve_opening(1,0,0),0); t.verifyEqual(valve_opening(1,0,NaN),1);
    end
    function t05_leak_boundary(t)
        p = t.p; CP = linspace(-40,90,500).'; CM = linspace(90,-40,500).';
        for allow = [false true]
            [H,qu,qd,qL,sup] = leak_node(CP,CM,p.B,p.K_L,p.H_ext,allow);
            t.verifyLessThan(max(abs(qu-qd-qL)),1e-15);
            act = ~sup; h = H-p.H_ext; t.verifyLessThan(max(abs(qL(act)-p.K_L*sign(h(act)).*sqrt(abs(h(act))))),1e-15);
            if ~allow, t.verifyTrue(all(qL(sup)==0)); t.verifyTrue(all(qL>=0)); end
        end
    end
    function t06_interior_moc(t)
        Hp = [10 9 8 7].'; Qa = [.1 .1 .1 .1].'; Qb = Qa; B = 2; R = 0.5; [CP,CM] = moc_characteristics(Hp,Qa,Qb,B,R);
        t.verifyEqual(CP,Hp(1:3)+B*Qb(1:3)-R*Qb(1:3).*abs(Qb(1:3)),'AbsTol',1e-15); t.verifyEqual(CM,Hp(2:4)-B*Qa(2:4)+R*Qa(2:4).*abs(Qa(2:4)),'AbsTol',1e-15);
        [Hi,Qi] = moc_interior(CP,CM,B); t.verifyEqual(Hi,0.5*(CP(1:2)+CM(2:3)),'AbsTol',1e-15); t.verifyEqual(Qi,(CP(1:2)-CM(2:3))/(2*B),'AbsTol',1e-15);
    end
    function t07_full_simulation_and_t08_t09_stability(t)
        r = moc_solver(t.p); t.verifyEqual(size(r.H),[3001 201]); t.verifyFalse(r.flags.nan_or_inf);
        t.verifyLessThan(max(abs(r.Qa(:,81)-r.Qb(:,81)-r.Q_leak)),1e-15);        % conservation at leak node
        t.verifyEqual(r.H(1,:),r.steady.H,'AbsTol',0);
    end
    function t08_validation_suite(t)
        [rows,~] = validation(t.p); t.verifyEqual(sum(strcmp(rows.status,'FAIL')),0,'declared criteria must pass unaltered');
    end
    function t10_output_files(t)
        d = tempname; r = moc_solver(hydraulic_parameters('t_end',0.5)); write_results(r,d);
        for f = {'pressure_distribution.csv','flow_distribution.csv','sensor_measurements.csv','leak_results.csv','matlab_moc_result.mat'}, t.verifyTrue(isfile(fullfile(d,f{1}))); end
        rmdir(d,'s');
    end
    function t11_python_vs_matlab(t)
        dd = fullfile(t.root,'python_reference','data'); t.assumeTrue(isfile(fullfile(dd,'ref_index.json')),'run python_reference/export_reference.py first');
        T = compare_python_matlab(); t.verifyTrue(all(T.status=="PASS"),'MATLAB deviates from Python reference beyond declared tolerance');
    end
    function t11b_detection_vs_python(t)
        dd = fullfile(t.root,'python_reference','data'); t.assumeTrue(isfile(fullfile(dd,'ref_d5_echo.mat')),'run export_detection_reference.py first');
        T = compare_detection_python_matlab(); t.verifyTrue(all(T.pass));
    end
    function t12_simulink_executes(t)
        t.assumeTrue(license('test','Simulink')==1 && ~isempty(ver('simulink')),'Simulink not available');
        r = run_pipeflow_simulink([],true); t.verifyEqual(size(r.H),[3001 201]); t.verifyTrue(all(isfinite(r.H(:))));
    end
    function t13_matlab_vs_simulink(t)
        t.assumeTrue(license('test','Simulink')==1 && ~isempty(ver('simulink')),'Simulink not available');
        T = compare_matlab_simulink(); t.verifyTrue(all(T.pass));
    end
end
end
