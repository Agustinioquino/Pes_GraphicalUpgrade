# pes_limb_micro_m (t53) sin saltos en las costuras de la mano (07/12, Agustin marco las uniones de los dedos y los nudillos; "en la
# vista original no se percibe mucho, debe ser por los shaders"). Medido: R (micro de dorso) y G (micro de palma) cambiaban de golpe
# en las costuras (p90 0.36 a 1 texel de 1024, 0.70 a 2): cada isla traia su 'pal' y la caja 4096 -> 1024 mezclaba islas.
#  - R / G de la mano: la 'palma' de det_cache promediada EN 3D (grilla 0.75 mm, sigma SIG) -> pasa de dorso a palma en ~SIG mm
#    sin importar donde cae el corte del UV. B (una) igual que antes. A (oclusion) = la de 2048 ya cosida (ao2k).
#  - bajada 2048 -> 1024 por isla: cada texel de 1024 promedia solo los hijos de su isla (la de la mayoria); afuera, relleno.
# uso: micro_m_3d.py <ao2k cosida .npy (uint8)> <salida .npy> (escribe tambien el .dds)
import sys, os, struct, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts')
from detalle import MM, ss
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt, label
AO, OUT = sys.argv[1], sys.argv[2]; SIG = float(os.environ.get('SIG', '2.5e-3')); VOX = 0.00075
W = '/home/user/w/tex/'
Z = np.load(W + 'bake4k_o7.npz'); K = np.load(W + 'det_cache.npz'); PL = np.load(W + 'plates.npz')
ys4 = Z['ys'].astype(np.int64); xs4 = Z['xs'].astype(np.int64); S4 = 4096
IDX = np.full((S4, S4), -1, np.int64); IDX[ys4, xs4] = np.arange(len(ys4))
Zold = np.load(W + 'bake4k.npz'); IDXo = np.full((S4, S4), -1, np.int64); IDXo[Zold['ys'].astype(np.int64), Zold['xs'].astype(np.int64)] = np.arange(len(Zold['ys']))
old = np.load('/home/user/w/micro/pes_limb_micro_m.npy').astype(np.float64) / 255   # 1024 RGB (o RGBA)
S = 2048
R = np.full((S, S), np.nan); G = np.full((S, S), np.nan); Bn = np.zeros((S, S)); cov = np.zeros((S, S), bool)
cov[ys4 // 2, xs4 // 2] = True
Rall = np.full((S, S), 0.85)   # brazo: como antes
for o in (1, 2):
    sel = K['sel%d' % o]                       # indices en bake4k (viejo): mismas posiciones de UV
    yo = Zold['ys'][sel].astype(np.int64); xo = Zold['xs'][sel].astype(np.int64)
    ii = IDX[yo, xo]; okk = ii >= 0
    pal = K['pal%d' % o].astype(np.float64)[okk]; nl = (K['nin%d' % o] < 0.25 * MM).astype(np.float64)[okk]
    P = Z['P'][ii[okk]].astype(np.float64); v = ss((pal - 0.30) / 0.40)
    lo = P.min(0) - 4 * SIG; dims = np.ceil((P.max(0) + 4 * SIG - lo) / VOX).astype(int) + 2; q = (P - lo) / VOX; iq = np.round(q).astype(int)
    g = np.zeros(tuple(dims)); c = np.zeros(tuple(dims))
    np.add.at(c, tuple(iq.T), 1.0); np.add.at(g, tuple(iq.T), v)
    vs = map_coordinates(gaussian_filter(g, SIG / VOX), q.T, order=1) / np.maximum(map_coordinates(gaussian_filter(c, SIG / VOX), q.T, order=1), 1e-6)
    yy = yo[okk] // 2; xx = xo[okk] // 2
    acc = np.zeros((S, S)); cnt = np.zeros((S, S)); np.add.at(acc, (yy, xx), vs); np.add.at(cnt, (yy, xx), 1)
    accn = np.zeros((S, S)); np.add.at(accn, (yy, xx), nl)
    m = cnt > 0; vv = acc[m] / cnt[m]; nn = accn[m] / cnt[m]
    Rall[m] = (1 - vv) * (1 - nn); G[m] = vv * (1 - nn); Bn[m] = nn
G = np.nan_to_num(G, nan=0.0)
A2 = np.load(AO).astype(np.float64).reshape(S, S) / 255
img = np.stack([Rall, G, Bn, A2], -1)
# islas a 2048 y bajada por isla
lab, nlab = label(cov)
o1 = np.zeros((1024, 1024, 4)); c1 = np.zeros((1024, 1024), bool)
L4 = lab.reshape(1024, 2, 1024, 2).transpose(0, 2, 1, 3).reshape(1024, 1024, 4)
I4 = img.reshape(1024, 2, 1024, 2, 4).transpose(0, 2, 1, 3, 4).reshape(1024, 1024, 4, 4)
best = np.zeros((1024, 1024), np.int64); bc = np.zeros((1024, 1024))
for k in range(4):
    lk = L4[..., k]; cntk = (L4 == lk[..., None]).sum(-1) * (lk > 0); upd = cntk > bc; best[upd] = lk[upd]; bc[upd] = cntk[upd]
w = ((L4 == best[..., None]) & (best[..., None] > 0)).astype(np.float64)
c1 = w.sum(-1) > 0
o1[c1] = (I4[c1] * w[c1][..., None]).sum(1) / w[c1].sum(-1)[:, None]
_, (fy, fx) = distance_transform_edt(~c1, return_indices=True); o1[~c1] = o1[fy[~c1], fx[~c1]]
# solo la mano cambia: brazo y relleno = la mascara viva (pes_limb_micro_m.dds BBFB4B41); B (una v4) = la viva
raw = open('/home/user/w/micro/pes_limb_micro_m.dds', 'rb').read(); live = np.frombuffer(raw, np.uint8, 1024 * 1024 * 4, 128).reshape(1024, 1024, 4).astype(np.float64) / 255
hc = np.zeros((S, S), bool); own4 = Z['owner']; hm = (own4 == 1) | (own4 == 2); hc[ys4[hm] // 2, xs4[hm] // 2] = True
hl = np.unique(lab[hc]); hl = hl[hl > 0]; hand1 = np.isin(best, hl) & c1
dh = distance_transform_edt(~hand1); padh = (dh <= 6) & ~c1
_, (gy, gx) = distance_transform_edt(~hand1, return_indices=True)
fin = live.copy(); sel = hand1 | padh
src = np.where(hand1[..., None], o1, o1[gy, gx])
nb = live[..., 2]
fin[sel, 0] = (src[sel, 0] * (1 - nb[sel])); fin[sel, 1] = src[sel, 1] * (1 - nb[sel]); fin[sel, 3] = src[sel, 3]
o1 = fin
out = (np.clip(o1, 0, 1) * 255 + 0.5).astype(np.uint8)
np.save(OUT, out)
mips = []; im = o1.astype(np.float32)
while True:
    mips.append(im)
    if im.shape[0] <= 1: break
    im = (im[0::2, 0::2] + im[1::2, 0::2] + im[0::2, 1::2] + im[1::2, 1::2]) * 0.25
hdr = struct.pack('<4sI I I I I I I 11I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, 1024, 1024, 4096, 0, len(mips), *([0] * 11))
pf = struct.pack('<I I 4s I I I I I', 32, 0x41, b'\0\0\0\0', 32, 0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000)
caps = struct.pack('<I I I I I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)
with open(OUT.replace('.npy', '.dds'), 'wb') as f:
    f.write(hdr + pf + caps)
    for m_ in mips: f.write((np.clip(m_, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
print('listo', OUT, 'islas', nlab)
