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
ROPA = {'tights_short': 0.0021, 'tights_middle': 0.0021, 'tights_long': 0.0021, 'spats': 0.0016, 'socks_noguard': 0.0014,
        'tights_short_classic': 0.0021, 'tights_middle_classic': 0.0021, 'tights_long_classic': 0.0021, 'spats_classic': 0.0016}   # holgura: tela + flecha de los triangulos grandes de Konami
D = {(op, s): np.load('pierna_%s_%s.npz' % (op, s)) for op in 'ABC' for s in 'lr'}
KLEG = live('thigh_short'); KSOCK = live('socks_noguard')
KMESH = trimesh.Trimesh(KLEG['pos'].astype(float), KLEG['faces'], process=False)
KLC = live('thigh_short_classic'); KMESH_C = trimesh.Trimesh(KLC['pos'].astype(float), KLC['faces'], process=False)   # las classic se apoyan en la pierna classic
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
LEGS = None
def push_out(Pn, Fc, gap, it=4):
    """los triangulos grandes de Konami cortan la pierna entre vertices (rodilla, ingle): se miran puntos DENTRO de cada triangulo
    contra las tres piernas (A / B / C) y se empujan sus vertices hacia afuera lo que falte"""
    global LEGS
    from exportar import assemble
    from geom import closest_on_tris
    if LEGS is None: LEGS = [assemble(op, 'short') for op in 'ABC']
    bc = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1/3, 1/3, 1/3], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6]])
    for _ in range(it):
        S = (Pn[Fc][:, None, :, :] * bc[None, :, :, None]).sum(2).reshape(-1, 3); fi = np.repeat(np.arange(len(Fc)), len(bc)); wb = np.tile(bc, (len(Fc), 1))
        m = (S[:, 1] > 0.33) & (S[:, 1] < 0.84)
        need = np.zeros(len(S))
        for V, UV, F, ys in LEGS:
            t, b, d = closest_on_tris(S[m], V, F); cp = (V[F[t]] * b[:, :, None]).sum(1)
            n = np.cross(V[F[t, 1]] - V[F[t, 0]], V[F[t, 2]] - V[F[t, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
            cen = np.where(cp[:, :1] > 0, [[0.13, 0, 0.06]], [[-0.13, 0, 0.06]]); rad = cp - cen; rad[:, 1] = 0
            n *= np.sign((n * rad).sum(1))[:, None]
            sd = ((S[m] - cp) * n).sum(1); need[m] = np.maximum(need[m], gap - sd)
        fn = np.cross(Pn[Fc[:, 1]] - Pn[Fc[:, 0]], Pn[Fc[:, 2]] - Pn[Fc[:, 0]]); fc = Pn[Fc].mean(1)
        cc = np.where(fc[:, :1] > 0, [[0.13, 0, 0.06]], [[-0.13, 0, 0.06]]); fr = fc - cc; fr[:, 1] = 0
        out_ = (fn * fr).sum(1) > 0
        if out_.mean() < 0.5: out_ = ~out_                       # cara de afuera de la tela (las de adentro del puno no se tocan)
        need = np.minimum(need, 0.004)
        bad = (need > 0) & out_[fi]
        if not bad.any(): break
        push = np.zeros(len(Pn)); cnt = np.zeros(len(Pn))
        for k in range(3):
            np.maximum.at(push, Fc[fi[bad], k], need[bad] * np.clip(wb[bad, k] * 1.5, 0.3, 1.0))
        c = np.where(Pn[:, :1] > 0, [[0.13, 0, 0.06]], [[-0.13, 0, 0.06]]); dr = Pn - c; dr[:, 1] = 0; dr /= np.linalg.norm(dr, axis=1, keepdims=True) + 1e-12
        Pn = Pn + dr * (push * 1.1)[:, None]
    return Pn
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
        loc, ir, _ = (KMESH_C if name.endswith('_classic') else KMESH).ray.intersects_location(c, d, multiple_hits=False)
        rk = np.full(len(sel), np.nan); rk[ir] = ((loc - c[ir]) * d[ir]).sum(1)
        bad = ~np.isfinite(rk) | (rk > 0.2) | (rk < 0.01)
        delta = np.where(bad, 0.0, rn - rk)
        w = ss(0.20, 0.30, y)                                                 # tobillo / botin: como Konami
        rnew = rp + delta * w
        rnew = np.where(y > 0.24, np.maximum(rnew, rn + gap), rnew)
        Pn[sel] = c + rnew[:, None] * d + hh
    Pn = push_out(Pn, Fc, gap * 0.5)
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
