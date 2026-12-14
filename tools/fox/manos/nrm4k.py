# Normal de la mano a 4096 (07/12, Agustin: "textura de baja calidad para las manos"): el normal vivo (2048) llevado a 4096 + el
# detalle del escaneo de Artec que a 2048 se perdia (horneado a 4096 menos el mismo horneado a 2048, en pendientes), con el mismo
# peso que usa compose.py (wv: lejos de las unas y de la muneca). Solo los texeles de la mano; el resto = el vivo agrandado.
# uso: nrm4k.py <nrm vivo 2k.npy> <bake_l 2k> <bake_r 2k> <bake_l 4k> <bake_r 4k> <wv 2k.npy> <salida 4k.npy> [K]
import sys, numpy as np
from scipy.ndimage import zoom, gaussian_filter
LIVE, BL2, BR2, BL4, BR4, WV, OUT = sys.argv[1:8]; K = float(sys.argv[8]) if len(sys.argv) > 8 else 1.0
a = np.load(LIVE).astype(np.float64) / 255
x = a[..., 0] * 2 - 1; y = a[..., 1] * 2 - 1; z = np.sqrt(np.clip(1 - x * x - y * y, 0.04, 1)); sx = x / z; sy = y / z
def up(t): return zoom(t, 2, order=3, mode='nearest')
sx4 = up(sx); sy4 = up(sy)
def slopes(p, S):
    B = np.load(p); ys = B['ys'].astype(int); xs = B['xs'].astype(int); n = B['n'].astype(np.float64); v = B['valid']
    X = np.zeros((S, S)); Y = np.zeros((S, S)); M = np.zeros((S, S))
    X[ys[v], xs[v]] = n[v, 0] / np.maximum(n[v, 2], 0.2); Y[ys[v], xs[v]] = n[v, 1] / np.maximum(n[v, 2], 0.2); M[ys[v], xs[v]] = 1
    return X, Y, M
dX = np.zeros((4096, 4096)); dY = np.zeros((4096, 4096)); M4 = np.zeros((4096, 4096))
for b2, b4 in ((BL2, BL4), (BR2, BR4)):
    X2, Y2, M2 = slopes(b2, 2048); X4, Y4, m4 = slopes(b4, 4096)
    # el 2k agrandado se normaliza por cobertura para no oscurecer los bordes de las islas
    c2 = up(M2); X2u = up(X2 * M2) / np.maximum(c2, 1e-3); Y2u = up(Y2 * M2) / np.maximum(c2, 1e-3)
    ok = (m4 > 0) & (c2 > 0.5)
    dX[ok] += (X4 - X2u)[ok]; dY[ok] += (Y4 - Y2u)[ok]; M4[ok] = 1
wv = np.clip(up(np.load(WV).astype(np.float64)), 0, 1)
sx4 += K * wv * dX; sy4 += K * wv * dY
n = np.stack([sx4, sy4, np.ones_like(sx4)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
o = np.zeros((4096, 4096, 4), np.uint8); o[..., 0] = np.clip(np.round((n[..., 0] * .5 + .5) * 255), 0, 255); o[..., 1] = np.clip(np.round((n[..., 1] * .5 + .5) * 255), 0, 255)
o[..., 2] = np.clip(np.round((n[..., 2] * .5 + .5) * 255), 0, 255); o[..., 3] = 255
np.save(OUT, o); print('texeles con detalle nuevo', int(M4.sum()), '| |d| p50 %.3f p99 %.3f' % tuple(np.percentile(np.hypot(dX, dY)[M4 > 0], [50, 99])))
