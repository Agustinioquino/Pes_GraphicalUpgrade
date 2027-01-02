# cuanto de cada prenda queda DENTRO de la pierna nueva (A / B / C): tiene que dar ~0
import sys, numpy as np
from exportar import assemble
from geom import closest_on_tris
def axis_pt(V, side, y):
    m = (np.abs(V[:, 1] - y) < 0.006) & ((V[:, 0] > 0) == side); return V[m].mean(0)
names = sys.argv[1:] or ['tights_short', 'tights_middle', 'tights_long', 'spats', 'socks_noguard', 'socks_short', 'socks_middle', 'socks_long']
for op in 'ABC':
    V, UV, F, ys = assemble(op, 'short')
    for n in names:
        g = np.load('out_B/%s_geo.npz' % n); P = g['V']; sel = (P[:, 1] > float(__import__('os').environ.get('CHK_Y0', '0.33'))) & (P[:, 1] < 0.84); P = P[sel]
        t, b, d = closest_on_tris(P, V, F); cp = (V[F[t]] * b[:, :, None]).sum(1)
        cen = np.array([axis_pt(V, p[0] > 0, p[1]) for p in cp]); rad = cp - cen; rad[:, 1] = 0; rad /= np.linalg.norm(rad, axis=1, keepdims=True)
        sd = ((P - cp) * rad).sum(1)
        print(op, '%-14s' % n, 'dentro %5.1f %%' % (100 * (sd < 0).mean()), 'p1 %5.1f mm' % (np.percentile(sd, 1) * 1000), 'p50 %4.1f mm' % (np.median(sd) * 1000))
