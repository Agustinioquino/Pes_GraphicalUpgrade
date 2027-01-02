# RENDER META DE MESSI (24/12 tc7k1c): pasa los mapas rehechos de la cara (hilo del pelo, paquete 20261224_messi_mapas) al formato de escena.py
# python3 mapas_nuevos.py <carpeta con face_bsm_alp_ver.png, face_nrm_ver.png, face_srm_ver.png> <salida>
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

E, S = sys.argv[1:3]
ab = lambda n: np.asarray(Image.open(os.path.join(E, "face_%s_ver.png" % n)).convert("RGB")).astype(np.float32) / 255  # noqa: E731
b = lambda a, s: nd.gaussian_filter(a, s if a.ndim == 2 else (s, s, 0))  # noqa: E731
col, nr, srm = ab("bsm_alp"), ab("nrm"), ab("srm")
nx = nr[..., :2] * 2 - 1
z = np.sqrt(np.clip(1 - (nx**2).sum(-1), 0.05, 1))
# hueco fino (poros y lineas): donde la superficie se junta. El poro es un poco mas oscuro y mas rojo que la piel de al lado
fino = nx - b(nx, 5)
hu = b(np.gradient(fino[..., 0], axis=1) - np.gradient(fino[..., 1], axis=0), 0.7)
if np.corrcoef(hu.ravel()[::7], b(nr[..., 2], 0.7).ravel()[::7])[0, 1] < 0:      # el canal azul guarda el hueco del poro: fija el signo
    hu = -hu
hu = np.clip(hu / np.percentile(np.abs(hu), 98), 0, 1)
col = col * (1 - hu[..., None] * np.array([0.06, 0.09, 0.10], np.float32))
# color de piel clara al aire libre: el mapa del juego tiene el rojo 2.3 veces el verde y con el SSS llegaba a 3 o 4 en las mejillas (medido en la version 2)
li = np.where(col <= 0.04045, col / 12.92, ((np.maximum(col, 0) + 0.055) / 1.055) ** 2.4)
n = col.shape[0]
yy, xx = np.mgrid[0:n, 0:n] / n
osc = li @ np.array([0.2126, 0.7152, 0.0722], np.float32)
# ceja pintada: hacia el color de la piel de al lado; el pelo ya esta en 3D y la pintura la hacia parecer de marcador
caja = ((np.abs(yy - 0.308) < 0.040) & (np.abs(np.abs(xx - 0.5) - 0.105) < 0.080)).astype(np.float32)
suave_ = b(osc, 2)
ce = b((suave_ < 0.122).astype(np.float32) * caja * (yy < 0.338), 3)
w0 = np.clip(1 - 2.5 * b((ce > 0.05).astype(np.float32), 4), 0, 1)
pi = np.stack([b(li[..., k] * w0, 34) for k in range(3)], -1) / np.maximum(b(w0, 34), 1e-3)[..., None]
fi = li / np.maximum(b(li, 14), 1e-4)
q = np.clip(ce * 1.3, 0, 1)[..., None] * 0.72
li = li * (1 - q) + pi * fi * q
# piel debajo de la barba: mas clara, entre pelo y pelo se tiene que ver piel
piel_ = np.median(li[(np.abs(yy - 0.42) < 0.02) & (np.abs(np.abs(xx - 0.5) - 0.13) < 0.03)], axis=0)
lum = b(osc, 25)
ba = np.clip((0.175 - lum) / 0.05, 0, 1) * np.clip((yy - 0.47) / 0.05, 0, 1) * np.clip((0.86 - yy) / 0.06, 0, 1) * np.clip((0.36 - np.abs(xx - 0.5)) / 0.04, 0, 1)
caj = b(((np.abs(yy - 0.622) < 0.056) & (np.abs(xx - 0.5) < 0.096)).astype(np.float32), 8)
labio = np.clip((b(li[..., 2] / np.maximum(li[..., 1], 1e-4), 3) - 0.92) / 0.25, 0, 1) * caj      # el labio es lo unico con mas azul que verde
labio = np.clip(b(labio, 3) * 1.4, 0, 1)
ba = b(ba * (1 - labio), 6)[..., None] * 0.40
li = li * (1 - ba) + piel_ * (li / np.maximum(b(li, 25), 1e-4)) * ba
# fosas nasales: el negro estaba pintado en la textura. Ahi va piel rosada: la oscuridad la tiene que dar la forma del hueco
fo = b(((b(osc, 1.5) < 0.045) & (np.abs(yy - 0.512) < 0.030) & (np.abs(xx - 0.5) < 0.085)).astype(np.float32), 3)
al = b(((np.abs(yy - 0.512) < 0.030) & (np.abs(xx - 0.5) < 0.075)).astype(np.float32), 10)
fo = np.clip(fo * 1.6 + 0.35 * al * np.clip((0.15 - b(osc, 4)) / 0.08, 0, 1), 0, 1)[..., None]
li = li * (1 - fo) + np.array([0.21, 0.075, 0.055], np.float32) * fo
# rubor: la mitad, y despues la ganancia a piel clara
rg = np.log(np.maximum(b(li[..., 0], 30), 1e-4) / np.maximum(b(li[..., 1], 30), 1e-4))
med = np.median(rg[(yy > 0.2) & (yy < 0.55) & (np.abs(xx - 0.5) < 0.2)])
baja = np.exp(-0.45 * np.clip(rg - med, 0, 1)) * (1 - labio) + labio
li[..., 0] *= baja
li *= np.array([1.30, 1.46, 1.44], np.float32) * (1 - labio[..., None]) + np.array([1.28, 1.02, 1.12], np.float32) * labio[..., None]
col = np.where(li <= 0.0031308, li * 12.92, 1.055 * np.maximum(li, 1e-9) ** (1 / 2.4) - 0.055)
pelo = np.clip((b(srm[..., 1], 9) - 0.90) / 0.06, 0, 1)
ro = srm[..., 1]
ro = 0.44 + (b(ro, 1) - np.median(ro[pelo < 0.05])) * 0.5
ro = ro * (1 - pelo) + 0.48 * pelo
g = lambda n, a: Image.fromarray((a.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(S, n), compress_level=6)  # noqa: E731
g("cara2_color.png", col)
g("cara2_normal.png", np.dstack([nx, z]) * 0.5 + 0.5)
g("cara2_rugosidad.png", ro.clip(0.28, 0.62))
print("LISTO; brillo de la piel p5 p50 p95", np.percentile(ro, [5, 50, 95]).round(3), "color medio", col.reshape(-1, 3).mean(0).round(3))
