function [root7, root6] = p7_paths()
%P7_PATHS  Add Phase 6 (sibling folder) and Phase 7 folders to the path. Phase 6 is only read, never modified.
here = fileparts(mfilename('fullpath'));          % .../Phase7_Simscape/simscape
root7 = fileparts(here);
root6 = fullfile(fileparts(root7),'Phase6_MATLAB');
assert(isfolder(root6),'Phase7:noPhase6','Phase6_MATLAB must be a sibling of Phase7_Simscape (looked in %s)',root6);
addpath(genpath(root6)); addpath(here); addpath(fullfile(root7,'geometry')); addpath(fullfile(root7,'visualization'));
end
