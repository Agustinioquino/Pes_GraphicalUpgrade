# PES21 FX (21/12 q6o44g) SOMBRAS PINTADAS FUERA de la textura de la cara de Messi (face_bsm_alp): la foto de la que salio la textura
# traia la luz del estudio horneada (cuencas de los ojos, parpado de arriba bajo la ceja, ojeras y el costado de la nariz desde el
# lagrimal) y en el juego / la vista previa se SUMA a la sombra real del sol y del cielo: cuencas negras ("residuos de sombra").
# Agustin 21/12 02:25: "parece que quedaron residuos de la sombra ... las sombras en la cara"; 02:26 "las sombras en la cuenca de la nariz".
# Se saca solo la parte de BAJA frecuencia (> ~2 mm) de la oscuridad en esas zonas, llevandola al brillo de la piel de alrededor
# (mejilla / frente / dorso de la nariz); poros, arrugas, la linea de las pestanas, los orificios de la nariz y el color propio
# (parpado mas rosado) quedan. El alfa (trazos de pelo) no se toca.
# Uso: python delight25.py entrada.ftex salida.ftex [fuerza=0.85]
import sys, zlib, numpy as np, cv2
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/ojos'); import ftexio
from PIL import Image
SRC, DST = sys.argv[1], sys.argv[2]; K = float(sys.argv[3]) if len(sys.argv) > 3 else 0.85
f, im = ftexio.load(SRC); TS = im.shape[0]
lin = (im[..., :3].astype(np.float32) / 255) ** 2.2; Y = lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)
U, V = np.meshgrid((np.arange(TS) + 0.5) / TS, (np.arange(TS) + 0.5) / TS)
def ell(u0, v0, ru, rv): return np.clip(1 - ((U - u0) / ru) ** 2 - ((V - v0) / rv) ** 2, 0, 1)
def seg(a, b, r):                                     # banda alrededor del segmento a-b (radio r en UV)
    a = np.array(a); b = np.array(b); d = b - a; t = np.clip(((U - a[0]) * d[0] + (V - a[1]) * d[1]) / (d @ d), 0, 1)
    return np.clip(1 - np.hypot(U - a[0] - t * d[0], V - a[1] - t * d[1]) / r, 0, 1)
EYES = ((0.392, 0.371), (0.610, 0.371))
zone = np.zeros_like(U)
for (eu, ev), s in zip(EYES, (1, -1)):
    zone = np.maximum(zone, np.clip(ell(eu, ev - 0.004, 0.092, 0.058) * 2.2, 0, 1))                # cuenca entera: bajo la ceja hasta la ojera
    zone = np.maximum(zone, seg((eu + s * 0.058, ev + 0.004), (0.5 - s * 0.030, 0.478), 0.030))      # lagrimal -> costado de la nariz
zone = cv2.GaussianBlur(zone.astype(np.float32), (0, 0), TS * 0.008)
# piel "limpia" para medir: sin trazos de pelo (alfa), sin la ranura del ojo ni los orificios (muy oscuros)
ALF = im[..., 3].astype(np.float32) / 255
Ybig = cv2.GaussianBlur(Y, (0, 0), TS * 0.05)
Yf = cv2.GaussianBlur(Y, (0, 0), TS * 0.003)
dark = (Y < 0.55 * Yf) | (Y < 0.22 * Ybig)              # solo lo FINO y oscuro (linea de pestanas, ranura, arrugas) o muy oscuro (orificios)
w0 = ((ALF < 0.15) & ~cv2.dilate(dark.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)).astype(np.float32)
def wblur(A, w, s): return cv2.GaussianBlur(A * w, (0, 0), s) / np.maximum(cv2.GaussianBlur(w, (0, 0), s), 1e-6)
Ylo = wblur(Y, w0, TS * 0.005)                           # brillo local (~2 mm) de la piel
# referencia = la piel de ALREDEDOR de la zona (fuera de ella), llevada adentro de fino a grueso
wr = w0 * (1 - np.clip(zone * 1.6, 0, 1)); ref = np.zeros_like(Y); got = np.zeros_like(Y)
for sg in (0.012, 0.025, 0.05, 0.1):
    ws = cv2.GaussianBlur(wr, (0, 0), TS * sg); cs = cv2.GaussianBlur(Y * wr, (0, 0), TS * sg) / np.maximum(ws, 1e-6)
    k = np.clip(ws / 0.15, 0, 1) * (1 - got); ref += cs * k; got += k
ref /= np.maximum(got, 1e-6)
gain = np.clip(ref / np.maximum(Ylo, 1e-4), 1.0, 1.9) ** K
gain = cv2.GaussianBlur(gain, (0, 0), TS * 0.003)
# en la linea de pestanas / ranura / orificios (oscuro de verdad) el aumento baja a un tercio: no se lavan
keepd = cv2.GaussianBlur(cv2.dilate(dark.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 3)
g = 1 + (gain - 1) * zone * (1 - 0.67 * keepd)
out = np.clip(lin * g[..., None], 0, 1) ** (1 / 2.2)
im2 = im.copy(); im2[..., :3] = np.round(out * 255).astype(np.uint8)
ftexio.save(f, im2, DST, fmt=f.fmt, mipcount=len(f.mips))
Image.fromarray(im2).save(DST.rsplit('.', 1)[0] + '_vista.png')
c = (slice(int(.29 * TS), int(.54 * TS)), slice(int(.27 * TS), int(.73 * TS)))
Image.fromarray(np.concatenate([im[c][..., :3], im2[c][..., :3]], 0)).save(DST.rsplit('.', 1)[0] + '_antes_despues.png')
Image.fromarray((np.clip(g[c] - 1, 0, 1) * 255).astype(np.uint8)).save(DST.rsplit('.', 1)[0] + '_ganancia.png')
print('ganancia p50/p95/max en la zona', np.percentile(g[zone > 0.5], [50, 95, 100]).round(3))
