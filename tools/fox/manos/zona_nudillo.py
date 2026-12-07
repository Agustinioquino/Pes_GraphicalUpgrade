# Zona de piel estirada sobre los nudillos con el puno cerrado (07/12, Agustin marco los nudillos: "mejorar la calidad y el equilibrio de
# color en las partes de cortes"). Por vertice: estiramiento lineal maximo de la piel en el puno (VS replicado, modo completo) promediado
# en la malla soldada; 0 hasta x1.25, 1 desde x1.9. Se hornea en el canal R (x) de pes_veins_arm.dds en los texeles de la mano (ahi
# R / G eran 128 planos: la mano no usa el relieve de venas de esa textura); el PS (aa7d) lo multiplica por el cierre del dedo (v1.x).
# uso: zona_nudillo.py <pes_veins_arm.dds vivo> <salida .dds>
import sys, os, numpy as np
sys.path.insert(0, '/home/user/w/scripts')
from scipy.spatial import cKDTree
SRC, DST = sys.argv[1], sys.argv[2]
FIST = {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}
zones = {}
for h in ('l', 'r'):
    os.environ['HAND'] = '/home/user/w/out7/hand_%s.fmdl' % h; os.environ['DDS'] = '/mnt/project-files/instalar/20261207_manos_datos/nuevo/pes_hand_%s.dds' % h
    g = {}; exec(open('/home/user/w/scripts/sim_vs_mano.py').read().split("if __name__")[0], g)
    P, F_, nv = g['P'], g['m']['faces'], g['nv']
    Mp = g['pose_mats'](g['H'], 1.0, FIST); A, _ = g['run'](Mp, 'completo')
    e1 = P[F_[:, 1]] - P[F_[:, 0]]; e2 = P[F_[:, 2]] - P[F_[:, 0]]; f1 = A[F_[:, 1]] - A[F_[:, 0]]; f2 = A[F_[:, 2]] - A[F_[:, 0]]
    s = np.linalg.svd(np.stack([f1, f2], 2) @ np.linalg.pinv(np.stack([e1, e2], 2)), compute_uv=False)[:, 0]
    _, wi = np.unique(np.round(P, 5), axis=0, return_inverse=True); wi = wi.ravel(); nw = wi.max() + 1
    vs = np.zeros(nw); vc = np.zeros(nw)
    for k in range(3): np.add.at(vs, wi[F_[:, k]], s); np.add.at(vc, wi[F_[:, k]], 1)
    v = vs / np.maximum(vc, 1)
    E = np.unique(np.sort(np.concatenate([wi[F_[:, [0, 1]]], wi[F_[:, [1, 2]]], wi[F_[:, [2, 0]]]]), 1), axis=0)
    for _ in range(4):   # suavizado en la malla soldada (sin escalones entre triangulos)
        a = np.zeros(nw); c = np.zeros(nw); np.add.at(a, E[:, 0], v[E[:, 1]]); np.add.at(a, E[:, 1], v[E[:, 0]]); np.add.at(c, E[:, 0], 1); np.add.at(c, E[:, 1], 1)
        v = 0.5 * v + 0.5 * a / np.maximum(c, 1)
    t = np.clip((v - 1.25) / 0.65, 0, 1); t = t * t * (3 - 2 * t)
    Pw = np.zeros((nw, 3)); Pw[wi] = P
    zones[h] = (Pw, t); print('mano', h, 'vertices con zona > 0.3: %d, > 0.7: %d' % ((t > 0.3).sum(), (t > 0.7).sum()))
np.savez('/tmp/zona_nudillo.npz', **{'P' + k: v[0] for k, v in zones.items()}, **{'t' + k: v[1] for k, v in zones.items()})
raw = bytearray(open(SRC, 'rb').read()); hdr = 148 if raw[84:88] == b'DX10' else 128; S = 2048
img = np.frombuffer(bytes(raw), np.uint8, S * S * 4, hdr).reshape(S, S, 4).copy()
Z = np.load('/home/user/w/tex/bake4k_o7.npz')
key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2; _, first = np.unique(key, return_index=True)
ys = Z['ys'][first].astype(np.int64) // 2; xs = Z['xs'][first].astype(np.int64) // 2; own = Z['owner'][first]; P = Z['P'][first].astype(np.float64)
done = np.zeros((S, S), bool)
for o in (1, 2):
    sel = own == o; Ps = P[sel]
    # que mano es cada owner: la de vertices mas cerca
    dl = cKDTree(zones['l'][0]).query(Ps[:200])[0].mean(); dr = cKDTree(zones['r'][0]).query(Ps[:200])[0].mean(); h = 'l' if dl < dr else 'r'
    Pw, t = zones[h]; d, j = cKDTree(Pw).query(Ps, k=6); w = 1.0 / np.maximum(d, 1e-5) ** 2; z = (t[j] * w).sum(1) / w.sum(1)
    img[ys[sel], xs[sel], 0] = np.clip(np.round(128 + z * 127), 128, 255).astype(np.uint8); done[ys[sel], xs[sel]] = True
    print('owner', o, '= mano', h, 'texeles con zona > 0.3:', int((z > 0.3).sum()))
# relleno hacia afuera de la mano (12 texeles) con la zona, sin tocar otras islas
from scipy.ndimage import distance_transform_edt
anyc = np.zeros((S, S), bool); anyc[Z['ys'].astype(np.int64) // 2, Z['xs'].astype(np.int64) // 2] = True
dd, (fy, fx) = distance_transform_edt(~done, return_indices=True); pad = (dd <= 12) & ~anyc
img[pad, 0] = img[fy[pad], fx[pad], 0]
# mips por caja
out = bytearray(raw[:hdr]); im = img.astype(np.float32); lv = 0
while True:
    out += np.clip(np.round(im), 0, 255).astype(np.uint8).tobytes(); lv += 1
    if im.shape[0] <= 1: break
    im = (im[0::2, 0::2] + im[1::2, 0::2] + im[0::2, 1::2] + im[1::2, 1::2]) * 0.25
assert len(out) == len(raw), (len(out), len(raw))
open(DST, 'wb').write(out); print('ok', DST, 'mips', lv)
