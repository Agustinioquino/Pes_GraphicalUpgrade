# (21/12 q6o44g) UV DE LAS HEBRAS SOBRE TEXELES OPACOS. Las hebras (cabeza y relleno: barba, nuca, cejas, pestanas, pelusa) tenian la UV de
# las TARJETAS calcadas de la v13 (mitad derecha de hair_parts: pelos dibujados sobre fondo transparente). Medido: 36 % de los vertices de la
# cabeza y ~60 % de los del relleno caian en alfa < 0.35. El juego (02f1 / c75f) y la vista previa descartan el pixel por el alfa de la
# textura: grupos de hebras desaparecian juntos y quedaban TEJAS con borde recto (atras, en la nuca) y barba / cejas ralas.
# Ahora cada hebra lee UN texel del interior opaco del casquete (mitad izquierda, alfa 1 aun en los mips chicos) con el color mas parecido al
# que tenia (promedio de los pelos opacos de la tarjeta alrededor de su UV vieja): mismo color, sin alfa. UV constante en toda la hebra (la
# punta mas clara la pone el shader).
# uso: uvfix.py entrada.npz salida.npz
import sys, numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, uniform_filter
from scipy.spatial import cKDTree
H = np.array(Image.open('/tmp/mr/orig/hair_parts_bsm_alp.png')).astype(np.float32) / 255; h, w = H.shape[:2]
a = H[..., 3]; rgb = H[..., :3]
# color de referencia de cada texel = promedio de lo opaco en una ventana de 9 texeles (el color del pelo dibujado, no el del fondo)
wsum = uniform_filter(a, 9) + 1e-4; ref = np.stack([uniform_filter(rgb[..., i] * a, 9) / wsum for i in range(3)], -1)
# texeles seguros: casquete (u < 0.49), alfa >= 0.99, a 16 texeles del borde (sobreviven a 4 mips)
safe = (a >= 0.99); safe[:, int(0.49 * w):] = False; safe = binary_erosion(safe, iterations=16)
sv, su = np.nonzero(safe); pool = rgb[sv, su]
# el casquete tiene pelos pintados: se usa el color medio local (3x3) para que un texel no caiga justo en una raya clara u oscura
pool = np.stack([uniform_filter(rgb[..., i], 3)[sv, su] for i in range(3)], -1)
KT = cKDTree(pool)
A = dict(np.load(sys.argv[1])); UV = A['UV'].astype(np.float64); sid = A['sid']
st = np.flatnonzero(np.r_[True, np.diff(sid) != 0]); en = np.r_[st[1:], len(sid)]; ns = len(st)
u = np.clip((UV[:, 0] % 1) * w, 0, w - 1).astype(int); v = np.clip((UV[:, 1] % 1) * h, 0, h - 1).astype(int)
cref = ref[v, u]; aold = a[v, u]
# color pedido por hebra: promedio de sus vertices pesado por el alfa de la ventana (lo que se veia de la tarjeta)
wv = uniform_filter(a, 9)[v, u] + 1e-3
tgt = np.stack([np.add.reduceat(cref[:, i] * wv, st) / np.add.reduceat(wv, st) for i in range(3)], -1)
rng = np.random.default_rng(2121); _, ii = KT.query(tgt, k=8, workers=-1); pick = ii[np.arange(ns), rng.integers(0, 8, ns)]
newuv = np.stack([(su[pick] + 0.5) / w, (sv[pick] + 0.5) / h], -1)
UVn = np.repeat(newuv, en - st, axis=0).astype(A['UV'].dtype)
d = np.abs(pool[pick] - tgt).mean(1)
print('%s: %d hebras; alfa < 0.35 antes %.1f %% de los vertices, ahora 0; diferencia de color media %.3f (p95 %.3f)' % (sys.argv[1], ns, 100 * (aold < 0.35).mean(), d.mean(), np.percentile(d, 95)))
A['UV'] = UVn
np.savez(sys.argv[2], **A)
