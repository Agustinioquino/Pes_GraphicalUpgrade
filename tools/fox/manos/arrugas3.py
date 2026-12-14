# (08/12 azl302) Agustin (visor, vista "Relieve de tension"): "los relieves de tension, esos normales, son de baja calidad".
# El mapa anterior (arrugas2.py) era envolvente x relieve del escaneo x 1.6: el escaneo es blando (0.34 mm por texel, sin pliegues
# finos) y dejaba un solo trazo por articulacion mas un rizado de escalera (facetas del escaneo amplificadas).
# Ahora la altura de flexion se arma en 3D en las coordenadas del dedo (largo s, angulo, ancho), a 4096 y se promedia a 2048:
#   pliegue principal (doble en MCP / IFP como en la piel real) con perfil en V redondeada, hondo en el centro de la cara palmar y
#   mas suave hacia los costados, curvado hacia la punta; rollos de piel con volumen a los lados; 3 pares de pliegues secundarios
#   cortados (aparecen y se van a lo ancho) cada vez mas suaves; todo con el recorrido irregular (ruido en 3D, sin costuras).
#   Palma: lineas del corazon, cabeza y vida igual (perfil + rollos + ramas finas).
# Del lado del dorso queda en 0 (el PS solo la usa del lado de la palma).
# Salida: npz con M (1, 1, S, S) en metros, para make_hand_wrinkle_w.py. uso: python3 arrugas3.py <salida.npz>
import sys, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools')
sys.path.insert(0, '/home/user/repo/tools/torsobody'); sys.path.insert(0, '/home/user/repo/tools/fox/torso'); sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from detalle import Hand, MM, FING, ss, g, vnoise3, dist_poly
from coords import finger_coords
W = '/home/user/w/tex/'; OUT = sys.argv[1]; S = 2048
Z = np.load(W + 'bake4k_o7.npz'); K = np.load(W + 'det_cache.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64); P = Z['P'].astype(np.float64)

def fold(u, depth, sig):          # pliegue: V redondeada (mm)
    return -depth * np.exp(-np.abs(u / sig) ** 1.5)

def height(hd, Pq, fi, fw, pal):
    n = len(Pq); H = np.zeros(n)
    for k, f in enumerate(FING):
        sel = np.nonzero((fi == k) & (fw > 0.2))[0]
        if not len(sel): continue
        Pp = Pq[sel]; Q = hd.H['segs'][f]; s, th, r, sg = finger_coords(Pp, Q, hd.H['palm'], lat=hd.H['lat'])
        L = [float(np.linalg.norm(Q[i + 1] - Q[i])) for i in range(len(Q) - 2)]; jn = np.cumsum([0] + L)
        palmar = ss((np.abs(th) - 80) / 35); fade = np.clip(fw[sel] * 1.6 - 0.3, 0, 1)
        ax = (np.pi - np.abs(np.radians(th))) * r / MM                    # mm a lo ancho desde el centro de la cara palmar
        n1 = vnoise3(Pp, 0.0040, 31 + k); n2 = vnoise3(Pp, 0.0016, 41 + k); n3 = vnoise3(Pp, 0.0075, 51 + k)
        if f == 'thumb': jc = [(1.6 * MM, [-0.9, 1.0], 1.0), (jn[1], [-1.0, 1.1], 0.9)]
        else: jc = [(0.45 * L[0] + 0.9 * MM, [-0.9, 0.9], 1.0), (jn[1], [-1.1, 0.9], 1.0), (jn[2], [-0.6], 0.75)]
        for j, (c, dbl, amp) in enumerate(jc):
            xd = (s - c) / MM
            x = xd + 0.16 * ax ** 1.3 / 6.0 + 0.42 * n1 + 0.14 * n2      # recorrido irregular, curvado hacia la punta en los costados
            env = np.exp(-0.5 * (xd / 5.5) ** 2) * palmar * (1 - ss((ax - 9.0) / 3.0)) * fade * amp
            side = 1 - 0.45 * ss(ax / 8.0); env = env * (1 - 0.9 * ss((ax - 3.0) / 7.0))   # mas suave hacia los costados del dedo, y se pierde
            h = np.zeros(len(sel))
            for q, off in enumerate(dbl):
                dep = 0.42 * (0.85 + 0.35 * vnoise3(Pp, 0.006, 61 + 7 * j + q)) * (1.0 if q == 0 else 0.8)
                h += fold(x - off, dep * side, 0.42)
            ctr = float(np.mean(dbl)); xa = np.abs(x - ctr)
            h += 0.20 * np.exp(-0.5 * ((xa - 2.7 - 0.5 * (len(dbl) - 1)) / 1.25) ** 2)      # rollos con volumen a los dos lados
            for q, (o2, d2) in enumerate(((2.05, 0.15), (3.15, 0.10), (4.30, 0.07))):
                for sgn in (-1, 1):
                    sd_ = 71 + 11 * j + 2 * q + (sgn > 0)
                    pres = ss((vnoise3(Pp * np.array([1.0, 1.0, 1.0]), 0.0050, sd_) + 0.15) / 0.5)   # cortados: aparecen y se van
                    wob = 0.35 * vnoise3(Pp, 0.0028, sd_ + 100)
                    h += fold(x - ctr - sgn * (o2 + 0.5 * (len(dbl) - 1)) - wob, d2 * pres * side, 0.30)
            H[sel] += h * env
    pm = np.nonzero((fw < 0.7) & (pal > 0.25))[0]
    if len(pm):
        Pp = Pq[pm]; Q = hd.palm_uv(Pp); nz = vnoise3(Pp, 0.004, 5) * 0.35
        wpal = ss((pal[pm] - 0.3) / 0.4) * (1 - ss((fw[pm] - 0.3) / 0.35)); hp = np.zeros(len(pm)); wsum = np.zeros(len(pm))
        for k, (poly, dep, wid) in enumerate(hd.creases):
            if k == 3: continue
            d, al = dist_poly(Q + nz[:, None] * 0.6, poly); taper = ss(al / 0.10) * ss((1 - al) / 0.15)
            dsg = d                                                        # distancia (mm) sin signo
            e = np.exp(-0.5 * (dsg / 9.0) ** 2) * wpal
            dep0 = 0.48 * (0.85 + 0.3 * vnoise3(Pp, 0.008, 90 + k)) * (0.35 + 0.65 * taper)
            h = fold(dsg + 0.12 * vnoise3(Pp, 0.0018, 95 + k), dep0, 0.48) + 0.20 * np.exp(-0.5 * ((dsg - 3.0) / 1.4) ** 2)
            for q, (o2, d2) in enumerate(((1.9, 0.13), (3.3, 0.09), (4.8, 0.06))):
                pres = ss((vnoise3(Pp, 0.0055, 110 + 5 * k + q) + 0.1) / 0.5)
                h += fold(dsg - o2 - 0.4 * vnoise3(Pp, 0.003, 130 + 5 * k + q), d2 * pres * taper, 0.30)
            hp = np.where(e > wsum, h * e, hp); wsum = np.maximum(wsum, e)
        H[pm] += hp
    return H * MM   # m

Hs = np.zeros(S * S); Cn = np.zeros(S * S)
for o, sd in ((1, 'l'), (2, 'r')):
    hd = Hand('/home/user/w/out7/hand_%s.fmdl' % sd, sd == 'l'); sel = K['sel%d' % o]
    h = height(hd, P[sel], K['fi%d' % o], K['fw%d' % o], K['pal%d' % o])
    key = (ys[sel] // 2) * S + xs[sel] // 2
    Hs += np.bincount(key, weights=h, minlength=S * S); Cn += np.bincount(key, minlength=S * S)
    print('mano', sd, 'altura mm: min %.2f max %.2f' % (h.min() * 1e3, h.max() * 1e3), flush=True)
Hm = (Hs / np.maximum(Cn, 1)).reshape(S, S).astype(np.float32)
np.savez_compressed(OUT, M=Hm[None, None], comp=np.array(['flex']))
print('ok', OUT)
