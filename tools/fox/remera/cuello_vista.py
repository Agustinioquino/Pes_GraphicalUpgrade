# (31/12 vcc50i) vista previa del cuello: necesita geo.npz (collar_038 + shirt_out), bsm.npy / det_new.npy / mat_new.npy (kit en 4K, detalle y material nuevos) y knit.npy en la carpeta de arriba
"""Vista previa del cuello + remera con los modelos del juego (collar_038 + shirt_out) y el kit de Argentina.
antes = trama fina del mod por UV2 en todo ; despues = tira por UV1 con acanalado del dibujo + relieve de la tela (detalle)"""
import sys, os, numpy as np
from PIL import Image, ImageDraw
W_, H_ = 1500, 1050
g = np.load(os.environ.get('PES_GEO', '../geo.npz'))   # PES_GEO = remera entera (2 mallas de shirt_out + mangas), ver pliegues_vista.py
bsm = np.load('../bsm.npy'); det = np.load('../det_new.npy'); knit = np.load('../knit.npy'); matn = np.load('../mat_new.npy')
def rot(yaw, pitch):
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]); Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    return Rx @ Ry
def raster(R, center, ppm):
    Z = np.full((H_, W_), -1e9, np.float32); out = {k: np.zeros((H_, W_, n), np.float32) for k, n in (('u1', 2), ('u2', 2), ('n', 3), ('t1', 3), ('b1', 3), ('t2', 3), ('b2', 3))}
    pid = np.zeros((H_, W_), np.int8)
    for part, key in ((1, 's'), (2, 'c')):
        P = (g[key + 'P'] - center) @ R.T; N = g[key + 'N'] @ R.T; U1 = g[key + 'U1']; U2 = g[key + 'U2']
        S = np.stack([P[:, 0] * ppm + W_ / 2, -P[:, 1] * ppm + H_ / 2], 1)
        for t in g[key + 'F']:
            p = S[t]; x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
            x0 = max(x0, 0); y0 = max(y0, 0); x1 = min(x1, W_ - 1); y1 = min(y1, H_ - 1)
            if x1 < x0 or y1 < y0: continue
            d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
            if abs(d) < 1e-9: continue
            fn = N[t].mean(0)
            if fn[2] <= 0.02: continue                      # de espaldas a la camara
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            l0 = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
            l1 = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
            l2 = 1 - l0 - l1; ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
            if not ins.any(): continue
            L = np.stack([l0[ins], l1[ins], l2[ins]], 1); z = L @ P[t, 2] + (0.0005 if part == 2 else 0)
            yy, xx = np.nonzero(ins); yy += y0; xx += x0
            ok = z > Z[yy, xx]; yy, xx, L, z = yy[ok], xx[ok], L[ok], z[ok]
            Z[yy, xx] = z; pid[yy, xx] = part
            out['u1'][yy, xx] = L @ U1[t]; out['u2'][yy, xx] = L @ U2[t]; nn = L @ N[t]; out['n'][yy, xx] = nn / np.linalg.norm(nn, axis=1, keepdims=True)
            e1, e2 = P[t[1]] - P[t[0]], P[t[2]] - P[t[0]]
            for nm, U in (('1', U1), ('2', U2)):
                a, b = U[t[1]] - U[t[0]], U[t[2]] - U[t[0]]; dd = a[0] * b[1] - a[1] * b[0]
                if abs(dd) < 1e-12: continue
                T = (e1 * b[1] - e2 * a[1]) / dd; B = (e2 * a[0] - e1 * b[0]) / dd
                out['t' + nm][yy, xx] = T / (np.linalg.norm(T) + 1e-9); out['b' + nm][yy, xx] = B / (np.linalg.norm(B) + 1e-9)
    return pid, out
def bil(img, uv):
    h, w = img.shape[:2]; x = uv[..., 0] * w - 0.5; y = uv[..., 1] * h - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    s = lambda yy, xx: img[yy % h, xx % w].astype(np.float32)
    return (s(y0, x0) * (1 - fx) + s(y0, x0 + 1) * fx) * (1 - fy) + (s(y0 + 1, x0) * (1 - fx) + s(y0 + 1, x0 + 1) * fx) * fy
lum = lambda c: c[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
def shade(pid, o, modo, kslice=2, rep=(80.0, 160.0), y911=0.0, z911=2.0, y644=1.0, dbg=False):
    u1, u2 = o['u1'], o['u2']; alb = bil(bsm, u1)[..., :3] / 255.0
    band = np.clip((u1[..., 1] - 0.908) / 0.003, 0, 1); band = band * band * (3 - 2 * band)
    kuv = u2 * np.array(rep) * 1.3
    kn = bil(knit[kslice], kuv - np.floor(kuv)) / 255.0
    kn[..., :2] = 0.5 + (kn[..., :2] - 0.5) * 1.3
    knM = knit[kslice][..., 3].mean() / 255.0
    cuK = np.ones_like(band) if modo == 'antes' else 1 - band * (1 - y911)
    kxy = (kn[..., :2] * 2 - 1) * 0.45 * cuK[..., None]
    cav = 1 + ((0.8 + 0.2 * kn[..., 3]) / (0.8 + 0.2 * knM) - 1) * 0.6 * cuK
    n = o['n'] + o['t2'] * kxy[..., :1] + o['b2'] * kxy[..., 1:2]
    if modo == 'despues':
        tx = np.array([1 / 2048.0, 0.0])
        lm = lum(bil(bsm, u1 - tx) / 255.0); lp = lum(bil(bsm, u1 + tx) / 255.0)
        d = np.clip((lm - lp) / (lm + lp + 0.30) * z911, -0.45, 0.45) * band
        n = n + o['t1'] * d[..., None]
        dt = (bil(det, u1)[..., :2] / 255.0 * 2 - 1) * y644
        n = n + o['t1'] * dt[..., :1] + o['b1'] * dt[..., 1:2]
        cav = cav * (1 - 0.35 * np.clip(np.linalg.norm(dt, axis=-1), 0, 1))
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    Ls = np.array([-0.55, 0.50, 0.67]); Ls /= np.linalg.norm(Ls)
    dif = np.clip(n @ Ls, 0, 1); amb = 0.30 + 0.12 * n[..., 1]
    rf = np.ones_like(band); sf = np.ones_like(band)
    if modo == 'despues':
        m = bil(matn, u1) / 255.0; wm = m[..., 3]
        rf = 1 + (m[..., 0] * 2 - 1) * wm; sf = 1 + (m[..., 1] * 2 - 1) * wm
        l0 = lum(alb); surco = np.clip((0.5 * (lm + lp) - l0) / (l0 + 0.30) * 4.0, 0, 1) * band * min(z911, 1.0)
        rf = rf * (1 + 0.25 * surco); sf = sf * (1 - 0.30 * surco)
    r = np.clip(0.60 * rf, 0.2, 1.0); shin = 2.0 / r ** 4 - 2.0
    Hh = Ls + np.array([0, 0, 1.0]); Hh /= np.linalg.norm(Hh)
    spec = 0.035 * sf * (shin + 2) / 8.0 * np.clip(n @ Hh, 0, 1) ** shin * dif
    lin = (alb ** 2.2 * (dif * 1.15 + amb)[..., None] + spec[..., None] * 1.15) * (cav ** 2)[..., None]
    col = np.clip(lin, 0, 1) ** (1 / 2.2)
    if dbg: col = (np.array([0.10, 0.75, 0.25]) * (1 - band[..., None]) + np.array([1.0, 0.45, 0.05]) * band[..., None]) * (0.35 + 0.65 * np.clip(lum(col) * 1.5, 0, 1))[..., None]
    col[pid == 0] = np.array([0.16, 0.17, 0.19])
    return (col * 255 + 0.5).astype(np.uint8)
if __name__ == '__main__':
    cP = g['cP']; band_v = g['cU1'][:, 1] > 0.905
    c = cP[band_v].mean(0); print('centro tira', c)
    vistas = {'frente': (np.radians(-18), np.radians(12), c + np.array([0.0, -0.045, 0]), 5200.0),
              'cerca':  (np.radians(-28), np.radians(8),  c + np.array([0.03, -0.035, 0]), 11000.0)}
    for nm, (yaw, pitch, cen, ppm) in vistas.items():
        pid, o = raster(rot(yaw, pitch), cen, ppm)
        a = shade(pid, o, 'antes'); d = shade(pid, o, 'despues'); db = shade(pid, o, 'despues', dbg=True)
        for tag, im in (('antes', a), ('despues', d), ('debug', db)):
            Image.fromarray(im).save('../prev_%s_%s.png' % (nm, tag))
        print(nm, 'ok', (pid == 2).sum(), (pid == 1).sum())
