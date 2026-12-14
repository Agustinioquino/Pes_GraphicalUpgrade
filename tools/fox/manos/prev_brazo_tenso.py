# Brazo: normal de reposo y normal tenso (06/12 16:14 Agustin: "que el brazo tambien tenga un normal asi, dos: uno de reposo y otro
# presionado"), con la transicion. Tenso = el mismo relieve real del brazo con la banda de 1.5-9 mm (venas, tendones, separacion de
# musculos) x (1 + GAN) y un poco mas de brillo en lo que sobresale (piel tirante); lo fino (poros) no cambia.
# uso: python3 prev_brazo_tenso.py <salida.png> <tono> [S]
import sys, os
OUTP, TONO = sys.argv[1], sys.argv[2]; SZ = int(sys.argv[3]) if len(sys.argv) > 3 else 520
src = open('/home/user/w/scripts/prev_cost.py').read().split("H = frame(os.environ")[0]
src = src.replace("OUT, TONE = sys.argv[1], sys.argv[2]", "OUT, TONE = OUTP, TONO").replace("int(sys.argv[3]) if len(sys.argv) > 3 else 560", "SZ")
exec(compile(src, 'prev_cost', 'exec'))
from scipy.ndimage import gaussian_filter
GAN = float(os.environ.get('GAN', '1.3'))
a = NRM_NEW; x = a[..., 0] * 2 - 1; y = a[..., 1] * 2 - 1; z = np.sqrt(np.clip(1 - x * x - y * y, 0.04, 1)); sx = x / z; sy = y / z
Z4 = np.load('/home/user/w/tex/bake4k_o7.npz'); arm = np.zeros((4096, 4096), bool); m3 = Z4['owner'] == 3; arm[Z4['ys'][m3].astype(int), Z4['xs'][m3].astype(int)] = True
armf = arm.reshape(2048, 2, 2048, 2).any((1, 3)).astype(np.float64)
def band(s):
    d1 = np.maximum(gaussian_filter(armf, 3.0), 1e-4); d2 = np.maximum(gaussian_filter(armf, 20.0), 1e-4)
    return (gaussian_filter(s * armf, 3.0) / d1 - gaussian_filter(s * armf, 20.0) / d2) * armf
bx, by = band(sx), band(sy)
def nrm_at(k):
    ox = sx + k * GAN * bx; oy = sy + k * GAN * by; n = np.stack([ox, oy, np.ones_like(ox)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    o = a.copy(); o[..., 0] = n[..., 0] * 0.5 + 0.5; o[..., 1] = n[..., 1] * 0.5 + 0.5; return o
np.save('/home/user/w/arrugas/arm_tenso_band.npy', np.stack([bx, by]).astype(np.float16))
am = Mesh('/home/user/w/out6b/arm.fmdl', 0); keep = (am.P[am.faces][:, :, 0] > 0).all(1); am.faces = am.faces[keep]
part = (am.P, am.N, am.T, am.UV, am.faces, am.P, am.N, am.T); sel = np.nonzero(am.P[:, 0] > 0)[0]
ax = am.P[sel]; c0 = ax.mean(0); w, v = np.linalg.eigh(np.cov((ax - c0).T)); axis = v[:, 2]
views = []
for nm_, d in (('antebrazo, lado de adentro', np.array([0, 0, -1.0])), ('antebrazo, lado de afuera', np.array([0, 0, 1.0]))):
    d = d - (d @ axis) * axis; d /= np.linalg.norm(d); R = look(d, up=tuple(-axis if axis[1] < 0 else axis)); q = ax @ R.T
    lo = q[:, 1] < np.percentile(q[:, 1], 55); cc = 0.5 * (q[lo].min(0) + q[lo].max(0)); sc = 0.95 * SZ / np.ptp(q[lo][:, 1])
    views.append((nm_, R, cc, sc))
ks = [(0.0, 'reposo'), (0.5, 'medio'), (1.0, 'tenso')]
im = Image.new('RGB', (SZ * len(ks) * len(views), SZ + 30), (20, 20, 24)); dr = ImageDraw.Draw(im)
for i, (nm_, R, cc, sc) in enumerate(views):
    for j, (k, lab) in enumerate(ks):
        im.paste(draw_micro(part, R, SZ, cc, sc, True, (-0.75, 0.3, -0.45), nrm_at(k)), ((i * len(ks) + j) * SZ, 30)); dr.text(((i * len(ks) + j) * SZ + 8, 8), '%s: %s (tono %s)' % (nm_, lab, TONO), fill=(255, 255, 255))
im.save(OUTP); print('ok', OUTP)
