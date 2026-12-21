# PES21 FX (21/12 q6o44g) CEJAS PINTADAS mas suaves en la textura de la cara de Messi (face_bsm_alp), como hace FC con el pelo de
# hebras: la pintura queda como una sombra suave debajo (30 % de lo que oscurecia) y el pelo lo ponen las hebras 3D.
# Agustin 21/12 02:05: "podrias bajarle en la textura face bsm las cejas para q no se vean tanto en la textura como hace fc con las
# texturas pintadas y el pelo en hebras?"
# Parte de la textura VIVA del juego (Dream Patch 21 Faces\...\7511\sourceimages\#windx11\face_bsm_alp.ftex, CRC 072C4FDF).
# Uso: python cejas_tex25.py vivo.ftex salida.ftex [deja=0.30]
import sys, numpy as np, cv2, zlib
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/ojos'); import ftexio
from PIL import Image
SRC, DST = sys.argv[1], sys.argv[2]; KEEP = float(sys.argv[3]) if len(sys.argv) > 3 else 0.30
f, im = ftexio.load(SRC); rgb = im[..., :3].astype(np.float32); TS = rgb.shape[0]
L = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
U, Vv = np.meshgrid((np.arange(TS) + 0.5) / TS, (np.arange(TS) + 0.5) / TS); box = lambda u0, u1, v0, v1: ((U > u0) & (U < u1) & (Vv > v0) & (Vv < v1))
reg = cv2.GaussianBlur(box(.29, .71, .268, .345).astype(np.float32), (0, 0), 12)
skin = cv2.GaussianBlur(np.where(L > 110, L, np.median(L[L > 110])).astype(np.float32), (0, 0), 40); dens = np.clip((skin - L) / (0.42 * skin), 0, 1)
# mascara = los trazos de pelo que marca el ALFA de la textura (Agustin 02:08), solo en la zona de las cejas: no toca parpados ni frente
ALF = im[..., 3].astype(np.float32) / 255
m = np.clip((cv2.GaussianBlur(ALF, (0, 0), 5) - 0.03) / 0.10, 0, 1) * np.clip((cv2.GaussianBlur(dens, (0, 0), 5) - 0.05) / 0.10, 0, 1)
m = cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5), np.uint8)), (0, 0), 4) * reg
# piel de relleno: promedio pesado por "no es pelo", de fino a grueso (como tex_cara.py)
w0 = ((1 - np.clip(cv2.dilate(dens, np.ones((7, 7), np.uint8)) / 0.10, 0, 1)) ** 2 * (L > 95)).astype(np.float32); fill = np.zeros_like(rgb); got = np.zeros(L.shape, np.float32)
for sg in (10, 25, 60, 140):
    ws = cv2.GaussianBlur(w0, (0, 0), sg); cs = cv2.GaussianBlur(rgb * w0[..., None], (0, 0), sg) / np.maximum(ws[..., None], 1e-6)
    k = np.clip(ws / 0.12, 0, 1) * (1 - got); fill += cs * k[..., None]; got += k
fill = fill / np.maximum(got[..., None], 1e-6)
hp = rgb - cv2.GaussianBlur(rgb, (0, 0), 3); y0, x0 = int(.20 * TS), int(.42 * TS); patch = hp[y0:y0 + 128, x0:x0 + 128]   # grano de la frente
til = np.tile(np.concatenate([np.concatenate([patch, patch[:, ::-1]], 1), np.concatenate([patch[::-1], patch[::-1, ::-1]], 1)], 0), (TS // 256 + 1, TS // 256 + 1, 1))[:TS, :TS]
clean = fill + til * 0.6
# queda KEEP de la oscuridad de la ceja pintada (sombra suave bajo las hebras), sin los trazos finos
soft = cv2.GaussianBlur(rgb, (0, 0), 3.0)
base = clean + (soft - clean) * KEEP
new = rgb * (1 - m[..., None]) + base * m[..., None]
out = im.copy(); out[..., :3] = np.clip(new + 0.5, 0, 255).astype(np.uint8)
bm = (dens > 0.45) & (m > 0.8)
print('ceja pintada: color antes %s -> ahora %s | pixeles cambiados %.1f %%' % (rgb[bm].mean(0).round(), new[bm].mean(0).round(), 100 * (np.abs(out[..., :3].astype(int) - im[..., :3]).max(-1) > 2).mean()))
ftexio.save(f, out, DST, fmt=f.fmt, mipcount=len(f.mips))
b = open(DST, 'rb').read(); print('%s %d bytes CRC %08X' % (DST, len(b), zlib.crc32(b) & 0xffffffff))
c = lambda a: a[int(.24 * TS):int(.37 * TS), int(.26 * TS):int(.74 * TS), :3]
Image.fromarray(np.vstack([c(im), c(out)])).save(DST.rsplit('.', 1)[0] + '_cejas_antes_despues.png')
Image.fromarray(out).save(DST.rsplit('.', 1)[0] + '_vista.png')
