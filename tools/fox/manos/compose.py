# Arma el normal final (2048) y la oclusion: manos = horneado del escaneo de Artec (bake_scan.py); brazo = normal separado por
# frecuencia (nrm_split.py). La oclusion de los pliegues va en el alfa de pes_limb_micro_m (1024).
# uso: python3 compose.py <arm_nrm_2k base.npy> <salida nrm.npy> <mask rgb.npy> <salida mask rgba dds> [fuerza=1.0]
import sys, numpy as np, struct
from scipy.ndimage import gaussian_filter
BASE, OUT, MASK, MDDS = sys.argv[1:5]; K = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
S = 2048
a = np.load(BASE); x = a[..., 0].astype(np.float64) / 255 * 2 - 1; y = a[..., 1].astype(np.float64) / 255 * 2 - 1
z = np.sqrt(np.clip(1 - x * x - y * y, 0.04, 1)); sx = x / z; sy = y / z
wsum = np.zeros((S, S)); nx = np.zeros((S, S)); ny = np.zeros((S, S)); hh = np.zeros((S, S)); cov = np.zeros((S, S), bool)
for sd in 'lr':
    B = np.load('/home/user/w/scan/bake_%s.npz' % sd); ys = B['ys'].astype(int); xs = B['xs'].astype(int); n = B['n'].astype(np.float64); v = B['valid']
    cov[ys, xs] = True
    wsum[ys[v], xs[v]] = 1.0; nx[ys[v], xs[v]] = n[v, 0] / np.maximum(n[v, 2], 0.2); ny[ys[v], xs[v]] = n[v, 1] / np.maximum(n[v, 2], 0.2); hh[ys[v], xs[v]] = B['h'][v]
# peso suave del escaneo. v2 (06/12 14:5x, Agustin: "cortes en la malla visibles", "texturas de unas desplazadas"):
#  - el suavizado se normaliza por la cobertura: antes caia a 0 tambien en el BORDE de cada isla y dejaba ahi una franja del normal
#    viejo (la costura que se veia en la base de los dedos y el costado de la mano); ahora solo cae junto a lo no valido (muneca)
#  - cerca de las unas vuelve el normal anterior (el de TorsoBody, que coincide con la una pintada): la una del escaneo cae en otro
#    lugar y es mas grande; 0 hasta NAIL0 texeles del borde de la una pintada, completo a NAIL1
from scipy.ndimage import distance_transform_edt
NAIL0, NAIL1 = 10.0, 28.0
covf = cov.astype(np.float64)
rr = gaussian_filter(wsum, 3.0) / np.maximum(gaussian_filter(covf, 3.0), 1e-6)
wv = np.clip(rr * 2.0 - 1.0, 0, 1) * wsum
Mk = np.load(MASK).astype(np.float64) / 255.0
# v3 (06/12 15:2x): unas pintadas de nuevo (unas_pint.py): la zona de la una, su relieve y la mascara B salen de la misma forma 3D
import os
UN = np.load(os.environ.get('UNAS', '/home/user/w/unas/out/unas_2k.npz')); DIN = UN['din'].astype(np.float64)
Mk[..., 2] = np.load(os.path.dirname(os.environ.get('UNAS', '/home/user/w/unas/out/unas_2k.npz')) + '/unas_b1024.npy') / 255.0
nail = (DIN < 0) & cov
dn = distance_transform_edt(~nail); tn = np.clip((dn - NAIL0) / (NAIL1 - NAIL0), 0, 1); wn = tn * tn * (3 - 2 * tn)
wv *= wn
# en el anillo alrededor de la una (entre la una pintada y donde vuelve el escaneo) el normal anterior va atenuado: sin eso volvian
# ahi las arrugas marcadas de la falange; dentro de la una y la cuticula (4 texeles) queda entero
# el normal anterior (TorsoBody) trae el relieve de SU una, corrida: 0 dentro de la una nueva y hasta 1 mm, 0.35 desde 2.4 mm
tf = np.clip((DIN - 0.0010) / 0.0014, 0, 1); fb = 0.35 * tf * tf * (3 - 2 * tf); fb = np.where(cov, fb, 1.0)
sx = sx * fb + UN['sx']; sy = sy * fb + UN['sy']
ox = sx * (1 - wv) + K * nx * wv; oy = sy * (1 - wv) + K * ny * wv
# relleno hacia afuera de las islas de la mano con el resultado final (32 texeles: sirve hasta el mip 4), sin pisar el brazo
Z4 = np.load('/home/user/w/tex/bake4k.npz'); anyc = np.zeros((4096, 4096), bool); anyc[Z4['ys'].astype(np.int64), Z4['xs'].astype(np.int64)] = True
anyc = anyc.reshape(S, 2, S, 2).any((1, 3)) | cov
dd_, (fy, fx) = distance_transform_edt(~cov, return_indices=True)
near = (dd_ < 32) & ~anyc
for arr in (ox, oy, hh, wv): arr[near] = arr[fy[near], fx[near]]
n = np.stack([ox, oy, np.ones_like(ox)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
out = a.copy(); out[..., 0] = np.round((n[..., 0] * 0.5 + 0.5) * 255); out[..., 1] = np.round((n[..., 1] * 0.5 + 0.5) * 255)
np.save(OUT, out); np.save(OUT.replace('.npy', '_wv.npy'), wv.astype(np.float32))
hand = wv > 0.5
print('manos: pendiente media antes %.3f, ahora %.3f' % (np.hypot(sx, sy)[hand].mean(), np.hypot(ox, oy)[hand].mean()))
# oclusion: pliegue hundido (mm) -> 1 abierto .. 0.35 fondo del pliegue; suave (sigma 1 texel de 2048)
cav = np.clip(-hh / 0.30, 0, 1) * wv; ao = 1.0 - 0.65 * gaussian_filter(cav, 1.0)
ao1 = ao.reshape(1024, 2, 1024, 2).mean((1, 3))
M = Mk
img = np.concatenate([M[..., :3], ao1[..., None]], 2); mips = []
while True:
    mips.append(img)
    if img.shape[0] <= 1: break
    img = (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2]) * 0.25
hdr = struct.pack('<4sI I I I I I I 11I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, 1024, 1024, 4096, 0, len(mips), *([0] * 11))
pf = struct.pack('<I I 4s I I I I I', 32, 0x41, b'\0\0\0\0', 32, 0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000)
caps = struct.pack('<I I I I I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)
with open(MDDS, 'wb') as f:
    f.write(hdr + pf + caps)
    for m_ in mips: f.write((np.clip(m_, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
np.save(MDDS.replace('.dds', '_ao2k.npy'), (np.clip(ao, 0, 1) * 255).astype(np.uint8))
print('oclusion: media en manos %.3f, minimo %.2f' % (ao[hand].mean(), ao[hand].min()))
