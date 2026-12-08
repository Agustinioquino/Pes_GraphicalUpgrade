"""(08/12 azl302) Agustin (capturas): la mano se ve mas palida / rosada que el brazo, mas en los tonos oscuros. Medido: el dorso de la
mano es 6 a 17 % mas claro que el antebrazo junto a la muneca. Arreglo: ganancia por canal en el dorso de la mano (mascara de dorso
de pes_limb_micro_m R, sin unas) para que su promedio sea el del antebrazo a 3-7 cm de la muneca; la palma queda como esta.
uso: mano_tono_brazo.py <dir bsm 2k npy> <micro_m.dds> <dir salida> [K=1.0]"""
import sys, os, numpy as np
from PIL import Image
src, mmp, dst = sys.argv[1:4]; K = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
os.makedirs(dst, exist_ok=True)
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); ys = Z['ys'].astype(int) // 2; xs = Z['xs'].astype(int) // 2; P = Z['P'].astype(float); ow = Z['owner']
W = np.array([0.5958, 1.0782, 0.0630]); A = np.array([0.6661, -0.7404, 0.0902]); s = (np.c_[np.abs(P[:, 0]), P[:, 1:]] - W) @ A
raw = open(mmp, 'rb').read(); hdr = 148 if raw[84:88] == b'DX10' else 128; wM = int.from_bytes(raw[16:20], 'little')
mm = np.frombuffer(raw, np.uint8, count=wM * wM * 4, offset=hdr).reshape(wM, wM, 4)
up = lambda c: np.asarray(Image.fromarray(mm[..., c]).resize((2048, 2048), Image.BILINEAR)).astype(np.float64) / 255.0
ch = (0, 1, 2)   # R8G8B8A8: R dorso, G palma, B una, A oclusion
print('formato', raw[84:88], 'canales', ch)
dor, pal, nail = up(ch[0]), up(ch[1]), up(ch[2])
hand = np.zeros((2048, 2048), bool); hand[ys[ow != 3], xs[ow != 3]] = True
sm = np.full((2048, 2048), -1.0); sm[ys, xs] = s
N = Z['N'].astype(float); Nm = np.c_[np.where(P[:, 0] < 0, -N[:, 0], N[:, 0]), N[:, 1:]]; PALM = np.array([-0.7590, -0.6381, 0.1295])
dn = np.zeros((2048, 2048)); dn[ys, xs] = -(Nm @ PALM)
ss = lambda a_, b_, x: (lambda t_: t_ * t_ * (3 - 2 * t_))(np.clip((x - a_) / (b_ - a_), 0, 1))
wN = ss(-0.15, 0.45, dn)                                    # dorso por la normal (igual a los dos lados del borde de la muneca)
has = np.zeros((2048, 2048), bool); has[ys, xs] = True
wD = np.where(hand, wN + (dor - wN) * ss(0.012, 0.030, sm), wN) * (1 - nail * hand) * has * (sm > -0.06)
armb = np.zeros((2048, 2048), bool); m = (ow == 3) & (s > -0.09) & (s < -0.05); armb[ys[m], xs[m]] = True
edges = np.arange(-0.06, 0.0301, 0.003); cen = 0.5 * (edges[1:] + edges[:-1])
for t in range(1, 7):
    a = np.load('%s/arm_%d_bsm_2k.npy' % (src, t)).astype(np.float64); rgb = a[..., :3]
    ar = rgb[armb].mean(0); core = (wD > 0.7) & hand & (sm > 0.03); hd = rgb[core].mean(0); pm = rgb[(pal > 0.7) & hand].mean(0)
    prof = np.array([rgb[(wD > 0.6) & (sm >= e0) & (sm < e1)].mean(0) for e0, e1 in zip(edges[:-1], edges[1:])]) / ar   # perfil a lo largo de la muneca
    prof = np.vstack([prof, hd / ar]); cc = np.r_[cen, 0.034]
    for _ in range(2): prof[1:-1] = 0.25 * prof[:-2] + 0.5 * prof[1:-1] + 0.25 * prof[2:]
    prof[0] = 1.0
    gs = np.stack([np.interp(sm, cc, 1 + K * (1 / prof[:, c] - 1), left=1.0) for c in range(3)], -1)
    rgb2 = np.clip(rgb * (1 + (gs - 1) * wD[..., None]), 0, 255)
    if t in (1, 6): print('  perfil R', prof[:, 0].round(2))
    o = a.copy(); o[..., :3] = rgb2; np.save('%s/arm_%d_bsm_2k.npy' % (dst, t), np.round(o).astype(np.uint8))
    print('tono %d brazo %s dorso %s (x%s) palma %s -> dorso %s' % (t, ar.round(0), hd.round(0), (hd / ar).round(2), pm.round(0), rgb2[core].mean(0).round(0)))
