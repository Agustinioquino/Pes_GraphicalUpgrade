# textura del brazo de Messi: piel nueva de TorsoBody (arm_3, poros, venas, unas) llevada al tono de Messi + su tatuaje como TINTA
# (capa multiplicativa sacada de su textura vieja, solo donde hay tinta, suavizada 1 px como tinta bajo la piel)
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from lab import rgb2lab, lab2rgb
N = 2048
m = np.array(Image.open('../arm_bsm_messi.png').convert('RGB').resize((N, N), Image.BICUBIC)).astype(np.float32) / 255
b = np.load('arm_3_bsm.npy')[..., :3].astype(np.float32) / 255
reg = (slice(int(0.15 * N), int(0.55 * N)), slice(int(0.58 * N), int(0.88 * N)))
dl = rgb2lab(m[reg].reshape(-1, 3)).mean(0) - rgb2lab(b[reg].reshape(-1, 3)).mean(0); print('corrimiento Lab', dl.round(2))
bl = lab2rgb(rgb2lab(b) + dl).astype(np.float32)
def blur(a, s): return np.stack([gaussian_filter(a[..., k], s) for k in range(a.shape[-1])], -1)
# piel de referencia = la piel NUEVA (bl) con la luz de fondo de la textura de Messi: ganancia muy ancha (60 px) medida solo en pixeles
# que son piel segun el color de su piel sin tatuar (Lab 46 / 12.7 / 12.7), asi la tinta densa no ensucia la referencia
lm = rgb2lab(m)
wsk = (np.clip(1 - (np.hypot(lm[..., 1] - 12.7, lm[..., 2] - 12.7) - 3) / 3, 0, 1) * np.clip((lm[..., 0] - 38) / 4, 0, 1)).astype(np.float32)
g = blur(m * wsk[..., None], 60) / (blur(bl * wsk[..., None], 60) + 1e-4)
gw = gaussian_filter(wsk, 60)[..., None]
g = np.clip(g, 0.6, 1.4); k = np.clip(gw / 0.06, 0, 1); k = k * k * (3 - 2 * k); g = 1.0 + (g - 1.0) * k   # sin borde donde casi no hay piel de referencia
skin = blur(bl, 2) * g
ls = rgb2lab(skin); dC = np.hypot(lm[..., 1] - ls[..., 1], lm[..., 2] - ls[..., 2])
T = np.clip(m / (skin + 1e-4), 0, 1.05)
# mascara de tinta: lo que esta claramente por debajo de la piel, crecida y suavizada; solo arriba (brazo) y donde hay algo de tinta
mask = np.clip((1 - T.mean(-1) - 0.04) / 0.10, 0, 1); mask = np.maximum(mask, np.clip((dC - 6) / 6, 0, 1))
mask = gaussian_filter(np.clip(gaussian_filter(mask, 2) * 2.0, 0, 1), 1.0)
mask *= np.clip((0.655 - np.arange(N)[:, None] / N) / 0.01, 0, 1)   # solo el brazo (las manos quedan con la piel nueva)
Ti = blur(T, 0.9)                                                  # tinta bajo la piel: borde blando
Ti = Ti * 0.92 + Ti.mean(-1, keepdims=True) * 0.08                 # un poco menos saturada (tinta curada)
out = bl * (1 - mask[..., None] + mask[..., None] * Ti)
out = np.clip(out, 0, 1)
np.save('arm_messi_out.npy', (out * 255 + 0.5).astype(np.uint8))
Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save('arm_bsm_messi_nuevo.png')
Image.fromarray((mask * 255).astype(np.uint8)).resize((1024, 1024)).save('mascara_tinta.png')
cmp = np.concatenate([m[:1100, :1024], out[:1100, :1024]], 1)
Image.fromarray((cmp * 255).astype(np.uint8)).resize((1024, 550)).save('comparar_brazo.jpg')
Image.fromarray((np.concatenate([m[300:812, 300:812], out[300:812, 300:812]], 1) * 255).astype(np.uint8)).save('comparar_brazo_cerca.jpg')
