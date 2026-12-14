"""(08/12 azl302) Agustin: "me gustaria que te inspires en el original y que no te inventes cosas raras, el brillo sirve para dar
detalle" + "este tipo de brillo no" (el rayado en rombos del microdetalle y las manchas de ruido).
El arm_srm ORIGINAL de Konami: R (brillo) = nivel 226 menos la cavidad del relieve fino: se ajusta con correlacion 0.80 a
  R = 226 + 143.6 d(nx)/dx - 190.0 d(ny)/dy   (nx, ny del arm_nrm de Konami, en texeles de 2048)
y G (rugosidad) = 178 parejo con manchas mas lisas en codo, nudillos y unas. Aca se aplica ESA misma receta a NUESTRO normal
(brazo y manos nuevos): el brillo sigue los poros, lineas y pliegues que el relieve ya tiene, sin dibujar nada. G = el de Konami
(mismo UV); unas lisas (mascara B de pes_limb_micro_m). Sin ruido ni zonas inventadas.
uso: srm_konami.py <konami arm_srm.npy> <nuestro arm_nrm 2k.npy> <pes_limb_micro_m.dds> <salida.npy>"""
import sys, numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
ksr, nrm, mmp, dst = sys.argv[1:5]; S = 2048
k = np.load(ksr).astype(np.float64); n = np.load(nrm).astype(np.float64)
x = (n[..., 0] - 127.5) / 127.5; y = (n[..., 1] - 127.5) / 127.5
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); ys = Z['ys'].astype(int) // 2; xs = Z['xs'].astype(int) // 2
cov = np.zeros((S, S), bool); cov[ys, xs] = True
# derivadas solo entre texeles de la misma isla (el borde de la isla no cuenta como relieve)
def dd(a, ax):
    g = np.zeros_like(a); f = np.roll(a, -1, ax); b = np.roll(a, 1, ax); ok = cov & np.roll(cov, -1, ax) & np.roll(cov, 1, ax); g[ok] = 0.5 * (f - b)[ok]; return g
D = 143.6 * dd(x, 1) - 190.0 * dd(y, 0)
# nuestro relieve (escaneo) es mas blando que el de Konami: la misma receta se lleva al contraste del original (desvio 24 en el
# brazo y 30 en la mano), sin pasar de x4
ow_ = Z['owner']; hand = np.zeros((S, S), bool); hand[ys[ow_ != 3], xs[ow_ != 3]] = True
for m, tgt in ((cov & ~hand, 24.0), (hand, 30.0)):
    g_ = min(4.0, tgt / max(D[m].std(), 1e-3)); D[m] *= g_; print('ganancia %.2f' % g_)
R = 226.0 + D
raw = open(mmp, 'rb').read(); mm = np.frombuffer(raw, np.uint8, count=1024 * 1024 * 4, offset=128).reshape(1024, 1024, 4)
nail = np.asarray(Image.fromarray(mm[..., 2]).resize((S, S), Image.BILINEAR)).astype(float) / 255
kn = np.load('/tmp/hc4/k_nudillo_2k.npy').astype(float)           # nudillos: como las manchas de G del original (178 -> 150)
G = np.where(hand, 178.0 - 28.0 * kn, k[..., 1])                  # el UV de las manos nuevas no es el de Konami: G del original solo en el brazo
R = R * (1 - nail) + 242.0 * nail; G = G * (1 - nail) + 76.0 * nail
idx = distance_transform_edt(~cov, return_distances=False, return_indices=True)
out = np.load(ksr).copy(); out[..., 0] = np.clip(np.round(R[idx[0], idx[1]]), 24, 255); out[..., 1] = np.clip(np.round(G[idx[0], idx[1]]), 0, 255)
np.save(dst, out)
ow = Z['owner']
for nm, m in (('brazo', ow == 3), ('mano', ow != 3)):
    print('%s: R media %.1f desvio %.1f (Konami %.1f / %.1f)' % (nm, out[ys[m], xs[m], 0].mean(), out[ys[m], xs[m], 0].std(), k[ys[m], xs[m], 0].mean(), k[ys[m], xs[m], 0].std()))
