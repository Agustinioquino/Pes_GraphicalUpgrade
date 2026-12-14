# (08/12 09:2x, azl302) Relieve de tension de la mano por partes AL JUEGO, sin DLL ni textura nueva: en las islas de la mano de
# pes_veins_arm.dds (t29, ya enlazada en brazos y manos) quedan dos alturas con signo (texeles: (c - 0.5) x HS):
#   A (w) = partes de cada dedo (tendon sobre la falange, nudillos MCP / PIP / DIP, almohadillas, interoseo del pulgar): el PS las
#           gradua con el cierre del dedo de CADA vertice (v1.x)
#   G (y) = palma (tenar, hipotenar, hueco) + tendones extensores de los dedos + extensores del pulgar y tabaquera: el PS las gradua con
#           el cierre medio de la mano (v1.z = 7 + (520 + 0..7) / 1200)
# (en la mano R = zona del nudillo y B = mascara de venas siguen; G ya no era relieve de venas: aa7d pone lv.xy = 0.5 en la mano)
# Las alturas salen de tension_mano.py (/tmp/tension_mano.npz, mm) y se pasan a texeles con el tamano real del texel en cada lugar.
# Se escriben solo los texeles de la mano y un relleno de 12 texeles donde no hay ninguna isla (ni brazo); mips de G y A rehechos.
# uso: python3 tension_al_juego.py <pes_veins_arm.dds base (vivo)> <tension_mano.npz> <bake4k_o7.npz> <salida.dds>
import sys, zlib, numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
base, tnz, bake, out = sys.argv[1:5]; HS = 8.0; S = 2048
d = bytearray(open(base, 'rb').read()); HD = 148 if d[84:88] == b'DX10' else 128
tex = np.frombuffer(bytes(d[HD:HD + S * S * 4]), np.uint8).reshape(S, S, 4).copy()
Z = np.load(bake); ys = Z['ys'] // 2; xs = Z['xs'] // 2
hand = np.zeros((S, S), bool); m = np.isin(Z['owner'], (1, 2)); hand[ys[m], xs[m]] = True
anyc = np.zeros((S, S), bool); anyc[ys, xs] = True
Pi = np.zeros((S, S, 3)); Pi[ys[m], xs[m]] = Z['P'][m]
ok = hand & np.roll(hand, 1, 1) & np.roll(hand, -1, 1) & np.roll(hand, 1, 0) & np.roll(hand, -1, 0)
tx = 0.25 * (np.linalg.norm(np.roll(Pi, -1, 1) - np.roll(Pi, 1, 1), axis=2) + np.linalg.norm(np.roll(Pi, -1, 0) - np.roll(Pi, 1, 0), axis=2))
tx = np.where(ok & (tx < 0.002), tx, 0.0); wgt = (tx > 0).astype(float); ts = gaussian_filter(tx, 6) / np.maximum(gaussian_filter(wgt, 6), 1e-6) * 1000.0   # mm por texel
H = np.load(tnz)['H'].astype(np.float64)
hA = H[0] + H[1] + H[2] + H[3] + H[4]
hG = H[5] + H[6] + H[7] + 0.8 * H[8] + 0.8 * H[9]
dist, (iy, ix) = distance_transform_edt(~hand, return_indices=True); fill = (~anyc) & (dist < 12)
for c, h in ((3, hA), (1, hG)):
    t = np.where(hand, h / np.maximum(ts, 0.05), 0.0)
    print('canal %s: texeles p0.1 %.2f p99.9 %.2f, fuera de escala %.3f %%' % ('AG'[c == 1], np.percentile(t[hand], 0.1), np.percentile(t[hand], 99.9), 100 * (np.abs(t[hand]) > HS / 2).mean()))
    t[fill] = t[iy[fill], ix[fill]]
    tex[..., c] = np.where(hand | fill, np.clip(np.round(127.5 + t / HS * 255.0), 0, 255).astype(np.uint8), tex[..., c])
# mips: G y A de nuevo desde el nivel 0 (promedio 2x2); R y B como estaban
o = HD; lvl = 0; mp = tex[..., [1, 3]].astype(np.float32)
while o < len(d):
    n = mp.shape[0]; cur = np.frombuffer(bytes(d[o:o + n * n * 4]), np.uint8).reshape(n, n, 4).copy()
    if lvl == 0: cur = tex
    else: cur[..., 1] = np.clip(np.round(mp[..., 0]), 0, 255); cur[..., 3] = np.clip(np.round(mp[..., 1]), 0, 255)
    d[o:o + n * n * 4] = cur.tobytes(); o += n * n * 4; lvl += 1
    if n == 1: break
    mp = mp.reshape(n // 2, 2, n // 2, 2, 2).mean((1, 3))
assert o == len(d), (o, len(d))
open(out, 'wb').write(bytes(d)); print('ok', out, 'niveles', lvl, 'CRC %08X' % (zlib.crc32(bytes(d)) & 0xffffffff))
