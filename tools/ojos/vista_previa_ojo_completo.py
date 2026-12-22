# PES21 FX (14/12 68b8mw) vista previa del OJO COMPLETO: ORIGINAL del juego (texturas del ojo del juego, sin el mod, tira plana de
# pestanas con la textura de la cara 111009) contra NUEVO (iris v3 + globo nuevos, shader del ojo v2 con anillo limbico, detalle segun
# la luz y lado de costado mas blando, pestanas con hebras v3 con su sombra suave, y las dos propuestas que faltan hacer en la malla
# de oclusion: sombra de contacto del parpado y linea de lagrima). Malla real de la tira de pestanas de 111009, mismo sol.
# Solo para mirar: no es una captura del juego.
# Uso: python vista_previa_ojo_completo.py carpeta_datos_111009 alfa_pestanas.png carpeta_ftex_juego carpeta_ftex_nuevas salida.png
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "pestanas"))
import vista_previa_globo as G
import vista_previa as vp
import vista_previa_v3 as v3
import vista_previa_ojo_v2 as O2
import lash_v3 as L3

EYE_C = O2.EYE_C; R_EYE = O2.R_EYE
K = np.radians(29.2) / 0.214


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def eye_full(W, H, R, center, scale, lashsh, Lw, T, new):
    skin = np.array([0.80, 0.60, 0.50]) ** 2.2
    yy, xx = np.mgrid[0:H, 0:W] + 0.5
    ec = (EYE_C - center) @ R.T
    ex, ey = ec[0] * scale + W / 2, -ec[1] * scale + H / 2
    rx, ry = 0.0135 * scale * abs(R[0, 0]) + 2, 0.0042 * scale
    ox = (xx - ex) / rx; oyv = (yy - ey) / ry
    e = ox ** 2 + oyv ** 2; eye = e < 1
    px = (xx - ex) / scale; py = -(yy - ey) / scale
    rr = np.hypot(px, py); nz = np.sqrt(np.clip(1 - (rr / R_EYE) ** 2, 0, 1))
    nv = np.stack([px / R_EYE, py / R_EYE, nz], -1)
    N = nv @ R                                                               # normal del globo en el espacio del ojo (= mundo)
    vd = R.T @ np.array([0, 0, 1.0])                                         # hacia la camara
    L = Lw / np.linalg.norm(Lw)
    th = np.arccos(np.clip(N[..., 2], -1, 1)); ph = np.arctan2(N[..., 1], N[..., 0])
    u = 0.5 + th / K * np.cos(ph); v = 0.5 - th / K * np.sin(ph)
    eps = 1e-3
    def uv_to_n(uu, vv):
        r = np.hypot(uu - 0.5, vv - 0.5) * K; p = np.arctan2(-(vv - 0.5), uu - 0.5)
        return np.stack([np.sin(r) * np.cos(p), np.sin(r) * np.sin(p), np.cos(r)], -1)
    Tu = uv_to_n(u + eps, v) - uv_to_n(u - eps, v); Tu /= np.linalg.norm(Tu, axis=-1, keepdims=True) + 1e-9
    Bu = uv_to_n(u, v - eps) - uv_to_n(u, v + eps); Bu /= np.linalg.norm(Bu, axis=-1, keepdims=True) + 1e-9
    h = G.sample(T["hgm"], u, v)[..., 1]
    vt = np.stack([(vd * Tu).sum(-1), (vd * Bu).sum(-1), (vd * N).sum(-1)], -1)
    off = 0.25 * 0.45 * h[..., None] * vt[..., :2] / np.maximum(vt[..., 2:3], 0.2)
    ui = u - off[..., 0]; vi = v + off[..., 1]
    mask = 1 - (1 - h) ** 4
    bsm = G.sample(T["bsm"], u, v)[..., :3] ** 2.2
    iris = G.sample(T["iris"], ui, vi)[..., :3] ** 2.2
    irisR = np.hypot(u - 0.5, v - 0.5) / 0.214; pupF = 0.092 / 0.214
    irisIn = (1 - np.clip((irisR - 0.97) / 0.06, 0, 1)) * np.clip((irisR - pupF + 0.06) / 0.07, 0, 1)
    ndv = np.clip((N * vd).sum(-1), 0, 1)
    if new:
        n_ = T["iris"].shape[0]; small = T["iris"][..., :3].reshape(n_ // 8, 8, n_ // 8, 8, 3).mean((1, 3))
        mean = G.sample(small, ui, vi) ** 2.2
        gz = sm(0.15, 0.50, 1 - np.clip(vt[..., 2], 0, 1)) * irisIn
        iris = (mean + (iris - mean) * (1 - 0.65 * gz)[..., None]) * (1 - 0.28 * gz)[..., None]
    base = bsm * (1 - mask[..., None]) + iris * mask[..., None]
    nt = G.sample(T["nrm"], u, v)
    nx = nt[..., 3] * 2 - 1; ny = nt[..., 1] * 2 - 1; nzz = np.sqrt(np.maximum(1 - nx * nx - ny * ny, 0))
    n = Tu * nx[..., None] + Bu * ny[..., None] + N * nzz[..., None]; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    ndl = np.clip((n * L).sum(-1), 0, 1)
    if new:
        du = u - 0.5; dv = v - 0.5
        ltx = (L * Tu).sum(-1); lty = -(L * Bu).sum(-1); ltl = np.hypot(ltx, lty) + 1e-6
        rx_, ry_ = du / (np.hypot(du, dv) + 1e-6), dv / (np.hypot(du, dv) + 1e-6)
        cres = np.clip(-(rx_ * ltx + ry_ * lty) / ltl, 0, 1) * np.clip(ltl * 2.5, 0, 1) * sm(pupF, pupF + 0.19, irisR) * (1 - sm(0.8, 1.0, irisR))
        ndl3 = np.clip((L * N).sum(-1), 0, 1) * 0.6 + 0.4
        li = base @ np.array([0.2126, 0.7152, 0.0722]); dark = 1 - sm(0.08, 0.30, li)
        irisC = np.minimum((li[..., None] + (base - li[..., None]) * 1.15) * (1 + (0.45 * ndl3 + 0.9 * cres * ndl3) * (0.25 + 0.75 * dark))[..., None], 0.5)
        base = base + (irisC - base) * irisIn[..., None]
        limb = sm(0.85, 1.0, irisR) * (1 - sm(1.05, 1.3, irisR))
        base = base * (1 - limb * (0.02 + 0.10 * (1 - ndv)))[..., None]
        ringL = np.exp(-((irisR - 0.98) / 0.10) ** 2)                            # anillo limbico
        base = base * (1 - 0.22 * ringL)[..., None] * (1 + (np.array([0.92, 0.94, 0.97]) - 1) * ringL[..., None])
        base = base * (1 - 0.22 * sm(2.3, 3.4, irisR))[..., None]
        shUp = sm(0.12, 0.40, N[..., 1]) * 0.35
        base = base * (1 - shUp[..., None]) * (1 - shUp[..., None] * (1 - np.array([1, 0.90, 0.86])))
    col = base * (0.30 + 0.95 * ndl[..., None])
    Rf = 2 * (N * vd).sum(-1)[..., None] * N - vd
    col += 0.9 * np.clip((Rf * L).sum(-1), 0, 1)[..., None] ** 300 + 0.02
    # oclusion de los parpados (textura del juego / la nueva) sobre la abertura
    oc = G.sample(T["occ"][..., 3:4].repeat(3, -1), np.clip(ox * 0.41 + 0.5, 0, 1), np.clip(oyv * 0.33 + 0.5, 0, 1))[..., 0]
    col = col * (1 - 0.75 * oc[..., None])
    if new:
        # PROPUESTAS (malla de oclusion, falta volcar su shader): sombra de contacto del parpado + linea de lagrima
        ee = np.sqrt(e)
        ao = np.clip((ee - 0.72) / 0.28, 0, 1) ** 1.6 * np.where(oyv < 0, 0.45, 0.30)
        col = col * (1 - ao[..., None]) * (1 - ao[..., None] * 0.35 * (1 - np.array([1.0, 0.75, 0.65])))
        tear = np.exp(-((ee - 0.978) / 0.008) ** 2) * (oyv > 0.25) * (1 - np.abs(ox) ** 2)
        col = col + tear[..., None] * np.array([0.60, 0.63, 0.68]) * 0.25
    img = np.where(eye[..., None], col, skin * (0.35 + 0.65 * max(L[2], 0.3)))
    nearE = np.clip(1.6 - e, 0, 1) ** 0.5
    img = img * (1 - (1 - lashsh) * nearE)[..., None]
    return np.clip(img, 0, 1) ** (1 / 2.2)


def panel(V, Tm, A0, h3, T, yaw, pitch, Lw, W, H, scale, new, SS=2):
    center = np.array([-0.0268, 1.6975, 0.158]); R = vp.rot(yaw, pitch)
    Ws, Hs, sc = W * SS, H * SS, scale * SS
    if new:
        sh = O2.lash_shadow(h3, R, Ws, Hs, center, sc, Lw, "nuevo")
        bg = eye_full(Ws, Hs, R, center, sc, sh, Lw, T, True)
        col, A = v3.render(h3, R, Ws, Hs, center, sc, Lw, natural=True)
        img = bg * (1 - A[..., None]) + col
    else:
        P = [0, 0, 0, 1]; layers = vp.build(V, Tm, P, True)
        sh = vp.shadow_map(layers, Tm, A0, R, Ws, Hs, center, sc, Lw, P)
        bg = eye_full(Ws, Hs, R, center, sc, sh, Lw, T, False)
        ink = vp.raster(layers, Tm, A0, R, Ws, Hs, center, sc, [0.06, 0.045, 0.04])
        img = bg * (1 - ink[..., 3:4]) + ink[..., :3] * ink[..., 3:4]
    img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


if __name__ == "__main__":
    d, fa, og, nw, out = sys.argv[1:6]
    cols = sys.argv[6].split(",") if len(sys.argv) > 6 else ["00_darkbrown", "07_blue"]
    V, Tm = vp.load(d)
    Tm = np.array([t for t in Tm if (V[list(t), 0] < 0).all()])
    A0 = np.asarray(Image.open(fa).convert("L")).astype(float) / 255.0
    h3 = L3.hairs_v3(V, Tm, L3.profile(A0))
    Lw = np.array([0.35, 0.85, 0.4]); Lw /= np.linalg.norm(Lw)
    W, H = 560, 315
    L2 = np.array([-0.7, 0.25, 0.65]); L2 /= np.linalg.norm(L2)
    views = [(0.0, 0.0, 17500.0, 1, "de frente, de cerca, sol arriba a la derecha"), (0.0, 0.0, 17500.0, 1, "de frente, sol bajo a la izquierda"),
             (0.0, 0.0, 2200.0, 4, "a tamano de partido (ampliado x4)")]
    rows = []; labels = []
    for c in cols:
        def ts(folder):
            g = lambda nm: G.tex(folder, nm) if G.tex(folder, nm) is not None else G.tex(og, nm)
            return {"hgm": g("cm_eye1_lens_hgm"), "bsm": g("cm_eyes0_def_bsm"), "nrm": g("cm_eyes0_v00_def_nrm"),
                    "occ": g("eye_occlusion_alp"), "iris": g("eye_color_sub_" + c)}
        To, Tn = ts(og), ts(nw)
        for (y, p, s, zoom, name) in views:
            Lx = L2 if "bajo" in name else Lw
            a = panel(V, Tm, A0, h3, To, y, p, Lx, W // zoom, H // zoom, s, False)
            b = panel(V, Tm, A0, h3, Tn, y, p, Lx, W // zoom, H // zoom, s, True)
            if zoom > 1:
                a = np.asarray(Image.fromarray(a).resize((W, H), Image.NEAREST)); b = np.asarray(Image.fromarray(b).resize((W, H), Image.NEAREST))
            rows.append(np.concatenate([a, np.full((H, 6, 3), 255, np.uint8), b], 1)); labels.append((c, name))
            print(c, name, flush=True)
    im = Image.fromarray(np.concatenate(sum([[r, np.full((6, r.shape[1], 3), 255, np.uint8)] for r in rows], [])[:-1], 0))
    dr = ImageDraw.Draw(im)
    for i, (c, name) in enumerate(labels):
        y0 = i * (H + 6) + 4
        dr.text((8, y0), "ORIGINAL del juego | %s | %s" % (c, name), fill=(255, 255, 255))
        dr.text((W + 14, y0), "NUEVO: iris v3, globo, shader v2, pestanas v3 + propuestas | %s | %s" % (c, name), fill=(255, 255, 255))
    im.save(out); print(out)
