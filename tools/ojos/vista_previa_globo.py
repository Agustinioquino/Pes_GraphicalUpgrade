# PES21 FX (14/12 68b8mw) vista previa del OJO de cerca con las texturas reales del juego contra las nuevas: globo de 12 mm, UV del
# eye.fmdl (por angulo desde el frente, el iris de 0.214 = 29 grados), paralaje del juego con cm_eye1_lens_hgm, mezcla iris / blanco
# con la misma mascara del shader (1 - (1 - h)^4), normal cm_eyes0_v00_def_nrm (R = 1, G = y, A = x), oclusion de los parpados
# eye_occlusion_alp sobre la abertura, sol de arriba a la izquierda. "nuevo" suma la sombra del parpado de arriba del shader v2
# (las texturas nuevas ya no la traen pintada). Solo para mirar: no es una captura del juego.
# Uso: python vista_previa_globo.py carpeta_ftex_juego carpeta_ftex_nuevas salida.png [colores, ej 00_darkbrown,07_blue]
import os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftexio

RE = 12.0; K = np.radians(29.2) / 0.214          # radianes por unidad de UV
W, H = 520, 300; MM = 0.040                       # mm por pixel / 1000 -> 26 mm de ancho
SUN = np.array([-0.45, 0.55, 0.70]); SUN /= np.linalg.norm(SUN)


def tex(folder, name):
    p = os.path.join(folder, name + ".ftex")
    return ftexio.load(p)[1].astype(np.float32) / 255 if os.path.exists(p) else None


def sample(t, u, v):
    h, w = t.shape[:2]
    x = np.clip(u * w - 0.5, 0, w - 1.001); y = np.clip(v * h - 0.5, 0, h - 1.001)
    x0 = x.astype(int); y0 = y.astype(int); a = (x - x0)[..., None]; b = (y - y0)[..., None]
    return (t[y0, x0] * (1 - a) + t[y0, x0 + 1] * a) * (1 - b) + (t[y0 + 1, x0] * (1 - a) + t[y0 + 1, x0 + 1] * a) * b


def render(T, yaw, new):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    X = (xx - W / 2) * MM * 1000 / 1000 * 1.0; Y = -(yy - H / 2) * MM
    X = (xx - W / 2) * 0.050; Y = -(yy - H / 2) * 0.050                     # mm
    cy, sy = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    vd = np.array([sy, 0.0, cy])                                           # hacia la camara (en el espacio del ojo)
    ex = np.array([cy, 0.0, -sy]); ey = np.array([0.0, 1.0, 0.0])
    O = X[..., None] * ex + Y[..., None] * ey                              # rayo ortografico
    b = (O * vd).sum(-1); c = (O * O).sum(-1) - RE * RE; disc = b * b - c
    hit = disc > 0
    t = -b + np.sqrt(np.maximum(disc, 0))
    P = O + t[..., None] * vd
    N = P / RE
    th = np.arccos(np.clip(N[..., 2], -1, 1)); ph = np.arctan2(N[..., 1], N[..., 0])
    ru = th / K
    u = 0.5 + ru * np.cos(ph); v = 0.5 - ru * np.sin(ph)
    # base del espacio tangente: T = +u, B = arriba (-v)
    eps = 1e-3
    def uv_to_n(uu, vv):
        r = np.hypot(uu - 0.5, vv - 0.5) * K; p = np.arctan2(-(vv - 0.5), uu - 0.5)
        return np.stack([np.sin(r) * np.cos(p), np.sin(r) * np.sin(p), np.cos(r)], -1)
    Tu = uv_to_n(u + eps, v) - uv_to_n(u - eps, v); Tu /= np.linalg.norm(Tu, axis=-1, keepdims=True) + 1e-9
    Bu = uv_to_n(u, v - eps) - uv_to_n(u, v + eps); Bu /= np.linalg.norm(Bu, axis=-1, keepdims=True) + 1e-9
    h = sample(T["hgm"], u, v)[..., 1]
    vt = np.stack([(vd * Tu).sum(-1), (vd * Bu).sum(-1), (vd * N).sum(-1)], -1)
    off = 0.25 * 0.45 * h[..., None] * vt[..., :2] / np.maximum(vt[..., 2:3], 0.2)
    ui = u - off[..., 0]; vi = v + off[..., 1]
    mask = 1 - (1 - h) ** 4
    bsm = sample(T["bsm"], u, v)[..., :3] ** 2.2
    iris = sample(T["iris"], ui, vi)[..., :3] ** 2.2
    base = bsm * (1 - mask[..., None]) + iris * mask[..., None]
    nt = sample(T["nrm"], u, v)
    nx = nt[..., 3] * 2 - 1; ny = nt[..., 1] * 2 - 1; nz = np.sqrt(np.maximum(1 - nx * nx - ny * ny, 0))
    n = Tu * nx[..., None] + Bu * ny[..., None] + N * nz[..., None]; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    ndl = np.clip((n * SUN).sum(-1), 0, 1)
    if new:                                                                # sombra del parpado de arriba del shader v2 (35 %)
        upN = N[..., 1]; base = base * (1 - 0.35 * np.clip((upN - 0.12) / 0.28, 0, 1)[..., None] ** 2 * (3 - 2 * np.clip((upN - 0.12) / 0.28, 0, 1)[..., None]))
    col = base * (0.30 + 0.95 * ndl[..., None])
    Rf = 2 * (N * vd).sum(-1)[..., None] * N - vd                          # brillo de la cornea / pelicula de lagrima (igual en las dos)
    col += 0.9 * np.clip((Rf * SUN).sum(-1), 0, 1)[..., None] ** 300 + 0.025
    # abertura de los parpados y oclusion
    ox = X / 13.5; oy = (Y - 0.6 - 0.9 * (1 - (X / 13.5) ** 2) * np.sign(Y)) / 5.2
    lid = (ox ** 2 + (Y / np.where(Y > 0, 5.6, 4.4)) ** 2) < 1
    oc = sample(T["occ"][..., 3:4].repeat(3, -1), np.clip(X / 33.0 + 0.5, 0, 1), np.clip(-Y / 16.0 + 0.5, 0, 1))[..., 0]
    col = col * (1 - 0.75 * oc[..., None])
    skin = np.array([0.62, 0.36, 0.27]) * (0.35 + 0.65 * 0.8)
    img = np.where((hit & lid)[..., None], col, skin)
    return (np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


if __name__ == "__main__":
    og, nw, out = sys.argv[1:4]
    cols = sys.argv[4].split(",") if len(sys.argv) > 4 else ["00_darkbrown", "07_blue"]
    def texset(folder, fb, iris):
        g = lambda nm: tex(folder, nm) if tex(folder, nm) is not None else tex(fb, nm)
        return {"hgm": g("cm_eye1_lens_hgm"), "bsm": g("cm_eyes0_def_bsm"), "nrm": g("cm_eyes0_v00_def_nrm"),
                "occ": g("eye_occlusion_alp"), "iris": g("eye_color_sub_" + iris)}
    rows = []
    for c in cols:
        for yaw in (0, 28):
            a = render(texset(og, og, c), yaw, False); b = render(texset(nw, og, c), yaw, True)
            ia = Image.fromarray(a); ib = Image.fromarray(b)
            for im, tx in ((ia, "juego"), (ib, "nuevo")):
                ImageDraw.Draw(im).text((8, 6), "%s  %s  %s" % (tx, c, "de frente" if yaw == 0 else "de costado 28 grados"), fill=(255, 255, 255))
            rows.append(np.concatenate([np.asarray(ia), np.full((H, 6, 3), 255, np.uint8), np.asarray(ib)], 1))
            rows.append(np.full((6, 2 * W + 6, 3), 255, np.uint8))
    Image.fromarray(np.concatenate(rows[:-1], 0)).save(out)
    print(out)
