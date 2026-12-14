function fig = phase7_scene(g, r, tq, varargin)
%PHASE7_SCENE  3D scene of the pipeline built from the SAME geometry struct g and coloured by the logged
%   Simscape node pressures r.P_nodes at time tq. Top: full 1000 m (transverse dimensions exaggerated, lengths
%   to scale). Bottom-left: true-scale detail (1:1:1) at the leak. Bottom-right: sensor pressures vs time.
ip = inputParser; addParameter(ip,'RadiusScale',50); addParameter(ip,'Visible','on'); parse(ip,varargin{:});
s = ip.Results.RadiusScale;
[~,iq] = min(abs(r.t-tq)); Pq = r.P_nodes(iq,:)/1e3; cl = [min(r.P_nodes(:)) max(r.P_nodes(:))]/1e3;
if cl(2)<=cl(1), cl = cl + [-1 1]; end
tauq = interp1(r.t,r.tau,tq); if ~isfinite(tauq), tauq = 1; end, tauq = max(0,min(1,tauq)); Q0 = max(abs(r.Q_seg(1,:))); Qq = r.Q_seg(iq,:);
fig = figure('Visible',ip.Results.Visible,'Color','w','Position',[50 50 1300 820]);
tl = tiledlayout(fig,2,2,'TileSpacing','compact');
% ---- full view
ax1 = nexttile(tl,[1 2]); hold(ax1,'on'); draw_pipe(ax1,g,Pq,s); draw_parts(ax1,g,s,tauq,false);
for k = 2:4:g.n_segments
    quiver3(ax1,g.seg_center_x(k)-15,-1.9*g.D/2*s,0,30*Qq(k)/max(Q0,eps),0,0,0,'k','LineWidth',1.5,'MaxHeadSize',2);
end
xlim(ax1,[-35 g.L+35]); ylim(ax1,[-14 14]); zlim(ax1,[-16 14]); pbaspect(ax1,[4 1 1]); view(ax1,[-32 22]);
xlabel(ax1,'x (m)'); ylabel(ax1,'y (m, exaggerated)'); zlabel(ax1,'z (m, exaggerated)'); grid(ax1,'on'); colormap(ax1,parula);
setclim(ax1,cl); cb = colorbar(ax1); cb.Label.String = 'Gauge pressure (kPa)';
title(ax1,sprintf('Phase 7: 1-D Simscape hydraulics on 3D geometry  |  t = %.3f s  |  radius x%g (lengths to scale)  |  valve opening tau = %.2f',tq,s,tauq));
% ---- true-scale detail at leak
ax2 = nexttile(tl); hold(ax2,'on'); draw_pipe(ax2,g,Pq,1); draw_parts(ax2,g,1,tauq,true);
xlim(ax2,g.x_leak+[-6 6]); ylim(ax2,[-1 1]); zlim(ax2,[-1.0 0.6]); daspect(ax2,[1 1 1]); view(ax2,[-30 20]);
xlabel(ax2,'x (m)'); ylabel(ax2,'y (m)'); zlabel(ax2,'z (m)'); grid(ax2,'on'); colormap(ax2,parula); setclim(ax2,cl);
title(ax2,sprintf('True scale 1:1:1 at leak (x = %g m, D = %g m, d_{leak} = %g mm)',g.x_leak,g.D,1e3*g.d_leak));
% ---- sensors
ax3 = nexttile(tl); plot(ax3,r.t,r.P_sensors/1e3,'LineWidth',1.1); hold(ax3,'on'); xline(ax3,tq,'k--');
xlabel(ax3,'t (s)'); ylabel(ax3,'Gauge pressure (kPa)'); grid(ax3,'on'); legend(ax3,cellstr(g.sensor_names),'Location','best');
title(ax3,'Sensor pressures (Simscape nodes at 100/300/500/700/900 m)');
end
function setclim(ax,cl), if exist('clim','file'), clim(ax,cl); else, caxis(ax,cl); end, end
function draw_pipe(ax,g,Pq,s)
[xc,yc,zc] = cylinder(g.D/2*s,32);
for k = 1:g.n_segments
    X = g.edges(k)+zc*g.Lseg; Y = xc; Z = yc+g.z; C = repmat([Pq(k);Pq(k+1)],1,size(xc,2));
    surf(ax,X,Y,Z,C,'EdgeColor','none','FaceColor','interp','Tag',sprintf('p7_pipe_s%g',s));
end
end
function draw_parts(ax,g,s,tau,detail)
r = g.D/2*s;
if ~detail
    [xc,yc,zc] = cylinder(8,40); surf(ax,-20+zc*20,xc,yc+g.z,'FaceColor',[0.3 0.5 0.9],'FaceAlpha',0.35,'EdgeColor','none','Tag','p7_reservoir');
    text(ax,-30,0,12,'Reservoir (schematic)','FontSize',8);
    [xc,yc,zc] = cylinder(1.6*r,24); surf(ax,g.L+zc*10,xc,yc+g.z,'FaceColor',[1-tau tau 0],'EdgeColor','none','Tag','p7_valve');
    text(ax,g.L-60,0,1.9*r+3,sprintf('Valve (tau=%.2f)',tau),'FontSize',8);
    stub = 10;
else
    stub = g.leak_stub_length;
end
[xc,yc,zc] = cylinder(g.d_leak/2*s,12);
surf(ax,g.x_leak+xc,yc,g.z-r-zc*stub,'FaceColor',[0.85 0.1 0.1],'EdgeColor','none','Tag','p7_leak');
plot3(ax,g.x_leak,0,g.z-r-stub,'v','MarkerFaceColor','r','MarkerEdgeColor','r');
text(ax,g.x_leak,0,g.z-r-stub-ifelse(detail,0.1,2.5),'Leak','Color','r','FontSize',8,'HorizontalAlignment','center');
for k = 1:numel(g.sensors_x)
    plot3(ax,g.sensors_x(k),0,g.z+r*1.3+ifelse(detail,0.05,0),'o','MarkerFaceColor','k','MarkerEdgeColor','k','MarkerSize',5);
    text(ax,g.sensors_x(k),0,g.z+r*1.3+ifelse(detail,0.2,3),char(g.sensor_names(k)),'FontSize',8,'HorizontalAlignment','center');
end
end
function y = ifelse(c,a,b), if c, y = a; else, y = b; end, end
