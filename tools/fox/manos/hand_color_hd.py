# Color de la mano rehecho en 3D (07/12, Agustin: "textura de baja calidad para las manos, y cortes notorios").
# El color de la mano en arm_N_bsm viene del 1024 de TorsoBody agrandado: borroso, con rayas estiradas en los bordes de las islas
# (la transferencia rellenaba hacia afuera) y saltos en las costuras. Aca, por texel de la mano (posicion de reposo en 3D):
#  1) base = el color actual promediado EN 3D (grilla de 0.75 mm, sigma BASE_SIG): se van las rayas y las costuras, quedan los
#     tonos por zona (nudillos mas rojos, palma, yemas) de cada tono de piel
#  2) pliegues = la altura del escaneo de Artec (bake_l / bake_r h, mm; la misma que da el normal): lo hundido mas oscuro y rojo,
#     lo alto un poco mas claro -> las arrugas de color caen justo sobre las del relieve
#  3) pigmento fino: ruido 3D de 0.5 / 1.2 / 3.5 mm (luminancia y rojo), continuo a traves de las costuras
#  4) unas y muneca quedan como estaban (unas: hasta 0.6 mm afuera de la una, mezcla hasta 2 mm; muneca: igual hasta 3 mm de la
#     costura con el brazo, nuevo completo desde 9 mm)
# uso: hand_color_hd.py <dir bsm vivos (arm_N_bsm_2k.npy)> <dir salida> [tonos 1..6]
import sys, os, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts')
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt
SRC, DST = sys.argv[1], sys.argv[2]; os.makedirs(DST, exist_ok=True)
TONES = [int(t) for t in sys.argv[3].split(',')] if len(sys.argv) > 3 else [1, 2, 3, 4, 5, 6]
S = 2048; VOX = 0.00075; BASE_SIG = float(os.environ.get('BASE_SIG', '2.6e-3'))
K_CAV = float(os.environ.get('K_CAV', '1.0')); K_PIG = float(os.environ.get('K_PIG', '1.0'))
from detalle import vnoise3
Z = np.load('/home/user/w/tex/bake4k_o7.npz')
key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2
_, first = np.unique(key, return_index=True)
ys = Z['ys'][first].astype(np.int64) // 2; xs = Z['xs'][first].astype(np.int64) // 2; own = Z['owner'][first]
P = Z['P'][first].astype(np.float64); N = Z['N'][first].astype(np.float64)
anyc = np.zeros((S, S), bool); anyc[ys, xs] = True
hand = (own == 1) | (own == 2); ys, xs, own, P, N = ys[hand], xs[hand], own[hand], P[hand], N[hand]
print('texeles de mano', len(ys))
# altura del escaneo por texel
Hm = np.zeros((S, S)); Hv = np.zeros((S, S), bool)
for sd in 'lr':
    B = np.load('/home/user/w/scan/bake_%s.npz' % sd); v = B['valid']; by = B['ys'].astype(int)[v]; bx = B['xs'].astype(int)[v]
    Hm[by, bx] = B['h'][v]; Hv[by, bx] = True
h = Hm[ys, xs]; hv = Hv[ys, xs]
# unas y muneca
DIN = np.load('/home/user/w/unas/out/unas_2k.npz')['din'].astype(np.float64)[ys, xs]
DW = np.load('/tmp/wf/m3_dist.npy').astype(np.float64)[ys, xs]; DW = np.where(np.isfinite(DW), DW, 1.0)
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
wnew = ss(0.0006, 0.0020, DIN) * ss(0.003, 0.009, DW)
# escaneo: el hundido en mm (h < 0) suavizado un poco en el UV de su isla (1 texel) para que no haga escalera
hh = np.where(hv, h, 0.0)
cav = np.clip(-hh / 0.14, 0, 1.6); ridge = np.clip(hh / 0.18, 0, 1.2)
cav = cav * hv; ridge = ridge * hv
# pigmento
n1 = vnoise3(P, 0.0005, 11); n2 = vnoise3(P, 0.0012, 12); n3 = vnoise3(P, 0.0035, 13); nr = vnoise3(P, 0.004, 14)
lum = 1 + K_PIG * (0.022 * n1 + 0.028 * n2 + 0.030 * n3)
red = K_PIG * 0.025 * nr
# dorso vs palma: el pigmento fino es mas visible en el dorso (la palma es mas pareja)
def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def lin2srgb(c): c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
for t in TONES:
    img = np.load(SRC + 'arm_%d_bsm_2k.npy' % t); C = srgb2lin(img[ys, xs, :3].astype(np.float64) / 255)
    out = img.copy()
    for o in (1, 2):
        s = own == o; Ps = P[s]; lo = Ps.min(0) - 4 * BASE_SIG; dims = np.ceil((Ps.max(0) + 4 * BASE_SIG - lo) / VOX).astype(int) + 2
        q = (Ps - lo) / VOX
        g = np.zeros(tuple(dims)); cnt = np.zeros(tuple(dims)); iq = np.round(q).astype(int)
        np.add.at(cnt, (iq[:, 0], iq[:, 1], iq[:, 2]), 1.0); cntb = gaussian_filter(cnt, BASE_SIG / VOX)
        base = np.zeros((s.sum(), 3))
        for ch in range(3):
            g[:] = 0; np.add.at(g, (iq[:, 0], iq[:, 1], iq[:, 2]), C[s, ch]); gb = gaussian_filter(g, BASE_SIG / VOX)
            base[:, ch] = map_coordinates(gb, q.T, order=1) / np.maximum(map_coordinates(cntb, q.T, order=1), 1e-6)
        c = base.copy()
        cv = cav[s][:, None]; rg = ridge[s][:, None]
        c = c * (1 - 0.20 * cv * np.array([0.75, 1.0, 1.0]) * K_CAV) * (1 + 0.045 * rg * K_CAV)
        c = c * lum[s][:, None] * (1 + red[s][:, None] * np.array([1.0, -0.6, -0.8]))
        w = wnew[s][:, None]; c = C[s] * (1 - w) + c * w
        out[ys[s], xs[s], :3] = np.clip(np.round(lin2srgb(c) * 255), 0, 255).astype(np.uint8)
    # relleno hacia afuera de las islas de la mano (32 texeles) sin pisar texeles de otras islas
    hm = np.zeros((S, S), bool); hm[ys, xs] = True
    d, (iy, ix) = distance_transform_edt(~hm, return_indices=True)
    pad = (~anyc) & (d <= 32) & hm[iy, ix]
    out[pad] = out[iy[pad], ix[pad]]
    np.save(DST + 'arm_%d_bsm_2k.npy' % t, out); print('tono', t, 'listo; texeles cambiados', int((out != img).any(-1).sum()))
