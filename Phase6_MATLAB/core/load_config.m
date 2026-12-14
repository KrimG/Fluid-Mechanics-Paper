function p = load_config(file)
%LOAD_CONFIG  Read a JSON parameter file (jsondecode) into hydraulic_parameters. null valve_closure_time = no movement.
s = jsondecode(fileread(file)); if isfield(s,'parameters'), s = s.parameters; end
if isfield(s,'valve_closure_time') && isempty(s.valve_closure_time), s.valve_closure_time = NaN; end
if isfield(s,'sensors_x'), s.sensors_x = s.sensors_x(:).'; end
p = hydraulic_parameters(s);
end
