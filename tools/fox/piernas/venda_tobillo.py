# (31/12 vcc50i, Agustin: "revisar ... las vendas de las piernas" para que no se atraviesen) VENDA DEL TOBILLO (taping.fmdl de Konami).
# MEDIDO con los modelos vivos: la venda va sobre la media con solo 0.6 a 1.5 mm de holgura; con la media corta nueva la media asoma
# hasta 1.3 mm adelante del tobillo, y los pesos de la venda difieren hasta 0.05 de los de la media (2 mm al flexionar el tobillo).
# Aca se le da HOLGURA de aire sobre TODAS las medias que se le pasen (la mayor de las cuatro en cada punto). Mismos vertices, indices,
# UV y pesos. No se tocan: los vertices que Konami mete adentro de la media (los bordes de arriba y abajo, que tapan el hueco) ni lo
# que queda dentro del botin (y < 0.110; ahi la media sale por adelante tambien con la de Konami).
# Uso: python3 venda_tobillo.py <taping.fmdl> <salida.fmdl> <media1.fmdl> [media2.fmdl ...]
import sys, os, zlib, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); sys.path.insert(0, os.path.dirname(AQUI))
from exportar import SP, fill_streams
from fmdl import Fmdl, meshes
from geom import vnormals, weld_index, closest_on_tris
HOLGURA = 0.0022
TOPE = 0.0050
BC = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1/3, 1/3, 1/3], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6]])
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

def cerca(X, V, N, F):
    """distancia con signo de X a la superficie (V, F) segun la normal de sus vertices (afuera = +), y distancia sin signo"""
    t, b, d = closest_on_tris(X, V, F); cp = (V[F[t]] * b[:, :, None]).sum(1); n = (N[F[t]] * b[:, :, None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    return ((X - cp) * n).sum(1), np.linalg.norm(X - cp, axis=1), t, b

def main(src, dst, *medias):
    F0 = Fmdl(src); MS = meshes(F0); socks = []
    for p in medias:
        m = meshes(Fmdl(p))[0]; V = m['pos'].astype(np.float64); N = m['nrm'][:, :3].astype(np.float64); F = np.asarray(m['faces']).reshape(-1, 3).astype(np.int64)
        k = (V[F][:, :, 1].min(1) < 0.20) & (V[F][:, :, 1].max(1) > 0.08); socks.append((V, N, F[k]))
    nuevo = {}; rep = []
    # la malla 0 (las dos piernas) trae ademas una capa de adentro en los mismos puntos: no tiene borde abierto. Se hace al final, copiando
    # el corrimiento de las mallas de una pierna (mismos puntos; calce a menos de 0.05 mm)
    hechoP, hechoD = [], []
    for mi, m in sorted(enumerate(MS), key=lambda x: -x[0]):
        M0 = SP.read_mesh(F0, mi); P = m['pos'].astype(np.float64); Fc = np.asarray(m['faces']).reshape(-1, 3).astype(np.int64)
        attrs = {vf['usage']: SP.decode(vf, SP.get_attr(M0, vf)) for vf in M0['vfs']}
        N0 = np.asarray(attrs[2], float)[:, :3]; N0n = N0 / (np.linalg.norm(N0, axis=1, keepdims=True) + 1e-12)
        # vertices que Konami metio adentro de alguna media (bordes): no se mueven
        SD = np.array([cerca(P, *s_)[0] for s_ in socks]); sd0 = SD.min(0)
        # borde abierto de la venda y su anillo vecino: ahi lo que esta adentro de la media es el doblez de Konami (no se mueve);
        # en el resto de la venda, estar adentro de una media es justamente el cruce que hay que sacar
        U0, inv0 = np.unique(np.round(P, 5), axis=0, return_inverse=True); inv0 = inv0.ravel(); tq = inv0[Fc]
        e = np.sort(np.concatenate([tq[:, [0, 1]], tq[:, [1, 2]], tq[:, [2, 0]]]), 1); e = e[e[:, 0] != e[:, 1]]; q, c = np.unique(e, axis=0, return_counts=True)
        bo = np.zeros(len(U0), bool); bo[np.unique(q[c == 1])] = True
        b1 = bo.copy(); b1[q[bo[q].any(1)].ravel()] = True                      # borde + un anillo
        fijo = b1[inv0] & (sd0 <= 0.0006)
        w = ss(0.110, 0.120, P[:, 1]) * np.where(fijo, ss(0.0, 0.0006, sd0), 1.0)
        libre = (P[:, 1] > 0.120) & ~fijo
        # direccion del corrimiento: la normal de la MEDIA de abajo (la venda de las dos piernas trae una capa de adentro con la normal al
        # reves en los mismos puntos: con la normal propia se iria para adentro)
        Dn = np.zeros_like(P)
        for s_ in socks:
            t, b, d = closest_on_tris(P, s_[0], s_[2]); n = (s_[1][s_[2][t]] * b[:, :, None]).sum(1); Dn += n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
        U, inv = np.unique(np.round(P, 5), axis=0, return_inverse=True); inv = inv.ravel()      # vertices repetidos (costura de UV, capa de adentro): se mueven juntos
        Du = np.zeros((len(U), 3)); np.add.at(Du, inv, Dn); Dn = Du[inv]; Dn /= np.linalg.norm(Dn, axis=1, keepdims=True) + 1e-12
        D = np.zeros(len(P)); Pn = P.copy()
        copia = not bo.any() and len(hechoP) > 0
        if copia:
            from scipy.spatial import cKDTree
            HP = np.concatenate(hechoP); HD = np.concatenate(hechoD); dd, ii = cKDTree(HP).query(P)
            Dv = np.where((dd < 5e-5)[:, None], HD[ii], 0.0); Pn = P + Dv; D = np.linalg.norm(Dv, axis=1); fijo = dd >= 5e-5
        for it in range(0 if copia else 8):
            need = np.zeros(len(P))
            S = (Pn[Fc][:, None, :, :] * BC[None, :, :, None]).sum(2).reshape(-1, 3); fi = np.repeat(np.arange(len(Fc)), len(BC)); wb = np.tile(BC, (len(Fc), 1))
            for V, N, F in socks:
                sd, dist, _, _ = cerca(S, V, N, F); nd = np.where((dist < 0.015) & (S[:, 1] > 0.116), HOLGURA - sd, 0.0)
                # cada vertice responde por si mismo; los puntos de adentro del triangulo solo cuentan si sus tres vertices se pueden mover
                # (si no, el vecino de un borde fijo se iria al tope tratando de levantar lo que no se mueve)
                tw = w[Fc[fi]].min(1)
                for k in range(3): np.maximum.at(need, Fc[fi, k], nd * np.where(wb[:, k] > 0.99, 1.0, np.where((wb[:, k] > 0.3) & (tw > 0.5), 1.0, 0.0)))
                # y al reves: puntos de la media con la venda a menos de HOLGURA por encima (medido sobre la normal de la media)
                Sv = (V[F][:, None, :, :] * BC[None, :4, :, None]).sum(2).reshape(-1, 3); Sn = (N[F][:, None, :, :] * BC[None, :4, :, None]).sum(2).reshape(-1, 3)
                kk = (Sv[:, 1] > 0.118) & (Sv[:, 1] < P[:, 1].max() - 0.002); Sv = Sv[kk]; Sn = Sn[kk] / (np.linalg.norm(Sn[kk], axis=1, keepdims=True) + 1e-12)
                t2, b2, d2 = closest_on_tris(Sv, Pn, Fc); cp2 = (Pn[Fc[t2]] * b2[:, :, None]).sum(1)
                al = ((cp2 - Sv) * Sn).sum(1); lat = np.linalg.norm((cp2 - Sv) - al[:, None] * Sn, axis=1)
                nd2 = np.where((lat < 0.0015) & (np.abs(al) < 0.012), HOLGURA - al, 0.0)       # solo si la venda esta justo encima de ese punto (no al costado de su borde)
                tw2 = w[Fc[t2]].min(1)
                for k in range(3): np.maximum.at(need, Fc[t2, k], nd2 * ((b2[:, k] >= 0.3) & (tw2 > 0.5)))
            need = np.clip(need, 0, None) * w
            nu = np.zeros(len(U)); np.maximum.at(nu, inv, need); need = nu[inv]
            if need.max() < 0.00005: break
            D = np.minimum(D + need, TOPE); Pn = P + Dn * D[:, None]
        if not copia: hechoP.append(P); hechoD.append(Pn - P)
        if os.environ.get('VENDA_DBG'):
            for i in np.argsort(-D)[:12]: print('   dbg v%d y %.3f x %.3f z %.3f D %.1f mm sd0 por media %s w %.2f' % (i, P[i, 1], P[i, 0], P[i, 2], D[i] * 1000, np.round(SD[:, i] * 1000, 1), w[i]))
        # normales nuevas solo donde se movio
        Nn = vnormals(Pn, Fc, weld_index(Pn)); Nn = np.where(((Nn * N0n).sum(1) < 0)[:, None], -Nn, Nn)
        mal = np.linalg.norm(Nn, axis=1) < 0.5; Nn[mal] = N0n[mal]
        mv = D > 1e-6; toca = np.zeros(len(P), bool); toca[Fc[mv[Fc].any(1)].ravel()] = True
        Nf = N0.copy(); Nf[toca] = Nn[toca]; T0 = np.asarray(attrs[14], float); Tn = T0[:, :3] - Nf * (T0[:, :3] * Nf).sum(1, keepdims=True); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True) + 1e-12
        Tn[~toca] = T0[~toca, :3]
        attrs[0] = Pn; attrs[2] = np.concatenate([Nf, np.asarray(attrs[2], float)[:, 3:]], 1); attrs[14] = np.concatenate([Tn, T0[:, 3:]], 1)
        nuevo[mi] = (len(Pn), Fc, fill_streams(M0, len(Pn), attrs))
        sd1 = np.min([cerca(Pn, *s)[0] for s in socks], 0)
        rep.append('  malla %d: %d de %d vertices movidos (medio %.1f, max %.1f mm), %d vertices de borde metidos en la media sin tocar | holgura de los libres: antes %.1f..%.1f mm, ahora %.1f..%.1f mm' % (
            mi, mv.sum(), len(P), D[mv].mean() * 1000 if mv.any() else 0, D.max() * 1000, fijo.sum(), np.percentile(sd0[libre], 2) * 1000, np.percentile(sd0[libre], 98) * 1000, np.percentile(sd1[libre], 2) * 1000, np.percentile(sd1[libre], 98) * 1000))
    rep = rep[::-1]
    out = SP.rebuild(F0, nuevo); open(dst, 'wb').write(out)
    A = meshes(Fmdl(dst))
    for a, m in zip(A, MS):
        assert np.array_equal(np.asarray(a['faces']), np.asarray(m['faces'])) and np.abs(a['uv'] - m['uv']).max() < 1e-6 and np.abs(a['pos'] - m['pos']).max() < TOPE + 1e-4
        assert np.array_equal(a['idx'], m['idx']) and np.abs(a['w'] - m['w']).max() < 1e-6, 'cambiaron los pesos'
    print('%s %08X -> %08X' % (os.path.basename(src), zlib.crc32(open(src, 'rb').read()), zlib.crc32(out))); print('\n'.join(rep))
if __name__ == '__main__': main(*sys.argv[1:])
