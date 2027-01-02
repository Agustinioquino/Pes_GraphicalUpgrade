# (02/01/2027 vcc50i, Agustin: "revisa uniones y problemas con la luz") AUDITORIA DE UNIONES entre piezas que se dibujan juntas.
# Para un conjunto de fmdl (por ejemplo cuerpo + manos + piernas + cara) busca, entre cada par de mallas y dentro de cada malla:
#   PUNTOS SOLDADOS  vertices en el mismo lugar (a menos de 0.02 mm). En esos puntos mide:
#       LUZ     angulo entre los normales de los dos lados (mas de 3 grados = se ve una linea de luz en la costura)
#       HUESOS  diferencia de pesos por NOMBRE de hueso (mas de 2 / 255 = la costura se abre al moverse)
#   CASI UNION       bordes abiertos de una malla que quedan a menos de 3 mm del borde de otra sin tocarla (hueco o escalon)
# No mira el juego: mide los archivos. El variante por jugador y el musculo se suman despues en el shader (ver auditar_datos.py).
# Uso: python3 -I auditar_uniones.py etiqueta=archivo.fmdl[:malla,malla] ...     (sin lista de mallas = todas)
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(AQUI)]
from fmdl import Fmdl, meshes
from scipy.spatial import cKDTree
EPS, CASI = 2e-5, 3e-3

def cargar(args):
    piezas = []; nombres = {}
    for a in args:
        et, p = a.split('=', 1); sel = None
        if ':' in p and not os.path.exists(p): p, s = p.rsplit(':', 1); sel = [int(x) for x in s.split(',')]
        f = Fmdl(p)
        for k, M in enumerate(meshes(f)):
            if (sel is not None and k not in sel) or M['pos'] is None or M['faces'] is None or M['nrm'] is None: continue
            F = M['faces'].reshape(-1, 3); F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
            if not len(F): continue
            us = np.unique(F); P = M['pos'].astype(np.float64)
            # borde abierto: aristas usadas por un solo triangulo, con los vertices soldados por posicion dentro de la malla
            _, inv = np.unique(np.round(P / EPS).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel(); Fw = inv[F]
            E = np.sort(np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), axis=1); ue, cnt = np.unique(E, axis=0, return_counts=True)
            bw = np.zeros(inv.max() + 1, bool); bw[ue[cnt == 1].ravel()] = True
            W = {}
            if M['w'] is not None and M['idx'] is not None:
                for c in range(4):
                    for b in np.unique(M['idx'][us, c]):
                        m = (M['idx'][us, c] == b) & (M['w'][us, c] > 0)
                        if m.any(): W.setdefault(f.bones[b]['name'], np.zeros(len(us)))[m] += M['w'][us, c][m]
            for n in W: nombres[n] = 1
            piezas.append(dict(et='%s[%d]' % (et, k), P=P[us], N=M['nrm'][us, :3].astype(np.float64), W=W, borde=bw[inv[us]], vid=us))
    return piezas, sorted(nombres)

def main(args):
    piezas, nombres = cargar(args); out = []
    of = np.cumsum([0] + [len(p['P']) for p in piezas]); P = np.concatenate([p['P'] for p in piezas]); N = np.concatenate([p['N'] for p in piezas])
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    pz = np.concatenate([np.full(len(p['P']), i) for i, p in enumerate(piezas)])
    W = np.zeros((len(P), len(nombres)), np.float32)
    for i, p in enumerate(piezas):
        for n, v in p['W'].items(): W[of[i]:of[i + 1], nombres.index(n)] = v
    borde = np.concatenate([p['borde'] for p in piezas]); T = cKDTree(P)
    pr = T.query_pairs(EPS, output_type='ndarray')
    out.append('%d mallas, %d vertices en uso, %d pares de puntos soldados' % (len(piezas), len(P), len(pr)))
    if len(pr):
        a, b = pr[:, 0], pr[:, 1]; ang = np.degrees(np.arccos(np.clip((N[a] * N[b]).sum(1), -1, 1))); dw = np.abs(W[a] - W[b]).max(1)
        hw = (np.abs(W[a]).sum(1) > 0) & (np.abs(W[b]).sum(1) > 0)
        key = pz[a] * 1000 + pz[b]
        for k in np.unique(key):
            m = key == k; i, j = k // 1000, k % 1000
            na = int((ang[m] > 3).sum()); nw = int(((dw[m] > 2.5 / 255) & hw[m]).sum())
            s = '  %-22s con %-22s %5d puntos soldados' % (piezas[i]['et'], piezas[j]['et'] if i != j else '(ella misma)', int(m.sum()))
            s += ' | LUZ: %4d con normales distintos (peor %5.1f grados)' % (na, ang[m].max()) if na else ' | luz pareja (peor %.1f grados)' % ang[m].max()
            s += ' | HUESOS: %4d con pesos distintos (peor %.0f %%)' % (nw, 100 * dw[m][hw[m]].max()) if nw else ' | huesos iguales'
            if na or nw:
                q = np.where(m & ((ang > 3) | ((dw > 2.5 / 255) & hw)))[0]; yy = P[a[q], 1]
                s += ' | alturas %.2f a %.2f m' % (yy.min(), yy.max())
                if nw:
                    qq = q[np.argmax(dw[q])]; d = W[a[qq]] - W[b[qq]]; o = np.argsort(-np.abs(d))[:3]
                    s += ' | ej. ' + ', '.join('%s %+.0f %%' % (nombres[x], 100 * d[x]) for x in o if abs(d[x]) > 0.01)
            out.append(s)
    # casi uniones: borde de una malla cerca del borde de OTRA sin tocarla
    ib = np.where(borde)[0]
    if len(ib):
        Tb = cKDTree(P[ib]); prb = Tb.query_pairs(CASI, output_type='ndarray')
        if len(prb):
            a, b = ib[prb[:, 0]], ib[prb[:, 1]]; d = np.linalg.norm(P[a] - P[b], axis=1); m0 = (pz[a] != pz[b]) & (d > EPS)
            # un borde "casi" solo cuenta si ese vertice no tiene ademas un punto soldado en la otra malla
            sold = set()
            for x, y in pr: sold.add((x, pz[y])); sold.add((y, pz[x]))
            best = {}
            for x, y, dd in zip(a[m0], b[m0], d[m0]):
                for u, v in ((x, y), (y, x)):
                    if (u, pz[v]) in sold: continue
                    k = (u, pz[v])
                    if k not in best or dd < best[k][0]: best[k] = (dd, v)
            por = {}
            for (u, pj), (dd, v) in best.items(): por.setdefault((min(pz[u], pj), max(pz[u], pj)), []).append((dd, P[u, 1], np.degrees(np.arccos(np.clip((N[u] * N[v]).sum(), -1, 1)))))
            for (i, j), L in sorted(por.items()):
                L = np.array(L)
                out.append('  CASI UNION %-22s con %-22s %4d puntos de borde a menos de 3 mm sin tocarse: hueco p50 %.2f mm, peor %.2f mm; normales hasta %.0f grados; alturas %.2f a %.2f m' % (
                    piezas[i]['et'], piezas[j]['et'], len(L), 1000 * np.median(L[:, 0]), 1000 * L[:, 0].max(), L[:, 2].max(), L[:, 1].min(), L[:, 1].max()))
    print('\n'.join(out)); return out

if __name__ == '__main__':
    main(sys.argv[1:])
