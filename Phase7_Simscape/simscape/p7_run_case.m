function r = p7_run_case(label, overrides)
%P7_RUN_CASE  Build, compile, simulate one scenario and return extracted results.
%   overrides: struct of Phase 6 parameter overrides, e.g. struct('leak_enabled',false,'valve_closure_time',NaN)
[root7,root6] = p7_paths();
p = load_config(fullfile(root6,'config','default_config.json'));
if nargin>1 && ~isempty(overrides), fn = fieldnames(overrides); for i=1:numel(fn), p.(fn{i}) = overrides.(fn{i}); end, end
p = hydraulic_parameters(p); st = steady_state(p);
mdl = matlab.lang.makeValidName(['p7_' label]);
info = p7_build_network(p,mdl,st);
set_param(mdl,'SimulationCommand','update');            % compile / resolve physical connections
md = fullfile(root7,'simscape','models'); if ~isfolder(md), mkdir(md); end
save_system(mdl,fullfile(md,[mdl '.slx']));
tic; out = sim(mdl); wall = toc;
r = p7_extract(out,info.g,p); r.st = st; r.label = label; r.wall_s = wall; r.stop_event = '';
try r.stop_event = char(string(out.SimulationMetadata.ExecutionInfo.StopEvent)); catch, end
close_system(mdl,0);
end
