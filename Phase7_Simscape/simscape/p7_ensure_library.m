function libname = p7_ensure_library()
%P7_ENSURE_LIBRARY  (Re)build Phase7_lib.slx from +Phase7/*.ssc with ssc_build when missing/stale.
here = fileparts(mfilename('fullpath')); libname = 'Phase7_lib'; libfile = fullfile(here,[libname '.slx']);
srcs = dir(fullfile(here,'+Phase7','*.ssc')); need = ~isfile(libfile);
if ~need, need = any([srcs.datenum] > dir(libfile).datenum); end
if need
    old = pwd; c = onCleanup(@() cd(old)); cd(here);
    if bdIsLoaded(libname), close_system(libname,0); end
    ssc_build('Phase7');
end
if ~bdIsLoaded(libname), load_system(libfile); end
end
