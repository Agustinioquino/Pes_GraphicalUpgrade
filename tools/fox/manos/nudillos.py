# Definicion de los nudillos (07/12 20:43, Agustin: "darle definicion a los nudillos al marcarse de una manera mas natural con un detalle
# mayor o modificando la textura"). Sin dibujar lineas: se usa lo que trae el escaneo de Artec en cada nudillo y se lo marca mas.
# Zona k por texel de la mano (posicion de reposo): dorso del dedo (0 a +-50 grados entero, nada desde 85) x campana a lo largo del dedo
# centrada en cada articulacion (MCP sigma 7.5 mm, media 5.5, distal 4.2; pulgar 6 y 4.5).
#   color : pliegues del escaneo mas marcados (x (1 + KC k)) y piel del nudillo un poco mas oscura y rojiza (PIG, mas en tonos oscuros
#           no: es el mismo factor para los 6 tonos, multiplica)
#   normal: el relieve (pendientes) x (1 + KN k)
#   oclusion (A de pes_limb_micro_m): (1 - ao) x (1 + KA k)
# uso: nudillos.py <dir bsm (arm_N_bsm_2k.npy)> <nrm 2k.npy> <ao2k.npy> <dir salida>
import sys, os, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts')
from coords import hand_ctx, finger_coords
from handframe import FING
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt
BSM, NRM, AO, DST = sys.argv[1:5]; os.makedirs(DST, exist_ok=True)
KC = float(os.environ.get('KC', '1.6')); KN = float(os.environ.get('KN', '0.8')); KA = float(os.environ.get('KA', '0.7')); PIG = float(os.environ.get('PIG', '0.07'))
S = 2048
Z = np.load('/home/user/w/tex/bake4k_o7.npz')
key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2; _, first = np.unique(key, return_index=True)
ys = Z['ys'][first].astype(np.int64) // 2; xs = Z['xs'][first].astype(np.int64) // 2; own = Z['owner'][first]; P = Z['P'][first].astype(np.float64)
anyc = np.zeros((S, S), bool); anyc[ys, xs] = True
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
Kimg = np.zeros((S, S)); hm = np.zeros((S, S), bool)
ctx = {h: hand_ctx('/home/user/w/out7/hand_%s.fmdl' % h) for h in 'lr'}
import fmdl as _f
vt = {h: cKDTree(_f.meshes(_f.Fmdl('/home/user/w/out7/hand_%s.fmdl' % h))[0]['pos']) for h in 'lr'}
for o in (1, 2):
    sel = own == o; Ps = P[sel]
    h = 'l' if vt['l'].query(Ps[:300])[0].mean() < vt['r'].query(Ps[:300])[0].mean() else 'r'; c = ctx[h]
    best = np.full(len(Ps), 1e9); k = np.zeros(len(Ps))
    for f in FING:
        Q = c['segs'][f]; s, th, r, sg = finger_coords(Ps, Q, c['palm'], dorsal_rot=(40 if f == 'thumb' else 0), lat=c['lat'])
        L = np.linalg.norm(np.diff(Q, axis=0), axis=1); js = np.concatenate([[0.0], np.cumsum(L)[:-1]])
        sig = [0.0060, 0.0045] if f == 'thumb' else [0.0075, 0.0055, 0.0042]
        along = np.zeros(len(Ps))
        for j, s0 in enumerate(js): along = np.maximum(along, np.exp(-0.5 * ((s - s0) / sig[j]) ** 2))
        kf = (1 - ss(50, 85, np.abs(th))) * along * (r < 0.020)
        nearer = r < best; best[nearer] = r[nearer]; k[nearer] = kf[nearer]
    Kimg[ys[sel], xs[sel]] = k; hm[ys[sel], xs[sel]] = True
    print('mano', h, 'texeles con zona > 0.5:', int((k > 0.5).sum()))
# la zona se suaviza un poco en 3D a traves de las costuras (el 'dedo mas cercano' cambia de golpe entre dedos)
from scipy.ndimage import gaussian_filter, map_coordinates
for o in (1, 2):
    sel = own == o; Ps = P[sel]; VOX = 0.001; SG = 0.0015
    lo = Ps.min(0) - 0.006; dims = np.ceil((Ps.max(0) + 0.006 - lo) / VOX).astype(int) + 2; q = (Ps - lo) / VOX; iq = np.round(q).astype(int)
    g = np.zeros(tuple(dims)); cn = np.zeros(tuple(dims)); np.add.at(g, tuple(iq.T), Kimg[ys[sel], xs[sel]]); np.add.at(cn, tuple(iq.T), 1.0)
    Kimg[ys[sel], xs[sel]] = map_coordinates(gaussian_filter(g, SG / VOX), q.T, order=1) / np.maximum(map_coordinates(gaussian_filter(cn, SG / VOX), q.T, order=1), 1e-6)
# unas y muneca: nada
DIN = np.load('/home/user/w/unas/out/unas_2k.npz')['din'].astype(np.float64); Kimg *= ss(0.0008, 0.0030, DIN)
np.save(DST + '/k_nudillo_2k.npy', Kimg.astype(np.float32))
hy, hx = np.nonzero(hm); k = Kimg[hy, hx]
# escaneo
Hm = np.zeros((S, S)); Hv = np.zeros((S, S), bool)
for sd in 'lr':
    B = np.load('/home/user/w/scan/bake_%s.npz' % sd); v = B['valid']; Hm[B['ys'].astype(int)[v], B['xs'].astype(int)[v]] = B['h'][v]; Hv[B['ys'].astype(int)[v], B['xs'].astype(int)[v]] = True
h = Hm[hy, hx] * Hv[hy, hx]; cav = np.clip(-h / 0.14, 0, 1.6); ridge = np.clip(h / 0.18, 0, 1.2)
def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def lin2srgb(c): c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
dd, (fy, fx) = distance_transform_edt(~hm, return_indices=True); pad = (dd <= 32) & ~anyc
for t in range(1, 7):
    p = BSM + '/arm_%d_bsm_2k.npy' % t
    if not os.path.exists(p): continue
    img = np.load(p); c = srgb2lin(img[hy, hx, :3].astype(np.float64) / 255)
    c = c * (1 - 0.20 * KC * (k * cav)[:, None] * np.array([0.75, 1.0, 1.0])) * (1 + 0.045 * KC * (k * ridge)[:, None])
    c = c * (1 - PIG * k[:, None] * np.array([0.55, 1.0, 1.05]))
    img[hy, hx, :3] = np.clip(np.round(lin2srgb(c) * 255), 0, 255).astype(np.uint8); img[pad] = img[fy[pad], fx[pad]]
    np.save(DST + '/arm_%d_bsm_2k.npy' % t, img)
a = np.load(NRM); x = a[hy, hx, 0].astype(np.float64) / 255 * 2 - 1; y = a[hy, hx, 1].astype(np.float64) / 255 * 2 - 1
z = np.sqrt(np.clip(1 - x * x - y * y, 0.04, 1)); sx = x / z * (1 + KN * k); sy = y / z * (1 + KN * k)
n = np.stack([sx, sy, np.ones_like(sx)], 1); n /= np.linalg.norm(n, axis=1, keepdims=True)
a = a.copy(); a[hy, hx, 0] = np.clip(np.round((n[:, 0] * .5 + .5) * 255), 0, 255); a[hy, hx, 1] = np.clip(np.round((n[:, 1] * .5 + .5) * 255), 0, 255)

a[pad] = a[fy[pad], fx[pad]]; np.save(DST + '/arm_nrm_2k.npy', a)
ao = np.load(AO).copy(); v = ao[hy, hx].astype(np.float64) / 255; ao[hy, hx] = np.clip(np.round((1 - (1 - v) * (1 + KA * k)) * 255), 0, 255).astype(np.uint8)
np.save(DST + '/ao2k.npy', ao); print('ok', DST)
