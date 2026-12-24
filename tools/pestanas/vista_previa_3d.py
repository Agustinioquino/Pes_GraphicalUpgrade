# PES21 FX (06/12 55gg2s) vista previa de PESTANAS 3D DE VERDAD: cada pelo es una hebra con volumen (tubo afinado, curvo en
# 3D, sombreado de pelo Kajiya-Kay con brillo), plantada en la tira REAL de la cara 111009 (filas de raiz / medio / borde de
# la malla) y con sombra del sol sobre el ojo y el parpado. Referencia anatomica (StatPearls NBK537278): arriba 90-160 pestanas
# en 2-3 filas, abajo 75-80, mas cortas; diametro ~0.1 mm; arriba salen hacia adelante-abajo y se curvan hacia arriba.
# Pedido de Agustin 06/12: menos pelos, finos, mas cortos, con volumen 3D. Solo para mirar, no es el juego.
# Uso: python vista_previa_3d.py carpeta_datos salida.png alfa_juego.png (izquierda = original del juego)
import sys, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vista_previa as vp

ROWS_UP = (0.0155, 0.1926, 0.3699)
ROWS_LO = (0.3899, 0.5, 0.6196)

def row_curve(V, v):
    m = (np.abs(V[:, 7] - v) < 1e-3) & (V[:, 0] < 0)
    s = V[m]; s = s[np.argsort(s[:, 6])]
    return s[:, 6], s[:, :3], s[:, 3:6]

def surf(rows, u):
    # punto de la tira en u para las 3 filas (raiz, medio, borde) + normal en la raiz
    P = [np.array([np.interp(u, r[0], r[1][:, k]) for k in range(3)]) for r in rows]
    n = np.array([np.interp(u, rows[0][0], rows[0][2][:, k]) for k in range(3)]); n /= np.linalg.norm(n)
    return P, n

def make_hairs(V, seed=5):
    rng = random.Random(seed)
    up = [row_curve(V, v) for v in ROWS_UP]; lo = [row_curve(V, v) for v in ROWS_LO]
    hairs = []
    def add(rows, u, Lmm, side, w_mm, depth, lean, clump=None):
        P, n = surf(rows, u)
        d0 = P[1] - P[0]; d0 /= np.linalg.norm(d0)                 # sale como la tira
        e = P[0] - surf(rows, min(u + 0.01, 1))[0][0]; e /= np.linalg.norm(e)   # a lo largo del parpado (hacia u = 0, rabillo)
        root = P[0] - n * depth * 0.001 + d0 * 0.0002
        L = Lmm * 0.001
        jit = rng.gauss(0, 0.22); twist = rng.gauss(0, 0.18)         # cada pelo sale con su angulo (no peine)
        curl = rng.uniform(0.55, 1.05) * (1.0 if side > 0 else 0.5)
        pts = [root]; p = root.copy(); N = 16
        for k in range(N):
            t = (k + 0.5) / N
            d = d0 + np.array([0, side * curl * 0.9 * t ** 1.6, 0]) + n * (0.3 * t + jit * 0.35) + e * (lean * t + twist * (0.4 + t))
            d /= np.linalg.norm(d)
            p = p + d * L / N
            if clump is not None and t > 0.45:                       # mechon: las puntas se juntan un poco
                p = p + (clump - p) * 0.06 * (t - 0.45)
            pts.append(p.copy())
        hairs.append((np.array(pts), w_mm * 0.001))
        return pts[-1]
    # ARRIBA ~110 en mechones de 1-3: hasta 3 filas de raices, largo segun el lugar (centro-afuera largo, lagrimal corto)
    u = 0.02
    while u < 0.95:
        prof = math.sin(math.pi * min(1.0, u + 0.12)) ** 0.5
        k = rng.choice([1, 1, 2, 2, 3])
        lean = 0.9 * (1 - u) ** 2 + rng.gauss(0, 0.15)
        Lc = (3.0 + 2.4 * prof) * (0.7 if u > 0.82 else 1.0)
        tip = None
        for j in range(k):
            Lmm = Lc * rng.uniform(0.7, 1.12)
            tip = add(up, u + j * 0.004 + rng.uniform(-0.003, 0.003), Lmm, +1, rng.uniform(0.09, 0.12), rng.uniform(0, 0.35), lean, tip)
        u += rng.uniform(0.0095, 0.019) * (1.4 if u > 0.82 else 1.0)
    # ABAJO ~45: cortas, finas, ralas
    u = 0.05
    while u < 0.88:
        Lmm = (1.5 + 1.3 * math.sin(math.pi * min(1.0, u + 0.1)) ** 0.7) * rng.uniform(0.8, 1.1)
        add(lo, u + rng.uniform(-0.004, 0.004), Lmm, -1, rng.uniform(0.06, 0.08), rng.uniform(0, 0.15), 0.6 * (1 - u) ** 2 + rng.uniform(-0.1, 0.1))
        u += rng.uniform(0.012, 0.027)
    return hairs

def render_hairs(hairs, R, W, H, center, scale, Lw, base=(0.035, 0.026, 0.022), alpha_only=False):
    img = np.zeros((H, W, 3)); A = np.zeros((H, W))
    Vd = R.T @ np.array([0, 0, 1.0])                        # hacia la camara (mundo)
    Hh = (Lw + Vd); Hh /= np.linalg.norm(Hh)
    segs = []
    for (pts, w) in hairs:
        q = (pts - center) @ R.T
        n = len(pts) - 1
        for k in range(n):
            t = (k + 0.5) / n
            T = pts[k + 1] - pts[k]; T /= np.linalg.norm(T)
            segs.append(((q[k, 2] + q[k + 1, 2]) / 2, q[k], q[k + 1], max(w * (1 - t) ** 0.85, 0.012e-3) * scale / 2, T, t))
    segs.sort(key=lambda s: s[0])
    for (_, a, b, hw, T, t) in segs:
        ax, ay = a[0] * scale + W / 2, -a[1] * scale + H / 2; bx, by = b[0] * scale + W / 2, -b[1] * scale + H / 2
        hwp = max(hw, 0.35); cov_scale = min(1.0, hw / 0.35)      # pelo mas fino que el pixel: se aclara, no desaparece
        r = hwp + 1.5
        x0, x1 = int(max(min(ax, bx) - r, 0)), int(min(max(ax, bx) + r + 1, W)); y0, y1 = int(max(min(ay, by) - r, 0)), int(min(max(ay, by) + r + 1, H))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
        dx, dy = bx - ax, by - ay; ll = dx * dx + dy * dy + 1e-9
        s = np.clip(((xx - ax) * dx + (yy - ay) * dy) / ll, 0, 1)
        ex, ey = xx - (ax + s * dx), yy - (ay + s * dy)
        d = np.hypot(ex, ey)
        cov = np.clip(hwp + 0.5 - d, 0, 1) * cov_scale * (1 - 0.55 * t ** 2)
        if alpha_only:
            A[y0:y1, x0:x1] = 1 - (1 - A[y0:y1, x0:x1]) * (1 - cov); continue
        across = np.clip((ex * dy - ey * dx) / (math.sqrt(ll) * hwp), -1, 1)   # -1..1 a lo ancho del tubo
        nz = np.sqrt(np.clip(1 - across ** 2, 0, 1))
        TL = float(T @ Lw); TH = float(T @ Hh)
        diff = math.sqrt(max(1 - TL * TL, 0))                    # Kajiya-Kay
        spec = math.sqrt(max(1 - TH * TH, 0)) ** 90
        spec2 = math.sqrt(max(1 - (TH - 0.12) ** 2, 0)) ** 30    # segundo brillo (color del pelo)
        nz3 = nz[..., None]
        lit = np.array(base) * (0.35 + 0.9 * diff * (0.45 + 0.55 * nz3)) + (0.55 * spec * nz3 ** 6 + 0.12 * spec2 * nz3 ** 3) * np.array([1, 0.95, 0.9])
        sub = img[y0:y1, x0:x1]
        img[y0:y1, x0:x1] = sub * (1 - cov[..., None]) + lit * cov[..., None]
        A[y0:y1, x0:x1] = 1 - (1 - A[y0:y1, x0:x1]) * (1 - cov)
    return img, A

def shadow(hairs, R, W, H, center, scale, Lw):
    # mapa de sombra ortografico desde el sol con las hebras; cada pixel del fondo se lleva al plano del ojo (z = 0.1535)
    Lz = Lw / np.linalg.norm(Lw); Lx = np.cross([0, 1.0, 0], Lz); Lx /= np.linalg.norm(Lx); Ly = np.cross(Lz, Lx); RL = np.stack([Lx, Ly, Lz])
    SW, ss = 700, 12000.0
    _, occ = render_hairs(hairs, RL, SW, SW, center, ss, Lw, alpha_only=True)
    occ = np.asarray(Image.fromarray((occ * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))) / 255.0
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    vx = (xx - W / 2) / scale; vy = -(yy - H / 2) / scale
    dirW = R.T @ np.array([0, 0, -1.0])
    o = np.stack([vx, vy, np.full_like(vx, 0.05)], -1) @ R + center
    pW = o + ((0.1535 - o[..., 2]) / dirW[2])[..., None] * dirW
    q = (pW - center) @ RL.T
    sx = np.clip((q[..., 0] * ss + SW / 2).astype(int), 0, SW - 1); sy = np.clip((-q[..., 1] * ss + SW / 2).astype(int), 0, SW - 1)
    return 1.0 - 0.55 * occ[sy, sx]

def panel(hairs, yaw, pitch, Lw, W, H, scale, SS=3):
    center = np.array([-0.0268, 1.6975, 0.158]); R = vp.rot(yaw, pitch)
    Ws, Hs, sc = W * SS, H * SS, scale * SS
    sh = shadow(hairs, R, Ws, Hs, center, sc, Lw)
    bg = vp.eye_bg(Ws, Hs, R, center, sc, sh)
    col, A = render_hairs(hairs, R, Ws, Hs, center, sc, Lw)
    img = bg * (1 - A[..., None]) + col
    img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
    return (np.clip(img, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8)

if __name__ == "__main__":
    d, out = sys.argv[1], sys.argv[2]
    V, T = vp.load(d)
    hairs = make_hairs(V)
    print("pelos:", len(hairs))
    Lw = np.array([0.35, 0.85, 0.4]); Lw /= np.linalg.norm(Lw)
    W, H = 640, 360
    views = [(0.0, 0.0, 20000.0, "de frente"), (-0.6, 0.25, 20000.0, "tres cuartos"), (-1.35, 0.05, 22000.0, "de costado"),
             (-0.35, -0.35, 26000.0, "de cerca, desde abajo")]
    # ORIGINAL: la tira plana del juego con su textura (sin curva, sin capas, sin sombra), mismo render que vista_previa2
    import vista_previa2 as vp2
    A0 = np.asarray(Image.open(sys.argv[3]).convert("L")).astype(float) / 255.0
    Tr = np.array([t for t in T if (V[list(t), 0] < 0).all()])
    sep = np.full((H, 8, 3), 255, np.uint8); rows = []
    for (y, p, s, name) in views:
        o = vp2.panel(V, Tr, A0, [0, 0, 0, 1], y, p, Lw, W, H, s)
        n = panel(hairs, y, p, Lw, W, H, s)
        rows.append(np.concatenate([o, sep, n], 1))
    im = Image.fromarray(np.concatenate(sum([[r, np.full((8, r.shape[1], 3), 255, np.uint8)] for r in rows], [])[:-1], 0))
    dr = ImageDraw.Draw(im)
    for i, (_, _, _, name) in enumerate(views):
        dr.text((8, i * 368 + 4), "ORIGINAL del juego: " + name, fill=(0, 0, 0))
        dr.text((656, i * 368 + 4), "NUEVA, hebras 3D con volumen: " + name, fill=(0, 0, 0))
    im.save(out)
