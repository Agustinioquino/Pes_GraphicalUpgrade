# (31/12 vcc50i) cuanto de cada calentador queda ADENTRO de la piel, en reposo, con los modelos vivos. Uso: python3 medir_ropa_vivo.py <carpeta con los fmdl>
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
from geom import closest_on_tris
def carga(p):
    F = Fmdl(p); out = []
    for m in meshes(F):
        out.append((m['pos'].astype(np.float64), m['nrm'][:, :3].astype(np.float64), np.asarray(m['faces']).reshape(-1, 3)))
    return out
def junta(ms):
    V = np.concatenate([m[0] for m in ms]); N = np.concatenate([m[1] for m in ms]); o = 0; Fs = []
    for m in ms: Fs.append(m[2] + o); o += len(m[0])
    return V, N, np.concatenate(Fs)
D = sys.argv[1]
pares = [('tights_short', 'thigh_short'), ('tights_middle', 'thigh_middle'), ('tights_long', 'thigh_long'), ('spats', 'thigh_short'),
         ('tights_short_classic', 'thigh_short_classic'), ('tights_middle_classic', 'thigh_middle_classic'), ('tights_long_classic', 'thigh_long_classic'), ('spats_classic', 'thigh_short_classic'),
         ('taping', 'thigh_short'), ('taping', 'thigh_long')]
res = {}
for prenda, piel in pares:
    gm = carga(os.path.join(D, prenda + '.fmdl')); sk = carga(os.path.join(D, piel + '.fmdl'))
    P, PN, PF = junta(gm[:1]); V, N, F = junta(sk[:1])
    t, b, d = closest_on_tris(P, V, F); cp = (V[F[t]] * b[:, :, None]).sum(1); n = (N[F[t]] * b[:, :, None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    sd = ((P - cp) * n).sum(1)
    # solo donde hay piel debajo de verdad (el punto mas cercano no es un borde lejano)
    cerca = np.linalg.norm(P - cp, axis=1) < 0.03
    if not cerca.any(): print(prenda, piel, "sin piel cerca: dist min %.3f" % np.linalg.norm(P - cp, axis=1).min()); continue
    s = sd[cerca] * 1000
    print('%-22s sobre %-20s mallas %d/%d verts %5d | y %.2f..%.2f | adentro %5.1f %% | p1 %6.1f  p5 %6.1f  p50 %5.1f  p95 %5.1f mm | peor %6.1f mm en y %.2f' % (
        prenda, piel, len(gm), len(sk), len(P), P[:, 1].min(), P[:, 1].max(), 100 * (s < 0).mean(), np.percentile(s, 1), np.percentile(s, 5), np.median(s), np.percentile(s, 95), s.min(), P[cerca][np.argmin(s), 1]))
    res[prenda + '|' + piel] = (P, sd, cerca)
