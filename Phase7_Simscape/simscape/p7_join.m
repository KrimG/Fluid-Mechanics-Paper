function p7_join(mdl,h1,h2)
%P7_JOIN  Connect two physical ports; if the first/second already carries a line, branch onto it (try both orders).
try, add_line(mdl,h1,h2); return; catch e1, end
try, add_line(mdl,h2,h1); return; catch, end
error('Phase7:join','Could not connect ports (branching not accepted by this release): %s',e1.message);
end
