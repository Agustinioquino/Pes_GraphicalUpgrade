# (06/12 23:5x, Agustin "y la textura") misma franja de la muneca que wrist_nrm_fix.py (MODE 2) en las texturas de color (y otras):
# color = forma suave (gauss SIG texeles, sin lineas finas) + detalle fino copiado de la piel de al lado (mismo corrimiento que el normal).
# uso: wrist_color_fix.py <franja.npz> <entrada.npy> <salida.npy> [SIG 6]
import sys, numpy as np
from scipy import ndimage
F = np.load(sys.argv[1]); img = np.load(sys.argv[2]).astype(np.float32); SIG = float(sys.argv[4]) if len(sys.argv) > 4 else 6.0
ys, xs, sy, sx, k, good = F['ys'], F['xs'], F['sy'], F['sx'], F['k'][:, None], F['good']
o = img.copy(); C = 3
lo = np.dstack([ndimage.gaussian_filter(img[..., c], SIG) for c in range(C)])
hp = img[..., :C] - np.dstack([ndimage.gaussian_filter(img[..., c], 3) for c in range(C)])
src = np.stack([ndimage.map_coordinates(hp[..., c], [sy, sx], order=1, mode='nearest') for c in range(C)], 1) * good[:, None]
o[ys, xs, :C] = img[ys, xs, :C] * k + (lo[ys, xs] + src) * (1 - k)
np.save(sys.argv[3], np.clip(np.round(o), 0, 255).astype(np.uint8))
print(sys.argv[2].split('/')[-1], 'cambio medio en la franja %.2f / 255, max %.1f' % (np.abs(o[ys, xs, :C] - img[ys, xs, :C]).mean(), np.abs(o[ys, xs, :C] - img[ys, xs, :C]).max()))
