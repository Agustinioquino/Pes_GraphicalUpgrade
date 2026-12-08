# (06/12 23:5x) Linea fina clara en la muneca que se ve aun con "Original": la tiene arm_nrm (relieve en la costura mano / brazo).
# Medido: el relieve fino (pendiente p90 x2.5) esta del lado de la MANO a 1-3 mm de la costura (borde de la mano vieja de TorsoBody).
# Arreglo: lado mano, de 0 a D0..D1 mm de la costura el detalle fino se saca (queda la forma suave, gauss 4 texeles);
# lado brazo solo el primer 1.5 mm. Fuera de las islas (relleno) se copia el peso del texel mas cercano.
# uso: wrist_nrm_fix.py <arm_nrm_2k.npy> <hand_l.fmdl> <hand_r.fmdl> <cuerpo_u.fmdl> <salida.npy> [D0 mm] [D1 mm]
import sys; sys.path.insert(0, '/home/user/repo/tools/fox')
import numpy as np
from fmdl import Fmdl, meshes
from scipy.spatial import cKDTree
from scipy import ndimage
src, hl, hr, cu, out = sys.argv[1:6]
D0 = float(sys.argv[6]) * 1e-3 if len(sys.argv) > 6 else 3.5e-3
D1 = float(sys.argv[7]) * 1e-3 if len(sys.argv) > 7 else 5.5e-3
img = np.load(src); S = img.shape[0]
def rim(P, Fc):
    q = np.round(P, 5); _, wi = np.unique(q, axis=0, return_inverse=True); wi = wi.ravel()
    T = wi[Fc]; E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    u, cn = np.unique(E, axis=0, return_counts=True); Pw = np.zeros((wi.max() + 1, 3)); Pw[wi] = P
    e = u[cn == 1]; return Pw[e[:, 0]], Pw[e[:, 1]]
# costura de la muneca = bordes abiertos de las manos (densos: 8 puntos por arista)
segs = [rim(m['pos'].astype(float), m['faces']) for m in (meshes(Fmdl(hl))[0], meshes(Fmdl(hr))[0])]
pts = np.concatenate([a + (b - a) * t for a, b in segs for t in np.linspace(0, 1, 9)])
tree = cKDTree(pts)
parts = [meshes(Fmdl(hl))[0], meshes(Fmdl(hr))[0], meshes(Fmdl(cu))[4]]
dist = np.full((S, S), np.inf); cov = np.zeros((S, S), bool); isH = np.zeros((S, S), bool)
for pi, m in enumerate(parts):
    P = m['pos'].astype(float); UV = m['uv'][:, :2].astype(float); Fc = m['faces']
    dv = tree.query(P)[0]
    for f in Fc[dv[Fc].min(1) < D1 + 0.01]:
        u = UV[f, 0] * S - 0.5; v = UV[f, 1] * S - 0.5
        x0, x1 = int(np.floor(u.min())), int(np.ceil(u.max())); y0, y1 = int(np.floor(v.min())), int(np.ceil(v.max()))
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]; px = xx.ravel(); py = yy.ravel()
        d = (v[1] - v[2]) * (u[0] - u[2]) + (u[2] - u[1]) * (v[0] - v[2])
        if abs(d) < 1e-12: continue
        a = ((v[1] - v[2]) * (px - u[2]) + (u[2] - u[1]) * (py - v[2])) / d; b = ((v[2] - v[0]) * (px - u[2]) + (u[0] - u[2]) * (py - v[2])) / d; g = 1 - a - b
        ok = (a >= -0.02) & (b >= -0.02) & (g >= -0.02) & (px >= 0) & (px < S) & (py >= 0) & (py < S)
        if not ok.any(): continue
        X = np.c_[a[ok], b[ok], g[ok]] @ P[f]; dd = tree.query(X)[0]
        np.minimum.at(dist, (py[ok], px[ok]), dd); cov[py[ok], px[ok]] = True
        if pi < 2: isH[py[ok], px[ok]] = True
A0, A1 = 0.3e-3, 4.0e-3   # lado del brazo: rampa suave (no tiene el relieve, solo empalma)
k = np.ones((S, S))
s = np.clip((dist - D0) / (D1 - D0), 0, 1); sh = s * s * (3 - 2 * s)
s = np.clip((dist - A0) / (A1 - A0), 0, 1); sa = s * s * (3 - 2 * s)
k[cov & isH] = sh[cov & isH]; k[cov & ~isH] = sa[cov & ~isH]
# relleno: texeles sin cubrir a <= 6 del area tocada toman el peso del cubierto mas cercano
near, idx = ndimage.distance_transform_edt(~cov, return_indices=True)
fill = (~cov) & (near <= 6) & (k[idx[0], idx[1]] < 1)
k[fill] = k[idx[0][fill], idx[1][fill]]
k = ndimage.minimum_filter(k, size=7)   # el filtrado bilineal y los mips no leen texeles sin aplanar junto a la costura
o = img.astype(np.float32).copy()
MODE = int(sys.argv[8]) if len(sys.argv) > 8 else 1   # 1 = deja la forma suave (borroso sigma 4) y saca el detalle fino; 0 = plano
base = 127.5 + 0 * o[..., :2]
if MODE: base = np.dstack([ndimage.gaussian_filter(o[..., c], 4) for c in range(2)])
if MODE == 2:
    # (Agustin 23:53: "que no quede como borrado, llena ese espacio de manera organica") la franja queda sin el relieve de la linea
    # (forma plana) pero con el detalle fino (poros, pliegues chicos) copiado de la piel de al lado: para cada texel de la franja se
    # toma el paso alto (n - gauss 3) del texel corrido SHIFT mm hacia adentro de su isla, siguiendo el gradiente de la distancia.
    SH_H, SH_A = 7.0e-3, 4.5e-3
    dd = np.where(cov, dist, np.nan); dfill = np.where(cov, dist, dist[idx[0], idx[1]]) if False else np.where(np.isfinite(dist), dist, 0.0)
    dsm = ndimage.gaussian_filter(np.where(cov, dist, 0.0), 3); wsm = ndimage.gaussian_filter(cov.astype(float), 3)
    dsm = dsm / np.maximum(wsm, 1e-6); dsm[wsm < 0.05] = np.nan
    gy, gx = np.gradient(dsm); gm = np.hypot(gx, gy)
    band = (k < 0.999) & np.isfinite(gm) & (gm > 1e-6)
    hp = o[..., :2] - np.dstack([ndimage.gaussian_filter(o[..., c], 3) for c in range(2)])
    ys, xs = np.nonzero(band)
    near_, idx_ = ndimage.distance_transform_edt(~band, return_indices=True)
    sh = np.where(isH[ys, xs] | isH[idx[0][ys, xs], idx[1][ys, xs]], SH_H, SH_A)
    stp = sh / gm[ys, xs]; ux = gx[ys, xs] / gm[ys, xs]; uy = gy[ys, xs] / gm[ys, xs]
    sx = xs + ux * stp; sy = ys + uy * stp
    src = np.dstack([ndimage.map_coordinates(hp[..., c], [sy, sx], order=1, mode='nearest') for c in range(2)])[0]
    # sanity: el origen debe caer en piel sin tocar (k ~ 1); si no, se usa el detalle propio atenuado
    ksrc = ndimage.map_coordinates(k, [sy, sx], order=1, mode='nearest')
    good = ksrc > 0.95
    det = np.where(good[:, None], src, hp[ys, xs] * 0.0)
    kk = k[ys, xs][:, None]
    o[ys, xs, :2] = 127.5 + (o[ys, xs, :2] - 127.5) * kk + det * (1 - kk)
    print('franja %d texeles, con detalle copiado %.1f %%' % (len(ys), 100 * good.mean()))
    np.savez(out.replace('.npy', '_franja.npz'), ys=ys, xs=xs, sy=sy, sx=sx, k=k[ys, xs], good=good)   # para wrist_color_fix.py
else:
    o[..., :2] = base + (o[..., :2] - base) * k[..., None]
np.save(out.replace('.npy', '_dist.npy'), np.where(cov, dist, np.inf).astype(np.float32)); np.save(out, np.clip(np.round(o), 0, 255).astype(np.uint8)); np.save(out.replace('.npy', '_k.npy'), k.astype(np.float32))
print('texeles tocados %d (k < 0.99), cubiertos %d, relleno %d' % ((k < 0.99).sum(), (cov & (k < 0.99)).sum(), fill.sum()))
