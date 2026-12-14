# Costuras de las texturas de la mano (06/12 14:52 Agustin: "evita costuras en las texturas evita desplazamientos").
# Los bordes de las islas del atlas de Konami (base de los dedos, costado de la mano, costado de cada dedo, muneca contra el brazo)
# quedan continuos: para cada texel cerca de un borde se promedian en 3D (posicion de reposo, sigma SIG mm) los texeles vecinos
# de TODOS los lados y los de su propio lado; la diferencia (lo que el otro lado ve distinto, en baja frecuencia) se le suma, y
# pegado al corte se mezcla hacia el promedio comun. El normal se trata en el espacio del modelo (x*T + y*B + z*N, B = cross(N, T) * w)
# y se devuelve al marco de cada texel; color, oclusion, srm y trm por canal. Despues se rellena hacia afuera de las islas.
# uso: python3 seam_fix.py <dir entrada> <dir salida>     (arm_nrm_2k.npy, arm_N_bsm_2k.npy, arm_srm_2k.npy, arm_trm_2k.npy, ao2k.npy)
import sys, os, glob, numpy as np
from scipy.spatial import cKDTree
import scipy.sparse as sp
from scipy.ndimage import distance_transform_edt
SRC, DST = sys.argv[1], sys.argv[2]; os.makedirs(DST, exist_ok=True)
S = 2048; SIG = 0.0006; RAD = 0.0015; BAND = 18; UVFAR = 20.0
Z = np.load(os.environ.get('GEO', '/home/user/w/tex/bake4k_o7.npz'))   # geometria por texel de la mano que se instala (formas del escaneo)
key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2
_, first = np.unique(key, return_index=True)
ys = Z['ys'][first].astype(np.int64) // 2; xs = Z['xs'][first].astype(np.int64) // 2; own = Z['owner'][first]
P = Z['P'][first].astype(np.float64); N = Z['N'][first].astype(np.float64); T4 = Z['T'][first].astype(np.float64)
T = T4[:, :3] / np.maximum(np.linalg.norm(T4[:, :3], axis=1, keepdims=True), 1e-9); B = np.cross(N, T) * np.where(T4[:, 3:4] < 0, -1.0, 1.0)
cov = np.zeros((S, S), bool); cov[ys, xs] = True
dborder = distance_transform_edt(cov)[ys, xs]
hand = (own == 1) | (own == 2)
# brazo: solo cerca de la muneca (borde abierto de la mano = texeles de la mano a menos de 3 mm de texeles del brazo)
ta = cKDTree(P[~hand]); dh, _ = ta.query(P[hand], distance_upper_bound=0.003); ring = P[hand][np.isfinite(dh)]
print('texeles 2048: %d (manos %d); mano pegada al brazo %d' % (len(P), hand.sum(), len(ring)))
near_arm = np.zeros(len(P), bool)
if len(ring):
    d2, _ = cKDTree(ring[::4]).query(P[~hand], distance_upper_bound=0.012); near_arm[np.nonzero(~hand)[0][np.isfinite(d2)]] = True
U = np.nonzero((hand & (dborder < BAND)) | near_arm)[0]
print('texeles en la franja de los bordes: %d' % len(U))
tu = cKDTree(P[U]); pr = tu.query_pairs(RAD, output_type='ndarray')
i, j = pr[:, 0], pr[:, 1]
d = np.linalg.norm(P[U[i]] - P[U[j]], axis=1); ok = (N[U[i]] * N[U[j]]).sum(1) > 0.5
i, j, d = i[ok], j[ok], d[ok]
w = np.exp(-0.5 * (d / SIG) ** 2)
# mismo lado del corte = la distancia en el atlas coincide con la distancia en 3D (escala local mm / texel); si en el atlas estan mucho mas
# lejos que en 3D, son los dos lados de un corte (sirve tambien en las pinzas de las puntas de los dedos, donde los bordes se juntan)
Pimg = np.full((S, S, 3), np.nan); Pimg[ys, xs] = P
sx_ = np.linalg.norm(Pimg[:, 1:] - Pimg[:, :-1], axis=2); sy_ = np.linalg.norm(Pimg[1:] - Pimg[:-1], axis=2)
sc = np.full((S, S), np.nan); sc[:, :-1] = sx_; sc[:-1] = np.fmin(sc[:-1], sy_); sc[:, 1:] = np.fmin(sc[:, 1:], sx_); sc[1:] = np.fmin(sc[1:], sy_)
sl = sc[ys[U], xs[U]]; sl = np.where(np.isfinite(sl) & (sl < 0.002), sl, np.nanmedian(sl))
duv = np.hypot(ys[U[i]] - ys[U[j]], xs[U[i]] - xs[U[j]]); same = duv * 0.5 * (sl[i] + sl[j]) < 2.5 * d + 0.0005
n = len(U)
def sym(ii, jj, ww): return sp.coo_matrix((np.concatenate([ww, ww]), (np.concatenate([ii, jj]), np.concatenate([jj, ii]))), shape=(n, n)).tocsr() + sp.identity(n, format='csr')
Wall = sym(i, j, w); Wsame = sym(i[same], j[same], w[same])
sall = np.asarray(Wall.sum(1)).ravel(); ssame = np.asarray(Wsame.sum(1)).ravel()
rho = 1.0 - ssame / sall                                  # parte del promedio que viene del otro lado del corte
u = np.clip(float(os.environ.get('UK', '2.6')) * rho, 0, 1) * float(os.environ.get('UM', '1.0'))
tb_ = np.clip(dborder[U] / 5.0, 0, 1); u = np.maximum(u, np.where(hand[U], 1.0 - tb_ * tb_ * (3 - 2 * tb_), 0.0) * (rho > 0.01))
print('pares %d (del otro lado %d); texeles con vecinos del otro lado: %d' % (len(i), (~same).sum(), (rho > 0.02).sum()))
def fix(V):                                              # V: (n, k) valores en la franja
    A = (Wall @ V) / sall[:, None]; As = (Wsame @ V) / ssame[:, None]
    V2 = V + (A - As); return V2 * (1 - u[:, None]) + A * u[:, None]
anyc = cov
dd_, (fy, fx) = distance_transform_edt(~cov, return_indices=True)
hcov = np.zeros((S, S), bool); hcov[ys[hand], xs[hand]] = True
dh_ = distance_transform_edt(~hcov); pad = (dh_ < 32) & ~cov
def refill(img): img[pad] = img[fy[pad], fx[pad]]; return img
uy, ux = ys[U], xs[U]
for f in sorted(glob.glob(SRC + '/*.npy')):
    name = os.path.basename(f); a = np.load(f)
    if a.shape[:2] != (S, S): continue
    if 'nrm' in name:
        s = a[uy, ux, :2].astype(np.float64) / 255 * 2 - 1; z = np.sqrt(np.clip(1 - (s * s).sum(1), 0.0, 1))
        Wn = s[:, :1] * T[U] + s[:, 1:2] * B[U] + z[:, None] * N[U]; Wn /= np.linalg.norm(Wn, axis=1, keepdims=True)
        W2 = fix(Wn); W2 /= np.maximum(np.linalg.norm(W2, axis=1, keepdims=True), 1e-9)
        M = np.stack([T[U], B[U], N[U]], 2); c = np.linalg.solve(M, W2[:, :, None])[:, :, 0]
        c[:, 2] = np.maximum(c[:, 2], 0.15); c /= np.linalg.norm(c, axis=1, keepdims=True)
        o = a.copy(); o[uy, ux, 0] = np.round((c[:, 0] * 0.5 + 0.5) * 255); o[uy, ux, 1] = np.round((c[:, 1] * 0.5 + 0.5) * 255)
        print('%s: giro medio aplicado %.2f grados (donde hay otro lado: %.2f)' % (name, np.degrees(np.arccos(np.clip((Wn * W2).sum(1), -1, 1))).mean(),
              np.degrees(np.arccos(np.clip((Wn * W2).sum(1), -1, 1)))[rho > 0.02].mean()))
    else:
        v = a[uy, ux].astype(np.float64).reshape(n, -1); v2 = fix(v)
        o = a.copy(); o[uy, ux] = np.clip(np.round(v2), 0, 255).astype(np.uint8).reshape(a[uy, ux].shape)
        print('%s: cambio medio %.2f, max %.1f (de 255)' % (name, np.abs(v2 - v)[rho > 0.02].mean(), np.abs(v2 - v).max()))
    np.save(os.path.join(DST, name), refill(o))
