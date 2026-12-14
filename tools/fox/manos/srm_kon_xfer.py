"""(08/12 azl302) Agustin: "inspirate en el original", "no siempre el detalle es igual en todas las partes de la mano". arm_srm de la
mano y el brazo nuevos = el ORIGINAL de Konami llevado por 3D (kon_xfer.py): R con sus poros, arrugas de nudillos y pliegues pintados,
G con sus zonas. Unas: las de nuestra malla (mascara B de pes_limb_micro_m). Tambien deja la cavidad de Konami en nuestro atlas
(/tmp/kon_cav_2k.npy, 0..1) para las arrugas de flexion. uso: srm_kon_xfer.py <konami arm_srm.npy> <pes_limb_micro_m.dds> <salida.npy>"""
import sys, numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, binary_erosion, map_coordinates
ksr, mmp, dst = sys.argv[1:4]; S = 2048
k = np.load(ksr).astype(np.float64); X = np.load('/tmp/kon_xfer.npz'); ys, xs, uv, ow = X['ys'], X['xs'], X['uv'].astype(np.float64), X['owner']
px = uv[:, 0] * S - 0.5; py = uv[:, 1] * S - 0.5
used = np.zeros((S, S), bool); used[np.clip(np.round(py).astype(int), 0, S - 1), np.clip(np.round(px).astype(int), 0, S - 1)] = True
from scipy.ndimage import binary_closing
used = binary_closing(used, iterations=2); inner = binary_erosion(used, iterations=3)      # sin el contorno de las islas de Konami
idx = distance_transform_edt(~inner, return_distances=False, return_indices=True)
out = np.load(ksr).copy(); res = {}
for c in (0, 1):
    src = k[..., c][idx[0], idx[1]]; v = map_coordinates(src, [py, px], order=1, mode='nearest')
    img = np.full((S, S), np.nan); img[ys, xs] = v; res[c] = img
cov = ~np.isnan(res[0]); fi = distance_transform_edt(~cov, return_distances=False, return_indices=True)
raw = open(mmp, 'rb').read(); mm = np.frombuffer(raw, np.uint8, count=1024 * 1024 * 4, offset=128).reshape(1024, 1024, 4)
nail = np.asarray(Image.fromarray(mm[..., 2]).resize((S, S), Image.BILINEAR)).astype(float) / 255
R = res[0][fi[0], fi[1]]; G = res[1][fi[0], fi[1]]
np.save('/tmp/kon_cav_2k.npy', (np.clip((226.0 - R) / 202.0, 0, 1) * cov).astype(np.float32))
R = R * (1 - nail) + 242.0 * nail; G = G * (1 - nail) + 76.0 * nail
out[..., 0] = np.clip(np.round(R), 0, 255); out[..., 1] = np.clip(np.round(G), 0, 255); np.save(dst, out)
for nm, m in (('brazo', ow == 3), ('mano', ow != 3)): print('%s: R media %.1f desvio %.1f, G media %.1f' % (nm, out[ys[m], xs[m], 0].mean(), out[ys[m], xs[m], 0].std(), out[ys[m], xs[m], 1].mean()))
