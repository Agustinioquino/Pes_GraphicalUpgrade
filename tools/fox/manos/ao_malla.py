"""(08/12 azl302) Agustin (visor, vista Oclusion): "hay que rehacer la oclusion" (la de la mano eran manchas sueltas del relieve del
escaneo y el brazo no tenia). Oclusion ambiente calculada desde la MALLA en reposo (mano + brazo juntos): por vertice, 128 rayos en
el hemisferio (peso coseno), alcance 30 mm con caida suave; pasa al atlas 2048 por los 4 vertices mas cercanos de cada texel
(posiciones de bake4k_o7) y se le suma un 30 % de la cavidad fina vieja. uso: ao_malla.py <ao2k viejo.npy> <salida ao2k.npy>"""
import sys; sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools/fox')
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
from prev_textura import Mesh
old, dst = sys.argv[1:3]
arm = Mesh('/home/user/w/cu_new/cuerpo_u_1.fmdl', 4); hl = Mesh('/home/user/w/out7/hand_l.fmdl', 0); hr = Mesh('/home/user/w/out7/hand_r.fmdl', 0)
parts = [hl, hr, arm]; off = np.cumsum([0] + [len(m.P) for m in parts])
P = np.concatenate([m.P for m in parts]); N = np.concatenate([m.N for m in parts]); N /= np.linalg.norm(N, axis=1, keepdims=True)
F = np.concatenate([m.faces + o for m, o in zip(parts, off)])
A, B, C = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; cen = (A + B + C) / 3; rad = np.max(np.linalg.norm(np.stack([A, B, C], 1) - cen[:, None], axis=2), 1)
DM = 0.030; tc = cKDTree(cen); rng = np.random.default_rng(3); NR = 128
u1, u2 = rng.random(NR), rng.random(NR); r = np.sqrt(u1); ph = 2 * np.pi * u2; loc = np.stack([r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - u1)], 1)   # coseno
ao = np.ones(len(P))
cand = tc.query_ball_point(P, DM + rad.max())
for i in range(len(P)):
    n = N[i]; t = np.cross(n, [0, 1, 0] if abs(n[1]) < 0.9 else [1, 0, 0]); t /= np.linalg.norm(t); b = np.cross(n, t)
    D = loc[:, 0:1] * t + loc[:, 1:2] * b + loc[:, 2:3] * n; o = P[i] + n * 0.0004
    ci = np.asarray(cand[i]); ci = ci[~(F[ci] == i).any(1)]
    if len(ci) == 0: continue
    e1 = B[ci] - A[ci]; e2 = C[ci] - A[ci]                       # Moller-Trumbore, rayos x triangulos
    pv = np.cross(D[:, None, :], e2[None]); det = (pv * e1[None]).sum(-1); ok = np.abs(det) > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    tv = o - A[ci]; uu = (pv * tv[None]).sum(-1) * inv; qv = np.cross(tv, e1); vv = (D[:, None, :] * qv[None]).sum(-1) * inv; tt = (qv * e2).sum(-1)[None] * inv
    hit = ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt > 1e-5) & (tt < DM)
    dmin = np.where(hit, tt, DM).min(1); occ = (1 - dmin / DM) ** 2
    ao[i] = 1 - occ.mean()
    if i % 4000 == 0: print(i, len(P), flush=True)
# suavizado leve por la malla soldada (vecinos a < 2.5 mm)
tv_ = cKDTree(P); nb = tv_.query_ball_point(P, 0.0025); ao = np.array([ao[j].mean() for j in nb])
print('ao por vertice: mano p1 %.2f p50 %.2f | brazo p1 %.2f p50 %.2f' % (np.percentile(ao[:off[2]], 1), np.median(ao[:off[2]]), np.percentile(ao[off[2]:], 1), np.median(ao[off[2]:])))
np.save('/tmp/ao_vert.npy', ao)
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); ys = Z['ys'].astype(int) // 2; xs = Z['xs'].astype(int) // 2; Pt = Z['P'].astype(float); ow = Z['owner']
out = np.ones((2048, 2048)); cnt = np.zeros((2048, 2048))
for owner, (a_, b_) in ((1, (off[0], off[1])), (2, (off[1], off[2])), (3, (off[2], off[3]))):
    m = ow == owner; key = ys[m] * 2048 + xs[m]; uq, first = np.unique(key, return_index=True); pt = Pt[m][first]
    d, j = cKDTree(P[a_:b_]).query(pt, k=4); w = 1 / (d + 2e-4) ** 2; v = (ao[a_:b_][j] * w).sum(1) / w.sum(1)
    out[uq // 2048, uq % 2048] = v; cnt[uq // 2048, uq % 2048] = 1
# relleno fuera de las islas (para los mips): el valor del texel valido mas cercano
from scipy.ndimage import distance_transform_edt
idx = distance_transform_edt(cnt == 0, return_distances=False, return_indices=True); out = out[idx[0], idx[1]]
out = np.clip((out - 0.0) / 1.0, 0, 1) ** 1.25                 # un poco mas de contraste en los huecos
fine = np.load(old).astype(np.float64); fine = fine / 255.0 if fine.max() > 1.5 else fine
res = np.clip(out * fine ** 0.3, 0, 1)
np.save(dst, res.astype(np.float32)); print('ok', dst, 'media mano %.3f brazo %.3f' % (res[ys[ow != 3], xs[ow != 3]].mean(), res[ys[ow == 3], xs[ow == 3]].mean()))
