function p = hydraulic_parameters(varargin)
%HYDRAULIC_PARAMETERS  Inputs + derived quantities (port of core/hydraulic_parameters.py).
%   p = hydraulic_parameters()                    default PLACEHOLDER test case
%   p = hydraulic_parameters('N',400,'f',0)       name/value overrides
%   p = hydraulic_parameters(struct_of_overrides)
% All hydraulic values are numerical test-case placeholders, NOT measured data.
G = 9.81;
p = struct('L',1000.0,'D',0.2,'a',1000.0,'N',200,'rho',998.2,'mu',1.002e-3,'f',0.02, ...
    'leak_enabled',true,'x_leak',400.0,'d_leak',0.005,'Cd_leak',0.62,'H_ext',0.0, ...
    'leak_inflow_allowed',false,'V0',0.3,'H_end',40.0, ...
    'valve_closure_time',0.5,'valve_closure_start',0.0,'t_end',15.0, ...
    'sensors_x',[100 300 500 700 900],'vapour_pressure_Pa',2339.0, ...
    'atm_pressure_Pa',101325.0,'mach_flag',1.0e-2);
% valve_closure_time: seconds (linear), 0 = instantaneous, NaN = no movement (Python None)
if numel(varargin)==1 && isstruct(varargin{1})
    s = varargin{1}; fn = fieldnames(s);
    for k=1:numel(fn), p.(fn{k}) = s.(fn{k}); end
else
    assert(mod(numel(varargin),2)==0,'name/value pairs required');
    for k=1:2:numel(varargin)
        assert(isfield(p,varargin{k}),'unknown parameter %s',varargin{k});
        p.(varargin{k}) = varargin{k+1};
    end
end
p.g        = G;
p.A        = pi*p.D^2/4;
p.dx       = p.L/p.N;
p.dt       = p.dx/p.a;
p.courant  = p.a*p.dt/p.dx;
p.B        = p.a/(G*p.A);
p.R        = p.f*p.dx/(2*G*p.D*p.A^2);
p.A_leak   = pi*p.d_leak^2/4;
if p.leak_enabled, p.K_L = p.Cd_leak*p.A_leak*sqrt(2*G); else, p.K_L = 0; end
p.j_leak   = round_half_even(p.x_leak/p.dx);
p.x_leak_snapped = p.j_leak*p.dx;
p.Q2       = p.V0*p.A;
p.H_vap    = (p.vapour_pressure_Pa-p.atm_pressure_Pa)/(p.rho*G);
p.Re0      = p.rho*p.V0*p.D/p.mu;
p.x        = (0:p.N)*p.dx;
end
