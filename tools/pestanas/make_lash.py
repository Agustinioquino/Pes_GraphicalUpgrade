# PES21 FX (03/12) textura nueva de pestanas: MISMO trazado que face_eyelash_alp del juego (512x256: fila de arriba con raices en
# y = 0.50 y puntas hacia arriba; fila de abajo con raices en y = 0.60 y puntas hacia abajo), en 1024x512 y con alfa fino:
# raiz opaca, punta translucida, pelos en mechones de 2-4 que se juntan en la punta, largos distintos. Salida: alfa (png L),
# normal (tangente, a lo ancho del pelo) y srm. Uso: python make_lash.py carpeta_salida
import sys, math, random
import numpy as np
from PIL import Image, ImageFilter
W, H, SS = 1024, 512, 4
def strand(acc, x0, y0, x1, y1, bend, w0, a0, rng):
    n = 48
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        def P(t):
            bx = bend * math.sin(math.pi * t) * (1 - 0.35 * t)
            return (x0 + (x1 - x0) * t + bx, y0 + (y1 - y0) * (1 - (1 - t) ** 1.25))
        p, q = P(t0), P(t1)
        tm = (t0 + t1) / 2
        wid = w0 * (1 - tm) ** 0.8 + 0.22            # se afina hacia la punta
        alp = a0 * (1 - 0.75 * tm ** 1.6)            # punta translucida
        acc.append((p, q, wid, alp))
def build(seed=7):
    rng = random.Random(seed)
    segs = []
    # arriba: raices y = 0.500 H, x de 0.02 a 0.97; largo mayor hacia el centro-afuera
    x = 0.022
    while x < 0.968:
        k = rng.choice([2, 3, 3, 4])                     # mechon
        u = (x - 0.022) / 0.946
        L = (0.30 + 0.16 * math.sin(math.pi * min(1, u * 1.15)) ** 0.8) * (0.85 + 0.3 * rng.random())
        tipx = x + rng.uniform(-0.012, 0.012); lean = rng.uniform(-0.02, 0.02)
        for j in range(k):
            rx = x + (j - (k - 1) / 2) * 0.0052 + rng.uniform(-0.0012, 0.0012)
            l = L * (1.0 if j == k // 2 else rng.uniform(0.72, 0.95))
            segs.append((rx * W, 0.502 * H, (tipx + lean + (rx - x) * 0.25) * W, (0.502 - l) * H,
                         rng.uniform(-5, 5), rng.uniform(2.3, 3.1), rng.uniform(0.88, 1.0)))
        if rng.random() < 0.45:                          # pelo corto de relleno (segunda fila)
            rx = x + rng.uniform(-0.004, 0.004)
            segs.append((rx * W, 0.502 * H, (rx + rng.uniform(-0.01, 0.01)) * W, (0.502 - L * rng.uniform(0.35, 0.55)) * H,
                         rng.uniform(-3, 3), rng.uniform(1.6, 2.2), rng.uniform(0.6, 0.8)))
        x += rng.uniform(0.0125, 0.0185)
    # abajo: raices y = 0.598 H, finas, cortas y separadas
    x = 0.15
    while x < 0.97:
        l = rng.uniform(0.10, 0.20)
        for j in range(rng.choice([1, 1, 2])):
            rx = x + j * 0.005
            segs.append((rx * W, 0.598 * H, (rx + rng.uniform(0.0, 0.022)) * W, (0.598 + l * rng.uniform(0.8, 1)) * H,
                         rng.uniform(-3, 3), rng.uniform(1.3, 1.9), rng.uniform(0.6, 0.85)))
        x += rng.uniform(0.02, 0.034)
    return segs
def raster(segs):
    a = np.zeros((H * SS, W * SS), np.float32); nx = np.zeros_like(a); wsum = np.zeros_like(a)
    for (x0, y0, x1, y1, bend, w0, a0) in segs:
        acc = []; strand(acc, x0, y0, x1, y1, bend, w0, a0, None)
        for (p, q, wid, alp) in acc:
            r = wid * SS / 2 + 1.5
            xa, xb = int(min(p[0], q[0]) * SS - r), int(max(p[0], q[0]) * SS + r) + 1
            ya, yb = int(min(p[1], q[1]) * SS - r), int(max(p[1], q[1]) * SS + r) + 1
            xa, ya, xb, yb = max(xa, 0), max(ya, 0), min(xb, W * SS), min(yb, H * SS)
            if xa >= xb or ya >= yb: continue
            yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
            px, py, qx, qy = p[0] * SS, p[1] * SS, q[0] * SS, q[1] * SS
            dx, dy = qx - px, qy - py; ll = dx * dx + dy * dy + 1e-6
            t = np.clip(((xx - px) * dx + (yy - py) * dy) / ll, 0, 1)
            ex, ey = xx - (px + t * dx), yy - (py + t * dy)
            d = np.sqrt(ex * ex + ey * ey); hw = wid * SS / 2
            cov = np.clip(hw + 0.5 - d, 0, 1) * alp
            side = (ex * dy - ey * dx) / (math.sqrt(ll) * max(hw, 1e-3))   # -1..1 a lo ancho
            sub = a[ya:yb, xa:xb]; m = cov > sub
            nx[ya:yb, xa:xb] = np.where(m, np.clip(side, -1, 1), nx[ya:yb, xa:xb])
            a[ya:yb, xa:xb] = np.maximum(sub, cov)
    def down(v): return v.reshape(H, SS, W, SS).mean((1, 3))
    return down(a), down(nx * (a > 0.02))
if __name__ == "__main__":
    out = sys.argv[1]
    a, nx = raster(build())
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out + "/face_eyelash_alp_1024.png")
    nz = np.sqrt(np.clip(1 - (nx * 0.8) ** 2, 0, 1))
    n = np.dstack([nx * 0.8 * 0.5 + 0.5, np.full_like(nx, 0.5), nz * 0.5 + 0.5])
    Image.fromarray((n * 255 + 0.5).astype(np.uint8)).save(out + "/face_eyelash_nrm_1024.png")
    prev = np.dstack([np.full((H, W), 205), np.full((H, W), 160), np.full((H, W), 135)]).astype(np.float32)
    prev = prev * (1 - a[..., None]) + np.array([28, 20, 16]) * a[..., None]
    Image.fromarray(prev.astype(np.uint8)).save(out + "/vista_alfa_sobre_piel.png")
