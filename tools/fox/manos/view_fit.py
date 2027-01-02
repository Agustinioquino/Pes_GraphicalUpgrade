# vista del ajuste: escaneo (gris) y nuestra mano en la pose ajustada (naranja), dorso / palma / costado
import sys; sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso'); sys.argv = sys.argv[:1] + ['/home/user/w/out4/hand_l.fmdl', '/home/user/w/scan/hand.npz', '/tmp/_nofit.npz']
import numpy as np
exec(open('/home/user/w/scan/fit_hand.py').read().split('# ---------------------------------------------------------------- inicio')[0])
from uvbake import rasterize
from render import look
from PIL import Image, ImageDraw
fz = np.load('/home/user/w/scan/fit_hand.npz'); x = fz['x']; mir = bool(fz['mirror'])
SVc = SV.copy()
if mir: SVc[:, 0] *= -1
X, _ = pose(x); OF = np.asarray(m['faces']).reshape(-1, 3)
SFc = SF[:, ::-1] if mir else SF
def shade(parts, R, S, c, sc, L=(-0.4, 0.5, -0.75)):
    tris = []; cols = []; nrm = []
    for V, F, col in parts:
        n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        q = V @ R.T; sp = np.stack([(q[:, 0] - c[0]) * sc + S / 2, S / 2 - (q[:, 1] - c[1]) * sc, -(q[:, 2] - c[2])], 1)
        tris.append(sp[F]); nrm.append(n @ R.T); cols.append(np.repeat(np.array(col)[None], len(F), 0))
    tris = np.concatenate(tris); nrm = np.concatenate(nrm); cols = np.concatenate(cols)
    idv, _, _ = rasterize(S, S, tris, '/tmp/_vf'); m_ = idv >= 0
    nv = nrm[idv[m_]]; nv[nv[:, 2] > 0] *= -1
    Lv = np.array(L) / np.linalg.norm(L); d_ = np.clip(nv @ Lv, 0, 1) * 0.85 + 0.12
    img = np.full((S, S, 3), 0.12); img[m_] = d_[:, None] * cols[idv[m_]]
    return Image.fromarray((np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
S = 520; _, _, Vt = np.linalg.svd(SVc - SVc.mean(0), full_matrices=False)
tiles = []
for lab, dv in (('dorso', Vt[2]), ('palma', -Vt[2]), ('costado', Vt[1])):
    R = look(dv, up=Vt[0]); q = SVc @ R.T; c = 0.5 * (q.min(0) + q.max(0)); sc = 0.9 * S / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
    tiles.append((lab + ': escaneo', shade([(SVc, SFc, (0.85, 0.85, 0.85))], R, S, c, sc)))
    tiles.append((lab + ': nuestra mano ajustada', shade([(X, OF, (0.95, 0.62, 0.40))], R, S, c, sc)))
    tiles.append((lab + ': las dos', shade([(SVc, SFc, (0.85, 0.85, 0.85)), (X, OF, (0.95, 0.62, 0.40))], R, S, c, sc)))
Wi = Image.new('RGB', (S * 3, S * 3), (20, 20, 24)); dr = ImageDraw.Draw(Wi)
for k, (lab, im) in enumerate(tiles):
    Wi.paste(im, ((k % 3) * S, (k // 3) * S)); dr.text(((k % 3) * S + 6, (k // 3) * S + 6), lab, fill=(255, 255, 0))
Wi.save(sys.argv[0].replace('view_fit.py', '') + '/tmp_fit.png' if False else '/tmp/fit_hand.png'); print('ok')
