# PES21 FX (06/12 55gg2s) textura de pestanas v2, 2048x1024, con el trazado REAL de UV de la tira del juego (medido en la cara
# 111009): arriba raiz v 0.0155 -> borde de la tira v 0.3699 (7.7 mm); abajo raiz v 0.3899 -> borde v 0.6196 (4.7 mm).
# u = 0 rabillo de afuera, u = 1 lagrimal; la tira mide ~19 mm de ancho. Pedido de Agustin (06/12): menos pelos, mas finos,
# mas cortos (no llegan al borde de la tira), mas resolucion. Pelos sueltos o de a 2-3, raiz opaca, punta translucida y fina,
# inclinados hacia afuera en el rabillo. Salida: alfa (L) y color+alfa (RGBA). Uso: python make_lash2.py carpeta_salida
import sys, math, random
import numpy as np
from PIL import Image
W, H, SS = 2048, 1024, 2
MM_U = W / 19.0                      # px por mm a lo ancho
UP = (0.0155, 0.3699, 7.7)           # raiz v, borde v, largo de la tira en mm
LO = (0.3899, 0.6196, 4.7)

def hair(segs, u, band, Lmm, lean_mm, bend_mm, w_mm, a0, sgn=1):
    v0, v1, Lb = band
    pxmm_v = (v1 - v0) * H / Lb
    x0, y0 = u * W, v0 * H + 2
    n = 28
    pts = []
    for i in range(n + 1):
        t = i / n
        x = x0 + (lean_mm * t ** 1.4 + bend_mm * math.sin(math.pi * t)) * MM_U
        y = y0 + Lmm * t * pxmm_v
        pts.append((x, y, t))
    for i in range(n):
        (xa, ya, ta), (xb, yb, tb) = pts[i], pts[i + 1]
        tm = (ta + tb) / 2
        wid = max(w_mm * MM_U * (1 - tm) ** 0.9, 0.9)          # se afina hasta ~1 px
        alp = a0 * (1 - 0.8 * tm ** 1.8)                        # punta translucida
        segs.append((xa, ya, xb, yb, wid, alp))

def build(seed=11):
    rng = random.Random(seed)
    segs = []
    # ARRIBA: ~90 pelos, mas densos al centro y afuera, ralos en el lagrimal; 3.4-5.6 mm (la tira mide 7.7)
    u = 0.025
    while u < 0.93:
        k = rng.choice([1, 1, 2, 2, 3])
        prof = math.sin(math.pi * min(1.0, (u + 0.08) / 1.0)) ** 0.6       # largo segun el lugar
        Lc = (3.0 + 2.6 * prof) * rng.uniform(0.9, 1.08)
        if u > 0.80: Lc *= 0.75
        lean = -(1.2 * (1 - u) ** 1.5) + 0.25 * u + rng.uniform(-0.25, 0.25)   # afuera se va al rabillo (u -> 0)
        for j in range(k):
            uj = u + (j - (k - 1) / 2) * rng.uniform(0.0035, 0.006)
            hair(segs, uj, UP, Lc * (1.0 if j == 0 else rng.uniform(0.75, 0.95)), lean + (uj - u) * 6 + rng.uniform(-0.12, 0.12),
                 rng.uniform(-0.15, 0.15), rng.uniform(0.10, 0.125), rng.uniform(0.92, 1.0))
        u += rng.uniform(0.013, 0.021) * (1.6 if u > 0.80 else 1.0)
    # relleno corto y fino (segunda fila de raices)
    for _ in range(22):
        u = rng.uniform(0.04, 0.85)
        hair(segs, u, UP, rng.uniform(1.6, 2.6), -(0.6 * (1 - u)) + rng.uniform(-0.2, 0.2), 0, rng.uniform(0.065, 0.08), rng.uniform(0.6, 0.8))
    # ABAJO: ~35-45 pelos cortos y ralos, 1.3-2.8 mm (la tira mide 4.7), casi nada en el lagrimal
    u = 0.04
    while u < 0.86:
        Lc = (1.2 + 1.2 * math.sin(math.pi * min(1.0, u + 0.1)) ** 0.7) * rng.uniform(0.85, 1.1)
        lean = -(0.7 * (1 - u) ** 1.5) + rng.uniform(-0.2, 0.2)
        for j in range(rng.choice([1, 1, 1, 2])):
            hair(segs, u + j * 0.005 + rng.uniform(-0.003, 0.003), LO, Lc * rng.uniform(0.8, 1.0), lean + rng.uniform(-0.25, 0.25),
                 rng.uniform(-0.1, 0.1), rng.uniform(0.07, 0.085), rng.uniform(0.75, 0.9))
        u += rng.uniform(0.014, 0.042)
    return segs

def raster(segs):
    a = np.zeros((H * SS, W * SS), np.float32)
    for (xa, ya, xb, yb, wid, alp) in segs:
        px, py, qx, qy = xa * SS, ya * SS, xb * SS, yb * SS
        hw = wid * SS / 2; r = hw + 2
        x0, x1 = int(max(min(px, qx) - r, 0)), int(min(max(px, qx) + r + 1, W * SS))
        y0, y1 = int(max(min(py, qy) - r, 0)), int(min(max(py, qy) + r + 1, H * SS))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
        dx, dy = qx - px, qy - py; ll = dx * dx + dy * dy + 1e-6
        t = np.clip(((xx - px) * dx + (yy - py) * dy) / ll, 0, 1)
        d = np.hypot(xx - (px + t * dx), yy - (py + t * dy))
        cov = np.clip(hw + 0.5 - d, 0, 1) * alp
        sub = a[y0:y1, x0:x1]
        a[y0:y1, x0:x1] = 1 - (1 - sub) * (1 - cov * 0.6) if False else np.maximum(sub, cov)
    return a.reshape(H, SS, W, SS).mean((1, 3))

if __name__ == "__main__":
    out = sys.argv[1]
    a = raster(build())
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out + "/pestanas_v2_alfa_2048.png")
    # color: casi negro en la raiz, castano oscuro en la punta (el juego multiplica por su luz)
    vv = np.linspace(0, 1, H)[:, None]
    t = np.clip(np.where(vv < 0.38, (vv - 0.0155) / 0.25, (vv - 0.3899) / 0.15), 0, 1)
    rgb = np.dstack([0.045 + 0.05 * t, 0.035 + 0.035 * t, 0.03 + 0.025 * t]) * np.ones((H, W, 1))
    rgba = np.dstack([rgb, a])
    Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(out + "/pestanas_v2_rgba_2048.png")
