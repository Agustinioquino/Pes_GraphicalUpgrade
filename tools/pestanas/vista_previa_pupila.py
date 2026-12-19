# PES21 FX (14/12 68b8mw) pupila reactiva v2 con la textura de iris del juego: mismo remapeo que fccd955f (solo se mueve el agujero,
# el borde de afuera del iris queda fijo). Uso: python vista_previa_pupila.py iris1.png[,iris2.png,...] salida.png
# Medidas del shader: iris que se ve = 0.214 de la textura (donde la mascara de la altura cruza la mitad); pupila de la textura del
# juego = 0.092 de la textura = 0.43 del iris (pupF).
import sys
import numpy as np
from PIL import Image, ImageDraw
IRIS = 0.214; PUPF = 0.092 / IRIS
S = 300
yy, xx = np.mgrid[0:S, 0:S] + 0.5
d = np.stack([(xx - S / 2) / (S / 2), (yy - S / 2) / (S / 2)], -1) * 1.25      # 1 = borde del iris
rn = np.hypot(d[..., 0], d[..., 1]); th = np.arctan2(d[..., 1], d[..., 0])


def frame(tex, pbase, name):
    shp = 1 + 0.025 * np.cos(2 * th) + 0.018 * np.sin(5 * th + 0.7) + 0.012 * np.sin(9 * th + 2.1)
    pb = pbase * shp
    rs = np.where(rn < pb, rn * (PUPF / pb), PUPF + (1 - PUPF) * (rn - pb) / (1 - pb))
    rs = np.where(rn >= 1, rn, rs)
    uv = 0.5 + d * IRIS * (rs / np.maximum(rn, 1e-5))[..., None]
    N = tex.shape[0] - 1
    u = np.clip(uv[..., 0] * N, 0, N).astype(int); v = np.clip(uv[..., 1] * N, 0, N).astype(int)
    c = tex[v, u]
    scl = np.array([0.86, 0.84, 0.82]); m = np.clip((rn - 0.98) / 0.05, 0, 1)[..., None]
    c = c * (1 - m) + scl * m
    li = c @ np.array([0.2126, 0.7152, 0.0722]); dark = 1 - np.clip((li - 0.08) / 0.22, 0, 1)
    c = np.where((rn < 1)[..., None], np.minimum(c * (1 + 0.45 * (0.25 + 0.75 * dark))[..., None], 0.5), c)
    im = Image.fromarray((np.clip(c, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8))
    ImageDraw.Draw(im).text((6, 4), name, fill=(255, 255, 255)); return np.asarray(im)


out = []
for path in sys.argv[1].split(","):
    tex = np.asarray(Image.open(path).convert("RGB").resize((512, 512), Image.LANCZOS)).astype(np.float32) / 255
    rows = [frame(tex, 0.48, "focos de noche: pupila 5.6 mm"), frame(tex, PUPF, "como el juego: 5 mm"), frame(tex, 0.24, "sol pleno: 2.8 mm")]
    sep = np.full((S, 6, 3), 255, np.uint8)
    out.append(np.concatenate([rows[0], sep, rows[1], sep, rows[2]], 1))
Image.fromarray(np.concatenate(out, 0)).save(sys.argv[2])
