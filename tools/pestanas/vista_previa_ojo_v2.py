# PES21 FX (13/12 68b8mw) vista previa "como deberia verse" del ojo: iris (fccd955f v2) y sombra de las pestanas (pes_browsh_ps rama
# pestanas) con las TEXTURAS DEL JUEGO (cm_eyes0_def_bsm esclerotica, eye_color_sub_00_darkbrown iris) y la malla real de la tira de
# pestanas de 111009 (hebras v3 = lash_v3.py). Columna izquierda = como esta (shader actual + sombra instalada 55 % ancha),
# derecha = nuevo (ganancia del iris segun lo oscuro, media luna de cerca, sombra del parpado de arriba 35 %, sombra de pestanas
# 10 % por pelo solo del lado del sol). Solo para mirar: no es una captura del juego.
# Uso: python vista_previa_ojo_v2.py carpeta_datos alfa_juego.png carpeta_texturas_juego salida.png
import sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import vista_previa as vp
import vista_previa_v3 as v3
import lash_v3 as L3

EYE_C = np.array([-0.0268, 1.6962, 0.150])
R_EYE = 0.0120          # radio del globo (m)
R_IRIS = 0.0058         # radio del iris (11.6 mm de diametro)
R_PUP = 0.0019


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def load_tex(d):
    bsm = np.asarray(Image.open(d + "/cm_eyes0_def_bsm.dds").convert("RGB")).astype(np.float32) / 255
    iris = np.asarray(Image.open(d + "/eye_color_sub_00_darkbrown.dds").convert("RGB")).astype(np.float32) / 255
    return bsm, iris


def eye_bg_tex(W, H, R, center, scale, lashsh, Lw, tex, mode, near):
    """fondo: piel + globo con las texturas del juego. mode 'actual' | 'v2'. lashsh = factor (0..1) de la sombra de pestanas."""
    bsm, iris = tex
    img = np.ones((H, W, 3), np.float32) * np.array([0.80, 0.60, 0.50], np.float32)
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    ec = (EYE_C - center) @ R.T
    ex, ey = ec[0] * scale + W / 2, -ec[1] * scale + H / 2
    rx, ry = 0.0135 * scale * abs(R[0, 0]) + 2, 0.0042 * scale
    e = ((xx - ex) / rx) ** 2 + ((yy - ey) / ry) ** 2
    eye = e < 1
    # normal del globo (esfera de radio R_EYE vista con R) en coordenadas de vista
    px = (xx - ex) / scale; py = -(yy - ey) / scale
    rr = np.sqrt(px * px + py * py); inside = rr < R_EYE
    nz = np.sqrt(np.clip(1 - (rr / R_EYE) ** 2, 0, 1))
    n = np.stack([px / R_EYE, py / R_EYE, nz], -1)
    Lv = R @ Lw
    ndl = np.clip((n * Lv).sum(-1), 0, 1)
    V = np.array([0, 0, 1.0]); Hh = Lv + V; Hh /= np.linalg.norm(Hh)
    spec = np.clip((n * Hh).sum(-1), 0, 1) ** 400
    # el iris esta en el frente del globo (direccion -z de la cabeza): su centro en vista
    fw = R @ np.array([0, 0, 1.0])   # frente del globo mirando a la camara
    ic = np.array([fw[0], fw[1]]) * R_EYE * 0.92
    # refraccion de la cornea (v2): corrimiento chico hacia el centro segun el angulo de vista, tope 0.012 UV (~3 % del iris)
    vt = np.array([fw[0], fw[1]])
    st = np.linalg.norm(vt) / 1.336; ct = math.sqrt(max(1 - st * st, 0.04))
    off = -vt / (np.linalg.norm(vt) + 1e-9) * (st / ct) * 0.030 * 0.8 if np.linalg.norm(vt) > 1e-5 else np.zeros(2)
    if np.linalg.norm(off) > 0.012: off = off / np.linalg.norm(off) * 0.012
    dx = px - ic[0]; dy = py - ic[1]
    if mode == "v2":
        dx = dx + off[0] * R_IRIS * 2 * near; dy = dy + off[1] * R_IRIS * 2 * near
    rI = np.sqrt(dx * dx + dy * dy) / R_IRIS
    # esclerotica: color medio de la textura del juego (parte clara)
    lum = bsm @ np.array([0.2126, 0.7152, 0.0722])
    scl = bsm[lum > 0.55].mean(0); scl = scl / max(scl.max(), 1e-3) * 0.86   # blanco del ojo como se ve en el partido (no gris)
    base = np.ones((H, W, 3), np.float32) * scl
    # iris: eye_color_sub_00 (el iris ocupa el disco central, radio 0.245 de la textura)
    u = np.clip((0.5 + dx / R_IRIS * 0.245) * 255, 0, 255).astype(int); v = np.clip((0.5 - dy / R_IRIS * 0.245) * 255, 0, 255).astype(int)
    irisT = iris[v, u]
    irisIn = smooth(1.02, 0.96, rI)
    pup = smooth(R_PUP / R_IRIS + 0.03, R_PUP / R_IRIS - 0.03, rI)
    if mode == "actual":
        # shader actual: iris de la textura (casi negro), limbo oscurecido 3 veces, sin sombra del parpado
        limb = 1 - 0.55 * smooth(0.80, 1.0, rI) * irisIn - 0.15 * smooth(1.0, 1.25, rI) * (1 - irisIn)
        col = base * (1 - irisIn[..., None]) + irisT * irisIn[..., None]
        col = col * limb[..., None]
        col = col * (0.70 + 0.30 * ndl)[..., None]
    else:
        li = irisT @ np.array([0.2126, 0.7152, 0.0722])
        dark = 1 - smooth(0.08, 0.30, li)
        ndl3 = ndl * 0.6 + 0.4
        lt = Lv[:2]; ltl = np.linalg.norm(lt); ltd = lt / ltl if ltl > 1e-4 else np.array([0, 1.0])
        rad = np.stack([dx, dy], -1) / (np.sqrt(dx * dx + dy * dy)[..., None] + 1e-9)
        cres = np.clip(-(rad * ltd).sum(-1), 0, 1) * min(1.0, ltl * 2.5)
        cres = cres * smooth(0.36, 0.55, rI) * (1 - smooth(0.80, 1.0, rI))
        gain = 1 + (0.45 * ndl3 + 0.9 * cres * ndl3 * near) * (0.25 + 0.75 * dark)
        irisC = (li[..., None] + (irisT - li[..., None]) * 1.15) * gain[..., None]
        irisC = np.minimum(irisC, 0.5)
        limb = 1 - 0.35 * smooth(0.85, 1.0, rI) * irisIn
        col = base * (1 - irisIn[..., None]) + irisC * irisIn[..., None]
        col = col * limb[..., None]
        col = col * (0.70 + 0.30 * ndl)[..., None]
        # sombra del parpado de arriba (por la normal del globo contra el arriba del mundo)
        upV = R @ np.array([0, 1.0, 0]); upN = (n * upV).sum(-1)
        sunUp = max(Lw[1], 0) * 0.5 + 0.5
        sh = smooth(0.12, 0.40, upN) * sunUp * 0.35
        tint = np.array([1.0, 0.90, 0.86]); sclK = 1 - irisIn
        tintM = 1 + (tint - 1) * (sclK * 0.7)[..., None]
        col = col * (1 + (tintM - 1) * sh[..., None]) * (1 - sh)[..., None]
        # linea humeda / brillo de la esclerotica: un poco mas de reflejo en v2 (humedad)
    col = col * (1 - pup[..., None]) + 0.01 * pup[..., None]
    col = col + spec[..., None] * np.array([1, 0.97, 0.92]) * 0.9
    img[eye] = col[eye]
    # la sombra de las pestanas cae en el ojo y en el borde del parpado
    nearE = np.clip(1.6 - e, 0, 1) ** 0.5
    s = 1 - (1 - lashsh) * nearE
    img = img * s[..., None]
    return img


def lash_shadow(hairs, R, W, H, center, scale, Lw, mode):
    """mode 'instalado': 55 % de la cobertura, borrosa y ancha (lo que esta en la PC). 'nuevo': 10 % por pelo apilado, mas angosta,
    solo donde la superficie mira al sol (N.L 0.10-0.45)."""
    Lz = Lw / np.linalg.norm(Lw); Lx = np.cross([0, 1.0, 0], Lz); Lx /= np.linalg.norm(Lx); Ly = np.cross(Lz, Lx); RL = np.stack([Lx, Ly, Lz])
    SW, ss = 700, 12000.0
    if mode == "instalado":
        _, occ = v3.render(hairs, RL, SW, SW, center, ss, Lw, alpha_only=True)
        occ = np.asarray(Image.fromarray((occ * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))) / 255.0
        dens = 0.55 * occ
    else:
        # apilado: cada pelo quita 10 % (x su cobertura); ancho x1.4 en vez de x1.8
        cnt = np.zeros((SW, SW), np.float32)
        for h in hairs:
            _, a = v3.render([h], RL, SW, SW, center, ss, Lw, alpha_only=True)
            cnt += a
        cnt = np.asarray(Image.fromarray(np.clip(cnt * 32, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5))) / 32.0
        dens = 1 - 0.90 ** cnt
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    vx = (xx - W / 2) / scale; vy = -(yy - H / 2) / scale
    dirW = R.T @ np.array([0, 0, -1.0])
    o = np.stack([vx, vy, np.full_like(vx, 0.05)], -1) @ R + center
    pW = o + ((0.1535 - o[..., 2]) / dirW[2])[..., None] * dirW
    q = (pW - center) @ RL.T
    sx = np.clip((q[..., 0] * ss + SW / 2).astype(int), 0, SW - 1); sy = np.clip((-q[..., 1] * ss + SW / 2).astype(int), 0, SW - 1)
    d = dens[sy, sx]
    if mode == "nuevo":
        ec = (EYE_C - center) @ R.T
        px = vx - ec[0]; py = vy - ec[1]
        rr = np.sqrt(px * px + py * py); nz = np.sqrt(np.clip(1 - (rr / R_EYE) ** 2, 0, 1))
        n = np.stack([px / R_EYE, py / R_EYE, nz], -1)
        ndl = (n * (R @ Lw)).sum(-1)
        d = d * smooth(0.10, 0.45, ndl)
    return 1.0 - d


def panel(hairs, yaw, pitch, Lw, W, H, scale, tex, mode, SS=2):
    center = np.array([-0.0268, 1.6975, 0.158]); R = vp.rot(yaw, pitch)
    Ws, Hs, sc = W * SS, H * SS, scale * SS
    irisPx = 2 * R_IRIS * scale
    near = 1 - min(1.0, max(0.0, (24 - irisPx) / 16))   # eyeNear del shader: 1 con iris >= 24 px, 0 con <= 8
    sh = lash_shadow(hairs, R, Ws, Hs, center, sc, Lw, "instalado" if mode == "actual" else "nuevo")
    bg = eye_bg_tex(Ws, Hs, R, center, sc, sh, Lw, tex, mode, near)
    col, A = v3.render(hairs, R, Ws, Hs, center, sc, Lw, natural=(mode != "actual"))
    img = bg * (1 - A[..., None]) + col
    img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
    return (np.clip(img, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8)


if __name__ == "__main__":
    d, fa, dtex, out = sys.argv[1:5]
    V, T = vp.load(d)
    T = np.array([t for t in T if (V[list(t), 0] < 0).all()])
    A0 = np.asarray(Image.open(fa).convert("L")).astype(float) / 255.0
    P = L3.profile(A0)
    h3 = L3.hairs_v3(V, T, P)
    tex = load_tex(dtex)
    Lw = np.array([0.35, 0.85, 0.4]); Lw /= np.linalg.norm(Lw)
    W, H = 560, 315
    L2 = np.array([-0.7, 0.25, 0.65]); L2 /= np.linalg.norm(L2)
    views = [(0.0, 0.0, 17500.0, 1, Lw, "de frente, de cerca (iris ~200 px), sol arriba a la derecha"),
             (0.0, 0.0, 17500.0, 1, L2, "de frente, de cerca, sol bajo a la izquierda"),
             (0.0, 0.0, 2200.0, 4, Lw, "a tamano de partido (iris ~25 px, ampliado x4)")]
    sep = np.full((H, 6, 3), 255, np.uint8); rows = []
    for (y, p, s, zoom, Lx, name) in views:
        a = panel(h3, y, p, Lx, W // zoom, H // zoom, s, tex, "actual"); b = panel(h3, y, p, Lx, W // zoom, H // zoom, s, tex, "v2")
        if zoom > 1:
            a = np.asarray(Image.fromarray(a).resize((W, H), Image.NEAREST)); b = np.asarray(Image.fromarray(b).resize((W, H), Image.NEAREST))
        rows.append(np.concatenate([a, sep, b], 1))
    im = Image.fromarray(np.concatenate(sum([[r, np.full((6, r.shape[1], 3), 255, np.uint8)] for r in rows], [])[:-1], 0))
    dr = ImageDraw.Draw(im)
    for i, (_, _, _, _, _, name) in enumerate(views):
        y0 = i * (H + 6) + 4
        dr.text((8, y0), "COMO ESTA (shader actual + sombra de pestanas instalada): " + name, fill=(255, 255, 255))
        dr.text((W + 14, y0), "NUEVO v2 (iris con luz, sombra parpado, sombra pestanas suave): " + name, fill=(255, 255, 255))
    im.save(out)
    # GIF: la luz gira alrededor del ojo (elevacion 35 grados, azimut 360) y despues sube y baja; izquierda como esta, derecha nuevo
    if len(sys.argv) > 5:
        frames = []
        Wg, Hg, sg = 420, 236, 13000.0
        angs = [(a, 35.0) for a in range(0, 360, 20)] + [(45.0, e) for e in (60, 45, 30, 15, 5, 15, 30, 45)]
        for (az, el) in angs:
            ra, re = math.radians(az), math.radians(el)
            Lg = np.array([math.sin(ra) * math.cos(re), math.sin(re), math.cos(ra) * math.cos(re)])
            if Lg[2] < 0.15: Lg[2] = 0.15; Lg /= np.linalg.norm(Lg)   # la luz no pasa detras de la cabeza
            a = panel(h3, 0.0, 0.0, Lg, Wg, Hg, sg, tex, "actual"); b = panel(h3, 0.0, 0.0, Lg, Wg, Hg, sg, tex, "v2")
            f = Image.fromarray(np.concatenate([a, np.full((Hg, 6, 3), 255, np.uint8), b], 1))
            d2 = ImageDraw.Draw(f)
            d2.text((8, 4), "COMO ESTA", fill=(255, 255, 255)); d2.text((Wg + 14, 4), "NUEVO v2", fill=(255, 255, 255))
            d2.text((8, Hg - 14), "sol: azimut %d, altura %d" % (az, el), fill=(255, 255, 255))
            frames.append(f.convert("P", palette=Image.ADAPTIVE, colors=128))
        frames[0].save(sys.argv[5], save_all=True, append_images=frames[1:], duration=180, loop=0)
