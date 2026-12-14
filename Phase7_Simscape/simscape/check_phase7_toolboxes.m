function info = check_phase7_toolboxes()
%CHECK_PHASE7_TOOLBOXES  Report which products/blocks Phase 7 can use. Read-only; changes nothing.
%   Run:  info = check_phase7_toolboxes();   then paste the printed report.
need = {'MATLAB','Simulink','Simscape','Simscape Fluids','Simscape Multibody','Signal Processing Toolbox'};
v = ver; names = string({v.Name}); rel = string({v.Release}); ver_s = string({v.Version});
info = struct();
fprintf('MATLAB %s\n', version);
for k = 1:numel(need)
    i = find(names == need{k}, 1);
    ok = ~isempty(i);
    licensed = ok && license('test', lic_name(need{k}));
    info.(matlab.lang.makeValidName(need{k})) = struct('installed',ok,'licensed',licensed);
    if ok, fprintf('%-28s installed  v%s %s  license=%d\n', need{k}, ver_s(i), rel(i), licensed);
    else,  fprintf('%-28s NOT INSTALLED\n', need{k}); end
end
% Block-library probes (only meaningful if Simscape Fluids is installed)
probe = {'fl_lib','ssc_lib','sm_lib'};
for k = 1:numel(probe)
    info.lib.(probe{k}) = ~isempty(which(probe{k}));
    fprintf('library %-8s %s\n', probe{k}, ternary(info.lib.(probe{k}),'found','not found'));
end
% Isothermal Liquid (IL) component probes by block path, via library load
try
    load_system('fl_lib');
    cand = {'fl_lib/Isothermal Liquid/Elements/Pipe (IL)', ...
            'fl_lib/Isothermal Liquid/Elements/Local Restriction (IL)', ...
            'fl_lib/Isothermal Liquid/Elements/Reservoir (IL)', ...
            'fl_lib/Isothermal Liquid/Valves & Orifices/Orifice (IL)'};
    for k = 1:numel(cand)
        ok = ~isempty(find_system('fl_lib','SearchDepth',4,'Name',regexprep(cand{k},'.*/','')));
        fprintf('block %-60s %s\n', cand{k}, ternary(ok,'found','not found (path may differ by release)'));
    end
catch ME
    fprintf('fl_lib probe skipped: %s\n', ME.message);
end
end
function n = lic_name(s)
m = containers.Map({'MATLAB','Simulink','Simscape','Simscape Fluids','Simscape Multibody','Signal Processing Toolbox'}, ...
    {'MATLAB','SIMULINK','Simscape','Simscape_Fluids','SimMechanics','Signal_Toolbox'}); n = m(s);
end
function r = ternary(c,a,b), if c, r = a; else, r = b; end, end
