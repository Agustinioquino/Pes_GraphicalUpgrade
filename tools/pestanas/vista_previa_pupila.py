# PES21 FX (14/12 68b8mw) pupila reactiva v2 con la textura de iris del juego: mismo remapeo que fccd955f (solo se mueve el agujero,
# el borde de afuera del iris queda fijo). Uso: python vista_previa_pupila.py eye_color_sub.dds salida.png
import sys, math
import numpy as np
from PIL import Image, ImageDraw
tex = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32) / 255
S = 300
yy, xx = np.mgrid[0:S, 0:S] + 0.5
d = np.stack([(xx - S / 2) / (S / 2), (yy - S / 2) / (S / 2)], -1) * 1.25      # 1 = borde del iris
rn = np.hypot(d[..., 0], d[..., 1]); th = np.arctan2(d[..., 1], d[..., 0])
def frame(pbase, name):
    shp = 1 + 0.025 * np.cos(2 * th) + 0.018 * np.sin(5 * th + 0.7) + 0.012 * np.sin(9 * th + 2.1)
    pb = pbase * shp
    rs = np.where(rn < pb, rn * (0.36 / pb), 0.36 + (1 - 0.36) * (rn - pb) / (1 - pb))
    rs = np.where(rn >= 1, rn, rs)
    uv = 0.5 + d * 0.245 * (rs / np.maximum(rn, 1e-5))[..., None]
    N = tex.shape[0] - 1
    u = np.clip(uv[..., 0] * N, 0, N).astype(int); v = np.clip(uv[..., 1] * N, 0, N).astype(int)
    c = tex[v, u]
    scl = np.array([0.86, 0.84, 0.82]); m = np.clip((rn - 0.98) / 0.05, 0, 1)[..., None]
    c = c * (1 - m) + scl * m
    li = c @ np.array([0.2126, 0.7152, 0.0722]); dark = 1 - np.clip((li - 0.08) / 0.22, 0, 1)
    c = np.where((rn < 1)[..., None], np.minimum(c * (1 + 0.45 * (0.25 + 0.75 * dark))[..., None], 0.5), c)
    im = Image.fromarray((np.clip(c, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8))
    ImageDraw.Draw(im).text((6, 4), name, fill=(255, 255, 255)); return np.asarray(im)
rows = [frame(0.48, "focos de noche: pupila 5.6 mm"), frame(0.36, "como el juego / nublado: 4.2 mm"), frame(0.24, "sol pleno: 2.8 mm")]
sep = np.full((S, 6, 3), 255, np.uint8)
Image.fromarray(np.concatenate([rows[0], sep, rows[1], sep, rows[2]], 1)).save(sys.argv[2])
