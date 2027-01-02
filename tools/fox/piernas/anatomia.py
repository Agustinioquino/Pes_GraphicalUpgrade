# (21/12, Agustin: "tener en cuenta la anatomia por dentro", "modelar la pierna completa hasta el corte del pie y despues van las medias",
# "esas partes de adentro te sirven para entender donde van venas, grupos musculares, rebotes, tendones, ligamentos",
# "se ven muchos saltos ... no se ve como una pierna real y menos de un futbolista")
# PIERNA DESDE ADENTRO. Modelo interno 3D: cada hueso / musculo / tendon / almohadilla de grasa es un tubo de seccion eliptica
# que cambia suave con la altura (nudos t, cx, cz, a, b; puntas redondeadas en origen e insercion).
#   coordenadas: X = hacia afuera (lateral) mm, Z = hacia adelante mm, t = (y - 0.107) / 0.436 (0 tobillo, 1 linea de la rodilla)
# La piel = envoltura de todo (cierre 3D: la fascia no entra en surcos angostos) + grasa bajo la piel.
# La forma final = forma GRANDE de la pierna vieja (escaneo real, alisado: sin bultitos de menos de ~4 cm) + correcciones de
# volumen de futbolista + RELIEVE del modelo interno (lo que la envoltura tiene de mas o de menos respecto de su version alisada).
# Asi la ropa, el esqueleto y los pesos siguen calzando, y el relieve queda donde manda la anatomia.
# Referencias: Gray's Anatomy fig. 437 / 438 (musculos de la pierna), 1239 / 1240 (anatomia de superficie); contornos ISAK de
# futbolistas de elite (pantorrilla 37.5 +- 2.0 cm con 1.84 m; el modelo del juego es ~5 % mas largo de pierna).
# Variantes: A = jugador comun (mas grasa, menos relieve), B = base atletica, C = en tension (vientres mas grandes, surcos mas hondos).
#   python3 anatomia.py [salida]  -> pierna_{A,B,C}_{l,r}.npz (mismos anillos y vertices) + anatomia_interna.json + denso_*.npz
import numpy as np, os, sys, json
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
KY, AY = 0.543, 0.107
ESC = 1.18                                   # el cuadro de abajo esta dibujado para una pierna de ~33 cm de pantorrilla
def T(y): return (y - AY) / (KY - AY)
def Yt(t): return AY + t * (KY - AY)
# nombre: (tipo, [(t, cx, cz, a, b), ...], (punta de abajo, punta de arriba) en t; None = sigue igual)
#   tipo: h hueso, m musculo, t tendon, g grasa profunda
E = {
    # ---- huesos
    'tibia':       ('h', [(-0.05, -6, 6, 17, 13), (0.03, -4, 8, 16, 12), (0.15, -5, 12, 13, 13), (0.30, -6, 18, 12, 13), (0.45, -7, 24, 12, 14),
                          (0.60, -8, 28, 12, 15), (0.80, -9, 30, 14, 16), (0.90, -6, 28, 20, 18), (0.98, -2, 6, 38, 25)], (None, 0.11)),
    'tibia_med':   ('h', [(0.10, -14, 4, 8, 8), (0.30, -16, 8, 8, 9), (0.50, -18, 12, 9, 10), (0.70, -19, 15, 9, 10), (0.85, -20, 16, 10, 10)], (0.08, 0.07)),
    'tuberosidad': ('h', [(0.90, 1, 43, 10, 6)], (0.07, 0.06)),
    'fibula':      ('h', [(-0.05, 24, -8, 11, 10), (0.03, 22, -4, 8, 8), (0.15, 24, -2, 7, 7), (0.45, 28, 0, 7, 7), (0.80, 30, -2, 8, 8),
                          (0.93, 33, -7, 12, 11)], (None, 0.05)),
    'femur':       ('h', [(1.02, -2, 0, 40, 30), (1.12, -2, 4, 36, 28), (1.25, 0, 0, 17, 17), (1.45, 0, 0, 15, 15)], (0.11, None)),
    'rotula':      ('h', [(1.04, 3, 41, 22, 9)], (0.055, 0.05)),
    # ---- frente y costado de afuera
    'tibial_ant':  ('m', [(0.30, 6, 26, 9, 8), (0.45, 9, 28, 12, 11), (0.60, 11, 28, 14, 13), (0.75, 11, 26, 14, 13), (0.88, 14, 24, 11, 10)], (0.10, 0.07)),
    'tibant_tend': ('t', [(-0.05, -6, 24, 5, 4), (0.05, -3, 23, 5, 4), (0.15, 2, 26, 6, 5), (0.28, 5, 27, 6, 5)], (None, 0.08)),
    'ext_dedos':   ('m', [(0.15, 13, 22, 7, 6), (0.30, 17, 18, 8, 8), (0.45, 21, 16, 9, 9), (0.60, 23, 14, 10, 9), (0.80, 24, 12, 9, 9)], (0.10, 0.08)),
    'peroneos':    ('m', [(0.15, 26, -12, 7, 8), (0.30, 30, -8, 9, 10), (0.45, 34, -6, 10, 12), (0.60, 36, -4, 11, 13), (0.80, 36, -4, 10, 12),
                          (0.88, 34, -4, 8, 9)], (0.06, 0.05)),
    'peroneo_tend': ('t', [(-0.05, 22, -20, 5, 5), (0.05, 21, -15, 5, 5), (0.14, 24, -13, 5, 6)], (None, 0.05)),
    # ---- atras
    'aquiles':     ('t', [(-0.08, 0, -30, 9, 5), (0.05, 0, -31, 9, 5), (0.20, 0, -34, 11, 6), (0.35, 0, -38, 14, 6), (0.48, 0, -40, 18, 6)], (None, 0.08)),
    'kager':       ('g', [(0.03, 0, -16, 12, 10), (0.15, 0, -18, 10, 8)], (0.06, 0.08)),
    'flexores':    ('m', [(0.03, -14, -12, 5, 6), (0.15, -12, -8, 9, 9), (0.30, -6, -2, 16, 12), (0.45, 0, -2, 20, 14), (0.70, 4, 0, 20, 14),
                          (0.80, 2, 0, 18, 12)], (0.06, 0.08)),
    'soleo':       ('m', [(0.14, 0, -22, 14, 8), (0.24, 0, -22, 25, 12), (0.36, 0, -23, 35, 15), (0.50, 1, -24, 41, 17), (0.65, 2, -22, 42, 17),
                          (0.80, 2, -20, 36, 14)], (0.07, 0.09)),
    'gem_med':     ('m', [(0.50, -20, -36, 14, 10), (0.58, -22, -37, 21, 17), (0.68, -22, -35, 23, 21), (0.80, -20, -32, 22, 19), (0.90, -18, -28, 19, 15),
                          (0.98, -22, -26, 14, 12), (1.05, -18, -28, 12, 9)], (0.045, 0.05)),
    'gem_lat':     ('m', [(0.57, 15, -34, 12, 9), (0.64, 16, -34, 17, 15), (0.72, 16, -32, 18, 17), (0.80, 17, -30, 18, 16), (0.90, 16, -26, 16, 13),
                          (0.98, 20, -24, 12, 10), (1.05, 16, -26, 10, 8)], (0.04, 0.05)),
    'popliteo':    ('m', [(0.90, 0, -8, 22, 10)], (0.07, 0.07)),
    'popl_grasa':  ('g', [(0.98, 0, -22, 14, 10), (1.04, 0, -26, 12, 8), (1.12, 0, -30, 10, 6)], (0.05, 0.08)),
    # ---- rodilla
    'tendon_rot':  ('t', [(0.92, 1, 42, 11, 5), (0.98, 2, 41, 12, 5)], (0.03, 0.04)),
    'hoffa_med':   ('g', [(0.975, -15, 32, 11, 8)], (0.06, 0.05)),
    'hoffa_lat':   ('g', [(0.975, 18, 32, 11, 8)], (0.06, 0.05)),
    'retin_med':   ('g', [(1.04, -24, 24, 13, 10)], (0.08, 0.09)),
    'retin_lat':   ('g', [(1.04, 27, 22, 11, 9)], (0.08, 0.09)),
    'pata_ganso':  ('t', [(0.90, -30, 6, 8, 8), (0.98, -32, 0, 8, 8)], (0.07, 0.05)),
    'semitend':    ('t', [(0.98, -30, -20, 6, 6), (1.04, -32, -24, 7, 7), (1.12, -34, -24, 7, 7), (1.25, -30, -30, 9, 9)], (0.05, 0.12)),
    'biceps_tend': ('t', [(0.95, 35, -12, 7, 7), (1.04, 38, -18, 8, 8), (1.12, 37, -20, 9, 9)], (0.03, 0.08)),
    # ---- muslo (lo que asoma bajo el short)
    'tendon_cuad': ('t', [(1.10, 1, 40, 17, 6), (1.18, 0, 39, 18, 8)], (0.05, 0.09)),
    'recto':       ('m', [(1.25, 0, 36, 24, 14), (1.45, 0, 42, 24, 14)], (0.09, None)),
    'vasto_med':   ('m', [(1.12, -28, 26, 16, 14), (1.20, -31, 24, 19, 17), (1.30, -32, 21, 20, 18), (1.45, -32, 20, 19, 17)], (0.07, None)),
    'vasto_lat':   ('m', [(1.20, 32, 16, 18, 17), (1.30, 35, 13, 23, 21), (1.45, 38, 10, 26, 24)], (0.09, None)),
    'semimem':     ('m', [(1.04, -24, -30, 9, 9), (1.12, -24, -30, 14, 12), (1.25, -22, -32, 18, 16), (1.45, -18, -38, 20, 18)], (0.05, None)),
    'biceps':      ('m', [(1.12, 34, -22, 11, 10), (1.25, 26, -32, 18, 15), (1.45, 22, -38, 20, 17)], (0.07, None)),
    'sartorio':    ('m', [(1.12, -38, -6, 8, 8), (1.25, -42, 0, 10, 9), (1.45, -44, 4, 12, 10)], (0.10, None)),
    'gracil':      ('m', [(1.25, -40, -18, 8, 8), (1.45, -38, -18, 10, 10)], (0.12, None)),
    'aductores':   ('m', [(1.40, -32, -16, 20, 18), (1.45, -32, -16, 21, 19)], (0.12, None)),
}
GRASA_Y = ([0.03, 0.15, 0.30, 0.45, 0.70, 0.90, 1.0, 1.12, 1.4], [2.0, 2.5, 3.0, 3.5, 4.0, 3.5, 3.5, 4.0, 6.0])   # ISAK: pliegue de pantorrilla 4.1 mm
# variantes: mus = tamano de los vientres, grasa = mm de mas, cierre = radio (mm) de la bola que la fascia no deja entrar,
# relieve = cuanto del relieve interno pasa a la piel, vol = correcciones de volumen (mm; ver VOL)
VAR = dict(A=dict(mus=0.93, grasa=+1.5, cierre=11.0, relieve=0.40, vol=0.35, hueco=0.7),
           B=dict(mus=1.00, grasa=0.0, cierre=9.0, relieve=0.62, vol=1.0, hueco=1.0),
           C=dict(mus=1.08, grasa=-0.4, cierre=7.0, relieve=0.88, vol=1.0, hueco=1.3))
# correcciones de volumen de futbolista sobre la forma grande: (y, angulo desde el frente con + afuera, mm, ancho y m, ancho angulo grados)
VOL = [(0.405, -150, 5.5, 0.055, 42),     # cabeza interna del gemelo (la mas grande y la que baja mas)
       (0.425, 152, 4.2, 0.050, 36),      # cabeza externa
       (0.430, 18, 2.2, 0.055, 32),       # tibial anterior: la canilla de costado es apenas convexa en la mitad de arriba
       (0.200, 0, 1.2, 0.045, 1e9),       # tobillo: el escaneo quedaba fino (21.4 cm a 9 cm de la articulacion)
       (0.300, 180, 1.5, 0.050, 50),      # soleo / tendon: que la pantorrilla no caiga de golpe
       (0.640, -40, 2.0, 0.035, 30),      # vasto interno (gota arriba y adentro de la rotula)
       (0.660, 60, 1.5, 0.045, 35)]       # vasto externo
HUECO = ([0.0, 0.18, 0.34, 0.85, 1.0, 1.15, 1.45], [10.0, 8.0, 3.5, 3.5, 5.0, 4.0, 3.5])     # hondura maxima de los huecos (mm)
RODILLA_SUAVE = 0.75
SY, STH = 0.022, 25.0                       # corte entre forma grande y relieve (m, grados)
DY = 0.002; Y0, Y1 = 0.090, 0.760; NG = 190; NPH = 256
_PCH = {}
def params(name, t, mus=1.0):
    tipo, K, (cl, ch) = E[name]; K = np.array(K, float); tl, th = K[0, 0], K[-1, 0]; k = 1.0
    if t < tl:
        if cl is None: tt = tl
        elif t <= tl - cl: return None
        else: k = np.sqrt(1 - ((tl - t) / cl) ** 2); tt = tl
    elif t > th:
        if ch is None: tt = th
        elif t >= th + ch: return None
        else: k = np.sqrt(1 - ((t - th) / ch) ** 2); tt = th
    else: tt = t
    if len(K) == 1: p = K[0, 1:]
    else:
        if name not in _PCH: _PCH[name] = PchipInterpolator(K[:, 0], K[:, 1:], axis=0)
        p = _PCH[name](tt)
    m = mus if tipo == 'm' else 1.0
    return p[0] * ESC, p[1] * ESC, max(p[2] * ESC * k * m, 0.0), max(p[3] * ESC * k * m, 0.0)
def campo(var):
    """ocupacion 3D (alto, Z, X) del modelo interno ya cerrado y suavizado; rejilla de 1 mm x 1 mm x 2 mm"""
    V = VAR[var]; ys = np.arange(Y0, Y1 + 1e-9, DY); g = (np.arange(NG) - NG / 2 + 0.5); X, Z = np.meshgrid(g, g)
    occ = np.zeros((len(ys), NG, NG), bool)
    for j, y in enumerate(ys):
        t = T(y); acc = np.zeros((NG, NG))
        for n in E:
            p = params(n, t, V['mus'])
            if p is None or p[2] < 0.4 or p[3] < 0.4: continue
            cx, cz, a, b = p
            if var == 'C' and n.startswith('gem'): cz *= 1.02; b *= 1.05
            d = (1 - np.sqrt(((X - cx) / a) ** 2 + ((Z - cz) / b) ** 2)) * min(a, b)
            acc += np.exp(np.clip(d / 2.0, -30, 30))
        occ[j] = 2.0 * np.log(np.maximum(acc, 1e-12)) > 0
    rc = V['cierre']; sp = (DY * 1000, 1.0, 1.0); pad = int(rc) + 3
    o = np.pad(occ, ((0, 0), (pad, pad), (pad, pad)), mode='edge')
    d_out = nd.distance_transform_edt(~o, sampling=sp)
    clo = nd.distance_transform_edt(d_out <= rc, sampling=sp) > rc            # cierre fino: surcos entre vientres vecinos
    # el interior es macizo (musculos profundos y grasa que no se dibujan uno por uno) y un corte de pierna es casi convexo:
    # la piel no se hunde mas que HUECO(t) mm respecto del casco convexo del corte (al lado del Aquiles hondo, en la pantorrilla apenas)
    from scipy.spatial import ConvexHull
    from PIL import Image, ImageDraw
    hue = np.interp(T(ys), HUECO[0], HUECO[1]) * V['hueco']
    for j in range(len(ys)):
        zz, xx = np.nonzero(o[j])
        if len(zz) < 30: continue
        pts = np.stack([xx, zz], 1).astype(float); hv = pts[ConvexHull(pts).vertices]
        im = Image.new('L', (o.shape[2], o.shape[1]), 0); ImageDraw.Draw(im).polygon([tuple(q) for q in hv], fill=1)
        clo[j] |= nd.distance_transform_edt(np.asarray(im) > 0) > hue[j]
    clo = clo[:, pad:-pad, pad:-pad] | occ
    f = nd.gaussian_filter(clo.astype(np.float32), (4.0 / sp[0], 3.5, 3.5))
    return ys, f
def contornos(ys, f, var, n=NPH):
    """por altura: poligono (n, 2) de la piel en mm (X afuera, Z frente) = borde del campo + grasa bajo la piel"""
    V = VAR[var]; ang = np.linspace(-np.pi, np.pi, n, endpoint=False); u = np.stack([np.sin(ang), np.cos(ang)], 1)
    s_ = np.arange(0, 92, 0.25); out = np.zeros((len(ys), n, 2)); g = (np.arange(NG) - NG / 2 + 0.5); X, Z = np.meshgrid(g, g)
    for j in range(len(ys)):
        m = f[j] > 0.5
        if m.sum() < 50: out[j] = np.nan; continue
        cen = np.array([X[m].mean(), Z[m].mean()])
        px = cen[0] + s_[:, None] * u[None, :, 0]; pz = cen[1] + s_[:, None] * u[None, :, 1]
        v = nd.map_coordinates(f[j], [pz + NG / 2 - 0.5, px + NG / 2 - 0.5], order=1, mode='constant')
        last = (len(s_) - 1) - np.argmax((v >= 0.5)[::-1], axis=0); last = np.clip(last, 0, len(s_) - 2)
        v0 = v[last, np.arange(n)]; v1 = v[last + 1, np.arange(n)]
        r = s_[last] + (v0 - 0.5) / np.maximum(v0 - v1, 1e-6) * 0.25
        t = T(ys[j]); gr = np.interp(t, *GRASA_Y) + V['grasa']
        w = 1.0 - 0.45 * np.exp(-((ang + 0.35) / 0.55) ** 2) + 0.25 * np.exp(-((np.abs(ang) - np.pi) / 0.9) ** 2) \
            + 0.6 * np.exp(-((ang + 1.6) / 0.5) ** 2) * np.exp(-((t - 1.0) / 0.12) ** 2)
        r = r + gr * w
        out[j] = cen + r[:, None] * u
    return out, ang
def rayos(P, n=NPH):
    """radio desde el origen del poligono P (m, 2) en n angulos (angulo desde el frente, + afuera)"""
    a = np.arctan2(P[:, 0], P[:, 1]); r = np.hypot(P[:, 0], P[:, 1]); o = np.argsort(a)
    ang = np.linspace(-np.pi, np.pi, n, endpoint=False)
    return np.interp(ang, a[o], r[o], period=2 * np.pi)
def lp(R, sy=SY, sth=STH):
    return nd.gaussian_filter(R, (sy / DY, sth / 360.0 * R.shape[1]), mode=('nearest', 'wrap'))
def perim_r(r):
    a = np.linspace(-np.pi, np.pi, len(r), endpoint=False); P = np.stack([r * np.sin(a), r * np.cos(a)], 1)
    return np.linalg.norm(np.roll(P, -1, 0) - P, axis=1).sum()
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
MODELOS = {}
def modelo(var):
    if var not in MODELOS:
        ys, f = campo(var); C, ang = contornos(ys, f, var); MODELOS[var] = (ys, C, ang)
    return MODELOS[var]
def rehacer(D, side, var, diag=None):
    """D: npz viejo -> (V nuevo, RR nuevo, denso (yu, phi, R))"""
    sg = 1.0 if side == 'l' else -1.0; Vv = VAR[var]
    y = D['y']; th = D['th']; RC = D['RC']; RF = D['RF']; RS = D['RSd']; RR = D['RR']; nr = len(y)
    ys, C, ang = modelo(var)                                            # ang = angulo desde el frente, + afuera
    # 1) pierna vieja en la rejilla pareja (alto x angulo lateral-positivo)
    phi_old = np.arctan2(sg * np.sin(th), np.cos(th))                    # angulo lateral-positivo de cada columna
    o = np.argsort(phi_old)
    Rth = np.array([np.interp(ang, phi_old[o], RR[i][o], period=2 * np.pi) for i in range(nr)])       # (nr, NPH)
    Ru = np.array([np.interp(ys, y, Rth[:, k]) for k in range(NPH)]).T * 1000                         # (ny, NPH) mm
    L = lp(Ru)
    # 2) correcciones de volumen
    dphi = lambda a0: (np.degrees(ang) - a0 + 180) % 360 - 180
    for (y0, a0, mm, sy, sa) in VOL:
        L = L + Vv['vol'] * mm * np.exp(-((ys[:, None] - y0) / sy) ** 2) * np.exp(-(dphi(a0)[None] / sa) ** 2)
    # 3) registro del modelo interno a la forma grande (centro y anchos, suaves en alto)
    u = np.stack([np.sin(ang), np.cos(ang)], 1); PL = L[:, :, None] * u[None]
    ok = np.isfinite(C[:, 0, 0])
    ext = lambda Q: (np.nanmax(Q, 1) - np.nanmin(Q, 1)) / 2; mid = lambda Q: (np.nanmax(Q, 1) + np.nanmin(Q, 1)) / 2
    mc = mid(C); ms = ext(C); lc = mid(PL); ls = ext(PL)
    S = ls / np.where(ok[:, None], ms, 1); c = lc - S * np.where(ok[:, None], mc, 0)
    for arr in (S, c):
        arr[~ok] = arr[ok][0] if ok.any() else 1
        arr[:] = nd.gaussian_filter1d(arr, 0.030 / DY, axis=0, mode='nearest')
    Em = np.array([rayos(c[j] + S[j] * C[j]) if ok[j] else L[j] for j in range(len(ys))])
    Dm = np.clip(Em - lp(Em), -9.0, 9.0)
    # rodilla: lo chico (almohadillas, retinaculos, tendones sueltos) pasa suavizado; quedan rotula, tendon y cabezas de los huesos
    wk = (RODILLA_SUAVE * np.exp(-(((ys - 0.107) / 0.436 - 1.02) / 0.13) ** 2))[:, None]
    Dm = (1 - wk) * Dm + wk * lp(Dm, 0.010, 10.0)
    fin = L + Vv['relieve'] * Dm
    fin = nd.gaussian_filter(fin, (0.004 / DY, 2.2), mode=('nearest', 'wrap'))
    if diag is not None: diag.update(ys=ys, ang=ang, L=L, Em=Em, Dm=Dm, fin=fin, Ru=Ru, S=S, c=c)
    # 4) a los anillos de la malla
    V0 = D['V'].reshape(*D['shp'], 3); V = V0.copy(); RRn = RR.copy()
    for i in range(nr):
        w = ss(0.125, 0.165, y[i]) * (1 - ss(0.700, 0.750, y[i]))     # hasta el corte del pie (abajo de 0.32 la tapa siempre la media: es la base de la media)
        if w <= 0: continue
        col = np.array([np.interp(y[i], ys, fin[:, k]) for k in range(NPH)]) / 1000
        rn = np.interp(phi_old, ang, col, period=2 * np.pi)
        RRn[i] = (1 - w) * RR[i] + w * rn
        p = RC[i] + RRn[i][:, None] * (np.cos(th)[:, None] * RF[i] + np.sin(th)[:, None] * RS[i])
        V[i, :64] = p; V[i, 64] = p[0]
    return V.reshape(-1, 3), RRn, (ys, ang, fin)
def guardar_modelo_interno(path):
    """el modelo interno queda guardado: sirve para ubicar venas, grupos musculares, masas del rebote, tendones y ligamentos"""
    json.dump(dict(conv='X afuera mm, Z frente mm (x ESC), t=(y-0.107)/0.436; tipo h hueso m musculo t tendon g grasa; nudos (t, cx, cz, a, b); puntas (abajo, arriba) en t',
                   ESC=ESC, estructuras={k: dict(tipo=v[0], nudos=v[1], puntas=v[2]) for k, v in E.items()}, grasa=GRASA_Y, variantes=VAR, volumen=VOL),
              open(path, 'w'), indent=1)
def contorno_viejo(D, yy, ang):
    i = np.argmin(abs(D['y'] - yy)); a = np.arctan2(np.sin(D['th']), np.cos(D['th'])); o = np.argsort(a)
    return perim_r(np.interp(ang, a[o], D['RR'][i][o], period=2 * np.pi)) * 100
if __name__ == '__main__':
    outdir = sys.argv[1] if len(sys.argv) > 1 else '.'
    base = lambda v, s: 'pierna_%s_%s_v10.npz' % (v, s) if os.path.exists('pierna_%s_%s_v10.npz' % (v, s)) else 'pierna_%s_%s.npz' % (v, s)
    for var in (sys.argv[2] if len(sys.argv) > 2 else 'ABC'):
        for side in 'lr':
            D = np.load(base(var, side)); V, RRn, (ys, ang, fin) = rehacer(D, side, var)
            out = {k: D[k] for k in D.files}; out['V'] = V; out['RR'] = RRn
            np.savez(os.path.join(outdir, 'pierna_%s_%s.npz' % (var, side)), **out)
            np.savez_compressed(os.path.join(outdir, 'denso_%s_%s.npz' % (var, side)), ys=ys, ang=ang, R=fin.astype(np.float32))
            if side == 'l':
                print(var, 'contorno cm (y: viejo -> nuevo):', ', '.join('%.2f: %.1f -> %.1f' % (yy, contorno_viejo(D, yy, ang), perim_r(fin[np.argmin(abs(ys - yy))]) / 10)
                                                                         for yy in (0.24, 0.30, 0.36, 0.41, 0.45, 0.50, 0.55, 0.60, 0.65)))
    guardar_modelo_interno(os.path.join(outdir, 'anatomia_interna.json'))
