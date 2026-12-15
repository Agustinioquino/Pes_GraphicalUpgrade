# calentadores (tights_short / middle / long), spats y medias sin canillera (socks_noguard) de Konami AJUSTADOS a la pierna nueva.
# Misma malla de Konami (UV, pesos, color, cantidad de indices: los disenos y la DLL no cambian); cada vertice se mueve en su
# direccion desde el eje de la pierna nueva: radio nuevo = su radio + (pierna nueva mas gruesa de A / B / C - pierna de Konami en esa
# direccion), y nunca menos que la pierna nueva + holgura (calza 0.6 mm, media 1.2 mm). Abajo (tobillo, dentro del botin) se queda
# como Konami. Normales y tangentes recalculadas.
import sys, os, numpy as np, trimesh
from exportar import SP, Fmdl, FPK, fill_streams
from geom import vnormals, tangents, weld_index
from ejes import live
from medias import ss
ROPA = {'tights_short': 0.0021, 'tights_middle': 0.0021, 'tights_long': 0.0021, 'spats': 0.0016, 'socks_noguard': 0.0014}   # holgura: tela + flecha de los triangulos grandes de Konami
D = {(op, s): np.load('pierna_%s_%s.npz' % (op, s)) for op in 'ABC' for s in 'lr'}
KLEG = live('thigh_short'); KSOCK = live('socks_noguard')
KMESH = trimesh.Trimesh(KLEG['pos'].astype(float), KLEG['faces'], process=False)
def frame(side, y):
    B = D[('B', side)]; ty = B['y']
    i = np.clip(np.searchsorted(ty, y) - 1, 0, len(ty) - 2); t = np.clip((y - ty[i]) / (ty[i + 1] - ty[i]), 0, 1)[:, None]
    c = B['RC'][i] * (1 - t) + B['RC'][i + 1] * t; f = B['RF'][i] * (1 - t) + B['RF'][i + 1] * t; s = B['RSd'][i] * (1 - t) + B['RSd'][i + 1] * t
    f /= np.linalg.norm(f, axis=1, keepdims=True); s /= np.linalg.norm(s, axis=1, keepdims=True)
    return c, f, s, i, t
def env(side, i, t, th):
    out = None
    for op in 'ABC':
        X = D[(op, side)]; RR = X['RR']; thl = X['th']
        r0 = np.array([np.interp(a, thl, RR[k], period=2 * np.pi) for a, k in zip(th, i)])
        r1 = np.array([np.interp(a, thl, RR[k + 1], period=2 * np.pi) for a, k in zip(th, i)])
        r = r0 * (1 - t[:, 0]) + r1 * t[:, 0]; out = r if out is None else np.maximum(out, r)
    return out
def fit(name):
    F0 = Fmdl(FPK + name + '.fmdl'); M0 = SP.read_mesh(F0, 0); m = live(name)
    P = m['pos'].astype(float); Fc = m['faces'].astype(np.int64); gap = ROPA[name]
    Pn = P.copy()
    for side, sg in (('l', 1), ('r', -1)):
        sel = np.where((P[:, 0] * sg > 0) & (P[:, 1] > 0.14))[0]
        if not len(sel): continue
        y = P[sel, 1]; c, f, s, i, t = frame(side, y)
        q = P[sel] - c; th = np.arctan2((q * s).sum(1), (q * f).sum(1)) % (2 * np.pi)
        d = np.cos(th)[:, None] * f + np.sin(th)[:, None] * s
        rp = (q * d).sum(1); hh = q - rp[:, None] * d                     # radio de la prenda y lo que no es radial (se conserva)
        rn = env(side, i, t, th)
        # pierna de Konami en esa direccion (rayo desde el eje nuevo); donde no hay pierna de Konami (abajo) se usa la prenda misma
        loc, ir, _ = KMESH.ray.intersects_location(c, d, multiple_hits=False)
        rk = np.full(len(sel), np.nan); rk[ir] = ((loc - c[ir]) * d[ir]).sum(1)
        bad = ~np.isfinite(rk) | (rk > 0.2) | (rk < 0.01)
        delta = np.where(bad, 0.0, rn - rk)
        w = ss(0.20, 0.30, y)                                                 # tobillo / botin: como Konami
        rnew = rp + delta * w
        rnew = np.where(y > 0.24, np.maximum(rnew, rn + gap), rnew)
        Pn[sel] = c + rnew[:, None] * d + hh
    weld = weld_index(Pn); N = vnormals(Pn, Fc, weld)
    if ((N * (Pn - Pn.mean(0) * [0, 1, 0] - np.where(Pn[:, :1] > 0, [[0.13, 0, 0.05]], [[-0.13, 0, 0.05]]))).sum(1) < 0).mean() > 0.5: N = -N
    N0 = m['nrm'][:, :3].astype(float)
    if (N * N0).sum(1).mean() < 0: N = -N                                     # mismo lado que las de Konami
    T, tw = tangents(Pn, Fc, m['uv'].astype(float), N)
    T0 = m['tan'].astype(float); tw = np.sign(T0[:, 3]); tw[tw == 0] = 1          # signo de la binormal como Konami
    attrs = {}
    for vf in M0['vfs']: attrs[vf['usage']] = SP.decode(vf, SP.get_attr(M0, vf))
    attrs[0] = Pn; attrs[2] = np.concatenate([N, np.zeros((len(Pn), 1))], 1); attrs[14] = np.concatenate([T, tw[:, None]], 1)
    out = SP.rebuild(F0, {0: (len(Pn), Fc, fill_streams(M0, len(Pn), attrs))})
    mv = np.linalg.norm(Pn - P, axis=1) * 1000
    return out, dict(nv=len(Pn), ni=len(Fc) * 3, mueve_mm=np.percentile(mv, [50, 95, 100]).round(1).tolist()), Pn, Fc
if __name__ == '__main__':
    od = sys.argv[1] if len(sys.argv) > 1 else 'out_B'
    for n in ROPA:
        b, info, Pn, Fc = fit(n); open(os.path.join(od, n + '.fmdl'), 'wb').write(b); np.savez(os.path.join(od, n + '_geo.npz'), V=Pn, F=Fc); print(n, info)
