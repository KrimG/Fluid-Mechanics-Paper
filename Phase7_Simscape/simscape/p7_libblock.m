function b = p7_libblock(compPath)
%P7_LIBBLOCK  Path of the Phase7_lib block generated from component compPath, e.g. 'Phase7.PipeSegment'.
lib = p7_ensure_library(); short = extractAfter(compPath,'.');
L = find_system(lib,'SearchDepth',3,'Type','Block');
for i = 1:numel(L)
    try cp = get_param(L{i},'ComponentPath'); catch, continue; end
    if strcmp(cp,compPath) || endsWith(cp,['.' short]), b = L{i}; return; end
end
error('Phase7:libblock','Component %s not found in %s. Blocks seen: %s',compPath,lib,strjoin(L,' | '));
end
