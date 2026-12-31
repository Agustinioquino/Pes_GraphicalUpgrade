"""borrar_ceja.py <datos>: saca la ceja PINTADA de cara2_color.png (render de Messi, prueba 3, 25/12).

En la prueba 3 las cejas seguian como "una banda borrosa y gruesa" con el entrecejo poblado, aunque las hebras ya eran menos y mas finas: lo que se veia era la ceja pintada en la
textura del juego, que mapas_nuevos.py solo aclaraba al 72 %. Aca se reemplaza del todo por la piel de al lado (color de afuera de la caja, con el grano fino propio del lugar).
Guarda el original una sola vez en cara2_color_con_ceja.png y siempre parte de ese: se puede correr varias veces.
"""
import os
import shutil
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

D = sys.argv[1]
dst, ori = os.path.join(D, "cara2_color.png"), os.path.join(D, "cara2_color_con_ceja.png")
if not os.path.exists(ori):
    shutil.copyfile(dst, ori)
im = Image.open(ori)
col = np.asarray(im.convert("RGB")).astype(np.float32) / 255
b = lambda a, s: nd.gaussian_filter(a, s if a.ndim == 2 else (s, s, 0))  # noqa: E731
li = np.where(col <= 0.04045, col / 12.92, ((col + 0.055) / 1.055) ** 2.4)
n = col.shape[0]
yy, xx = np.mgrid[0:n, 0:n] / n
k = n / 2048
caja = (np.abs(yy - 0.308) < 0.046) & (np.abs(np.abs(xx - 0.5) - 0.105) < 0.090)
w0 = 1.0 - b(caja.astype(np.float32), 6 * k)
piel = np.stack([b(li[..., c] * w0, 46 * k) for c in range(3)], -1) / np.maximum(b(w0, 46 * k), 1e-3)[..., None]      # la piel de alrededor, llevada hacia adentro
lum = lambda a: a @ np.array([0.2126, 0.7152, 0.0722], np.float32)  # noqa: E731
rel = b(lum(li), 2.5 * k) / np.maximum(lum(piel), 1e-4)
ce = b(((rel < 0.94) & caja).astype(np.float32), 2 * k)
ce = np.clip(b((ce > 0.25).astype(np.float32), 5 * k) * 1.8, 0, 1) * b(caja.astype(np.float32), 4 * k)
grano = np.clip(li / np.maximum(b(li, 7 * k), 1e-4), 0.85, 1.18)                                                    # poros y puntitos del lugar
q = ce[..., None]
li = li * (1 - q) + piel * grano * q
sal = np.where(li <= 0.0031308, li * 12.92, 1.055 * np.maximum(li, 0) ** (1 / 2.4) - 0.055)
out = Image.fromarray((np.clip(sal, 0, 1) * 255 + 0.5).astype(np.uint8))
if im.mode == "RGBA":
    out.putalpha(im.getchannel("A"))
out.save(dst)
print("ceja pintada borrada en", dst, "- pixeles tocados:", int((ce > 0.5).sum()))
