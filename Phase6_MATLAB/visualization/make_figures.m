function make_figures(res, outdir)
%MAKE_FIGURES  Diagnostic figures from a result struct only (the solver never calls this).
if ~exist(outdir,'dir'), mkdir(outdir); end
p = res.p; fig = figure('Visible','off');
subplot(2,2,1); plot(res.x,res.H(1,:),res.x,res.H(round(0.5/p.dt)+1,:)); xlabel('x [m]'); ylabel('H [m]'); title('Head profile t=0, 0.5 s'); grid on
subplot(2,2,2); for k=1:numel(p.sensors_x), plot(res.t,res.P(:,round_half_even(p.sensors_x(k)/p.dx)+1)/1e3); hold on; end
xlabel('t [s]'); ylabel('p [kPa]'); title('Sensor pressures'); grid on; xlim([0 min(5,res.t(end))])
subplot(2,2,3); plot(res.t,res.Q_leak*1e3); xlabel('t [s]'); ylabel('Q_{leak} [L/s]'); title('Leak discharge'); grid on
subplot(2,2,4); plot(res.t,res.tau); xlabel('t [s]'); ylabel('\tau'); title('Valve opening'); grid on
exportgraphics(fig,fullfile(outdir,'diagnostics.png'),'Resolution',150); close(fig);
end
