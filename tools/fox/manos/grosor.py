# Grosor real de la mano por vertice (rayo hacia adentro por la normal hasta la cara de enfrente), para la translucidez (trm)
import sys; sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools/fox')
import numpy as np
from fmdl import Fmdl, meshes
out = {}
for sd in 'lr':
    m = meshes(Fmdl('/home/user/w/out4/hand_%s.fmdl' % sd))[0]; P = m['pos'].astype(float); N = m['nrm'][:, :3].astype(float)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    if ((P - P.mean(0)) * N).sum(1).mean() < 0: N = -N
    F = np.asarray(m['faces']).reshape(-1, 3); F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    A = P[F[:, 0]]; E1 = P[F[:, 1]] - A; E2 = P[F[:, 2]] - A
    O = P - N * 2e-4; Dv = -N; T = np.full(len(P), 0.06)
    for i in range(0, len(P), 256):
        o = O[i:i + 256, None]; d = Dv[i:i + 256, None]
        pv = np.cross(d, E2[None]); det = (E1[None] * pv).sum(-1); ok = np.abs(det) > 1e-14; inv = 1.0 / np.where(ok, det, 1)
        tv = o - A[None]; u = (tv * pv).sum(-1) * inv; qv = np.cross(tv, E1[None]); v = (d * qv).sum(-1) * inv; t = (E2[None] * qv).sum(-1) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-3)
        T[i:i + 256] = np.where(hit, t, 0.06).min(1)
    out['P' + sd] = P; out['T' + sd] = T
    print(sd, 'grosor mm: p5 %.1f mediana %.1f p95 %.1f' % tuple(np.percentile(T * 1000, [5, 50, 95])))
np.savez('/home/user/w/scan/grosor.npz', **out)
