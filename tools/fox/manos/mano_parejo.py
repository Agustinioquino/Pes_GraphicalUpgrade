"""(08/12 azl302) Agustin 08:40: "la textura base en los cortes, textura en reposo y textura en poses". En el visor, con los dedos
estirados quedan bandas rojizo-violaceas en los nudillos de las falanges y manchas verdosas en la cara de adentro de los dedos:
son variaciones de color de escala media (3-8 mm) del color horneado. Aca se baja esa escala media (x KM) dentro de la mano y se
deja intacto el detalle fino (< 2 mm: pliegues, poros) y el tono general (> 8 mm). Filtros normalizados por isla (no mezclan con el
vacio ni con otras islas). uso: mano_parejo.py <dir bsm> <dst> [KM=0.3]"""
import sys, os, numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
src, dst = sys.argv[1:3]; KM = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3; os.makedirs(dst, exist_ok=True); S = 2048
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); ow = Z['owner']; hm = np.zeros((S, S), bool); m = ow != 3; hm[Z['ys'][m].astype(int) // 2, Z['xs'][m].astype(int) // 2] = True
P = np.zeros((S, S, 3)); P[Z['ys'][m].astype(int) // 2, Z['xs'][m].astype(int) // 2] = Z['P'][m]
W = np.array([0.5958, 1.0782, 0.0630]); A = np.array([0.6661, -0.7404, 0.0902]); s = (np.stack([np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1) - W) @ A
f = np.clip((s - 0.005) / 0.02, 0, 1) * hm; f = f * f * (3 - 2 * f)      # entra desde la muneca (la union queda como esta)
hf = hm.astype(float)
def nf(a, sg): return gaussian_filter(a * hf, sg) / np.maximum(gaussian_filter(hf, sg), 1e-4)
for t in range(1, 7):
    a = np.load(src + '/arm_%d_bsm_2k.npy' % t).astype(np.float64); out = a.copy()
    for c in range(3):
        x = a[..., c]; l6 = nf(x, 6.0); l23 = nf(x, 23.0)
        y = l23 + KM * (l6 - l23) + (x - l6)
        out[..., c] = np.where(hm, x + (y - x) * f, x)
    np.save(dst + '/arm_%d_bsm_2k.npy' % t, np.clip(np.round(out), 0, 255).astype(np.uint8))
    d = np.abs(out - a)[hm].mean(); print('tono', t, 'cambio medio %.2f / 255' % d)
