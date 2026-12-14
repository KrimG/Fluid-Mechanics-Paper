function results = run_all_tests()
%RUN_ALL_TESTS  Run every Phase 6 test and print a summary table.
here = fileparts(mfilename('fullpath')); addpath(genpath(here));
results = runtests(fullfile(here,'tests','PipeflowTests.m')); disp(table(results));
end
