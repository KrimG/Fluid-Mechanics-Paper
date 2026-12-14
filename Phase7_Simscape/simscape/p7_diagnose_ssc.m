function p7_diagnose_ssc()
%P7_DIAGNOSE_SSC  Print the FULL ssc_build error (and every cause) so component syntax problems are visible.
here = fileparts(mfilename('fullpath')); old = pwd; c = onCleanup(@() cd(old)); cd(here); addpath(here);
if bdIsLoaded('Phase7_lib'), close_system('Phase7_lib',0); end
try, ssc_build('Phase7'); disp('ssc_build OK');
catch ME, disp(getReport(ME,'extended','Hyperlinks','off'));
    for k = 1:numel(ME.cause), fprintf('--- cause %d ---\n%s\n',k,getReport(ME.cause{k},'extended','Hyperlinks','off')); end
end
end
