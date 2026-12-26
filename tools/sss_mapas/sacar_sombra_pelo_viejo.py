# Saca del mapa de piel propio de Messi (canal B = oclusion) la sombra del peinado viejo del juego (tarjetas). Es la limpieza sin_sombra_vieja de la
# vista previa v36b (fisica35_video.py), que no habia pasado al archivo del juego. Quedan parpados, nariz, boca y orejas; R, G y A no cambian.
# Uso: python sacar_sombra_pelo_viejo.py <966b8f46d9e7.dds de antes> <salida.dds>. Las posiciones de las orejas son las de las UV de Messi (7511).
import sys, zlib
import cv2, numpy as np


def sin_sombra_vieja(o):
    n = o.shape[0]; r = np.roll(o, n // 2, 1); k = n / 1024; yy, xx = np.mgrid[:n, :n].astype(np.float32) / k
    ore = np.zeros_like(r)
    for cx in (364, 660):
        ore = np.maximum(ore, np.clip((1.12 - np.sqrt(((xx - cx) / 36) ** 2 + ((yy - 478) / 104) ** 2)) / 0.24, 0, 1))
    m = cv2.morphologyEx(((r > 0.5) & (ore < 0.5)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    _, l, st, _ = cv2.connectedComponentsWithStats(m)
    q = np.isin(l, 1 + np.nonzero(st[1:, 4] > 20000 * k * k)[0]).astype(np.uint8)
    q = cv2.dilate(cv2.morphologyEx(q, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)), np.ones((21, 21), np.uint8)); q[yy < 200] = 1
    q = cv2.GaussianBlur(q.astype(np.float32), (0, 0), 2.5 * k) * (1 - ore)
    return np.roll(r * (1 - q), -(n // 2), 1)


b = bytearray(open(sys.argv[1], 'rb').read()); W = int.from_bytes(b[16:20], 'little'); x = 128; lv = None
while W:
    m = np.frombuffer(bytes(b[x:x + W * W * 4]), np.uint8).reshape(W, W, 4).copy()
    if lv is None:
        lv = sin_sombra_vieja(m[..., 2].astype(np.float32) / 255) * 255
    else:
        lv = (lv[0::2, 0::2] + lv[1::2, 0::2] + lv[0::2, 1::2] + lv[1::2, 1::2]) / 4
    m[..., 2] = np.clip(lv + 0.5, 0, 255); b[x:x + W * W * 4] = m.tobytes(); x += W * W * 4; W //= 2
assert x == len(b)
open(sys.argv[2], 'wb').write(b); print('%08X' % zlib.crc32(bytes(b)))
