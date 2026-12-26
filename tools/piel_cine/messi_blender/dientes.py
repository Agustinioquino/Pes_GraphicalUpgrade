# RENDER META DE MESSI (24/12 tc7k1c) version 4, pedido de Agustin 17:51: "una prueba mostrando los dientes con unos dientes mas realistas".
# Dientes, encia, lengua y paladar hechos por cuenta (no son del juego ni de otro modelo) y la cara con la boca abierta. Medidas de corona de Wheeler's Dental Anatomy.
# Solo para el render: no toca la boca del juego.
import heapq

import numpy as np

# tipo, ancho, alto, fondo (mm), alto de la punta (mm), cuspides, giro propio (grados), corrimiento hacia adelante (mm). Los giros y corrimientos chicos evitan la dentadura de catalogo
# Los de Messi, medidos en las fotos que paso Agustin (24/12 18:15 a 18:17; boca de ~66 mm de punta a punta): paletas anchas y casi cuadradas (9.3 mm) de borde recto, laterales de poco mas de la
# mitad (5.8), colmillos chicos y sin punta marcada, todos casi a la misma altura y pegados; se ven hasta el segundo premolar. Abajo cuatro incisivos parecidos y uno apenas corrido. Casi sin encia
ARRIBA = [("i", 9.2, 9.9, 7.2, 0.12, 1, 1.5, 0.0), ("i", 6.1, 9.0, 6.0, 0.22, 1, -3.0, -0.25), ("c", 7.0, 9.3, 7.8, 0.75, 1, 4.0, 0.25), ("p", 6.8, 8.6, 9.0, 0.95, 1, 1.0, 0.0),
          ("p", 6.7, 8.2, 9.0, 0.85, 1, -2.0, 0.0), ("m", 10.0, 7.5, 11.0, 0.9, 2, 0.0, 0.0), ("m", 9.2, 7.0, 11.0, 0.8, 2, 0.0, 0.0)]
ABAJO = [("i", 5.6, 8.8, 6.0, 0.10, 1, -3.0, 0.20), ("i", 6.0, 9.0, 6.4, 0.14, 1, 5.0, -0.35), ("c", 6.8, 9.8, 7.6, 0.9, 1, -4.0, 0.25), ("p", 7.0, 8.5, 7.7, 1.1, 1, 2.0, 0.0),
         ("p", 7.0, 8.0, 8.0, 1.0, 1, 0.0, 0.0), ("m", 10.8, 7.5, 10.5, 0.9, 2, 0.0, 0.0), ("m", 10.2, 7.0, 10.0, 0.8, 2, 0.0, 0.0)]


def _s(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Arco:
    """curva de los dientes en planta (elipse), recorrida por largo"""

    def __init__(self, z0, ancho, fondo, x0=0.0008):
        t = np.linspace(-1.5, 1.5, 3001)
        self.p = np.stack([x0 + ancho * np.sin(t), z0 - fondo * (1 - np.cos(t))], 1)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.p, axis=0), axis=1))]
        self.s = s - s[1500]
        d = np.gradient(self.p, self.s, axis=0)
        self.t = d / np.linalg.norm(d, axis=1, keepdims=True)

    def en(self, s):
        f = lambda a: np.stack([np.interp(s, self.s, a[:, k]) for k in (0, 1)], -1)  # noqa: E731
        t = f(self.t)
        t /= np.linalg.norm(t, axis=-1, keepdims=True)
        return f(self.p), t, np.stack([-t[..., 1], t[..., 0]], -1)                 # punto, a lo largo, hacia afuera


def normales(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)


def _tira(a, b, cerrada):
    j = np.arange(b if cerrada else b - 1)
    i, j = np.meshgrid(np.arange(a - 1), j, indexing="ij")
    k = (j + 1) % b
    q = np.stack([i * b + j, (i + 1) * b + j, (i + 1) * b + k, i * b + k], -1).reshape(-1, 4)
    return np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]]


def corona(d, g, nh=90, na=128, lob=1.0):
    """una corona: v = 0 cuello (sigue 2 mm bajo la encia), 1 = borde. Devuelve (a lo largo, alto desde el borde hacia la encia, hacia afuera) en mm"""
    tipo, W, H, D, punta, cus, _, _ = d
    h = np.r_[np.linspace(-0.25, 0.86, nh - 34), 0.86 + 0.14 * np.sin(np.linspace(0, np.pi / 2, 35))[1:]]
    a = np.linspace(0, 2 * np.pi, na, endpoint=False)
    hh = h.clip(0, 1)[:, None]
    dist = 1.0 + 0.0 * a
    ancho = W / 2 * (({"i": 0.86, "c": 0.84}.get(tipo, 0.82)) + {"i": 0.14, "c": 0.16}.get(tipo, 0.18) * _s(hh / 0.50))      # contacto largo, desde media corona: asi no queda triangulo entre dientes
    redondo = {"i": 0.30, "c": 0.46, "p": 0.42, "m": 0.16}[tipo]
    ro_ = 1 - np.sqrt(1 - ((hh - 0.80) / 0.20).clip(0, 1) ** 2 * 0.985)                         # cuarto de elipse: con una potencia la esquina salia cortada en diagonal, como un bloque
    ancho = ancho * (1 - redondo * ro_)
    ca, sa = np.cos(a)[None], np.sin(a)[None]
    ex = 2 / (2.6 if tipo in "im" else 2.3)                                                # cara mas curva de lado a lado: con 3.1 las paletas eran una tabla
    m = ancho * np.sign(ca) * np.abs(ca) ** ex * dist
    if tipo == "i":                                                                     # el angulo de afuera es mas redondo que el del medio
        m = m - 0.05 * W * (m > 0) * ((hh - 0.75) / 0.25).clip(0, 1) ** 2 * (m / (W / 2)) ** 2
    fuera = D * {"i": 0.36, "c": 0.42, "p": 0.40, "m": 0.40}[tipo] * (0.80 + 0.20 * np.exp(-(((hh - 0.28) / 0.30) ** 2)) - (0.30 if tipo in "ic" else 0.16) * hh**2.2)
    if tipo in "ic":
        dentro = D * 0.62 * (1 - 0.94 * _s((hh - 0.10) / 0.92) ** 0.75)                  # cingulo gordo atras y borde de 1 mm
        fuera = fuera * (1 - 0.55 * ro_)
        eje = -D * 0.02 * hh
    else:
        dentro = D * 0.56 * (1 - 0.25 * hh**2)
        cie = ((hh - 0.86) / 0.14).clip(0, 1)
        fuera, dentro, eje = fuera * (1 - 0.72 * cie**2.2), dentro * (1 - 0.90 * cie**2.2), 0 * hh
    f = np.where(sa > 0, fuera, dentro) * np.sign(sa) * np.abs(sa) ** ex + eje
    u = m / (W / 2)
    gor = np.where(sa > 0, 1.0, 0.0)
    f = f - lob * gor * (0.075 if tipo in "ic" else 0.07) * (np.exp(-(((u + 0.30) / 0.11) ** 2)) + np.exp(-(((u - 0.30) / 0.11) ** 2))) * _s((hh - 0.25) / 0.5) * _s((1.02 - hh) / 0.1)      # dos surcos suaves de los lobulos
    # borde: recto con ondas en los incisivos, en punta en caninos y premolares, dos puntas en las muelas
    x = u * (1.0 if cus == 1 else 2.0)
    pico = np.abs(x) if cus == 1 else np.abs(np.abs(x) - 1.0)
    if tipo == "i":
        e = (punta + 0.16) * np.abs(u) ** 3 + 0.05 * np.sin(u * 7.0 + g.uniform(0, 6)) + 0.05 * u
    else:
        e = punta * pico**1.15
    y = H * (1 - h[:, None]) + e * hh**3
    if tipo in "pm" and lob == 1.0:                                                     # la cuspide de adentro es mas corta: si no, de frente asoma un pedazo de diente suelto detras de la fila
        y = y + 2.4 * np.clip(-sa, 0, 1) * hh**2
    r = lambda: g.normal(0, 1)  # noqa: E731
    f = f + 0.05 * (np.sin(y * 0.9 + r()) * r() + lob * np.sin(m * 1.3 + r()) * r()) * gor     # ningun esmalte es liso
    P = np.stack([m, y * np.ones_like(m), f], -1)
    return P, np.broadcast_to(h[:, None], m.shape), u


def dentadura(lado, z0, ancho, fondo, y0, curva, semilla=3):
    """lado = 1 arriba (la encia queda arriba), -1 abajo. Devuelve dientes [(P, F, UV)] y encia (P, F, UV) en metros. UV de diente: x = alto en la corona, y = al azar por diente"""
    g = np.random.default_rng(semilla)
    A = Arco(z0 * 1000, ancho, fondo)
    D = ARRIBA if lado > 0 else ABAJO
    sal, centros = [], []
    for q in (1, -1):
        s = 0.03
        for i, d in enumerate(D):
            c = s + d[1] / 2
            s += d[1] - 0.06                                                              # se tocan
            P, h, u = corona(d, g, lob=1.0 if lado > 0 else 0.0)                          # abajo lisos: los dos surcos se leian como rayas
            P = P.reshape(-1, 3).copy()
            if q < 0:
                P[:, 0] *= -1
            gi = np.radians(d[6] * q + g.normal(0, 1.6))
            P[:, 0], P[:, 2] = P[:, 0] * np.cos(gi) + P[:, 2] * np.sin(gi), P[:, 2] * np.cos(gi) - P[:, 0] * np.sin(gi)
            inc = np.radians((9.0 if d[0] == "i" else 3.0) * (1 if lado > 0 else 0.6))    # el borde va mas adelante que la raiz
            P[:, 2] -= np.tan(inc) * P[:, 1]
            p, t, n = A.en(np.array(q * c))
            corre = d[7] + g.normal(0, 0.12) - d[3] * {"i": 0.36, "c": 0.42, "p": 0.40, "m": 0.40}[d[0]]
            alto = y0 * 1000 + lado * curva * (c / 40.0) ** 2 + lado * (0.28 if (d[0] == "i" and i == 1 and lado > 0) else 0.0) + g.normal(0, 0.05)
            X = np.stack([p[0] + P[:, 0] * t[0] + (P[:, 2] + corre) * n[0], alto + lado * P[:, 1], p[1] + P[:, 0] * t[1] + (P[:, 2] + corre) * n[1]], 1) / 1000
            F = _tira(h.shape[0], h.shape[1], True)
            N = normales(X, F)
            cen = X.mean(0)
            if ((X - cen) * N).sum() < 0:
                F = F[:, ::-1]
            sal.append((X.astype(np.float32), F, np.stack([h.ravel(), np.full(h.size, g.random())], 1).astype(np.float32)))
            centros.append((q * c, d[1], d[2], alto, inc))
    centros.sort()
    # encia: por fuera del arco, con el borde festoneado y una papila entre diente y diente
    cs, cw, ch, ca, ci = (np.array(x) for x in zip(*centros))
    s = np.linspace(cs[0] - 3, cs[-1] + 3, 900)
    k = np.abs(s[:, None] - cs[None]).argmin(1)
    u = ((s - cs[k]) / (cw[k] / 2)).clip(-1.2, 1.2)
    base = np.interp(s, cs, ca)
    alto = np.interp(s, cs, ch) * 0.96
    borde = alto - (alto * 0.30) * np.abs(u.clip(-1, 1)) ** 3.0                           # papila corta, tapada por el contacto largo
    v = np.r_[np.linspace(0, 1, 26), np.linspace(1, 14, 50)[1:]]                        # mm desde el borde; el primer milimetro es el rodete
    y = borde[:, None] + (v[None] - 0.0)
    p, t, n = A.en(s)
    tan = np.tan(np.interp(s, cs, ci))[:, None]
    gordo = -2.0 + 2.10 * _s(v / 0.60) ** 0.5                                            # sale de atras del diente y hace el rodete
    raiz = 0.40 * np.cos(np.pi * u.clip(-1, 1) / 2)[:, None] * np.exp(-((v / 7.0) ** 2))
    papila = -0.75 * np.abs(u[:, None]) ** 3 * np.exp(-((v / 2.5) ** 2))
    gr = g.normal(0, 1, (900, len(v)))
    if lado < 0:                                                                        # abajo se corta a los 4 mm: tapada por el labio, y mas abajo asomaba por el menton
        v = v * 0.30
        y = borde[:, None] + v[None]
        papila = papila * 0.5
    f = gordo[None] + raiz + papila - tan * y - 0.05 + 0.02 * gr * 0 + 0.10 * (v[None] - 4).clip(0, 20) ** 0.9 * 0.3
    X = np.stack([p[:, 0, None] + f * n[:, 0, None], base[:, None] + lado * y, p[:, 1, None] + f * n[:, 1, None]], -1) / 1000
    F = _tira(900, len(v), False)
    if lado > 0:
        F = F[:, ::-1]
    X = X.reshape(-1, 3)
    if (normales(X, F) * np.repeat(np.stack([n[:, 0], 0 * s, n[:, 1]], 1), len(v), 0)).sum() < 0:
        F = F[:, ::-1]
    enc = X.astype(np.float32), F, np.stack([np.broadcast_to(v / 14, f.shape).ravel(), np.repeat(s / 100, len(v))], 1).astype(np.float32)
    return sal, enc


def bulto(c, r, semilla=0, nudos=0.0, abierto=None):
    a, b = np.meshgrid(np.linspace(0, np.pi, 120), np.linspace(0, 2 * np.pi, 160), indexing="ij")
    q = np.stack([np.cos(a), np.sin(a) * np.cos(b), np.sin(a) * np.sin(b)], -1)
    P = (np.array(c) + q * np.array(r)).reshape(-1, 3)
    F = _tira(120, 160, False)
    if abierto is not None:
        F = F[(P[F, 2] < abierto).all(1)]
    return P.astype(np.float32), F, np.stack([a / np.pi, b / 6.2832], -1).reshape(-1, 2).astype(np.float32)


def borde_boca(P, G):
    """vecinos y recorrido del contorno abierto de la boca (el mas largo)"""
    e = np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]])
    u, c = np.unique(np.sort(e, 1), axis=0, return_counts=True)
    b = u[c == 1]
    b = b[(P[b][:, :, 1] > 1.59).all(1) & (P[b][:, :, 1] < 1.67).all(1) & (np.abs(P[b][:, :, 0]) < 0.045).all(1)]
    vec = {}
    for q, r in b:
        vec.setdefault(q, []).append(r)
        vec.setdefault(r, []).append(q)
    mejor, visto = [], set()
    for a in sorted(vec, key=lambda k: -P[k, 0]):
        if a in visto:
            continue
        orden, ant = [a], None
        while True:
            s = [k for k in vec[orden[-1]] if k != ant]
            ant = orden[-1]
            if not s or s[0] == a or s[0] in visto:
                break
            orden.append(s[0])
            visto.add(s[0])
        visto.add(a)
        if len(orden) > len(mejor):
            mejor = orden
    return vec, mejor


def saco(V, F, n=192):
    """forro de la boca: nace en el borde de adentro de los labios (el agujero de la malla de la cara), pasa por delante de la encia y va a la garganta. Asi no queda
    ningun borde suelto en las comisuras (Agustin 24/12 18:13: "pedazos de poligonos mezclados")"""
    V = V.astype(np.float64)
    _, uno, inv = np.unique(np.round(V / 2e-5).astype(int), axis=0, return_index=True, return_inverse=True)
    G = inv.ravel()[F]
    P = V[uno]
    vec, orden = borde_boca(P, G)
    a = orden[0]
    L = P[orden + [a]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    L = np.stack([np.interp(np.linspace(0, s[-1], n, endpoint=False), s, L[:, k]) for k in range(3)], 1)
    cen = np.array([0.0008, L[:, 1].mean()])
    d = L[:, :2] - cen
    an = np.arctan2(d[:, 1] / 0.017, d[:, 0] / 0.027)
    t = np.linspace(0, 1, 60)
    aros = []
    for k in t:
        w = _s(k / 0.16)                                             # primero se abre (surco entre labio y encia), despues va para atras y al final se cierra
        cie = 1 - 0.93 * _s((k - 0.62) / 0.38)
        z = np.where(k < 0.16, 0, 1) * (0.075 * _s((k - 0.10) / 0.90)) + 0.004 * w
        E = np.stack([cen[0] + 0.0365 * cie * np.cos(an), cen[1] - 0.002 + 0.0300 * cie * np.sin(an)], 1)
        aros.append(np.c_[L[:, :2] + (E - L[:, :2]) * w, L[:, 2] * (1 - _s((k - 0.05) / 0.4)) + 0.1450 * _s((k - 0.05) / 0.4) - z])
    X = np.array(aros)
    f = _tira(60, n, True)
    N = normales(X.reshape(-1, 3), f)
    if ((X.reshape(-1, 3) - np.array([cen[0], cen[1], 0.11])) * N)[60 * n // 3: 60 * n // 2].sum() > 0:           # mira hacia adentro
        f = f[:, ::-1]
    return X.reshape(-1, 3).astype(np.float32), f, np.stack([np.repeat(t, n), np.tile(np.linspace(0, 1, n), 60)], 1).astype(np.float32)


# ------------------------------------------------------------------ la cara con la boca abierta
EJE = np.array([0.0, 1.6900, 0.0680])                                                       # articulacion de la mandibula, delante del oido


def _geo(P, vec, semillas, tope):
    d = np.full(len(P), tope)
    q = []
    for s in semillas:
        d[s] = 0
        q.append((0.0, int(s)))
    heapq.heapify(q)
    while q:
        a, i = heapq.heappop(q)
        if a > d[i]:
            continue
        for j in vec[i]:
            b = a + float(np.linalg.norm(P[i] - P[j]))
            if b < d[j]:
                d[j] = b
                heapq.heappush(q, (b, j))
    return d


def girar(P, grados):
    a = np.radians(grados)
    q = P - EJE
    return EJE + np.stack([q[..., 0], q[..., 1] * np.cos(a) - q[..., 2] * np.sin(a), q[..., 1] * np.sin(a) + q[..., 2] * np.cos(a)], -1)


# Sonrisa de Messi medida en cuatro fotos (Agustin 24/12 19:56: "la sonrisa nop se parece"), en distancias entre ojos: boca 1.01 a 1.19 de ancho (media 1.06 = 61 mm; la nuestra daba 77),
# y 1.00 en un doble digital hecho sobre su escaneo (Luc Begin); comisuras 1.05 por debajo de los ojos, a la misma altura que el medio del labio de arriba, y 0.19 a 0.37 de abertura (15 mm), con el labio de abajo en U
MEDIA, ALTO, ABIERTA, CENTRO = 0.0295, 1.6425, 0.0130, 0.0008


# la boca cerrada del modelo, leida de la malla: comisuras y las dos lineas donde el labio se junta con la piel (x, y)
COMISURAS = np.array([(-0.0226, 1.6331), (0.0264, 1.6320)])
LINEA_ARRIBA = np.array([(-0.0226, 1.6340), (-0.0185, 1.6368), (-0.0130, 1.6392), (-0.0085, 1.6411), (0.0, 1.6408), (0.0080, 1.6418), (0.0128, 1.6406), (0.0172, 1.6382), (0.0220, 1.6356), (0.0264, 1.6330)])
LINEA_ABAJO = np.array([(-0.0226, 1.6322), (-0.0200, 1.6304), (-0.0130, 1.6268), (-0.0050, 1.6247), (0.0065, 1.6249), (0.0132, 1.6256), (0.0187, 1.6272), (0.0230, 1.6304), (0.0264, 1.6312)])


def labios_de(P, G):
    """puntos de afuera del labio de arriba y del de abajo, entre las dos comisuras (de ahi se mide el camino por la piel que separa un labio del otro)"""
    N = np.zeros_like(P)
    c = np.cross(P[G[:, 1]] - P[G[:, 0]], P[G[:, 2]] - P[G[:, 0]])
    for k in range(3):
        np.add.at(N, G[:, k], c)
    nz = N[:, 2] / np.maximum(np.linalg.norm(N, axis=1), 1e-12)
    nz *= np.sign(np.median(nz[(np.abs(P[:, 0]) < 0.02) & (P[:, 1] > 1.645) & (P[:, 1] < 1.655) & (P[:, 2] > 0.165)]))
    x, y = P[:, 0], P[:, 1]
    raya = np.interp(x, [COMISURAS[0, 0], 0.0, COMISURAS[1, 0]], [COMISURAS[0, 1], 1.6333, COMISURAS[1, 1]])
    ok = (nz > 0.25) & (P[:, 2] > 0.150) & (x > COMISURAS[0, 0] + 0.0006) & (x < COMISURAS[1, 0] - 0.0006)
    la, lb = np.interp(x, *LINEA_ARRIBA.T), np.interp(x, *LINEA_ABAJO.T)
    return np.flatnonzero(ok & (y > 0.5 * (raya + la)) & (y < la + 0.0010)), np.flatnonzero(ok & (y < 0.5 * (raya + lb)) & (y > lb - 0.0010))


def arco(x, h):
    """frente de los dientes de arriba, corrido h hacia afuera"""
    return 0.1192 + (0.0435 + h) * np.sqrt(np.clip(1 - ((x - 0.0008) / (0.0312 + h)) ** 2, 0.02, 1))


CORTE = None                                                                                # triangulos que tapaban la abertura en la ultima sonrisa (ver a_medida)


def a_medida(P, o, dA, dB, e, G, zona, fuerza):
    """corre los labios hasta las medidas de las fotos: marcas en las comisuras y en los cuatro bordes de los labios, y el resto de la piel las sigue de a poco"""
    global CORTE
    cx, med = COMISURAS[:, 0].mean(), np.ptp(COMISURAS[:, 0]) / 2
    tn = np.abs(P[:, 0] - cx) / med
    duro = 0.55 + 3.0 * (1 - _s((tn - 0.86) / 0.14))
    sup = 1 - _s(0.5 + duro * (dA - dB) / (np.minimum(dA, dB) + 0.0004))                    # 1 = labio de arriba. Entre las comisuras corta justo en la raya; mas afuera pasa de a poco, como un abanico
    raya = np.interp(P[:, 0], [COMISURAS[0, 0], 0.0, COMISURAS[1, 0]], [COMISURAS[0, 1], 1.6333, COMISURAS[1, 1]])
    hondo = _s((np.minimum(dA, dB) - 0.0135) / 0.0020) * (1 - _s((tn - 0.90) / 0.08))       # adentro de la boca el camino por la piel engania (pasa por la union de las puntas): manda la altura
    sup = sup + ((P[:, 1] > raya) * 1.0 - sup) * hondo
    # por dentro el modelo trae los dos labios pegados hasta 6 a 10 mm antes de la comisura (nunca se penso para abrir la boca): ahi se cortan, si no queda una cortina delante de los dientes
    cruza = lambda k: (sup[k] > 0.5).any(1) & (sup[k] <= 0.5).any(1) & (tn[k] < 0.95).all(1) & (P[k][:, :, 1] > 1.620).all(1) & (P[k][:, :, 1] < 1.650).all(1) & (P[k][:, :, 2] > 0.120).all(1)  # noqa: E731
    CORTE = cruza(G)
    e = e[~cruza(e)]
    n = np.maximum(np.bincount(e.ravel(), minlength=len(P)), 1)[:, None]
    fr = zona & (P[:, 1] > 1.612) & (P[:, 1] < 1.650) & (P[:, 2] > 0.140)
    marcas, meta, grupo = [], [], []

    def marca(i, q, g):
        marcas.append(int(i))
        meta.append(q)
        grupo.append(g)

    for s, (xc, yc) in zip((-1, 1), COMISURAS):
        d = np.where(fr, np.hypot(P[:, 0] - xc, P[:, 1] - yc) - 0.2 * P[:, 2], 9)
        marca(d.argmin(), (CENTRO + s * MEDIA, ALTO, arco(CENTRO + s * MEDIA, 0.0050)), 2)
    for t in (-0.92, -0.80, -0.62, -0.42, -0.21, 0.0, 0.21, 0.42, 0.62, 0.80, 0.92):
        x, xm = cx + t * med, CENTRO + t * MEDIA
        yl = ALTO - ABIERTA * (1 - abs(t) ** 2.6)                                           # borde del labio de abajo, en U
        for arriba in (True, False):
            c = np.flatnonzero(fr & (np.abs(P[:, 0] - x) < 0.0011) & ((sup > 0.6) if arriba else (sup < 0.4)))
            c = c[P[c, 2] > P[c, 2].max() - 0.0060]
            y = P[c, 1]
            libre = c[y.argmin() if arriba else y.argmax()]
            borde = c[np.abs(y - np.interp(x, *(LINEA_ARRIBA if arriba else LINEA_ABAJO).T)).argmin()]
            if arriba:
                marca(libre, (xm, ALTO + 0.0004 * (1 - abs(t)), arco(xm, 0.0040)), 0)
                marca(borde, (xm, ALTO + 0.0050 - 0.0034 * t**2, arco(xm, 0.0066 - 0.0012 * t**2)), 0)
            else:
                marca(libre, (xm, yl, arco(xm, 0.0036)), 1)
                marca(borde, (xm, yl - 0.0086 + 0.0070 * t**2, arco(xm, 0.0060 - 0.0008 * t**2)), 1)
    marcas, meta, grupo = np.array(marcas), np.array(meta), np.array(grupo)
    z_ = np.flatnonzero(zona & (np.linalg.norm(P - np.array([0, 1.632, 0.155]), axis=1) < 0.060))
    for vuelta in range(4):
        for g, peso in ((0, sup), (1, 1 - sup)):
            k = (grupo == g) | (grupo == 2)
            p = P[marcas[k]]
            r = (meta[k] - p - o[marcas[k]]) * fuerza
            nu = lambda a, b: np.exp(-((np.linalg.norm(a[:, None] - b[None], axis=2) / 0.0095) ** 2))  # noqa: E731
            w = np.linalg.solve(nu(p, p) + 0.03 * np.eye(len(p)), r)
            o[z_] += (nu(P[z_], p) @ w) * peso[z_, None]
        for _ in range(6):
            q = np.stack([np.bincount(e[:, 0], o[e[:, 1], j], len(P)) + np.bincount(e[:, 1], o[e[:, 0], j], len(P)) for j in range(3)], 1) / n
            o = np.where(zona[:, None], 0.5 * o + 0.5 * q, o)
    # lo humedo de adentro no cuelga por debajo del borde del labio (hacia una lengueta en cada punta): se dobla para adentro, delante de los dientes
    cerca = zona & (np.minimum(dA, dB) < 0.030) & (P[:, 1] > 1.618) & (P[:, 1] < 1.648) & (P[:, 2] > 0.120)
    for vuelta in range(3):
        q = P + o
        t = np.abs(q[:, 0] - CENTRO) / MEDIA
        dentro = cerca & (t < 1.0)
        sobra = np.where(dentro & (sup > 0.5), ALTO + 0.0004 * (1 - t) - q[:, 1], 0).clip(0, None)
        o[:, 1] += 1.35 * sobra
        sobra = np.where(dentro & (sup <= 0.5), q[:, 1] - (ALTO - ABIERTA * (1 - t.clip(0, 1) ** 2.6)), 0).clip(0, None)
        o[:, 1] -= 1.35 * sobra
        for _ in range(3):
            q = np.stack([np.bincount(e[:, 0], o[e[:, 1], j], len(P)) + np.bincount(e[:, 1], o[e[:, 0], j], len(P)) for j in range(3)], 1) / n
            o = np.where(cerca[:, None], 0.5 * o + 0.5 * q, o)
    m = (P + o)[G].mean(1)                                                                  # retazos de adentro que quedaron asomando en la abertura
    t = np.abs(m[:, 0] - CENTRO) / MEDIA
    CORTE |= (t < 0.96) & (m[:, 1] < ALTO - 0.0002) & (m[:, 1] > ALTO - ABIERTA * (1 - t.clip(0, 1) ** 2.6) + 0.0002) & (np.minimum(dA, dB)[G].min(1) > 0.0015) & (P[G][:, :, 1].min(1) > 1.618) & (P[G][:, :, 1].max(1) < 1.652) & (P[G][:, :, 2].min(1) > 0.120)
    # y el filo de los dos lados del corte: alli atras solo tiene que verse la sombra de la mejilla
    b = np.stack([(P[:, 0] + 0.05) / 0.0008, (P[:, 1] - 1.60) / 0.0008], 1).round().astype(int).clip(0, 129)
    ok = (np.abs(P[:, 0]) < 0.05) & (P[:, 1] > 1.60) & (P[:, 1] < 1.70)
    frente = np.zeros((132, 132))
    np.maximum.at(frente, (b[ok, 0] + 1, b[ok, 1] + 1), P[ok, 2])
    frente = np.max([np.roll(frente, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)[b[:, 0] + 1, b[:, 1] + 1]
    filo = ok & (P[:, 2] < frente - 0.0032) & (np.abs(P[:, 1] - raya) < 0.0045) & (tn > 0.45) & (tn < 0.985) & (P[:, 2] > 0.144)      # solo lo que esta tapado por el labio
    CORTE |= filo[G].all(1)
    q = P[marcas] + o[marcas]
    print("sonrisa a medida: boca %.0f mm de ancho, comisuras a %.1f y %.1f mm bajo los ojos, abierta %.0f mm; error medio %.1f mm" % (
        1e3 * (q[1, 0] - q[0, 0]), 1e3 * (1.7035 - q[0, 1]), 1e3 * (1.7035 - q[1, 1]), 1e3 * (q[2 + 20, 1] - q[2 + 22, 1]), 1e3 * np.linalg.norm(q - meta, axis=1).mean()))
    return o


def sonrisa(V, F, abre=3.2, risa=1.45, enojo=0.0, base=False):
    """cuanto se mueve cada punto de la piel: mandibula que gira, comisuras afuera y arriba, labio de arriba que sube y se estira, mejilla que empuja. enojo: labios que se
    corren y dejan los dientes a la vista (elevador del labio, risorio y depresor), nariz fruncida, surco hondo y mandibula apretada"""
    V = V.astype(np.float64)
    _, uno, inv = np.unique(np.round(V / 2e-5).astype(int), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    P = V[uno]
    G = inv[F]
    zona = (P[:, 1] > 1.52) & (P[:, 1] < 1.72) & (P[:, 2] > 0.02)
    vec = [[] for _ in P]
    E = np.unique(np.sort(np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]]), 1), axis=0)
    for a, b in E[zona[E].all(1)]:
        vec[a].append(b)
        vec[b].append(a)
    arr, aba = labios_de(P, G)
    dA, dB = _geo(P, vec, arr, 0.2), _geo(P, vec, aba, 0.2)
    man = _s((dA - dB + 0.008) / 0.018)                                                    # 1 = va con la mandibula
    man = np.where(zona, man, (P[:, 1] < 1.62) * 1.0)
    man *= _s((P[:, 1] - 1.500) / 0.075)                                                   # el cuello no gira
    o = (girar(P, abre) - P) * man[:, None]
    boca = np.minimum(dA, dB)
    for s, k in ((1, 1.06), (-1, 0.94)):
        c = np.array([s * 0.0262, 1.6318, 0.1500])
        d = np.linalg.norm(P - c, axis=1)
        w = np.exp(-((d / (0.0170 if enojo else (0.0245 if base else 0.0195))) ** 2)) * k * risa
        o += w[:, None] * (np.array([s * 0.0058, 0.0044, -0.0046]) if enojo else np.array([s * 0.0046, 0.0046, -0.0046] if base else [s * 0.0088, 0.0052, -0.0068]))      # en sus fotos la boca pasa de 52 a casi 70 mm
        m = np.array([s * 0.0400, 1.6640, 0.1400])                                        # mejilla
        w = np.exp(-((np.linalg.norm((P - m) * np.array([1, 1.1, 0.8]), axis=1) / 0.0170) ** 2)) * k * risa
        o += w[:, None] * (np.array([s * 0.0022, 0.0040, 0.0030]) if enojo else np.array([s * 0.0022, 0.0040, 0.0026] if base else [s * 0.0024, 0.0046, 0.0040]))
        a, b = np.array([s * 0.0205, 1.6625, 0.1660]), np.array([s * 0.0345, 1.6330, 0.1480])      # surco de la nariz a la boca
        t = (((P - a) @ (b - a)) / ((b - a) @ (b - a))).clip(0, 1)
        ds = np.linalg.norm(P - (a + t[:, None] * (b - a)), axis=1)
        o[:, 2] -= (0.0009 if base else 0.0020) * np.exp(-((ds / (0.0048 if base else 0.0030)) ** 2)) * np.sin(np.pi * (0.12 + 0.8 * t)) * k * risa
    an = 0.0200 if enojo else 0.0255
    # el borde libre del labio se mueve mas que el borde de la piel: al sonreir los labios se afinan (al reves quedaban gruesos y rojos en las puntas)
    la = np.exp(-(((P[:, 1] - (1.6400 if enojo else 1.6366)) / 0.0085) ** 2)) * np.exp(-((P[:, 0] / an) ** 4)) * (1 - man) * (P[:, 2] > 0.130)
    o += la[:, None] * np.array([0, 0.0050 if enojo else 0.0034, -0.0042 if enojo else 0.0]) * (0.92 + 0.40 * np.clip((np.abs(P[:, 0]) - 0.006) / 0.014, 0, 1))[:, None] * risa                              # sube el labio de arriba y se aplana contra los dientes
    if not enojo:                      # hacia atras va todo el labio junto: si el borde de abajo entra mas que el de arriba, el labio queda mirando al piso y de frente no se ve
        o[:, 2] -= 0.0017 * risa * np.exp(-(((P[:, 1] - 1.6410) / 0.0140) ** 2)) * np.exp(-((P[:, 0] / an) ** 4)) * (1 - man) * (P[:, 2] > 0.130)
    lb = np.exp(-(((P[:, 1] - (1.6280 if enojo else 1.6318)) / 0.0080) ** 2)) * np.exp(-((P[:, 0] / 0.0200) ** 2)) * man * (P[:, 2] > 0.135)
    o += lb[:, None] * np.array([0, -0.0046 if enojo else -0.0034, -0.0014]) * risa                              # el de abajo baja y muestra los dientes de abajo
    if enojo:                          # en los cuadros donde esta enojado de verdad (Weghorst 2022, clasico 2018, San Jose 2025) abre bien los ojos, muestra sobre todo los dientes de ABAJO y el labio de arriba casi no sube
        x, y = np.abs(P[:, 0]), P[:, 1]
        fr = _s((P[:, 2] - 0.118) / 0.022)
        cuad = np.exp(-((x / 0.0265) ** 6))                                                # boca cuadrada: sube y baja parejo hasta cerca de las comisuras
        o[:, 1] += enojo * 0.0066 * np.exp(-(((y - 1.6350) / 0.0066) ** 2)) * cuad * (1 - man) * fr * (0.92 + 0.10 * np.exp(-(((x - 0.013) / 0.007) ** 2)))
        o[:, 2] += enojo * -0.0012 * np.exp(-(((y - 1.6370) / 0.0050) ** 2)) * cuad * (1 - man) * fr
        o[:, 1] -= enojo * 0.0128 * np.exp(-(((y - 1.6305) / 0.0072) ** 2)) * cuad * man * fr
        o[:, 2] -= enojo * 0.0012 * np.exp(-(((y - 1.6270) / 0.0095) ** 2)) * cuad * man * fr
        for s, k in ((1, 1.05), (-1, 0.95)):                                                 # un lado tira mas que el otro
            d = lambda c, r: np.exp(-((np.linalg.norm(P - np.array([s * c[0], c[1], c[2]]), axis=1) / r) ** 2)) * k * enojo  # noqa: E731
            o += d((0.0262, 1.6318, 0.1500), 0.0150)[:, None] * np.array([s * 0.0085, -0.0006, -0.0052])
            o += d((0.0160, 1.6680, 0.1720), 0.0085)[:, None] * np.array([s * 0.0012, 0.0012, -0.0004])       # ala de la nariz
            o += d((0.0330, 1.6680, 0.1480), 0.0150)[:, None] * np.array([s * 0.0014, 0.0030, 0.0032])       # mejilla que se junta debajo del ojo
            o += d((0.0148, 1.6650, 0.1650), 0.0060)[:, None] * np.array([s * 0.0014, 0.0004, 0.0004])       # se abre la fosa (AU38)
            o += d((0.0600, 1.6260, 0.0760), 0.0170)[:, None] * np.array([s * 0.0030, 0.0, 0.0006])          # masetero
            a, b = np.array([s * 0.0185, 1.6700, 0.1660]), np.array([s * 0.0360, 1.6270, 0.1440])
            t = (((P - a) @ (b - a)) / ((b - a) @ (b - a))).clip(0, 1)
            ds = np.linalg.norm(P - (a + t[:, None] * (b - a)), axis=1)
            o[:, 2] -= 0.0030 * np.exp(-((ds / 0.0030) ** 2)) * np.sin(np.pi * (0.18 + 0.72 * t)) * k * enojo
    if enojo:                                                                              # menton que sube y se arruga (AU17), labio tenso y mas fino (AU23)
        me = np.exp(-(((x / 0.0180) ** 2) ** 1.4)) * np.exp(-(((y - 1.6020) / 0.0110) ** 2)) * _s((P[:, 2] - 0.125) / 0.02)
        o += enojo * me[:, None] * np.array([0, 0.0030, 0.0016])
        o[:, 2] -= enojo * 0.0014 * np.exp(-(((y - 1.6150) / 0.0032) ** 2)) * np.exp(-((x / 0.0170) ** 4)) * fr          # surco entre el labio y el menton
    fino = np.exp(-((boca / 0.010) ** 2)) * (P[:, 2] > 0.135)
    o[:, 0] += 0.05 * P[:, 0] * fino * risa
    e = E[zona[E].all(1)]                                                                  # se empareja entre vecinos: sin esto quedaban pellizcos en las comisuras. No cruza de un labio al otro
    n = np.maximum(np.bincount(e.ravel(), minlength=len(P)), 1)[:, None]
    for _ in range(16 if enojo else 30):
        q = np.stack([np.bincount(e[:, 0], o[e[:, 1], k], len(P)) + np.bincount(e[:, 1], o[e[:, 0], k], len(P)) for k in range(3)], 1) / n
        o = np.where(zona[:, None], 0.5 * o + 0.5 * q, o)
    if base:                                                                               # version 10: solo la piel de alrededor; la boca la modela boca_nueva.py
        return P, o, inv, zona, e
    if not enojo:
        o = a_medida(P, o, dA, dB, e, G, zona, risa / 1.75)
    if not enojo:                      # el labio de arriba no se mete en los dientes (en 2K quedaba detras y parecia que no habia labio): guarda al menos la mitad de la distancia que tenia
        def fuera(q):                  # distancia al frente de los dientes de arriba, en metros
            a, b, c = 0.0312, 0.0435, 0.1612 - 0.0420
            r = np.hypot((q[:, 0] - 0.0008) / a, (q[:, 2] - c).clip(0.001, None) / b)
            return (r - 1) * np.hypot(q[:, 0], q[:, 2] - c) / np.maximum(r, 0.2)

        lab = (man < 0.5) & (P[:, 1] > 1.6300) & (P[:, 1] < 1.6520) & (np.abs(P[:, 0]) < 0.034) & (P[:, 2] > 0.125)
        for _ in range(4):
            falta = np.where(lab, (0.55 * fuera(P).clip(0.0012, 0.0070) - fuera(P + o)).clip(0, None), 0.0)
            print("labio contra dientes: %d puntos, hasta %.1f mm" % ((falta > 0).sum(), falta.max() * 1e3))
            if falta.max() < 1e-4:
                break
            for _ in range(5):
                falta = np.maximum(falta, 0.5 * falta + 0.5 * (np.bincount(e[:, 0], falta[e[:, 1]], len(P)) + np.bincount(e[:, 1], falta[e[:, 0]], len(P))) / n[:, 0])
            h = np.stack([P[:, 0] + o[:, 0], 0 * o[:, 0], (P[:, 2] + o[:, 2] - 0.1192)], 1)
            o += falta[:, None] * h / np.linalg.norm(h, axis=1, keepdims=True)
    return o[inv].astype(np.float32)
