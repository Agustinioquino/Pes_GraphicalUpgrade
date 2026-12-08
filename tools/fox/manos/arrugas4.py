# Arrugas de flexion de la mano (06/12 15:37 Agustin: "esas arrugas tienen que tener volumen, detalle en textura").
# Como los "wrinkle maps" de Jimenez (2011) / MetaHuman: mapas de altura por articulacion que se prenden segun cuanto se dobla cada una.
# Por dedo y articulacion (MCP, IFP, IFD; pulgar MCP, IF):
#  FLEX (al doblar): del lado de la palma el pliegue se hunde (0.55 mm), al lado salen 2-3 arrugas finas paralelas y la piel se junta en
#        rollos con volumen a los dos lados del pliegue (+0.7 mm, ~2 mm del pliegue). Del dorso la piel se estira (eso lo hace el shader:
#        aplana las arrugas del nudillo).
#  EXT (dedo derecho o para atras): del dorso las arrugas concentricas del nudillo se juntan y se hunden mas, con rollitos entre ellas.
#  PALMA (promedio de los MCP: puno / agarre): las lineas del corazon, cabeza y vida se hunden, rollos a los costados y arrugas finas.
#  TENAR (pulgar hacia la palma): la linea de la vida se hunde y la eminencia tenar se junta en pliegues finos.
# Salida (2048, atlas de Konami): por componente altura h (m) y pendientes hT, hB en el marco tangente (x = -dh/dT como el juego).
# uso: python3 arrugas.py <salida.npz>
import sys, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools')
sys.path.insert(0, '/home/user/repo/tools/torsobody'); sys.path.insert(0, '/home/user/repo/tools/fox/torso'); sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from detalle import Hand, MM, FING, ss, g, vnoise3, dist_poly
from coords import finger_coords
W = '/home/user/w/tex/'; OUT = sys.argv[1]; S = 2048
Z = np.load(W + 'bake4k_o7.npz'); K = np.load(W + 'det_cache.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64); P = Z['P'].astype(np.float64); N = Z['N'].astype(np.float64); Tg = Z['T'].astype(np.float64)
t3 = Tg[:, :3] - N * (Tg[:, :3] * N).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9)
b3 = np.cross(N, t3) * np.where(Tg[:, 3:4] < 0, -1.0, 1.0)
COMP = ['f0', 'f1', 'f2', 'e0', 'e1', 'e2', 'palma', 'tenar']   # f / e = flexion / extension de la articulacion 0 (MCP), 1, 2 del dedo del texel

def heights(hd, Pq, fi, fw, pal):
    """alturas (m) por componente en los puntos Pq: dict comp -> (n,)"""
    n = len(Pq); out = {c: np.zeros(n) for c in COMP}; Hh = hd.H
    # ---- dedos
    for k, f in enumerate(FING):
        sel = np.nonzero((fi == k) & (fw > 0.2))[0]
        if not len(sel): continue
        Q = Hh['segs'][f]; s, th, r, sg = finger_coords(Pq[sel], Q, Hh['palm'], lat=Hh['lat'])
        L = [float(np.linalg.norm(Q[i + 1] - Q[i])) for i in range(len(Q) - 2)]; jn = np.cumsum([0] + L)
        thd = th; arc = np.radians(thd) * r   # finger_coords ya da grados (0 = dorso)
        palmar = ss((np.abs(thd) - 80) / 35); dors = 1 - ss((np.abs(thd) - 50) / 25)
        nz = vnoise3(Pq[sel], 0.003, 11 + k); nz2 = vnoise3(Pq[sel], 0.0012, 21 + k)
        fade = np.clip(fw[sel] * 1.6 - 0.3, 0, 1)
        if f == 'thumb':
            jc = [(1.6 * MM, [-0.9, 1.0], 9.0), (jn[1], [-1.0, 1.1], 7.5)]          # (centro del pliegue, pliegues dobles, radio del nudillo)
        else:
            jc = [(0.45 * L[0] + 0.9 * MM, [-0.9, 0.9], 0.0), (jn[1], [-1.1, 0.9], 6.5), (jn[2], [-0.6], 4.2)]
        for j, (c, dbl, krad) in enumerate(jc):
            ax = (np.pi - np.abs(np.radians(thd))) * r / MM                       # distancia a lo ancho desde el centro de la cara palmar
            xd = (s - c) / MM + 0.30 * nz
            x = xd + 0.16 * ax ** 1.3 / 6.0     # los pliegues se curvan hacia la punta en los costados
            lat_env = palmar * (1 - ss((ax - 9.0) / 3.0))
            # FLEX: pliegues hondos (los de la piel real, dobles en la IFP), arrugas finas paralelas y rollos de piel con volumen
            out['f%d' % j][sel] += g(xd / 5.5) * lat_env * fade
            # EXT: dorso del nudillo (no hay en el MCP de los dedos: ahi el nudillo es la cabeza del metacarpiano)
            if krad > 0:
                y = arc / MM; re = np.sqrt((xd / 1.0) ** 2 + (y / 2.2) ** 2) + 0.35 * nz
                envk = g(re / (krad * 0.6)) * dors * (1 - ss((np.abs(y) - 6.0) / 2.0))
                out['e%d' % j][sel] += envk * fade
    # ---- palma
    pm = np.nonzero((fw < 0.7) & (pal > 0.25))[0]
    if len(pm):
        Q = hd.palm_uv(Pq[pm]); nz = vnoise3(Pq[pm], 0.004, 5) * 0.35; nz2 = vnoise3(Pq[pm], 0.0012, 6)
        wpal = ss((pal[pm] - 0.3) / 0.4) * (1 - ss((fw[pm] - 0.3) / 0.35))
        for k, (poly, dep, wid) in enumerate(hd.creases):
            if k == 3: continue   # la de la muneca va con la muneca, no con la mano
            d, al = dist_poly(Q + nz[:, None] * 0.6, poly); taper = ss(al / 0.10) * ss((1 - al) / 0.15)
            c_ = 'tenar' if k == 2 else 'palma'; out[c_][pm] = np.maximum(out[c_][pm], g(d / 9.0) * wpal)
    return out

res = {}
for o, sd in ((1, 'l'), (2, 'r')):
    hd = Hand('/home/user/w/out7/hand_%s.fmdl' % sd, sd == 'l'); sel = K['sel%d' % o]
    key = (ys[sel] // 2) * S + xs[sel] // 2; uq, first, inv = np.unique(key, return_index=True, return_inverse=True); cnt = np.bincount(inv).astype(float)
    def avg(A): return np.stack([np.bincount(inv, weights=A[:, i]) / cnt for i in range(A.shape[1])], 1)
    P2 = avg(P[sel]); T2 = avg(t3[sel]); B2 = avg(b3[sel]); T2 /= np.linalg.norm(T2, axis=1, keepdims=True); B2 /= np.linalg.norm(B2, axis=1, keepdims=True)
    fi = K['fi%d' % o][first]; fw = K['fw%d' % o][first]; pal = K['pal%d' % o][first]
    h0 = heights(hd, P2, fi, fw, pal)
    res[o] = dict(y=uq // S, x=uq % S, fi=fi, **{c: np.clip(h0[c], 0, 1) for c in COMP})
    print('mano', sd, {c: '%.2f' % h0[c].max() for c in COMP})
# mapas 2048: (C, 3, S, S) float16 + dedo por texel
# relieve REAL: el escaneo de Artec ya horneado (bake_scan.py): pendientes relativas y altura h (mm). Al doblar, los pliegues que la
# mano ya tiene se hunden mas (x PROF) y la piel entre ellos se abulta (rollos = lo hundido difundido ~1.5 mm, con volumen)
from scipy.ndimage import gaussian_filter
import os
PROF = float(os.environ.get('PROF', '1.6')); ROLL = float(os.environ.get('ROLL', '0.9'))
sx = np.zeros((S, S), np.float32); sy = np.zeros((S, S), np.float32); hh = np.zeros((S, S), np.float32); cov = np.zeros((S, S), np.float32)
# (08/12 azl302, Agustin: "las arrugas estan mal tambien son feas", "inspirate en el original") el relieve que se hunde al doblar ya
# no es el del escaneo (blando, con rizado) ni uno modelado (arrugas3.py): es la cavidad que el ORIGINAL de Konami trae pintada
# (arrugas de nudillos, pliegues de los dedos y de la palma), llevada por 3D a la mano nueva (hq/srm_kon_xfer.py -> kon_cav_2k.npy)
cav = gaussian_filter(np.load('/tmp/kon_cav_2k.npy').astype(np.float32), 0.8)
Zm = np.load(W + 'bake4k_o7.npz'); mh = Zm['owner'] != 3; cov[Zm['ys'][mh].astype(int) // 2, Zm['xs'][mh].astype(int) // 2] = 1
hh = -float(os.environ.get('CAVMM', '0.6')) * np.clip(cav - 0.12, 0, 1) * cov      # mm; el grano de los poros (cav < 0.06) no cuenta
den = np.maximum(gaussian_filter(cov, 7.0), 1e-4)
deep = np.clip(-hh, 0, 1.2) * cov; roll = gaussian_filter(deep, 7.0) / den - deep          # mm: + entre pliegues, - en el fondo
hE = (-PROF * deep + ROLL * np.clip(roll, -0.2, 1.0)) * 1e-3 * cov                         # m
M = np.zeros((len(COMP), 3, S, S), np.float16); FI = np.full((S, S), -1, np.int8)
for o in (1, 2):
    R = res[o]; FI[R['y'], R['x']] = R['fi']
    for ci, c in enumerate(COMP):
        e = R[c].astype(np.float32); yy, xx = R['y'], R['x']
        M[ci, 0, yy, xx] = e * hE[yy, xx]; M[ci, 1, yy, xx] = -e * PROF * sx[yy, xx]; M[ci, 2, yy, xx] = -e * PROF * sy[yy, xx]
np.savez_compressed(OUT, M=M, FI=FI, comp=np.array(COMP))
print('ok, hundido max %.2f mm, rollo max %.2f mm' % (deep.max() * PROF, roll.max() * ROLL))
