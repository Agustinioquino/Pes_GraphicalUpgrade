# ejes de las piernas: juego (thigh_short vivo) y escaneo; mapeo de alturas
import sys, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
from secc import radii, centroid, frame
C = '/home/user/w/piernas/fpk/'
NT = 72; TH = np.arange(NT) * 2 * np.pi / NT
def live(name, k=0):
    m = fmdl.meshes(fmdl.Fmdl(C + name + '.fmdl'))[k]; return m
SK = {'l': dict(H=np.array([0.09, 0.96, 0.053]), K=np.array([0.141, 0.543, 0.088]), A=np.array([0.194, 0.107, 0.041]))}
SK['r'] = {k: v * [-1, 1, 1] for k, v in SK['l'].items()}
def axis_horiz(V, F, ys, c0, it=3, near=0.16):
    """centro (centroide del corte horizontal) por altura, partiendo de c0(y)"""
    out = []
    n = np.array([0, 1.0, 0])
    for y in ys:
        c = c0(y).copy(); c[1] = y
        for _ in range(it):
            r, (f, s) = radii(V, F, c, n, TH, near)
            if not np.all(np.isfinite(r)): break
            g = centroid(r, TH); c = c + g[0] * f + g[1] * s
        out.append(c)
    return np.array(out)
def fit_curve(P, deg=3):
    y = P[:, 1]; cx = np.polyfit(y, P[:, 0], deg); cz = np.polyfit(y, P[:, 2], deg)
    return lambda yy: np.array([np.polyval(cx, yy), yy, np.polyval(cz, yy)]), lambda yy: (lambda t: t / np.linalg.norm(t))(np.array([np.polyval(np.polyder(cx), yy), 1.0, np.polyval(np.polyder(cz), yy)]))
if __name__ == '__main__':
    m = live('thigh_short'); V, F = m['pos'], m['faces']
    d = np.load('/home/user/w/piernas/scan/body_g.npz'); SV, SF = d['V'], d['F']
    for side, sg in (('l', 1), ('r', -1)):
        A, K = SK[side]['A'], SK[side]['K']
        line = lambda y: A + (K - A) * (y - A[1]) / (K[1] - A[1])
        G = axis_horiz(V, F, np.arange(0.33, 0.80, 0.02), line)
        # escaneo: guia inicial por cortes de componente (comp.py): izq x 0.34 en 0.10 -> 0.15 en 0.66 ; der x -0.09
        g0 = (lambda y: np.array([0.355 - 0.30 * y, y, -0.06 + 0.15 * y])) if side == 'l' else (lambda y: np.array([-0.09 - 0.0 * y, y, -0.04 + 0.05 * y]))
        S = axis_horiz(SV, SF, np.arange(0.10, 0.78, 0.02), g0)
        np.save('eje_juego_%s.npy' % side, G); np.save('eje_scan_%s.npy' % side, S)
        print(side, 'juego', np.round(G[::4], 3).tolist()); print(side, 'scan ', np.round(S[::4], 3).tolist())
