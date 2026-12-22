# Mascara del microdetalle de brazo y mano en el atlas de Konami (06/12 azl302; Agustin 13:48 "mas texturas ... inspirarte en Unreal,
# texturas agregadas ... modificar como el normal afecta"). Va en t53 del PS de la piel (la DLL la enlaza con los micro en t51 / t52):
#   R = piel de dorso (vello fino y lineas cruzadas, pes_limb_micro_d): brazo entero, dorso de la mano y de los dedos
#   G = piel de la palma (crestas de las huellas, pes_limb_micro_v): palma y cara de adentro de los dedos
#   B = una (sin micro de piel, brillo liso)
# Se arma a 4096 con los mismos datos de tex2k.py y se baja a 1024 (caja 4 x 4), con las islas rellenadas hacia afuera.
# uso: python3 mask_micro.py <salida.npy>
import sys, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts')
from detalle import MM, ss
from scipy.ndimage import distance_transform_edt, gaussian_filter
W = '/home/user/w/tex/'; S = 4096
Z = np.load(W + 'bake4k.npz'); K = np.load(W + 'det_cache.npz'); PL = np.load(W + 'plates.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64)
IDX = np.full((S, S), -1, np.int64); IDX[ys, xs] = np.arange(len(ys))
M = np.zeros((S, S, 3), np.float32)
ANY = np.zeros((S, S), bool); ANY[ys, xs] = True
M[ANY, 0] = 0.85                                     # brazo: piel de dorso un poco menos marcada que la mano
pin = IDX[PL['ys'], PL['xs']]
for o in (1, 2):
    sel = K['sel%d' % o]; pal = K['pal%d' % o].astype(np.float64); fw = K['fw%d' % o].astype(np.float64)
    m = (PL['owner'] == o) & (pin >= 0)
    nail = np.zeros(len(ys), np.float32); nail[pin[m]] = 1.0
    nl = (K['nin%d' % o] < 0.25 * MM).astype(np.float32)   # la una del relieve (tex4k) = donde cae la una pintada de TorsoBody (medido)
    v = ss((pal - 0.30) / 0.40)                      # palma / adentro de los dedos
    d = 1.0 - v
    M[ys[sel], xs[sel], 0] = d * (1.0 - nl)
    M[ys[sel], xs[sel], 1] = v * (1.0 - nl)
    M[ys[sel], xs[sel], 2] = nl
# relleno de las islas hacia afuera (antes del suavizado: sin borde oscuro) y borde de la una suave
_, (fy, fx) = distance_transform_edt(~ANY, return_indices=True)
FILL = (distance_transform_edt(~ANY) < 48) & ~ANY
M[FILL] = M[fy[FILL], fx[FILL]]
for c in range(3): M[..., c] = gaussian_filter(M[..., c], 1.5)
M = M.reshape(1024, 4, 1024, 4, 3).mean((1, 3))
out = (np.clip(M, 0, 1) * 255 + 0.5).astype(np.uint8)
np.save(sys.argv[1], out)
# pes_limb_micro_m.dds: RGBA8 sin comprimir (A = 1), mips por caja (1024 -> 1)
import struct
img = np.concatenate([M, np.ones(M.shape[:2] + (1,), np.float32)], 2); mips = []
while True:
    mips.append(img)
    if img.shape[0] <= 1: break
    img = (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2]) * 0.25
hdr = struct.pack('<4sI I I I I I I 11I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, 1024, 1024, 4096, 0, len(mips), *([0] * 11))
pf = struct.pack('<I I 4s I I I I I', 32, 0x41, b'\0\0\0\0', 32, 0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000)
caps = struct.pack('<I I I I I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)
with open(sys.argv[1].replace('.npy', '.dds'), 'wb') as f:
    f.write(hdr + pf + caps)
    for m_ in mips: f.write((np.clip(m_, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
print('mascara', out.shape, 'dorso medio %.2f palma %.2f una %.3f' % tuple(out.reshape(-1, 3).mean(0) / 255))
