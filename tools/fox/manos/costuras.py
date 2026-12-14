# Mide las costuras de la mano: vertices con la misma posicion y distinto UV (bordes de las islas del atlas de Konami).
# Por cada par: normal del vertice, normal de sombreado (mapa de normales llevado al mundo con T, B = cross(N, T) * w), color, oclusion.
# uso: python3 costuras.py <hand.fmdl> <nrm.npy> <color.npy> <ao2k.npy> [d_uv=0]   (d_uv: texeles hacia adentro de la isla)
import sys; sys.path.insert(0, '/home/user/w/scripts')
import numpy as np
from handframe import frame
H = frame(sys.argv[1]); m = H['m']
P = m['pos'].astype(float); N = m['nrm'][:, :3].astype(float); T4 = m['tan'].astype(float); UV = m['uv'][:, :2].astype(float)
N /= np.linalg.norm(N, axis=1, keepdims=True); T = T4[:, :3] / np.maximum(np.linalg.norm(T4[:, :3], axis=1, keepdims=True), 1e-9)
Bt = np.cross(N, T) * T4[:, 3:4]
def samp(img, uv):
    S = img.shape[0]; x = uv[:, 0] * S - 0.5; y = uv[:, 1] * S - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    g = lambda yy, xx: img[np.clip(yy, 0, S - 1), np.clip(xx, 0, S - 1)].astype(float).reshape(len(uv), -1)
    return (g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy
q = np.round(P / 1e-5).astype(np.int64); _, inv, cnt = np.unique(q, axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
order = np.argsort(inv, kind='stable'); pairs = []
start = np.concatenate([[0], np.cumsum(cnt)])
for k in np.nonzero(cnt > 1)[0]:
    ids = order[start[k]:start[k + 1]]
    for a in ids[1:]:
        if np.abs(UV[a] - UV[ids[0]]).max() > 1e-4: pairs.append((ids[0], a))
pairs = np.array(pairs); a, b = pairs[:, 0], pairs[:, 1]
print('%s: %d v, pares de costura %d' % (sys.argv[1].split('/')[-2:], len(P), len(pairs)))
ang = lambda u, v: np.degrees(np.arccos(np.clip((u * v).sum(1), -1, 1)))
print('  normal del vertice: dif media %.3f, max %.3f grados' % (ang(N[a], N[b]).mean(), ang(N[a], N[b]).max()))
nm = np.load(sys.argv[2]); col = np.load(sys.argv[3]); ao = np.load(sys.argv[4])
def shade(i):
    s = samp(nm, UV[i])[:, :2] / 255 * 2 - 1; z = np.sqrt(np.clip(1 - (s * s).sum(1), 0, 1))
    w = s[:, :1] * T[i] + s[:, 1:2] * Bt[i] + z[:, None] * N[i]; return w / np.linalg.norm(w, axis=1, keepdims=True)
d = ang(shade(a), shade(b)); print('  normal de sombreado en la costura: dif media %.2f, p90 %.2f, max %.2f grados' % (d.mean(), np.percentile(d, 90), d.max()))
dn = ang(shade(a), N[a]); print('  desvio del normal de sombreado respecto del vertice en la costura: media %.2f, p90 %.2f grados' % (dn.mean(), np.percentile(dn, 90)))
dc = np.abs(samp(col, UV[a])[:, :3] - samp(col, UV[b])[:, :3]).max(1); print('  color: dif media %.1f, p90 %.1f, max %.1f (de 255)' % (dc.mean(), np.percentile(dc, 90), dc.max()))
da = np.abs(samp(ao, UV[a]) - samp(ao, UV[b]))[:, 0]; print('  oclusion: dif media %.1f, p90 %.1f, max %.1f (de 255)' % (da.mean(), np.percentile(da, 90), da.max()))
np.save('/tmp/costura_pairs.npy', np.c_[a, b, d, dc, da])
