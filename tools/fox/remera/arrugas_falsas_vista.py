# (31/12 vcc50i) vista previa de las ARRUGAS FALSAS (fila 764): con la remera del juego EN REPOSO (sin compresion del simulador) dibuja lo que
# suman las dos medidas del bloque de arrugas dinamicas de 7e64: "por triangulo" (amtC, rojo) y "curvatura" (curvW, verde), antes y despues.
# Necesita lo mismo que pliegues_vista.py. Uso: PES_GEO=geo_full.npz python arrugas_falsas_vista.py tile_viejo.dds tile_nuevo.dds salida.png
"""amtC y curvW salen de derivadas de pantalla, pero el cociente no depende de la camara: se calculan aca por triangulo con la UV1 y la
posicion / normal de los vertices (misma metrica G que el shader). svPhys = 0 (reposo)."""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
import cuello_vista as cv
from pliegues_vista import tile

def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def por_triangulo(P, N, U, F, y69=0.47):
    """-> amtC, raw (curvatura sin restar), cdir (direccion comprimida en UV) por triangulo"""
    P = P.astype(np.float64); U = U.astype(np.float64); N = N / np.linalg.norm(N, axis=1, keepdims=True)
    d1, d2 = U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    def duv(e1, e2): return (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None], (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
    Pu, Pv = duv(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    Nu, Nv = duv(N[F[:, 1]] - N[F[:, 0]], N[F[:, 2]] - N[F[:, 0]])
    g11, g22, g12 = (Pu * Pu).sum(1), (Pv * Pv).sum(1), (Pu * Pv).sum(1)
    tr = g11 + g22; disc = np.sqrt(np.maximum(tr * tr / 4 - (g11 * g22 - g12 * g12), 0)); lmax = tr / 2 + disc; lmin = np.maximum(tr / 2 - disc, 1e-12)
    aniso = np.sqrt(lmax / lmin)
    amtC = sm(1 + y69 * 0.8, 1 + y69 * 4.0, aniso) ** 2 * 0.6
    cd = np.stack([lmin - g22, g12], 1); nn = np.linalg.norm(cd, axis=1, keepdims=True)
    cd = np.where(nn > 1e-14, cd / np.maximum(nn, 1e-14), np.where((g11 < g22)[:, None], [[1.0, 0.0]], [[0.0, 1.0]]))
    raw = (np.linalg.norm(Nu, axis=1) + np.linalg.norm(Nv, axis=1)) / (2048 * 0.002) * 0.08
    return amtC.astype(np.float32), raw.astype(np.float32), cd.astype(np.float32)

def raster_tri(R, center, ppm):
    """como cv.raster, pero devuelve tambien el numero de triangulo de la remera en cada pixel (-1 = cuello o fondo)"""
    pid, o = cv.raster(R, center, ppm)
    g = cv.g; P = (g['sP'] - center) @ R.T; N = g['sN'] @ R.T
    S = np.stack([P[:, 0] * ppm + cv.W_ / 2, -P[:, 1] * ppm + cv.H_ / 2], 1)
    Z = np.full((cv.H_, cv.W_), -1e9, np.float32); tid = np.full((cv.H_, cv.W_), -1, np.int32)
    for k, t in enumerate(g['sF']):
        p = S[t]; x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
        x0 = max(x0, 0); y0 = max(y0, 0); x1 = min(x1, cv.W_ - 1); y1 = min(y1, cv.H_ - 1)
        if x1 < x0 or y1 < y0: continue
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9 or N[t].mean(0)[2] <= 0.02: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l0 = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        l1 = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        l2 = 1 - l0 - l1; ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not ins.any(): continue
        z = l0[ins] * P[t[0], 2] + l1[ins] * P[t[1], 2] + l2[ins] * P[t[2], 2]
        yy, xx = np.nonzero(ins); yy += y0; xx += x0; ok = z > Z[yy, xx]
        Z[yy[ok], xx[ok]] = z[ok]; tid[yy[ok], xx[ok]] = k
    tid[pid != 1] = -1
    return pid, o, tid

def shade(pid, o, tid, M, T, x764, y764, tope, z22, x69=0.5, z69=0.95, dbg=False):
    amtC0, raw0, cd0 = M; ok = tid >= 0; k = np.where(ok, tid, 0)
    amtC = np.where(ok, amtC0[k], 0) * (1 - x764); curv = np.clip(np.where(ok, raw0[k], 0) - y764, 0, 1)
    if dbg:
        col = np.stack([amtC, curv * 0.4, np.zeros_like(amtC)], -1) * 1.6 + 0.03; col[pid == 0] = (0.16, 0.17, 0.19); col[pid == 2] = 0.10
        return (np.clip(col, 0, 1) * 255 + 0.5).astype(np.uint8)
    u1 = o['u1']; alb = cv.bil(cv.bsm, u1)[..., :3] / 255.0
    amt = np.clip(0.18 + amtC + curv * 0.4, 0, 1) * x69
    cdir = cd0[k]; c0 = np.array([0.0, 1.0]); sg = np.sign(cdir @ c0 + 1e-3)[..., None]; wd = np.clip(amtC / (1 - x764 + 1e-6) / 0.25, 0, 1)[..., None] if x764 < 1 else np.zeros(amtC.shape + (1,))
    cdir = c0 * sg * (1 - wd) + cdir * wd; cdir /= np.linalg.norm(cdir, axis=-1, keepdims=True) + 1e-9
    ax = np.stack([-cdir[..., 1], cdir[..., 0]], -1); sc = 7.0 / z69
    fuv = np.stack([(u1 * ax).sum(-1), (u1 * cdir).sum(-1)], -1) * sc
    fo = cv.bil(T, fuv - np.floor(fuv)) / 255.0; fxy = fo[..., :2] * 2 - 1
    pxy = fxy[..., :1] * ax + fxy[..., 1:2] * cdir
    f2uv = fuv * 0.3 + 0.37; f2 = cv.bil(T, f2uv - np.floor(f2uv))[..., :2] / 255.0 * 2 - 1
    pxy = pxy * (1 + 0.6 * z22 * 0.5) + (f2[..., :1] * ax + f2[..., 1:2] * cdir) * 0.9 * z22
    pd = pxy * amt[..., None] * 0.9
    if tope > 0:
        L = np.linalg.norm(pd, axis=-1, keepdims=True); pd = pd * tope / np.sqrt(tope * tope + L * L)
    n = o['n'] + o['t1'] * pd[..., :1] + o['b1'] * pd[..., 1:2]; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    cav = 1 - (1 - (0.85 + 0.15 * fo[..., 3])) * amt * 0.6
    Ls = np.array([0.45, 0.88, 0.12]); Ls /= np.linalg.norm(Ls)
    lin = alb ** 2.2 * ((np.clip(n @ Ls, 0, 1) * 3.2 + (0.34 + 0.10 * n[..., 1]) * 0.8) * cav)[..., None]
    col = np.clip(lin, 0, 1) ** (1 / 2.2); col[pid == 0] = (0.16, 0.17, 0.19)
    return (col * 255 + 0.5).astype(np.uint8)

if __name__ == '__main__':
    Tv, Tn = tile(sys.argv[1]), tile(sys.argv[2]); g = cv.g
    M = por_triangulo(g['sP'], g['sN'], g['sU1'], g['sF'])
    c = g['sP'].mean(0)
    pid, o, tid = raster_tri(cv.rot(np.radians(-62), np.radians(6)), c + np.array([0.10, 0.10, 0.0]), 3000.0)
    cols = (('HOY: arrugas falsas en reposo', (Tv, 0.0, 0.0, 0.0)), ('PAQUETE v2: tile nuevo + tope', (Tn, 0.0, 0.0, 0.30)), ('+ FILA 764: sin arrugas falsas', (Tn, 1.0, 1.0, 0.30)))
    x0, x1 = 150, 1350; w = x1 - x0
    S = Image.new('RGB', (w * 3 + 20, cv.H_ * 2 + 70), (18, 18, 20)); d = ImageDraw.Draw(S); F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 26)
    for i, (nm, (T, x7, y7, tp)) in enumerate(cols):
        S.paste(Image.fromarray(shade(pid, o, tid, M, T, x7, y7, tp, 1.0)[:, x0:x1]), (i * (w + 10), 60))
        S.paste(Image.fromarray(shade(pid, o, tid, M, T, x7, y7, tp, 1.0, dbg=True)[:, x0:x1]), (i * (w + 10), 70 + cv.H_))
        d.text((i * (w + 10) + 14, 14), nm, font=F, fill=(255, 255, 255))
    d.text((14, 74 + cv.H_), 'vista de prueba: rojo = medida por triángulo, verde = curvatura', font=F, fill=(255, 255, 255))
    S.save(sys.argv[3]); print('ok', S.size)
