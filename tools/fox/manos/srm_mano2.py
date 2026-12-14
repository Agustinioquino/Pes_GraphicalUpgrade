"""(08/12 azl302) Agustin: "el brillo de las manos es pobre, mira como funciona en el arm el brillo para hacer algo similar".
En el juego (piel real, x293) el brazo NO usa arm_srm: usa las zonas de pes_var_arm_skin_a (brillo 0.80 y rugosidad 0.66 de base,
codo mas aspero, adentro del brazo mas liso, ruido suave). La mano si usa arm_srm (aa7d, hQs 516..527) y era pareja (0.88 / 0.70,
desvio 0.02): mas brillante que el antebrazo y sin zonas. Ahora la mano se arma igual que el brazo, en la misma escala:
  dorso 0.80 / 0.66 (lo del brazo en la muneca, entra sin escalon); nudillos mas secos y asperos; palma mas mate (0.70 / 0.72) con
  yemas y eminencias algo mas lisas; fondo de los pliegues y huecos entre dedos sin brillo (oclusion + pliegues); unas lisas y
  brillantes (0.95 / 0.30) con el borde de la cuticula; y variacion suave en 3D (sin costuras) como la del brazo.
uso: srm_mano2.py <arm_srm 2k.npy> <pes_limb_micro_m.dds> <k_nudillo_2k.npy> <ao2k.npy> <arrugas3.npz> <salida.npy>"""
import sys; sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts')
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt
from detalle import vnoise3
src, mmp, kn, aop, arr, dst = sys.argv[1:7]; S = 2048
a = np.load(src).copy()
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2; _, first = np.unique(key, return_index=True)
ys = Z['ys'][first].astype(int) // 2; xs = Z['xs'][first].astype(int) // 2; ow = Z['owner'][first]; P = Z['P'][first].astype(float)
hm = ow != 3; ys, xs, P = ys[hm], xs[hm], P[hm]
W = np.array([0.5958, 1.0782, 0.0630]); A = np.array([0.6661, -0.7404, 0.0902]); s = (np.c_[np.abs(P[:, 0]), P[:, 1:]] - W) @ A
raw = open(mmp, 'rb').read(); mm = np.frombuffer(raw, np.uint8, count=1024 * 1024 * 4, offset=128).reshape(1024, 1024, 4)
up = lambda c: np.asarray(Image.fromarray(mm[..., c]).resize((S, S), Image.BILINEAR)).astype(float)[ys, xs] / 255
dor, pal, nail = up(0), up(1), up(2); pal = pal / np.maximum(dor + pal, 1e-3)
k = np.load(kn)[ys, xs]; ao = np.load(aop).astype(float); ao = (ao / 255 if ao.max() > 1.5 else ao)[ys, xs]
H = np.load(arr)['M'][0, 0].astype(float)[ys, xs] * 1e3                      # mm, pliegues de flexion (negativo = fondo)
cre = np.clip(-H / 0.30, 0, 1); roll = np.clip(H / 0.15, 0, 1)
ss = lambda a_, b_, x: (lambda t_: t_ * t_ * (3 - 2 * t_))(np.clip((x - a_) / (b_ - a_), 0, 1))
Pm = np.c_[np.abs(P[:, 0]), P[:, 1:]]                                         # las dos manos iguales
n1 = vnoise3(Pm, 0.012, 83); n2 = vnoise3(Pm, 0.0045, 84); n3 = vnoise3(Pm, 0.0018, 85)
occ = 1 - ao
spec = (0.80 * (1 - pal) + 0.70 * pal) * (1 - 0.10 * k * (1 - pal)) * (1 + 0.05 * n1 + 0.04 * n2 + 0.03 * n3)
spec = spec * (1 - 0.45 * cre) * (1 + 0.05 * roll * pal) * (1 - 0.35 * np.clip(occ / 0.5, 0, 1))
rough = 0.66 * (1 - pal) + 0.72 * pal + 0.06 * k * (1 - pal) - 0.035 * roll * pal + 0.07 * cre + 0.10 * np.clip(occ / 0.5, 0, 1) + 0.02 * n1 + 0.02 * n2 + 0.015 * n3
spec = spec * (1 - nail) + 0.95 * nail; rough = rough * (1 - nail) + 0.30 * nail
edge = np.clip(4 * nail * (1 - nail), 0, 1); spec *= 1 - 0.35 * edge; rough += 0.12 * edge       # cuticula / borde de la una: mate
# entrada desde la muneca: 0.80 / 0.66 (lo del brazo en el juego) hasta s = 0, la mano completa desde s = 25 mm
f = ss(0.0, 0.025, s); spec = 0.80 + (spec - 0.80) * f; rough = 0.66 + (rough - 0.66) * f
R = a[..., 0].astype(float); G = a[..., 1].astype(float)
R[ys, xs] = np.clip(spec, 0, 1) * 255; G[ys, xs] = np.clip(rough, 0, 1) * 255
hand = np.zeros((S, S), bool); hand[ys, xs] = True
anyc = np.zeros((S, S), bool); anyc[Z['ys'].astype(int) // 2, Z['xs'].astype(int) // 2] = True
d, (fy, fx) = distance_transform_edt(~hand, return_indices=True); pad = (d <= 24) & ~anyc
R[pad] = R[fy[pad], fx[pad]]; G[pad] = G[fy[pad], fx[pad]]
a[..., 0] = np.round(R).astype(np.uint8); a[..., 1] = np.round(G).astype(np.uint8); np.save(dst, a)
for nm, m in (('dorso', (pal < 0.2) & (nail < 0.1) & (s > 0.03)), ('palma', (pal > 0.8) & (s > 0.03)), ('una', nail > 0.9)):
    print('%s: brillo %.2f (desvio %.3f), rugosidad %.2f (desvio %.3f)' % (nm, spec[m].mean(), spec[m].std(), rough[m].mean(), rough[m].std()))
