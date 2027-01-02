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


def render(T, yaw, new, mode=None, lux=None, det=True):
    mode = (1 if new else 0) if mode is None else mode   # 0 juego, 1 texturas nuevas + shader v2, 2 propuesta (resto del ojo)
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
    if lux is not None and det and mode >= 1:                                     # shader v2: detalle del iris segun la luz que le llega
        n_ = T["iris"].shape[0]; small = T["iris"][..., :3].reshape(n_ // 8, 8, n_ // 8, 8, 3).mean((1, 3))
        mean = sample(small, ui, vi) ** 2.2
        facing = np.clip((np.dot(np.array([0, 0, 1.0]), SUN) + 0.2) / 0.8, 0, 1)
        detLit = 0.30 + 0.70 * min(1.0, lux * (0.45 + 0.55 * facing) * 1.3)
        rI = np.hypot(u - 0.5, v - 0.5) / 0.214
        inI = np.clip((rI - 0.37) / 0.07, 0, 1) * (1 - np.clip((rI - 0.97) / 0.06, 0, 1))
        iris = mean + (iris - mean) * (1 + (detLit - 1) * inI)[..., None]
    if mode >= 1:                                                           # shader v2: lado del iris muy de costado, borroso y algo oscuro
        n_ = T["iris"].shape[0]; small = T["iris"][..., :3].reshape(n_ // 8, 8, n_ // 8, 8, 3).mean((1, 3))
        mean2 = sample(small, ui, vi) ** 2.2
        rI = np.hypot(u - 0.5, v - 0.5) / 0.214
        inI = np.clip((rI - 0.37) / 0.07, 0, 1) * (1 - np.clip((rI - 0.97) / 0.06, 0, 1))
        gz = np.clip((1 - np.clip(vt[..., 2], 0, 1) - 0.15) / 0.35, 0, 1); gz = gz * gz * (3 - 2 * gz) * inI
        iris = (mean2 + (iris - mean2) * (1 - 0.65 * gz)[..., None]) * (1 - 0.28 * gz)[..., None]
    base = bsm * (1 - mask[..., None]) + iris * mask[..., None]
    nt = sample(T["nrm"], u, v)
    nx = nt[..., 3] * 2 - 1; ny = nt[..., 1] * 2 - 1; nz = np.sqrt(np.maximum(1 - nx * nx - ny * ny, 0))
    n = Tu * nx[..., None] + Bu * ny[..., None] + N * nz[..., None]; n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    ndl = np.clip((n * SUN).sum(-1), 0, 1)
    du = u - 0.5; dv = v - 0.5; irisR = np.hypot(du, dv) / 0.214; pupF = 0.092 / 0.214
    ndv = np.clip((N * vd).sum(-1), 0, 1)
    if mode >= 1:
        # shader v2 (fccd955f): iris con luz (ganancia segun lo oscuro + media luna de la cornea del lado contrario al sol)
        irisIn = (1 - np.clip((irisR - 0.97) / 0.06, 0, 1)) * np.clip((irisR - pupF + 0.06) / 0.07, 0, 1)
        ltx = (SUN * Tu).sum(-1); lty = -(SUN * Bu).sum(-1); ltl = np.hypot(ltx, lty) + 1e-6
        rx_, ry_ = du / (np.hypot(du, dv) + 1e-6), dv / (np.hypot(du, dv) + 1e-6)
        sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
        cres = np.clip(-(rx_ * ltx + ry_ * lty) / ltl, 0, 1) * np.clip(ltl * 2.5, 0, 1) * sm(pupF, pupF + 0.19, irisR) * (1 - sm(0.8, 1.0, irisR))
        ndl3 = (np.clip((SUN * N).sum(-1), 0, 1) * 0.6 + 0.4) * (1.0 if lux is None else 0.35 + 0.65 * lux)
        li = base @ np.array([0.2126, 0.7152, 0.0722]); dark = 1 - sm(0.08, 0.30, li)
        irisC = (li[..., None] + (base - li[..., None]) * 1.15) * (1 + (0.45 * ndl3 + 0.9 * cres * ndl3) * (0.25 + 0.75 * dark))[..., None]
        irisC = np.minimum(irisC, 0.5)
        base = base + (irisC - base) * irisIn[..., None]
        limb = sm(0.85, 1.0, irisR) * (1 - sm(1.05, 1.3, irisR))
        base = base * (1 - limb * (0.02 + 0.10 * (1 - ndv)))[..., None]
        base = base * (1 - 0.22 * sm(2.3, 3.4, irisR))[..., None]                 # hacia las comisuras
        ringL = np.exp(-((irisR - 0.98) / 0.10) ** 2) * 1.0                         # anillo limbico (14/12)
        base = base * (1 - np.clip(0.22 * ringL, 0, 1))[..., None] * (1 + (np.array([0.92, 0.94, 0.97]) - 1) * ringL[..., None])
        upN = N[..., 1]; shUp = sm(0.12, 0.40, upN) * 0.35                        # sombra del parpado de arriba (35 %)
        base = base * (1 - shUp[..., None]) * (1 - shUp[..., None] * (1 - np.array([1, 0.90, 0.86])))
    if mode >= 2:
        # PROPUESTA (no esta en el shader todavia): lo blanco con luz que pasa (SSS: el terminador no corta seco y tira a calido),
        wrap = np.clip(((n * SUN).sum(-1) + 0.35) / 1.35, 0, 1)
        sss = (wrap - ndl)[..., None] * np.array([1.0, 0.55, 0.45]) * (1 - irisIn[..., None])
        col = base * (0.30 + 0.95 * ndl[..., None]) + base * sss * 0.9
    else:
        col = base * (0.30 + 0.95 * ndl[..., None])
    Rf = 2 * (N * vd).sum(-1)[..., None] * N - vd                          # brillo de la cornea / pelicula de lagrima (igual en las dos)
    col += 0.9 * np.clip((Rf * SUN).sum(-1), 0, 1)[..., None] ** 300 + 0.025
    if mode >= 2:
        # cornea que refleja el entorno (cielo claro arriba, tribuna oscura abajo) con Fresnel: el ojo se ve mojado, no pintado
        F = 0.025 + 0.975 * (1 - ndv) ** 5
        ts = np.clip((Rf[..., 1:2] + 0.25) / 0.85, 0, 1); ts = ts * ts * (3 - 2 * ts)
        env = np.array([0.09, 0.08, 0.07]) * (1 - ts) + np.array([0.50, 0.57, 0.66]) * ts
        corn = np.clip((irisR - 1.25) / -0.25, 0, 1)[..., None]                    # solo sobre la cornea (abombada)
        col = col * (1 - F[..., None] * 0.5) + env * (F[..., None] * 0.5 + 0.022 * corn)
    # abertura de los parpados y oclusion
    ox = X / 13.5; oy = (Y - 0.6 - 0.9 * (1 - (X / 13.5) ** 2) * np.sign(Y)) / 5.2
    lid = (ox ** 2 + (Y / np.where(Y > 0, 5.6, 4.4)) ** 2) < 1
    oc = sample(T["occ"][..., 3:4].repeat(3, -1), np.clip(X / 33.0 + 0.5, 0, 1), np.clip(-Y / 16.0 + 0.5, 0, 1))[..., 0]
    col = col * (1 - 0.75 * oc[..., None])
    if mode >= 2:
        # sombra de contacto del parpado (el globo entra bajo la piel: oscuro y calido en el borde, mas arriba que abajo) y LINEA DE
        # LAGRIMA: un menisco humedo fino sobre el parpado de abajo que agarra un brillo del cielo
        hh = np.where(Y > 0, 5.6, 4.4); e = np.sqrt(ox ** 2 + (Y / hh) ** 2)
        ao = np.clip((e - 0.72) / 0.28, 0, 1) ** 1.6 * np.where(Y > 0, 0.45, 0.30)
        col = col * (1 - ao[..., None]) * (1 - ao[..., None] * 0.35 * (1 - np.array([1.0, 0.75, 0.65])))
        tear = np.exp(-((e - 0.975) / 0.011) ** 2) * (Y < 0) * (1 - np.abs(ox) ** 4)
        col = col + tear[..., None] * np.array([0.60, 0.63, 0.68]) * 0.45
    skin = np.array([0.62, 0.36, 0.27]) * (0.35 + 0.65 * 0.8)
    img = np.where((hit & lid)[..., None], col, skin)
    return (np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


def sheet_luz(og, nw, out, cols):
    """iris segun la luz: noche / nublado / sol, texturas nuevas + shader v2, con y sin el detalle segun la luz"""
    rows = []
    for c in cols:
        T = {"hgm": tex(nw, "cm_eye1_lens_hgm"), "bsm": tex(nw, "cm_eyes0_def_bsm"), "nrm": tex(nw, "cm_eyes0_v00_def_nrm"),
             "occ": tex(nw, "eye_occlusion_alp"), "iris": tex(nw, "eye_color_sub_" + c)}
        for keep in (False, True):
            ims = []
            for lx, nm in ((0.12, "poca luz (noche, focos lejos)"), (0.5, "nublado"), (1.0, "sol")):
                im = render(T, 0, True, 1, lx, keep)
                im = (np.asarray(im).astype(np.float32) * (0.12 + 0.88 * lx) ** (1 / 2.2)).astype(np.uint8)   # menos luz = todo mas oscuro
                im = Image.fromarray(im)
                ImageDraw.Draw(im).text((8, 6), "%s | %s | %s" % (nm, c, "detalle segun la luz (nuevo)" if keep else "detalle siempre igual"), fill=(255, 255, 255))
                ims += [np.asarray(im), np.full((H, 6, 3), 255, np.uint8)]
            rows.append(np.concatenate(ims[:-1], 1)); rows.append(np.full((6, rows[-1].shape[1], 3), 255, np.uint8))
    Image.fromarray(np.concatenate(rows[:-1], 0)).save(out); print(out)


if __name__ == "__main__":
    og, nw, out = sys.argv[1:4]
    cols = sys.argv[4].split(",") if len(sys.argv) > 4 else ["00_darkbrown", "07_blue"]
    if len(sys.argv) > 5 and sys.argv[5] == "luz": sheet_luz(og, nw, out, cols); sys.exit()
    def texset(folder, fb, iris):
        g = lambda nm: tex(folder, nm) if tex(folder, nm) is not None else tex(fb, nm)
        return {"hgm": g("cm_eye1_lens_hgm"), "bsm": g("cm_eyes0_def_bsm"), "nrm": g("cm_eyes0_v00_def_nrm"),
                "occ": g("eye_occlusion_alp"), "iris": g("eye_color_sub_" + iris)}
    TIT = ["juego (texturas y luz del juego)", "nuevo: texturas + shader v2 (lo que se instala)", "propuesta: + lagrima, blanco con SSS, cornea mojada, sombra de parpado"]
    rows = []
    for c in cols:
        for yaw in (0, 28):
            ims = []
            for m in range(3):
                im = Image.fromarray(render(texset(og if m == 0 else nw, og, c), yaw, m > 0, m))
                ImageDraw.Draw(im).text((8, 6), "%s | %s | %s" % (TIT[m], c, "de frente" if yaw == 0 else "de costado 28 grados"), fill=(255, 255, 255))
                ims += [np.asarray(im), np.full((H, 6, 3), 255, np.uint8)]
            rows.append(np.concatenate(ims[:-1], 1))
            rows.append(np.full((6, rows[-1].shape[1], 3), 255, np.uint8))
    Image.fromarray(np.concatenate(rows[:-1], 0)).save(out)
    print(out)
