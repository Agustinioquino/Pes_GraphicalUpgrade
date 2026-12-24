# PES21 FX (13/12 68b8mw) vista previa comparativa de pestanas: ORIGINAL del juego (tira plana con la textura de la cara 111009) |
# INSTALADO (hebras 06-08/12, misma cuenta que el GS actual) | NUEVO v3 (lash_v3.py = la cuenta de la DLL + GS nuevos).
# Misma malla real de la tira de 111009, mismo sol, misma sombra simple sobre el ojo. Solo para mirar, no es una captura del juego.
# Uso: python vista_previa_v3.py carpeta_datos alfa_juego.png salida.png
import sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vista_previa as vp
import vista_previa2 as vp2
import lash_v3 as L3


def render(hairs, R, W, H, center, scale, Lw, alpha_only=False, natural=True, trans=False):
    img = np.zeros((H, W, 3), np.float32); A = np.zeros((H, W), np.float32)
    Vd = R.T @ np.array([0, 0, 1.0]); Hh = (Lw + Vd); Hh /= np.linalg.norm(Hh)
    segs = []
    for (pts, wid, cov, lower) in hairs:
        q = (pts - center) @ R.T
        base = np.array([0.070, 0.047, 0.036]) if not lower else np.array([0.085, 0.058, 0.045])   # castano oscuro (no negro puro)
        if not natural: base = np.array([0.030, 0.022, 0.018]) if not lower else np.array([0.038, 0.029, 0.024])   # lo instalado: casi negro
        for k in range(len(pts) - 1):
            T = pts[k + 1] - pts[k]; T /= (np.linalg.norm(T) + 1e-12)
            t = (k + 0.5) / (len(pts) - 1)
            segs.append(((q[k, 2] + q[k + 1, 2]) / 2, q[k], q[k + 1], 0.5 * (wid[k] + wid[k + 1]) * scale, T, t, 0.5 * (cov[k] + cov[k + 1]), base))
    segs.sort(key=lambda s: s[0])
    for (_, a, b, hw, T, t, cv, base) in segs:
        ax, ay = a[0] * scale + W / 2, -a[1] * scale + H / 2; bx, by = b[0] * scale + W / 2, -b[1] * scale + H / 2
        hwp = max(hw, 0.35); cs = min(1.0, hw / 0.35)
        r = hwp + 1.5
        x0, x1 = int(max(min(ax, bx) - r, 0)), int(min(max(ax, bx) + r + 1, W)); y0, y1 = int(max(min(ay, by) - r, 0)), int(min(max(ay, by) + r + 1, H))
        if x0 >= x1 or y0 >= y1: continue
        yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
        dx, dy = bx - ax, by - ay; ll = dx * dx + dy * dy + 1e-9
        s = np.clip(((xx - ax) * dx + (yy - ay) * dy) / ll, 0, 1)
        ex, ey = xx - (ax + s * dx), yy - (ay + s * dy)
        d = np.hypot(ex, ey)
        c = np.clip(hwp + 0.5 - d, 0, 1) * cs * cv
        if alpha_only:
            A[y0:y1, x0:x1] = 1 - (1 - A[y0:y1, x0:x1]) * (1 - c); continue
        across = np.clip((ex * dy - ey * dx) / (math.sqrt(ll) * hwp), -1, 1)
        nz = np.sqrt(np.clip(1 - across ** 2, 0, 1))[..., None]
        TL = float(T @ Lw); TH = float(T @ Hh)
        diff = math.sqrt(max(1 - TL * TL, 0)); spec = math.sqrt(max(1 - TH * TH, 0)) ** 90
        spec2 = math.sqrt(max(1 - (TH - 0.12) ** 2, 0)) ** 30
        tipc = base * (0.8 + 1.3 * t)                                  # punta castana, raiz casi negra
        lit = tipc * (0.35 + 0.9 * diff * (0.45 + 0.55 * nz)) + (0.5 * spec * nz ** 6 + 0.12 * spec2 * nz ** 3) * np.array([1, 0.95, 0.9])
        if trans:   # (14/12) pes_brow_ps: la luz atraviesa la pestana (camara mirando hacia la luz), la punta mas que la raiz
            back = float(np.clip(-(Lw @ Vd) / 0.85, 0, 1)); back = back * back * (3 - 2 * back)
            cT = np.clip(np.clip(tipc, 0, 1) ** 0.55 * np.array([1.30, 1.02, 0.80]), 0, 1)
            lit = lit + (cT * 0.85 - lit) * (0.6 * back * (0.35 + 0.65 * t * t))
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - c[..., None]) + lit * c[..., None]
        A[y0:y1, x0:x1] = 1 - (1 - A[y0:y1, x0:x1]) * (1 - c)
    return img, A


def shadow(hairs, R, W, H, center, scale, Lw):
    Lz = Lw / np.linalg.norm(Lw); Lx = np.cross([0, 1.0, 0], Lz); Lx /= np.linalg.norm(Lx); Ly = np.cross(Lz, Lx); RL = np.stack([Lx, Ly, Lz])
    SW, ss = 700, 12000.0
    _, occ = render(hairs, RL, SW, SW, center, ss, Lw, alpha_only=True)
    occ = np.asarray(Image.fromarray((occ * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))) / 255.0
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    vx = (xx - W / 2) / scale; vy = -(yy - H / 2) / scale
    dirW = R.T @ np.array([0, 0, -1.0])
    o = np.stack([vx, vy, np.full_like(vx, 0.05)], -1) @ R + center
    pW = o + ((0.1535 - o[..., 2]) / dirW[2])[..., None] * dirW
    q = (pW - center) @ RL.T
    sx = np.clip((q[..., 0] * ss + SW / 2).astype(int), 0, SW - 1); sy = np.clip((-q[..., 1] * ss + SW / 2).astype(int), 0, SW - 1)
    return 1.0 - 0.55 * occ[sy, sx]


def panel(hairs, yaw, pitch, Lw, W, H, scale, SS=3, natural=True, trans=False):
    center = np.array([-0.0268, 1.6975, 0.158]); R = vp.rot(yaw, pitch)
    Ws, Hs, sc = W * SS, H * SS, scale * SS
    sh = shadow(hairs, R, Ws, Hs, center, sc, Lw)
    bg = vp.eye_bg(Ws, Hs, R, center, sc, sh)
    col, A = render(hairs, R, Ws, Hs, center, sc, Lw, natural=natural, trans=trans)
    img = bg * (1 - A[..., None]) + col
    img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
    return (np.clip(img, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8)


if __name__ == "__main__":
    d, fa, out = sys.argv[1:4]
    V, T = vp.load(d)
    T = np.array([t for t in T if (V[list(t), 0] < 0).all()])
    A0 = np.asarray(Image.open(fa).convert("L")).astype(float) / 255.0
    P = L3.profile(A0)
    v4 = len(sys.argv) > 4 and sys.argv[4] == "v4"   # (14/12) original | v3d instalada (plana sobre la tira) | v4 tubos 3D
    if v4: _e = L3.LASH_EXT_UP; L3.LASH_EXT_UP = 1.08   # la v3d instalada usaba 1.08
    h2 = L3.hairs_v3(V, T, P) if v4 else L3.hairs_v2(V, T, A0)
    if v4: L3.LASH_EXT_UP = _e
    h3 = L3.hairs_v4(V, T, P) if v4 else L3.hairs_v3(V, T, P)
    cnt = lambda h: (sum(1 for x in h if not x[3]), sum(1 for x in h if x[3]))
    print("instalado arriba/abajo", cnt(h2), "nuevo", cnt(h3))
    Lw = np.array([0.35, 0.85, 0.4]); Lw /= np.linalg.norm(Lw)
    W, H = 560, 315
    views = [(0.0, 0.0, 17500.0, "de frente"), (-0.6, 0.25, 17500.0, "tres cuartos"), (-1.35, 0.05, 19000.0, "de costado"),
             (-0.35, -0.35, 23000.0, "de cerca, desde abajo")]
    if v4: views.append((-0.25, 0.05, 19000.0, "a contraluz (sol atras, la luz cruza el pelo)"))
    sep = np.full((H, 6, 3), 255, np.uint8); rows = []
    for (y, p, s, name) in views:
        Lv = Lw
        if "contraluz" in name: Lv = np.array([0.25, 0.35, -0.90]); Lv = Lv / np.linalg.norm(Lv)
        o = vp2.panel(V, T, A0, [0, 0, 0, 1], y, p, Lv, W, H, s)
        rows.append(np.concatenate([o, sep, panel(h2, y, p, Lv, W, H, s, natural=v4), sep, panel(h3, y, p, Lv, W, H, s, trans=v4)], 1))
    im = Image.fromarray(np.concatenate(sum([[r, np.full((6, r.shape[1], 3), 255, np.uint8)] for r in rows], [])[:-1], 0))
    dr = ImageDraw.Draw(im)
    for i, (_, _, _, name) in enumerate(views):
        y0 = i * (H + 6) + 4
        dr.text((8, y0), "ORIGINAL del juego: " + name, fill=(0, 0, 0))
        dr.text((W + 14, y0), ("INSTALADO v3d (sobre la tira): " if v4 else "INSTALADO (hebras 06/12): ") + name, fill=(0, 0, 0))
        dr.text((2 * W + 20, y0), ("NUEVO v4 (pelos 3D): " if v4 else "NUEVO v3: ") + name, fill=(0, 0, 0))
    im.save(out)
