# (31/12 vcc50i) vista previa de la camiseta transpirada: zonas de antes (PesSwShirt) contra las nuevas (pes_tela_mojada.hlsli), sobre shirt_out del juego.
# Necesita lo mismo que cuello_vista.py en la carpeta de arriba. Uso: python mojada_vista.py salida.png
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
import cuello_vista as cv
def gota(uv, c, r): d = (uv - np.array(c)) / np.array(r); return 1 - (d * d).sum(-1)
def viejo(uv, sw):
    s = np.clip((sw - 0.22) / 0.78, 0, 1); g = 0.45 + 0.9 * s; m = np.zeros(uv.shape[:2])
    for k, c, r in ((1, (0.75, 0.30), (0.075, 0.21)), (0.85, (0.25, 0.24), (0.065, 0.13)), (0.95, (0.08, 0.16), (0.05, 0.065)), (0.95, (0.42, 0.16), (0.05, 0.065))):
        m = np.maximum(m, k * (1 - np.linalg.norm((uv - np.array(c)) / (np.array(r) * g), axis=-1)))
    return np.clip(m / 0.30, 0, 1) * np.clip(s * 2.5, 0, 1) * 0.7, 0.36
def nuevo(uv, sw):
    s = np.clip((sw - 0.10) / 0.90, 0, 1); g = 0.55 + 1.35 * s; m = np.full(uv.shape[:2], -1.0)
    for k, c, r in ((1, (0.500, 0.335), (0.050, 0.105)), (0.9, (0.500, 0.165), (0.075, 0.055)), (0.9, (0.505, 0.665), (0.055, 0.075)), (0.6, (0.505, 0.760), (0.070, 0.050)),
                    (0.95, (0.350, 0.615), (0.035, 0.050)), (0.95, (0.660, 0.615), (0.035, 0.050)), (0.95, (0.362, 0.335), (0.035, 0.050)), (0.95, (0.640, 0.335), (0.035, 0.050)),
                    (0.8, (0.495, 0.432), (0.060, 0.025)), (0.8, (0.510, 0.598), (0.050, 0.022))):
        m = np.maximum(m, k * gota(uv, c, np.array(r) * g))
    t = np.clip(m / 0.60, 0, 1); w = t * t * (3 - 2 * t) * np.clip(s * 3, 0, 1)
    return np.maximum(w, 0.85 * np.clip((s - 0.8) * 5, 0, 1)) * 0.7, 0.26
def shade(pid, o, fn, sw):
    u1 = o['u1']; alb = cv.bil(cv.bsm, u1)[..., :3] / 255.0; w, osc = fn(u1, sw)
    l = cv.lum(alb)[..., None]; alb = np.clip(l + (alb - l) * (1 + 0.18 * w[..., None]), 0, 1) * (1 - osc * w[..., None])
    Ls = np.array([-0.35, 0.60, 0.72]); Ls /= np.linalg.norm(Ls); n = o['n']
    dif = np.clip(n @ Ls, 0, 1); amb = 0.36 + 0.10 * n[..., 1]
    Hh = Ls + np.array([0, 0, 1.0]); Hh /= np.linalg.norm(Hh)
    spec = (0.02 + 0.10 * w * (fn is nuevo)) * np.clip(n @ Hh, 0, 1) ** (18 + 40 * w) * dif
    col = np.clip(alb ** 2.2 * (dif * 1.1 + amb)[..., None] + spec[..., None], 0, 1) ** (1 / 2.2); col[pid == 0] = np.array([0.16, 0.17, 0.19])
    return (col * 255 + 0.5).astype(np.uint8)
if __name__ == '__main__':
    c = cv.g['sP'].mean(0); x0, x1 = 420, 1080; w = x1 - x0
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 24)
    S = Image.new('RGB', (w * 4 + 30, cv.H_ + 56), (18, 18, 20)); d = ImageDraw.Draw(S)
    vistas = (('frente', 0.0), ('espalda', np.pi))
    for j, (fn, tit) in enumerate(((viejo, 'ANTES'), (nuevo, 'DESPUÉS'))):
        for i, (nm, yaw) in enumerate(vistas):
            pid, o = cv.raster(cv.rot(yaw, np.radians(4)), c, 1500.0); pid = np.where(pid == 2, 1, pid)
            im = shade(pid, o, fn, 0.65); x = (j * 2 + i) * (w + 10)
            S.paste(Image.fromarray(im[:, x0:x1]), (x, 56)); d.text((x + 12, 14), '%s, %s (sudor 65 %%)' % (tit, nm), font=F, fill=(255, 255, 255))
    S.save(sys.argv[1]); print('ok', S.size)
