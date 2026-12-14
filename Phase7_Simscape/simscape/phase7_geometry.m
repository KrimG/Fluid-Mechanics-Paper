function g = phase7_geometry(cfg6, cfg7)
%PHASE7_GEOMETRY  Single source of truth for 3D layout AND hydraulic segmentation.
%   Both the Simscape network builder and the 3D scene must consume this struct, so that
%   geometry and physics cannot drift apart. Units: m. Axis +x = flow direction (reservoir -> valve).
%   g = phase7_geometry()                      uses Phase 6 default config
here = fileparts(mfilename('fullpath')); root7 = fileparts(here); root = fileparts(root7);
if nargin<1 || isempty(cfg6), cfg6 = fullfile(root,'Phase6_MATLAB','config','default_config.json'); end
if nargin<2 || isempty(cfg7), cfg7 = fullfile(root7,'config','phase7_default_config.json'); end
addpath(genpath(fullfile(root,'Phase6_MATLAB')));
p = load_config(cfg6); s7 = jsondecode(fileread(cfg7)); gc = s7.geometry;
n = gc.n_segments; Lseg = p.L/n;
assert(abs(Lseg-gc.segment_length_m)<1e-12, 'n_segments*segment_length must equal L');
edges = (0:n)*Lseg;                                   % segment boundary x-coordinates
% every leak/sensor position must coincide with a segment boundary (no hydraulic re-meshing)
onGrid = @(x) all(abs(x./Lseg - round(x./Lseg)) < 1e-9);
assert(onGrid(p.x_leak) && onGrid(p.sensors_x), 'leak/sensor positions not on segment boundaries');
g = struct();
g.L = p.L; g.D = p.D; g.wall = gc.wall_thickness_m; g.n_segments = n; g.edges = edges;
g.seg_center_x = (edges(1:end-1)+edges(2:end))/2;
g.x_leak = p.x_leak; g.leak_edge_index = round(p.x_leak/Lseg)+1;   % 1-based index into edges
g.d_leak = p.d_leak; g.leak_stub_length = gc.leak_stub_length_m;
g.sensors_x = p.sensors_x; g.sensor_edge_index = round(p.sensors_x/Lseg)+1;
g.sensor_names = compose('S%d',1:numel(p.sensors_x));
g.z = gc.z_elevation_m;
g.reservoir_x = 0; g.valve_x = p.L;
g.A = pi*p.D^2/4; g.volume = g.A*p.L;
g.phase6_params = p;
end
