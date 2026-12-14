function g = phase7_geometry(p, cfg7)
%PHASE7_GEOMETRY  Single source of truth for the 3D layout AND the hydraulic segmentation.
%   g = phase7_geometry()          Phase 6 default parameters
%   g = phase7_geometry(p)         p = Phase 6 parameter struct (hydraulic_parameters) or config path
%   Units: m. +x = flow direction (reservoir at x=0 -> valve at x=L). Straight horizontal pipe.
here = fileparts(mfilename('fullpath')); root7 = fileparts(here);
addpath(fullfile(root7,'simscape')); [~,root6] = p7_paths();
if nargin<1 || isempty(p), p = load_config(fullfile(root6,'config','default_config.json')); end
if ischar(p) || isstring(p), p = load_config(char(p)); end
if nargin<2 || isempty(cfg7), cfg7 = fullfile(root7,'config','phase7_default_config.json'); end
gc = jsondecode(fileread(cfg7)).geometry;
n = gc.n_segments; Lseg = p.L/n; stride = p.N/n;
assert(abs(stride-round(stride))<1e-12,'N must be a multiple of n_segments (MOC nodes must coincide with segment edges)');
edges = (0:n)*Lseg;
onGrid = @(x) all(abs(x./Lseg - round(x./Lseg)) < 1e-9);
assert(onGrid(p.x_leak) && onGrid(p.sensors_x),'leak/sensor positions must lie on segment boundaries');
assert(abs(p.x_leak - p.x_leak_snapped) < 1e-9,'leak position must coincide with a MOC node');
g = struct('L',p.L,'D',p.D,'wall',gc.wall_thickness_m,'n_segments',n,'Lseg',Lseg,'edges',edges, ...
    'seg_center_x',(edges(1:end-1)+edges(2:end))/2,'z',gc.z_elevation_m, ...
    'x_leak',p.x_leak,'leak_edge_index',round(p.x_leak/Lseg)+1,'d_leak',p.d_leak,'leak_stub_length',gc.leak_stub_length_m, ...
    'sensors_x',p.sensors_x,'sensor_edge_index',round(p.sensors_x/Lseg)+1, ...
    'sensor_names',{compose('S%d',1:numel(p.sensors_x))},'reservoir_x',0,'valve_x',p.L, ...
    'A',pi*p.D^2/4,'moc_stride',stride);
g.moc_cols = (0:n)*stride + 1;                     % MOC column of every segment edge (1-based)
g.volume = g.A*p.L;
end
