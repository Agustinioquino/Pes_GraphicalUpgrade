# Unas pintadas de nuevo (06/12 15:04, Agustin: "el menique la una esta mal posicionada y deformada, las demas tienen esa parte
# blanca al reves"; foto de una real: lunula clara en la BASE junto a la cuticula, cuerpo rosado, borde libre fino en la punta).
# La una se define en 3D sobre la falange distal (detalle.Hand.nail_coords: u a lo ancho, v 0 = cuticula .. 1 = punta) y con ESA
# misma forma se hacen el color, el relieve del normal y la mascara B del microdetalle: no puede haber desplazamiento entre ellos,
# ni cortes donde la una cruza una costura del UV (todo sale de la posicion 3D del texel).
#  1. se borra la una pintada de TorsoBody (cae corrida y mas chica): piel del anillo de alrededor llevada por cercania en 3D
#  2. una nueva: lecho rosado, lunula en la base, banda del final, borde libre fino, cuticula, pliegues laterales
#  3. relieve: placa apenas hundida entre los pliegues de la base y los costados, surco fino en el contorno, borde libre con escalon
# uso: python3 unas_pint.py <dir v1 (arm_N_bsm_2k.npy)> <dir salida>
import sys, os, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools')
sys.path.insert(0, '/home/user/repo/tools/torsobody'); sys.path.insert(0, '/home/user/repo/tools/fox/torso'); sys.path.insert(0, '/home/user/w/tools')
sys.path.insert(0, '/home/user/repo/tools/fox')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from detalle import Hand, MM, FING, ss, g, vnoise3
from scipy.spatial import cKDTree
W = '/home/user/w/tex/'; IN, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
S = 2048
LUNF = dict(thumb=1.0, index=0.85, middle=0.8, ring=0.7, pinky=0.5)
ZIN, ZOUT = float(os.environ.get('ZIN', '1.6')) * MM, float(os.environ.get('ZOUT', '3.0')) * MM      # borrado de la una vieja
Z = np.load(W + 'bake4k.npz'); K = np.load(W + 'det_cache.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64); P = Z['P'].astype(np.float64); N = Z['N'].astype(np.float64); Tg = Z['T'].astype(np.float64)
t3 = Tg[:, :3] - N * (Tg[:, :3] * N).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9)
b3 = np.cross(N, t3) * np.where(Tg[:, 3:4] < 0, -1.0, 1.0)
def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def lin2srgb(c): c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
def lum(c): return c @ np.array([0.2126, 0.7152, 0.0722])

def nail_fields(hd, f, Pq):
    """campos de la una del dedo f en los puntos Pq: din (m, < 0 adentro), dz (para borrar la vieja), u, v, d_tip, out, alto h (m)"""
    c = nail_coords_f(hd, Pq, f); n = hd.nail[f]
    sp = c['sp']; Lv = np.maximum(n['s1'] - sp, 1e-4)
    u = c['u']; v = c['v']; out = c['out']
    d_tip = (v - (1.0 - 0.05 * np.clip(u, -1, 1) ** 2)) * Lv
    r = c['rc']   # esquinas de la punta redondeadas (propias de cada una)
    din = np.where((out > -r) & (d_tip > -r), np.hypot(np.maximum(out + r, 0), np.maximum(d_tip + r, 0)) - r, np.maximum(out, d_tip))
    ok = c['front'] & (c['s'] > c['s0'] - 7 * MM)
    din = np.where(ok, din, 0.02); dz = np.where(ok, np.maximum(out, d_tip - 1.2 * MM), 0.02)
    # relieve (m)
    wf = 1 - ss((v - 0.55) / 0.35)                      # pliegues de la base y los costados (hacia la punta la placa queda al ras)
    ins = ss(-din / (0.30 * MM))
    h = -0.09 * MM * ins * wf                            # placa apenas mas baja que los pliegues
    h += 0.07 * MM * c['cv'] * ins * np.clip(1 - u * u, 0, 1)      # placa combada a lo ancho
    h += -0.045 * MM * g(out / (0.26 * MM)) * wf * (d_tip < 0)          # surco del contorno
    h += 0.05 * MM * g((out - 0.8 * MM) / (0.5 * MM)) * wf * (d_tip < 0) * (out > 0)   # pliegue proximal / lateral apenas hinchado
    tip = (d_tip > 0) & (np.abs(u) < 1.05)
    h += -0.13 * MM * ss(d_tip / (0.22 * MM)) * (1 - ss((d_tip - 0.3 * MM) / (1.4 * MM))) * tip * ss((1.05 - np.abs(u)) / 0.15)  # escalon del borde libre
    h = np.where(ok, h, 0.0)
    return dict(din=din, dz=dz, u=u, v=v, d_tip=d_tip, out=out, h=h, ok=ok, Lv=Lv)

from fmdl import Fmdl, meshes
def alinear(hd, Pm):
    """(06/12 15:27 Agustin: 'la una del menique no es igual que la de los demas', 'y la del dedo gordo tambien'): cada una se
    centra en el dorso REAL de su falange: la seccion del dedo (malla out7) se mide por PCA; el dorso es perpendicular al eje ancho
    y el centro va al medio del ancho. Antes el pulgar llevaba un giro fijo de 33 grados (31 de mas) y menique / anular 7-10."""
    for f in FING:
        for it in range(3):
            n = hd.nail[f]; R = Pm - n['a']; sv = R @ n['d']; Rr = R - np.outer(sv, n['d']); r = np.linalg.norm(Rr, axis=1)
            m = (sv > n['s0']) & (sv < n['s0'] + 0.5 * (n['s1'] - n['s0'])) & (r < 12 * MM)
            x = Rr[m] @ n['dorN']; y = Rr[m] @ n['sideN']
            w, v = np.linalg.eigh(np.cov(np.stack([x, y]))); dv = v[:, 0] * np.sign(v[0, 0])   # eje angosto, del lado del dorso
            dor = dv[0] * n['dorN'] + dv[1] * n['sideN']; dor /= np.linalg.norm(dor); side = np.cross(n['d'], dor)
            ys_ = Rr[m] @ side; c = 0.5 * (ys_.max() + ys_.min())
            n['dorN'] = dor; n['sideN'] = side; n['a'] = n['a'] + c * side
        print('una %s alineada (giro residual %.1f grados)' % (f, np.degrees(np.arctan2(dv[1], dv[0]))))
# forma propia de cada una (medidas de adulto, proporcion largo / ancho y forma; 15:27 Agustin: "las unas en cada dedo son distintas
# en ancho y forma, largo tambien"): ancho (mm), largo visible (mm), radio de las esquinas de la punta (mm), curva de la cuticula (mm),
# angostamiento hacia la base (fraccion), combado a lo ancho
FORMA = dict(thumb=(14.6, 12.6, 2.6, 2.9, 0.06, 1.25),   # ancha, chata, casi cuadrada, lunula grande
             index=(11.0, 12.0, 1.7, 2.3, 0.10, 1.0),    # rectangular, un poco mas larga que ancha
             middle=(11.6, 12.8, 1.7, 2.4, 0.10, 1.0),   # la mas larga
             ring=(10.6, 11.6, 1.9, 2.3, 0.12, 1.0),     # algo mas angosta
             pinky=(8.6, 9.6, 2.4, 2.0, 0.16, 0.9))      # chica y ovalada, se angosta hacia la base
def nail_coords_f(hd, P, f):
    n = hd.nail[f]; W_, L_, rc, cb, tp, cv = FORMA[f]
    R = P - n['a']; sv = R @ n['d']; Rr = R - np.outer(sv, n['d'])
    th = np.arctan2(Rr @ n['sideN'], Rr @ n['dorN']); r = np.linalg.norm(Rr, axis=1); arc = th * r
    w = W_ * 0.5 * MM; s0 = n['s1'] - L_ * MM - 0.6 * cb * MM
    wl = w * (1 - tp + tp * ss((sv - s0) / (0.45 * (n['s1'] - s0))))
    sp = s0 + cb * MM * np.clip(arc / wl, -1, 1) ** 2
    out = np.maximum(np.abs(arc) - wl, sp - sv)
    v = (sv - sp) / np.maximum(n['s1'] - sp, 1e-4)
    return dict(s=sv, th=th, arc=arc, out=out, v=v, u=arc / wl, wl=wl, front=np.abs(th) < np.radians(100), sp=sp, s0=s0, rc=rc * MM, cv=cv)
HD = {}
for o, sd in ((1, 'l'), (2, 'r')):
    hd = Hand('/home/user/w/out4/hand_%s.fmdl' % sd, sd == 'l'); sel = K['sel%d' % o]
    alinear(hd, meshes(Fmdl('/home/user/w/out7/hand_%s.fmdl' % sd))[0]['pos'].astype(float))
    key = (ys[sel] // 2) * S + xs[sel] // 2; uq, first, inv = np.unique(key, return_index=True, return_inverse=True); cnt = np.bincount(inv).astype(float)
    def avg(A): return np.stack([np.bincount(inv, weights=A[:, i]) / cnt for i in range(A.shape[1])], 1)
    P2 = avg(P[sel]); T2 = avg(t3[sel]); B2 = avg(b3[sel]); T2 /= np.linalg.norm(T2, axis=1, keepdims=True); B2 /= np.linalg.norm(B2, axis=1, keepdims=True)
    fi = K['fi%d' % o][first]; pal = K['pal%d' % o][first]; fw = K['fw%d' % o][first]
    n = len(uq); F = {k: np.full(n, d) for k, d in (('din', 0.02), ('dz', 0.02), ('u', 0.0), ('v', 0.0), ('d_tip', 0.0), ('out', 0.02), ('h', 0.0), ('hT', 0.0), ('hB', 0.0))}
    F['f'] = np.full(n, -1)
    eps = 0.00010
    for k, f in enumerate(FING):
        m = np.nonzero(fi == k)[0]
        if not len(m): continue
        c = nail_fields(hd, f, P2[m]); near = c['dz'] < 8 * MM; mm = m[near]
        for q in ('din', 'dz', 'u', 'v', 'd_tip', 'out', 'h'): F[q][mm] = c[q][near]
        F['f'][mm] = k
        F['hT'][mm] = (nail_fields(hd, f, P2[mm] + eps * T2[mm])['h'] - nail_fields(hd, f, P2[mm] - eps * T2[mm])['h']) / (2 * eps)
        F['hB'][mm] = (nail_fields(hd, f, P2[mm] + eps * B2[mm])['h'] - nail_fields(hd, f, P2[mm] - eps * B2[mm])['h']) / (2 * eps)
        print('mano %s %s: una %d texeles, largo %.1f mm, ancho %.1f mm, pendiente max %.2f' % (sd, f, (c['din'] < 0).sum(), np.median(c['Lv'][c['din'] < 0]) / MM, 2 * hd.nail[f]['w'] / MM, np.abs(F['hT'][mm]).max()))
    HD[o] = dict(y=uq // S, x=uq % S, P=P2, fi=fi, pal=pal, fw=fw, **F)

# ---------------------------------------------------------------- mapas comunes (2048): pendientes de la una, distancia, zona
sx = np.zeros((S, S), np.float32); sy = np.zeros((S, S), np.float32); DIN = np.full((S, S), 0.02, np.float32); DZ = np.full((S, S), 0.02, np.float32)
for o in (1, 2):
    H = HD[o]; sx[H['y'], H['x']] = -H['hT']; sy[H['y'], H['x']] = -H['hB']; DIN[H['y'], H['x']] = H['din']; DZ[H['y'], H['x']] = H['dz']
from scipy.ndimage import gaussian_filter
_hm = (DIN < 0.015).astype(np.float32); _d = np.maximum(gaussian_filter(_hm, 0.9), 1e-4)
sx = np.where(_hm > 0, gaussian_filter(sx * _hm, 0.9) / _d, 0).astype(np.float32); sy = np.where(_hm > 0, gaussian_filter(sy * _hm, 0.9) / _d, 0).astype(np.float32)   # sin dientes de texel en el surco
np.savez_compressed(OUT + '/unas_2k.npz', sx=sx, sy=sy, din=DIN, dz=DZ)
# mascara B a 1024 (cobertura de la una; borde suave de medio texel de 2048)
cov = np.clip(0.5 - DIN / (0.12 * MM), 0, 1); np.save(OUT + '/unas_b1024.npy', (cov.reshape(1024, 2, 1024, 2).mean((1, 3)) * 255 + 0.5).astype(np.uint8))

# ---------------------------------------------------------------- color por tono
for t in '123456':
    a = np.load(IN + '/arm_%s_bsm_2k.npy' % t); img = srgb2lin(a[..., :3].astype(np.float64) / 255.0)
    for o in (1, 2):
        H = HD[o]; c = img[H['y'], H['x']]; dz = H['dz']; f = H['f']
        dors = (H['pal'] < 0.2) & (H['fw'] < 0.3) & (dz > 4 * MM)
        ld = np.median(lum(c[dors])); dark = float(np.clip((0.235 - ld) / 0.19, 0, 0.9))
        # 1. piel sin la una vieja: promedio gaussiano (3D, 2.2 mm) de la piel del anillo del mismo dedo
        skin = c.copy()
        for k in range(5):
            zone = np.nonzero((f == k) & (dz < ZOUT))[0]; ring = np.nonzero((f == k) & (dz >= ZOUT) & (dz < ZOUT + 3.5 * MM))[0][::3]
            if not len(zone) or len(ring) < 50: continue
            d, j = cKDTree(H['P'][ring]).query(H['P'][zone], k=48); w = np.exp(-0.5 * ((d - d[:, :1]) / (1.6 * MM)) ** 2)
            est = (c[ring][j] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
            wz = 1 - ss((dz[zone] - ZIN) / (ZOUT - ZIN))
            # grano fino para que no quede liso
            est *= (1 + 0.035 * vnoise3(H['P'][zone], 0.0006, 7) + 0.03 * vnoise3(H['P'][zone], 0.0018, 9))[:, None]
            skin[zone] = c[zone] * (1 - wz[:, None]) + est * wz[:, None]
        col = skin.copy()
        # 2. una nueva
        m = np.nonzero((f >= 0) & (H['din'] < 1.5 * MM))[0]; u = H['u'][m]; v = H['v'][m]; din = H['din'][m]; out = H['out'][m]; dt = H['d_tip'][m]; ref = skin[m]
        pink = np.array([0.66, 0.36, 0.32]) * (1 - 0.60 * dark); aa = 0.36
        bed = ref * (1 - aa) + pink * aa
        # lecho: mas palido cerca de la base, mas rosado hacia el final
        red = ss((v - 0.30) / 0.45); nc = bed * (1.04 - 0.07 * red)[:, None] * (1 - red[:, None] * np.array([0.0, 0.06, 0.05]))
        # lunula: media luna clara en la BASE (convexa hacia la punta), mas grande en el pulgar
        lunv = np.array([0.17 * LUNF[q] for q in FING])[np.clip(f[m], 0, 4)]
        lu = ss((lunv * np.clip(1 - (u / 0.78) ** 2, 0, 1) - v) / 0.07 + 0.5) * (np.abs(u) < 0.78)
        white = np.array([0.80, 0.69, 0.64]) * (1 - 0.50 * dark)
        nc = nc * (1 - 0.36 * lu[:, None]) + white * 0.36 * lu[:, None]
        # banda del final (un poco mas roja) y borde libre fino, marfil
        band = np.exp(-0.5 * ((dt + 1.15 * MM) / (0.22 * MM)) ** 2); nc *= (1 - band[:, None] * np.array([0.03, 0.12, 0.10]))
        fr = ss((dt + 0.85 * MM) / (0.20 * MM)); ivory = np.array([0.78, 0.71, 0.60]) * (1 - 0.42 * dark)
        nc = nc * (1 - 0.62 * fr[:, None]) + (0.40 * bed + 0.60 * ivory) * 0.62 * fr[:, None]
        # costados en sombra, cuticula que se funde con la piel
        nc *= (1 - 0.13 * ss((np.abs(u) - 0.80) / 0.20) * (1 - fr))[:, None]
        cu = (1 - ss(-out / (0.45 * MM))) * (dt < -0.8 * MM); nc = nc * (1 - 0.40 * cu[:, None]) + ref * 1.03 * 0.40 * cu[:, None]
        nc *= (1 + 0.025 * np.sin(u * 21.0 + f[m] * 1.7) * (1 - lu) + 0.03 * vnoise3(H['P'][m], 0.0012, 61))[:, None]
        al = np.clip(0.5 - din / (0.14 * MM), 0, 1)
        # piel pegada a la una: sombra rojiza del pliegue (base y costados), nada en la punta
        rim = np.exp(-0.5 * (np.maximum(out, 0) / (0.45 * MM)) ** 2) * (out > -0.2 * MM) * (dt < 0)
        sk = ref * (1 - rim[:, None] * np.array([0.10, 0.17, 0.16]))
        col[m] = sk * (1 - al[:, None]) + nc * al[:, None]
        img[H['y'], H['x']] = col
    out8 = a.copy(); out8[..., :3] = (lin2srgb(img) * 255 + 0.5).astype(np.uint8); np.save(OUT + '/arm_%s_bsm_2k.npy' % t, out8)
    print('tono', t, 'oscuridad %.2f' % dark)
