# PES21 FX (03/12) - ESCULTURA DEL TORSO DESDE CERO: primitivas de distancia con signo (SDF) y una grilla para evaluarlas.
# Pedido de Agustin: "rehace el modelo completo... como un modelador 3D profesional... el de Konami solo como referencia".
# Cada volumen (hueso, musculo, grasa) es una primitiva; se unen con union suave (k = cuanto se funden: k chico = surco marcado).
# Ejes del juego: x = izquierda del jugador, y = arriba, z = adelante; metros. Todo se define en un lado (x >= 0) y se espeja.
import numpy as np

def rot(ax=0.0, ay=0.0, az=0.0):
    """matriz de giro (grados) z * y * x"""
    a, b, c = np.radians([ax, ay, az])
    Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx

class Elip:
    """elipsoide: centro c, radios r, giro R (columnas = ejes propios)"""
    def __init__(s, c, r, R=None): s.c = np.array(c, float); s.r = np.array(r, float); s.R = np.eye(3) if R is None else R
    def caja(s):
        e = np.abs(s.R) @ s.r; return s.c - e, s.c + e
    def __call__(s, P):
        q = (P - s.c) @ s.R; k0 = np.linalg.norm(q / s.r, axis=-1); k1 = np.linalg.norm(q / (s.r * s.r), axis=-1)
        return np.where(k1 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-9), -s.r.min())

class Caps:
    """capsula de a a b con radio ra -> rb; ez = aplastado (radio en z * ez) en el marco del mundo"""
    def __init__(s, a, b, ra, rb=None, esc=(1, 1, 1)):
        s.a = np.array(a, float); s.b = np.array(b, float); s.ra = ra; s.rb = ra if rb is None else rb; s.esc = np.array(esc, float)
    def caja(s):
        m = max(s.ra, s.rb) * s.esc.max(); return np.minimum(s.a, s.b) - m, np.maximum(s.a, s.b) + m
    def __call__(s, P):
        ab = s.b - s.a; t = np.clip(((P - s.a) @ ab) / (ab @ ab), 0, 1)
        d = (P - s.a - t[..., None] * ab) / s.esc
        return (np.linalg.norm(d, axis=-1) - (s.ra + (s.rb - s.ra) * t)) * s.esc.min()

class Curva:
    """tubo por una poligonal de puntos con radios (cadena de capsulas)"""
    def __init__(s, pts, rad, esc=(1, 1, 1)):
        s.seg = [Caps(pts[i], pts[i + 1], rad[i], rad[i + 1], esc) for i in range(len(pts) - 1)]
    def caja(s):
        lo = np.min([c.caja()[0] for c in s.seg], 0); hi = np.max([c.caja()[1] for c in s.seg], 0); return lo, hi
    def __call__(s, P):
        d = s.seg[0](P)
        for c in s.seg[1:]: d = np.minimum(d, c(P))
        return d

def smin(a, b, k):
    if k <= 0: return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * h * k / 6.0      # cubica: sin salto de curvatura
def smax(a, b, k): return -smin(-a, -b, k)

class Grilla:
    """mitad x >= 0 del cuerpo (se espeja al final). paso en metros."""
    def __init__(s, lo=(0.0, 0.93, -0.14), hi=(0.36, 1.68, 0.23), paso=0.002):
        s.lo = np.array(lo, float); s.paso = paso; s.n = np.ceil((np.array(hi) - s.lo) / paso).astype(int) + 1
        s.D = np.full(s.n, 1.0, np.float32); s.warp = None
    def _caja(s, prim, margen):
        lo, hi = prim.caja(); lo = lo.copy(); hi = hi.copy()
        if lo[0] < 0.06: lo[0] = min(lo[0], -hi[0])
        i0 = np.clip(np.floor((lo - margen - s.lo) / s.paso).astype(int), 0, s.n - 1); i1 = np.clip(np.ceil((hi + margen - s.lo) / s.paso).astype(int) + 1, 1, s.n)
        return i0, i1
    def _pts(s, i0, i1):
        ax = [s.lo[k] + s.paso * np.arange(i0[k], i1[k]) for k in range(3)]
        return np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    def _sim(s, prim, i0, i1):
        P = s._pts(i0, i1)
        if s.warp is not None: P = s.warp(P)
        d = prim(P)
        if prim.caja()[0][0] < 0.06: d = np.minimum(d, prim(P * [-1, 1, 1]))     # cerca del medio: tambien la copia espejada
        return d.astype(np.float32)
    def sumar(s, prim, k):
        i0, i1 = s._caja(prim, 3 * k + 0.13)
        if np.any(i1 - i0 < 2): return
        sl = tuple(slice(a, b) for a, b in zip(i0, i1)); d = s._sim(prim, i0, i1)
        s.D[sl] = smin(s.D[sl], d, k)
    def restar(s, prim, k):
        i0, i1 = s._caja(prim, 3 * k + 0.13)
        if np.any(i1 - i0 < 2): return
        sl = tuple(slice(a, b) for a, b in zip(i0, i1)); d = s._sim(prim, i0, i1)
        s.D[sl] = smax(s.D[sl], -d, k)
    def entero(s):
        """campo de todo el cuerpo (espejado en x): devuelve D, origen"""
        D = np.concatenate([s.D[:0:-1], s.D], 0); lo = s.lo.copy(); lo[0] = -s.paso * (s.n[0] - 1); return D, lo
