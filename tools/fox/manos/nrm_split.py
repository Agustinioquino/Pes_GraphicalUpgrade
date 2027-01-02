# Normal nuevo del brazo y la mano (06/12 azl302; Agustin 13:48 "reemplazar el normal map por uno mejor, inspirarte en Unreal"):
# como en UE5 / MetaHuman el normal del atlas queda con la forma (musculos, venas, tendones, pliegues) y el detalle fino lo pone el
# microdetalle en mosaico (pes_limb_micro), de tamano real y que de lejos pasa a rugosidad. El de TorsoBody trae una "piel de
# naranja" de 1-3 mm pintada en el atlas (en el brazo, 0.45 mm por texel a 2048) que de cerca se ve como cuero y de lejos titila:
# se separa por frecuencia (gauss de 3 texeles, sin mezclar islas) y lo fino se deja en 50 % en el brazo, 70 % en el dorso de la
# mano y los dedos (0.2 mm por texel: arrugas de los nudillos) y 85 % en la palma (pliegues). Lo de mas de ~4 mm queda igual.
# uso: python3 nrm_split.py <arm_nrm_2k.npy entrada> <salida.npy>
import sys, numpy as np
from scipy.ndimage import gaussian_filter
W = '/home/user/w/tex/'; S = 4096
Z = np.load(W + 'bake4k.npz'); K = np.load(W + 'det_cache.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64)
ANY = np.zeros((S, S), np.float32); ANY[ys, xs] = 1
KEEP = np.full((S, S), 0.50, np.float32)
for o in (1, 2):
    sel = K['sel%d' % o]; pal = K['pal%d' % o]
    v = np.clip((pal - 0.30) / 0.40, 0, 1); v = v * v * (3 - 2 * v)
    KEEP[ys[sel], xs[sel]] = 0.70 + 0.15 * v
    KEEP[ys[sel][K['nin%d' % o] < 0], xs[sel][K['nin%d' % o] < 0]] = 1.0
def down2(a): return 0.25 * (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2])
m = down2(ANY); keep = down2(KEEP * ANY) / np.maximum(m, 1e-6); keep[m <= 0] = 1.0
keep = gaussian_filter(keep, 2.0)   # sin escalones entre zonas
a = np.load(sys.argv[1]); x = a[..., 0].astype(np.float64) / 255 * 2 - 1; y = a[..., 1].astype(np.float64) / 255 * 2 - 1
z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1)); sx = x / np.maximum(z, 0.2); sy = y / np.maximum(z, 0.2)   # pendientes
w = (m > 0.5).astype(np.float64); den = np.maximum(gaussian_filter(w, 3.0), 1e-6)
bx = gaussian_filter(sx * w, 3.0) / den; by = gaussian_filter(sy * w, 3.0) / den
nx = bx + keep * (sx - bx); ny = by + keep * (sy - by)
n = np.stack([nx, ny, np.ones_like(nx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
out = a.copy()
ok = m > 0
out[..., 0][ok] = np.round((n[..., 0][ok] * 0.5 + 0.5) * 255).astype(np.uint8)
out[..., 1][ok] = np.round((n[..., 1][ok] * 0.5 + 0.5) * 255).astype(np.uint8)
np.save(sys.argv[2], out)
hp0 = np.sqrt((sx - bx) ** 2 + (sy - by) ** 2)[ok].mean(); hp1 = (np.sqrt((sx - bx) ** 2 + (sy - by) ** 2) * keep)[ok].mean()
print('detalle fino medio (pendiente): antes %.3f, despues %.3f; forma (gauss) %.3f' % (hp0, hp1, np.sqrt(bx ** 2 + by ** 2)[ok].mean()))
