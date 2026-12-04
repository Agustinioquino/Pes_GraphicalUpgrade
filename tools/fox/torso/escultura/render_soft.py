# PES21 FX (03/12) - dibujo por software (sin GPU) de mallas de triangulos: vista ortografica, z-buffer por muestras, normales
# interpoladas, luz de estudio (principal + relleno + contraluz), oclusion aproximada y brillo de piel. Para las capturas de la escultura.
import numpy as np
from scipy.ndimage import gaussian_filter

def normales(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N = np.zeros_like(P)
    for k in range(3): np.add.at(N, F[:, k], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-20)

def vista(yaw, pitch=0.0):
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    cp, sp = np.cos(np.radians(pitch)), np.sin(np.radians(pitch)); return np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ R

def dibujar(mallas, yaw, pitch=0.0, centro=(0, 1.28, 0.05), alto=0.80, tam=(900, 1100), fondo=(0.16, 0.17, 0.19), luz=None):
    """mallas: lista de (P, F, color rgb o por vertice, N o None). Devuelve imagen float (alto, ancho, 3)."""
    W, H = tam; R = vista(yaw, pitch); esc = H / alto; c0 = np.array(centro) @ R.T
    zb = np.full(H * W, -1e9, np.float32); nb = np.zeros((H * W, 3), np.float32); cb = np.zeros((H * W, 3), np.float32)
    for P, F, col, N in mallas:
        if N is None: N = normales(P, F)
        Q = (P @ R.T - c0); Nn = N @ R.T
        X = Q[:, 0] * esc + W / 2; Y = H / 2 - Q[:, 1] * esc; Zv = Q[:, 2]
        col = np.asarray(col, np.float32); C = np.broadcast_to(col, (len(P), 3)) if col.ndim == 1 else col
        e = np.maximum.reduce([np.hypot(X[F[:, a]] - X[F[:, b]], Y[F[:, a]] - Y[F[:, b]]) for a, b in ((0, 1), (1, 2), (2, 0))])
        ns = np.clip(np.ceil(e / 0.7).astype(int), 1, 64)
        for n in np.unique(ns):
            f = F[ns == n]
            ij = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]; b = np.array([[i, j, n - i - j] for i, j in ij], np.float32) / n
            if n == 1: b = np.array([[1/3, 1/3, 1/3], [1, 0, 0], [0, 1, 0], [0, 0, 1]], np.float32)
            for lo in range(0, len(f), 200000):
                g = f[lo:lo + 200000]
                x = X[g] @ b.T; y = Y[g] @ b.T; z = Zv[g] @ b.T
                ix = np.round(x).astype(int).ravel(); iy = np.round(y).astype(int).ravel(); z = z.ravel()
                ok = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H); pid = (iy * W + ix)[ok]; z = z[ok]
                o = np.argsort(z, kind="stable"); pid = pid[o]; z = z[o]
                m = z > zb[pid]                                   # el ultimo escrito (mas cerca) gana
                pid = pid[m]; sel = np.nonzero(ok)[0][o][m]
                zb[pid] = z[m]
                tri = sel // len(b); bi = sel % len(b)
                nb[pid] = np.einsum('kj,kjc->kc', b[bi], Nn[g[tri]]); cb[pid] = np.einsum('kj,kjc->kc', b[bi], C[g[tri]])
    zb = zb.reshape(H, W); nb = nb.reshape(H, W, 3); cb = cb.reshape(H, W, 3); m = zb > -1e8
    n = nb / (np.linalg.norm(nb, axis=2, keepdims=True) + 1e-9); n = n * np.where(n[..., 2:3] < 0, -1, 1)
    L = luz or [((-0.55, 0.55, 0.62), 1.00, (1.0, 0.97, 0.92)), ((0.75, 0.15, 0.45), 0.30, (0.75, 0.85, 1.0)), ((0.0, 0.85, -0.5), 0.25, (1, 1, 1))]
    img = np.zeros((H, W, 3), np.float32) + 0.10 * cb
    V = np.array([0, 0, 1.0])
    for d, pw, lc in L:
        d = np.array(d, float); d /= np.linalg.norm(d); nl = n @ d
        dif = np.clip((nl + 0.25) / 1.25, 0, 1) ** 1.4                         # difuso envolvente (piel)
        h = d + V; h /= np.linalg.norm(h); sp = np.clip(n @ h, 0, 1) ** 38 * 0.16 * (nl > 0)
        img += pw * (cb * dif[..., None] + sp[..., None]) * np.array(lc)
    zf = np.where(m, zb, np.nan); zfill = np.where(m, zb, zb[m].min() if m.any() else 0)
    ao = np.ones((H, W), np.float32)
    for s, a in ((3, 0.5), (9, 0.6), (24, 0.5)):
        bl = gaussian_filter(zfill, s) ; ao *= np.clip(1 - a * np.clip(bl - zfill, 0, None) / (0.004 * s), 0.35, 1)
    img *= ao[..., None]
    img = np.where(m[..., None], img, np.array(fondo, np.float32))
    return np.clip(img, 0, 1) ** (1 / 1.0)
