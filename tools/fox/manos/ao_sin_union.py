"""(08/12 azl302) Agustin: "la linea de la union en la oclusion no deberia estar". La oclusion horneada dejaba una banda (0.83-0.90)
en el borde de la mano contra el brazo (s -14..+2 mm sobre el eje de la muneca). En la muneca no hay nada que tape la luz: la
oclusion vale 1 hasta s = 0 y entra de a poco hasta s = +22 mm. uso: ao_sin_union.py <ao2k.npy> <salida.npy>"""
import sys, numpy as np
from scipy.ndimage import distance_transform_edt
src, dst = sys.argv[1:3]
a = np.load(src).astype(np.float64)
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); ys = Z['ys'].astype(int) // 2; xs = Z['xs'].astype(int) // 2; P = Z['P'].astype(float)
W = np.array([0.5958, 1.0782, 0.0630]); A = np.array([0.6661, -0.7404, 0.0902])
Q = P.copy(); Q[:, 0] = np.abs(Q[:, 0]); s = (Q - W) @ A
S = np.full((2048, 2048), np.nan); S[ys, xs] = s
idx = distance_transform_edt(np.isnan(S), return_distances=False, return_indices=True); S = S[idx[0], idx[1]]
t = np.clip((S - 0.0) / 0.022, 0, 1); k = t * t * (3 - 2 * t)
k = np.where(S < -0.06, 1.0, k)          # codo / hombro (lejos de la muneca): sin cambio
out = 1 - (1 - a) * k
np.save(dst, out.astype(np.float32))
v = out[ys, xs]
for lo in np.arange(-0.022, 0.03, 0.008):
    m = (s >= lo) & (s < lo + 0.008); print('%+.3f p1 %.3f p10 %.3f' % (lo, np.percentile(v[m], 1), np.percentile(v[m], 10)))
