# (06/12 21:53 Agustin: "perfecto pasemoslo al juego") Arrugas de la mano al juego SIN DLL ni textura nueva: el canal w de pes_veins_arm.dds
# (t29, ya enlazada en brazos y manos) en la zona de las manos pasa a ser la ALTURA con signo de las arrugas del escaneo (arrugas2.py:
# envolvente por articulacion x relieve del escaneo x 1.6), en texeles: w - 0.5 = altura / HS (HS texeles a fondo de escala). El PS
# (aa7d) la gradua con el cierre del dedo de cada vertice (v1.x) y el lado (palma / dorso, mascara t53). El brazo (codo) no se toca.
# uso: python3 make_hand_wrinkle_w.py <pes_veins_arm.dds base> <arrugas_2k.npz> <bake4k_o7.npz> <salida.dds>
import sys, numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
base, arr, bake, out = sys.argv[1:5]; HS = 6.0
d = bytearray(open(base, 'rb').read()); S = 2048
tex = np.frombuffer(bytes(d[148:148 + S * S * 4]), np.uint8).reshape(S, S, 4).copy()
Z = np.load(bake); ys = Z['ys'] // 2; xs = Z['xs'] // 2; hand = np.zeros((S, S), bool); m = np.isin(Z['owner'], (1, 2)); hand[ys[m], xs[m]] = True
Pi = np.zeros((S, S, 3)); Pi[ys[m], xs[m]] = Z['P'][m]
ok = hand & np.roll(hand, 1, 1) & np.roll(hand, -1, 1) & np.roll(hand, 1, 0) & np.roll(hand, -1, 0)
tx = 0.25 * (np.linalg.norm(np.roll(Pi, -1, 1) - np.roll(Pi, 1, 1), axis=2) + np.linalg.norm(np.roll(Pi, -1, 0) - np.roll(Pi, 1, 0), axis=2))
tx = np.where(ok & (tx < 0.002), tx, 0.0); wgt = (tx > 0).astype(float); ts = gaussian_filter(tx, 6) / np.maximum(gaussian_filter(wgt, 6), 1e-6)
print('texel de la mano: mediana %.3f mm (p5 %.3f, p95 %.3f)' % tuple(1000 * np.percentile(ts[ok], [50, 5, 95])))
A = np.load(arr); H = A['M'].astype(np.float32)[:, 0].sum(0)
Ht = np.where(hand, H / np.maximum(ts, 5e-5), 0.0)
print('altura en texeles: p0.1 %.2f p99.9 %.2f; fuera de escala %.4f %%' % (np.percentile(Ht[hand], 0.1), np.percentile(Ht[hand], 99.9), 100 * (np.abs(Ht[hand]) > HS / 2).mean()))
# relleno hacia afuera de las islas (el bilineal y los mips no mezclan con el vacio)
idx = distance_transform_edt(~hand, return_distances=True, return_indices=True); dist, (iy, ix) = idx
fill = (~hand) & (dist < 12); Ht[fill] = Ht[iy[fill], ix[fill]]
w = np.clip(np.round(127.5 + Ht / HS * 255.0), 0, 255).astype(np.uint8)
region = hand | fill; tex[..., 3] = np.where(region, w, tex[..., 3])
# escribir: nivel 0 completo; en los mips solo el canal w (los otros canales no se tocan)
o = 148; mipw = tex[..., 3].astype(np.float32); lvl = 0
while o < len(d):
    n = mipw.shape[0]; cur = np.frombuffer(bytes(d[o:o + n * n * 4]), np.uint8).reshape(n, n, 4).copy()
    if lvl == 0: cur = tex
    else: cur[..., 3] = np.clip(np.round(mipw), 0, 255).astype(np.uint8)
    d[o:o + n * n * 4] = cur.tobytes(); o += n * n * 4; lvl += 1
    if n == 1: break
    mipw = mipw.reshape(n // 2, 2, n // 2, 2).mean((1, 3))
open(out, 'wb').write(bytes(d)); import zlib; print('ok', out, 'niveles', lvl, 'CRC %08X' % zlib.crc32(bytes(d)))
