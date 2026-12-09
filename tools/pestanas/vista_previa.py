# PES21 FX (03/12 55gg2s) vista previa de las PESTANAS 3D con la malla REAL de la cara 111009 (leida de la PC 03/12) y su textura
# de pestanas (alfa). Repite la cuenta del VS 66917213 (PesLashOffset) en Python: curva + capas, y una sombra simple del sol
# (mapa de sombra ortografico con el alfa) sobre un plano en la superficie del ojo / parpado. Solo para mirar, no es el juego.
# Uso: python vista_previa.py carpeta_datos salida.png [alfa.png]
import sys, math, csv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def load(d):
    V = []
    with open(d + "/A_pestanas.csv") as f:
        for r in csv.DictReader(f): V.append([float(r[k]) for k in ("x", "y", "z", "nx", "ny", "nz", "u", "v")])
    T = [tuple(int(x) for x in l.split(",")) for l in open(d + "/A_pestanas_tri.csv") if l.strip()]
    return np.array(V), np.array(T)

def lash_offset(uv, n, layer, P):
    side = np.where(uv[:, 1] < 0.38, 1.0, -1.0)
    t = np.where(side > 0, (uv[:, 1] - 0.0155) / (0.3699 - 0.0155), (uv[:, 1] - 0.3899) / (0.6196 - 0.3899)).clip(0, 1)
    ln = np.where(side > 0, 0.0077, 0.0047)
    curlL = [1.0, 1.25, 0.8, 1.1][layer]
    curl = P[1] * np.where(side > 0, 0.26, 0.18) * ln * curlL
    d = np.zeros((len(uv), 3)); d[:, 1] = side * curl * t * t
    uvo = np.zeros_like(uv)
    if layer > 0:
        uvo[:, 0] = [0, 0.031, -0.047, 0.019][layer]
        nn = n / np.linalg.norm(n, axis=1, keepdims=True)
        d -= nn * (0.00025 * layer * (1 - 0.6 * t))[:, None]
        d[:, 1] += side * ln * 0.06 * layer * t
    return d, uvo

def build(V, T, P, on):
    pos, uv, n = V[:, :3], V[:, 6:8], V[:, 3:6]
    out = []
    layers = [0] + (list(range(1, int(P[0]) + 1)) if on else [])
    for L in layers:
        if on: d, uvo = lash_offset(uv, n, L, P)
        else: d, uvo = np.zeros_like(pos), np.zeros_like(uv)
        out.append((pos + d, uv + uvo))
    return out

def sample_alpha(A, uv):
    h, w = A.shape
    x = (np.mod(uv[..., 0], 1.0) * (w - 1)).astype(int); y = (np.clip(uv[..., 1], 0, 1) * (h - 1)).astype(int)
    return A[y, x]

def raster(layers, T, A, R, W, H, center, scale, ink, zbuf=None, plane=None):
    # R: 3x3 rotacion de vista; proyeccion ortografica; alfa "over" de atras hacia adelante
    img = np.zeros((H, W, 4))
    tris = []
    for (p, uv) in layers:
        q = (p - center) @ R.T
        for t in T: tris.append((q[list(t)], uv[list(t)]))
    tris.sort(key=lambda tr: tr[0][:, 2].mean())   # z mas chico = mas lejos
    for (q, uv) in tris:
        sx = q[:, 0] * scale + W / 2; sy = -q[:, 1] * scale + H / 2
        x0, x1 = int(max(sx.min(), 0)), int(min(sx.max() + 1, W)); y0, y1 = int(max(sy.min(), 0)), int(min(sy.max() + 1, H))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
        den = (sy[1] - sy[2]) * (sx[0] - sx[2]) + (sx[2] - sx[1]) * (sy[0] - sy[2])
        if abs(den) < 1e-9: continue
        a = ((sy[1] - sy[2]) * (xx - sx[2]) + (sx[2] - sx[1]) * (yy - sy[2])) / den
        b = ((sy[2] - sy[0]) * (xx - sx[2]) + (sx[0] - sx[2]) * (yy - sy[2])) / den
        c = 1 - a - b
        m = (a >= 0) & (b >= 0) & (c >= 0)
        if not m.any(): continue
        u = a * uv[0, 0] + b * uv[1, 0] + c * uv[2, 0]; v = a * uv[0, 1] + b * uv[1, 1] + c * uv[2, 1]
        al = sample_alpha(A, np.dstack([u, v])) * m
        sub = img[y0:y1, x0:x1]
        sub[..., :3] = sub[..., :3] * (1 - al[..., None]) + np.array(ink) * al[..., None]
        sub[..., 3] = sub[..., 3] * (1 - al) + al
    return img

def rot(yaw, pitch):
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    Ry = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]]); Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    return Rx @ Ry

def eye_bg(W, H, R, center, scale, shadow):
    # piel + abertura del ojo (elipse entre las raices de arriba y de abajo del ojo derecho del jugador, x < 0) + sombra
    img = np.ones((H, W, 3)) * np.array([0.80, 0.60, 0.50])
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    # punto de la superficie del ojo en el mundo para cada pixel (plano z = 0.152 visto con R) -> aproximado: centro del ojo
    eye_c = np.array([-0.0268, 1.6962, 0.150]) - center
    ec = eye_c @ R.T
    ex, ey = ec[0] * scale + W / 2, -ec[1] * scale + H / 2
    rx, ry = 0.0135 * scale * abs(R[0, 0]) + 2, 0.0042 * scale
    e = ((xx - ex) / rx) ** 2 + ((yy - ey) / ry) ** 2
    eye = e < 1
    img[eye] = [0.88, 0.86, 0.84]
    ir = ((xx - ex) ** 2 + (yy - ey) ** 2) < (0.0058 * scale) ** 2
    img[eye & ir] = [0.30, 0.20, 0.12]
    # la sombra cae en el ojo y en el borde del parpado (hasta ~1.5 mm alrededor de la abertura), no lejos en la piel
    near = np.clip(1.6 - e, 0, 1) ** 0.5
    sh = 1 - (1 - shadow) * near
    img = img * sh[..., None]
    return img

def shadow_map(layers, T, A, R, W, H, center, scale, L, P):
    # sombra del sol (direccion L, mundo) sobre la superficie del ojo / parpado, vista con R: proyectar cada pixel del fondo al
    # plano z = 0.153 y mirar hacia el sol si una pestana lo tapa (alfa) -> visibilidad
    Rinv = R.T
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    vx = (xx - W / 2) / scale; vy = -(yy - H / 2) / scale
    # rayo de vista (ortografica, direccion -z de la vista) contra el plano del mundo z = 0.153
    dirW = Rinv @ np.array([0, 0, -1.0])
    o = np.stack([vx, vy, np.full_like(vx, 0.05)], -1) @ Rinv.T + center
    tpl = (0.1535 - o[..., 2]) / dirW[2]
    pW = o + tpl[..., None] * dirW
    # mapa del sol: base ortonormal con eje -L
    Lz = L / np.linalg.norm(L); up = np.array([0, 1.0, 0]); Lx = np.cross(up, Lz); Lx /= np.linalg.norm(Lx); Ly = np.cross(Lz, Lx)
    RL = np.stack([Lx, Ly, Lz])
    SW, SH, ss = 600, 600, 9000.0
    occ = raster(layers, T, A, RL, SW, SH, center, ss, [0, 0, 0])[..., 3] * P[2]
    q = (pW - center) @ RL.T
    sx = np.clip((q[..., 0] * ss + SW / 2).astype(int), 0, SW - 1); sy = np.clip((-q[..., 1] * ss + SH / 2).astype(int), 0, SH - 1)
    # penumbra: promedio 5 x 5 (como el PCF del atlas)
    from PIL import ImageFilter
    occB = np.asarray(Image.fromarray((occ * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))) / 255.0
    return 1.0 - 0.75 * occB[sy, sx]

def panel(V, T, A, P, on, yaw, pitch, L, W=520, H=300, scale=16000.0):
    center = np.array([-0.0268, 1.6965, 0.157])
    R = rot(yaw, pitch)
    layers = build(V, T, P, on)
    sh = shadow_map(layers, T, A, R, W, H, center, scale, L, P if on else [0, 0, 0]) if True else None
    bg = eye_bg(W, H, R, center, scale, sh)
    ink = raster(layers, T, A, R, W, H, center, scale, [0.09, 0.075, 0.07])
    img = bg * (1 - ink[..., 3:4]) + ink[..., :3] * ink[..., 3:4]
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == "__main__":
    d, out = sys.argv[1], sys.argv[2]
    V, T = load(d)
    T = np.array([t for t in T if (V[list(t), 0] < 0).all()])   # solo el ojo derecho del jugador (x < 0)
    A = np.asarray(Image.open(sys.argv[3]).convert("L")).astype(float) / 255.0 if len(sys.argv) > 3 else np.ones((64, 64))
    P = [1, 1, 0.85, 1]
    L = np.array([0.35, 0.85, 0.4])   # sol alto, un poco de costado y de frente
    rows = []
    for (yaw, pitch, name) in [(0.0, 0.0, "de frente"), (-1.25, 0.0, "de costado"), (-0.6, 0.25, "tres cuartos")]:
        a = panel(V, T, A, P, False, yaw, pitch, L); b = panel(V, T, A, P, True, yaw, pitch, L)
        rows.append(np.concatenate([a, np.full((a.shape[0], 8, 3), 255, np.uint8), b], 1))
        rows.append(np.full((8, rows[-1].shape[1], 3), 255, np.uint8))
    im = Image.fromarray(np.concatenate(rows, 0))
    dr = ImageDraw.Draw(im)
    dr.text((8, 4), "JUEGO (tira plana)", fill=(0, 0, 0)); dr.text((536, 4), "PESTANAS 3D (curva + 1 capa + sombra del sol)", fill=(0, 0, 0))
    im.save(out)
