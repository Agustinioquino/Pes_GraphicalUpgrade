"""(08/12 azl302) Agustin (visor, vista Brillo): "las manos no tiene brillo" (R de arm_srm en la mano 194 de media contra 231 del brazo,
con escalon en la muneca). El detalle fino de la mano se conserva (R - R suavizado dentro de la mano) y el nivel pasa a ser el del
antebrazo en el dorso (media del brazo a 3-8 cm de la muneca) y algo menos en la palma (x PALMA), entrando de a poco desde la muneca.
uso: srm_mano.py <arm_srm 2k.npy vivo> <pes_limb_micro_m.dds> <salida.npy> [PALMA=0.92]"""
import sys, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt
src, mmp, dst = sys.argv[1:4]; PALMA = float(sys.argv[4]) if len(sys.argv) > 4 else 0.92
a = np.load(src).copy(); S = a.shape[0]; assert S == 2048
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); ys = Z['ys'].astype(int) // 2; xs = Z['xs'].astype(int) // 2; P = Z['P'].astype(float); ow = Z['owner']
W = np.array([0.5958, 1.0782, 0.0630]); A = np.array([0.6661, -0.7404, 0.0902]); s = (np.c_[np.abs(P[:, 0]), P[:, 1:]] - W) @ A
hand = np.zeros((S, S), bool); hand[ys[ow != 3], xs[ow != 3]] = True; sm = np.zeros((S, S)); sm[ys, xs] = s
raw = open(mmp, 'rb').read(); mm = np.frombuffer(raw, np.uint8, count=1024 * 1024 * 4, offset=128).reshape(1024, 1024, 4)
pal = np.asarray(Image.fromarray(mm[..., 1]).resize((S, S), Image.BILINEAR)).astype(float) / 255
m = (ow == 3) & (s > -0.08) & (s < -0.03); ref = a[ys[m], xs[m], 0].astype(float).mean()
R = a[..., 0].astype(float); hf = hand.astype(float)
low = gaussian_filter(R * hf, 20) / np.maximum(gaussian_filter(hf, 20), 1e-3)
ss = lambda a_, b_, x: (lambda t_: t_ * t_ * (3 - 2 * t_))(np.clip((x - a_) / (b_ - a_), 0, 1))
base = ref * (1 - (1 - PALMA) * pal * ss(0.0, 0.03, sm))
Rn = np.clip(base + (R - low), 0, 255)
a[..., 0] = np.where(hand, np.round(Rn), R).astype(np.uint8)
# relleno alrededor de la mano (mips): el valor de la isla mas cercana, solo fuera de toda isla
anyc = np.zeros((S, S), bool); anyc[ys, xs] = True; d, (fy, fx) = distance_transform_edt(~hand, return_indices=True); pad = (d <= 24) & ~anyc
a[pad, 0] = a[fy[pad], fx[pad], 0]
np.save(dst, a); v = a[ys[ow != 3], xs[ow != 3], 0]; print('ok', dst, 'brazo ref %.1f | mano R media %.1f desvio %.1f' % (ref, v.mean(), v.std()))
