# PES21 FX (21/12 q6o44g) NORMAL MAP de la cara de Messi SIN LOS PELOS DE LAS CEJAS en relieve: el face_nrm de Dream Patch trae
# cada pelo de la ceja (y un ondulado en el entrecejo) como relieve; con las cejas de hebras 3D eso queda como un "derretido" ondulado
# debajo de las hebras que agarra la luz ("residuos" del pelo viejo, Agustin 21/12 02:25). Se alisa SOLO ahi (los trazos que marca el
# alfa de face_bsm_alp, dilatados, y el entrecejo): queda la forma grande (arco de la ceja, pliegue del entrecejo) y los poros del juego
# ponen el grano fino. El resto del normal no se toca.
# Uso: python nrm_cejas25.py face_nrm.png face_bsm_alp.ftex plantilla.ftex salida.ftex
import sys, numpy as np, cv2
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/ojos'); import ftexio, ftex
from PIL import Image
NRM, ALPF, TPL, DST = sys.argv[1:5]
n = np.asarray(Image.open(NRM).convert('RGBA')).astype(np.float32) / 255; TS = n.shape[0]
_, fa = ftexio.load(ALPF); A = cv2.resize(fa[..., 3].astype(np.float32) / 255, (TS, TS))
U, V = np.meshgrid((np.arange(TS) + 0.5) / TS, (np.arange(TS) + 0.5) / TS)
box = cv2.GaussianBlur(((U > .28) & (U < .72) & (V > .262) & (V < .350)).astype(np.float32), (0, 0), TS * 0.006)
strokes = np.clip((cv2.GaussianBlur(A, (0, 0), TS * 0.003) - 0.02) / 0.08, 0, 1)
strokes = cv2.GaussianBlur(cv2.dilate(strokes, np.ones((15, 15), np.uint8)), (0, 0), TS * 0.004) * box
glab = np.clip(1 - ((U - 0.5) / 0.045) ** 2 - ((V - 0.335) / 0.05) ** 2, 0, 1); glab = cv2.GaussianBlur(np.clip(glab * 2, 0, 1), (0, 0), TS * 0.006)
m = np.clip(np.maximum(strokes, glab) * 1.2, 0, 0.92)
xy = n[..., :2] * 2 - 1; lo = cv2.GaussianBlur(xy, (0, 0), TS * 0.0035)
xy2 = xy * (1 - m[..., None]) + lo * m[..., None]
out = np.asarray(Image.open(NRM).convert('RGBA')).copy(); out[..., :2] = np.clip(np.round((xy2 * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)
Image.fromarray(out).save(DST.rsplit('.', 1)[0] + '.png')
f = ftex.Ftex(open(TPL, 'rb').read()); ftexio.save(f, out, DST, fmt=11)
c = (slice(int(.23 * TS), int(.40 * TS)), slice(int(.27 * TS), int(.73 * TS))); vis = lambda a: np.concatenate([a[c][..., :2], np.full(a[c].shape[:2] + (1,), 255, np.uint8)], -1)
Image.fromarray(np.concatenate([vis(np.asarray(Image.open(NRM).convert('RGBA'))), vis(out)], 0)).save(DST.rsplit('.', 1)[0] + '_antes_despues.png')
print('mascara > 0.5: %.2f %% de la textura' % (100 * (m > 0.5).mean()))
