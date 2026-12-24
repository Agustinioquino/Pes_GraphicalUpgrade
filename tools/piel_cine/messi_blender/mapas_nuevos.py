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
col = col * (1 - hu[..., None] * np.array([0.10, 0.16, 0.17], np.float32))
pelo = np.clip((b(srm[..., 1], 9) - 0.90) / 0.06, 0, 1)
ro = srm[..., 1]
ro = 0.44 + (b(ro, 1) - np.median(ro[pelo < 0.05])) * 0.5
ro = ro * (1 - pelo) + 0.48 * pelo
g = lambda n, a: Image.fromarray((a.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(S, n), compress_level=6)  # noqa: E731
g("cara2_color.png", col)
g("cara2_normal.png", np.dstack([nx, z]) * 0.5 + 0.5)
g("cara2_rugosidad.png", ro.clip(0.28, 0.62))
print("LISTO; brillo de la piel p5 p50 p95", np.percentile(ro, [5, 50, 95]).round(3), "color medio", col.reshape(-1, 3).mean(0).round(3))
