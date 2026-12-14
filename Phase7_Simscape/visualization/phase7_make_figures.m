function files = phase7_make_figures(g, r, outdir, times)
%PHASE7_MAKE_FIGURES  Save 3D scene snapshots (PNG) at several times.
if nargin<4, times = [0 0.5 1.0 2.0]; end
if ~isfolder(outdir), mkdir(outdir); end
files = strings(0,1);
for tq = times
    f = phase7_scene(g,r,tq,'Visible','off'); fn = fullfile(outdir,sprintf('p7_scene_t%04.0fms.png',1e3*tq));
    exportgraphics(f,fn,'Resolution',130); close(f); files(end+1,1) = string(fn); %#ok<AGROW>
end
end
