# PES21 FX (03/12) - TORSO ESCULPIDO DESDE CERO, v2 (Agustin: la v1 de volumenes sueltos "no es para nada realista"; mando 5 fotos
# de referencia: fisico atletico de futbolista, definido pero suave, hombros anchos, cintura fina, pecho plano).
# Metodo (como se modela a mano): 1) SILUETA: el tronco sale de perfiles por altura (ancho, frente, espalda) y los hombros de pocas
# masas grandes bien fundidas; 2) RELIEVE: los grupos musculares, los huesos que se ven y la grasa se suman como altura sobre esa
# piel (almohadas de borde blando y surcos), en milimetros reales; 3) DETALLE fino y horneado (bake) del normal map.
# Limites: pegar con los brazos (arm.fmdl) y el cuello del juego, entrar bajo las camisetas. Ejes: x izquierda, y arriba, z adelante (m).
import numpy as np
from scipy.ndimage import gaussian_filter
from sdf_lib import Elip, Caps, Curva, Grilla, rot, smin

EJE_BRAZO = np.array([0.737, -0.676, 0.0])                 # el brazo del juego baja 42.5 grados (pose de armado)
HOMBRO = np.array([0.210, 1.424, 0.018])                   # cabeza del humero (sobre el eje del brazo del juego)

# ---------------------------------------------------------------------------------------------- 1) silueta
#          y     ancho  frente  espalda  z del ancho  n frente  n espalda
PERFIL = np.array([
    (0.94, 0.150, 0.140, -0.050, 0.060, 2.4, 2.6),
    (1.00, 0.150, 0.150, -0.046, 0.066, 2.4, 2.6),         # cadera, bajo el short
    (1.06, 0.146, 0.157, -0.040, 0.066, 2.4, 2.6),
    (1.10, 0.142, 0.159, -0.036, 0.066, 2.4, 2.6),         # ombligo
    (1.16, 0.140, 0.157, -0.036, 0.062, 2.4, 2.7),         # cintura (lo mas angosto)
    (1.22, 0.145, 0.158, -0.042, 0.054, 2.5, 2.8),
    (1.28, 0.157, 0.160, -0.050, 0.040, 2.6, 3.0),         # fin de las costillas
    (1.33, 0.170, 0.160, -0.056, 0.028, 2.7, 3.0),         # linea de las tetillas
    (1.38, 0.176, 0.157, -0.061, 0.022, 2.7, 3.0),         # axila
    (1.42, 0.168, 0.150, -0.064, 0.020, 2.6, 3.0),
    (1.46, 0.148, 0.136, -0.062, 0.022, 2.5, 2.8),
    (1.50, 0.112, 0.110, -0.052, 0.026, 2.3, 2.5),
    (1.54, 0.078, 0.094, -0.034, 0.032, 2.1, 2.1),
    (1.60, 0.058, 0.092, -0.024, 0.038, 2.0, 2.0),         # cuello
    (1.70, 0.056, 0.096, -0.018, 0.044, 2.0, 2.0)])

def perfil(y):
    return [np.interp(y, PERFIL[:, 0], PERFIL[:, k]) for k in range(1, 7)]

def tronco(P):
    """distancia aproximada a la piel del tronco (superelipse por altura)"""
    x = np.abs(P[..., 0]); y = P[..., 1]; z = P[..., 2]
    a, zf, zb, zc, nf, nb = perfil(y)
    ad = z >= zc; d = np.where(ad, zf - zc, zc - zb); n = np.where(ad, nf, nb)
    u = x / a; v = np.abs(z - zc) / d
    r = (u ** n + v ** n) ** (1.0 / n); R = np.hypot(x, z - zc)
    return np.where(r > 1e-6, R * (1 - 1 / np.maximum(r, 1e-6)), -np.minimum(a, d))

def silueta(paso):
    g = Grilla(paso=paso)
    n = g.n; P = g._pts(np.zeros(3, int), n)
    g.D = tronco(P).astype(np.float32)
    S = g.sumar
    S(Curva([(0.070, 1.515, -0.005), (0.130, 1.497, -0.004), (0.186, 1.478, 0.004)], [0.030, 0.027, 0.028]), 0.045)     # linea del hombro (trapecio, acromion)
    S(Elip(HOMBRO + 0.020 * EJE_BRAZO + [0.008, 0.012, 0.0], (0.062, 0.049, 0.052), rot(az=-42.5)), 0.035)            # deltoides
    S(Caps(HOMBRO, HOMBRO + 0.40 * EJE_BRAZO, 0.0445, 0.040), 0.02)                                                    # brazo (sigue al del juego)
    S(Curva([(0.120, 1.372, 0.100), (0.172, 1.390, 0.068), (0.218, 1.402, 0.040)], [0.027, 0.024, 0.020]), 0.035)      # pliegue de adelante de la axila (pectoral al brazo)
    S(Curva([(0.138, 1.335, -0.030), (0.174, 1.372, -0.022), (0.206, 1.398, -0.008)], [0.024, 0.022, 0.018]), 0.035)   # pliegue de atras (dorsal y redondo mayor al brazo)
    D, lo = g.entero()
    return gaussian_filter(D, 0.003 / paso), lo

# ---------------------------------------------------------------------------------------------- 2) relieve
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def gau(d, w): return np.exp(-0.5 * (d / w) ** 2)

def d_poligono(px, py, V):
    """distancia con signo (negativa adentro) de puntos 2D a un poligono (lista de vertices)"""
    V = np.asarray(V, float); d = np.full(px.shape, 1e9); s = np.ones(px.shape)
    for i in range(len(V)):
        a = V[i]; b = V[i - 1]; ex, ey = a - b; wx = px - b[0]; wy = py - b[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        c1 = py >= b[1]; c2 = py < a[1]; c3 = ex * wy > ey * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)

def d_linea(px, py, V):
    V = np.asarray(V, float); d = np.full(px.shape, 1e9)
    for i in range(len(V) - 1):
        b = V[i]; ex, ey = V[i + 1] - b; wx = px - b[0]; wy = py - b[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
    return np.sqrt(d)

def almohada(sd, borde, afuera=0.003): return 1 - ss(-borde, afuera, sd)

PECTORAL = [(0.010, 1.440), (0.060, 1.452), (0.120, 1.452), (0.165, 1.425), (0.182, 1.395), (0.164, 1.350), (0.136, 1.318),
            (0.100, 1.300), (0.060, 1.296), (0.026, 1.304), (0.010, 1.320)]
PECTORAL_BAJO = [(0.012, 1.312), (0.030, 1.302), (0.060, 1.296), (0.100, 1.300), (0.136, 1.318), (0.164, 1.350)]
INFRAESPINOSO = [(0.076, 1.338), (0.064, 1.440), (0.160, 1.446), (0.172, 1.400), (0.130, 1.346)]
DORSAL = [(0.100, 1.360), (0.178, 1.372), (0.174, 1.300), (0.152, 1.220), (0.122, 1.150), (0.070, 1.105), (0.040, 1.160), (0.050, 1.260), (0.070, 1.330)]

def relieve(x, y, z, definicion=1.0, grasa=1.0):
    """altura (m, + = sale) sobre la silueta en cada punto. definicion: cuanto se marcan los musculos; grasa: cuanto los tapa."""
    ax = np.abs(x); a, zf, zb, zc, nf, nb = perfil(y)
    phi = np.degrees(np.arctan2(ax / a, (z - zc) / np.where(z >= zc, zf - zc, zc - zb)))        # 0 frente, 90 costado, 180 columna
    wf = 1 - ss(70, 100, phi); wb = ss(95, 125, phi)
    tronco_ = 1 - ss(0.170, 0.205, ax) * ss(1.34, 1.39, y)                                      # 0 en el brazo
    s = phi * (np.pi / 180) * a                                                                # largo de arco alrededor del torso (m)
    m = definicion; h = np.zeros(x.shape, np.float32)
    # ----- frente
    sd = d_poligono(ax, y, PECTORAL); lleno = 0.50 + 0.50 * ss(1.445, 1.335, y)                 # pectoral: plano arriba, lleno abajo y afuera
    h += wf * (0.0075 * (0.6 + 0.4 * m)) * almohada(sd, 0.024) * lleno * (0.85 + 0.15 * ss(0.02, 0.12, ax))
    h -= wf * 0.0015 * m * gau(d_linea(ax, y, PECTORAL_BAJO) , 0.006) * (sd > -0.004)           #   pliegue bajo el pectoral
    h -= wf * 0.0020 * m * gau(ax, 0.009) * ss(1.29, 1.33, y) * (1 - ss(1.43, 1.46, y))         # surco del esternon
    h -= wf * 0.0040 * gau(np.hypot(ax, y - 1.466), 0.012)                                      # hueco sobre el esternon
    cl = d_linea(ax, y, [(0.018, 1.462), (0.070, 1.470), (0.120, 1.479), (0.176, 1.487)])
    h += 0.0034 * gau(cl, 0.0065) * (1 - ss(85, 115, phi)) * (z > 0.0)                          # clavicula
    h -= 0.0025 * wf * np.exp(-0.5 * (((ax - 0.085) / 0.030) ** 2 + ((y - 1.496) / 0.011) ** 2))  # hueco de arriba de la clavicula
    h -= 0.0018 * m * wf * gau(d_linea(ax, y, [(0.150, 1.452), (0.172, 1.415), (0.190, 1.385)]), 0.007)   # surco entre deltoides y pectoral
    recto = almohada(d_poligono(ax, y, [(0.004, 1.000), (0.004, 1.282), (0.050, 1.276), (0.068, 1.240), (0.070, 1.100), (0.050, 1.000)]), 0.012)
    filas = sum(gau(y - (yi + 0.05 * (ax - 0.035)), 0.0055) for yi in (1.236, 1.180, 1.124))
    h += wf * 0.0026 * (0.5 + 0.5 * m) * recto * (1 - 0.3 * ss(1.11, 1.03, y))                  # recto abdominal
    h -= wf * 0.0022 * m * recto * np.clip(filas, 0, 1)                                         #   sus cortes
    h -= wf * 0.0024 * m * gau(ax, 0.0065) * ss(1.03, 1.07, y) * (1 - ss(1.27, 1.30, y))        # linea alba
    h -= wf * 0.0014 * m * gau(ax - (0.073 + 0.008 * ss(1.10, 1.26, y)), 0.008) * ss(1.03, 1.07, y) * (1 - ss(1.24, 1.28, y))   # linea semilunar
    h += wf * 0.0014 * m * gau(d_linea(ax, y, [(0.014, 1.284), (0.052, 1.262), (0.096, 1.226), (0.128, 1.186)]), 0.012)        # borde de las costillas
    h -= wf * 0.0012 * m * gau(np.hypot(ax, y - 1.268) , 0.016)                                 # hueco del estomago bajo el esternon
    for i in range(4):                                                                          # serrato (dedos sobre las costillas)
        c, e = np.cos(np.radians(38)), np.sin(np.radians(38)); ds = s - np.radians(64 + 5 * i) * a; dy = y - (1.290 - 0.033 * i)
        h += 0.0019 * m * np.exp(-0.5 * (((c * ds + e * dy) / 0.016) ** 2 + ((-e * ds + c * dy) / 0.0065) ** 2)) * tronco_
    h += 0.0022 * (0.6 + 0.4 * grasa) * np.exp(-0.5 * (((phi - 78) / 24) ** 2 + ((y - 1.085) / 0.045) ** 2))                    # oblicuo sobre la cadera
    h -= 0.0024 * m * gau(d_linea(phi * 0.0025, y, [(95 * 0.0025, 1.064), (62 * 0.0025, 1.040), (36 * 0.0025, 1.000)]), 0.008)  # surco de la ingle (la V)
    # ----- espalda
    h -= wb * (0.0030 + 0.0018 * (1 - ss(1.10, 1.24, y))) * gau(ax, 0.013) * ss(1.00, 1.04, y) * (1 - ss(1.44, 1.50, y))       # canal de la columna
    h += wb * 0.0026 * gau(ax - 0.040, 0.020) * (1 - ss(1.20, 1.34, y)) * ss(0.98, 1.03, y)                                    # erectores (lumbares)
    h += wb * 0.0030 * (0.6 + 0.4 * m) * almohada(d_poligono(ax, y, INFRAESPINOSO), 0.020) * tronco_                           # infraespinoso / escapula
    h += wb * 0.0016 * m * gau(d_linea(ax, y, [(0.078, 1.330), (0.063, 1.400), (0.070, 1.448)]), 0.009)                        # borde de la escapula
    h += 0.0024 * gau(d_linea(ax, y, [(0.066, 1.449), (0.130, 1.470), (0.186, 1.486)]), 0.008) * ss(85, 110, phi) * (z < 0.02) # espina de la escapula
    h += wb * 0.0032 * (0.6 + 0.4 * m) * almohada(d_poligono(ax, y, DORSAL), 0.026) * tronco_                                  # dorsal ancho
    h += wb * 0.0014 * m * almohada(d_poligono(ax, y, [(0.0, 1.250), (0.060, 1.390), (0.050, 1.450), (0.0, 1.470)]), 0.020)    # trapecio bajo y medio
    # ----- grasa: rellena un poco la panza baja y la zona lumbar
    h += 0.0020 * (grasa - 0.5) * (1 - ss(1.08, 1.20, y)) * (0.6 * wf + 0.8 * wb + 0.4)
    return h

def detalles_piel(D, lo, paso):
    """ombligo y tetillas"""
    from sdf_lib import smax
    n = np.array(D.shape)
    def local(c, r):
        i0 = np.maximum(np.floor((np.array(c) - r - lo) / paso).astype(int), 0); i1 = np.minimum(np.ceil((np.array(c) + r - lo) / paso).astype(int) + 1, n)
        sl = tuple(slice(a, b) for a, b in zip(i0, i1)); P = np.stack(np.meshgrid(*[lo[k] + paso * np.arange(i0[k], i1[k]) for k in range(3)], indexing="ij"), -1); return sl, P
    def frente(x, y):
        i = int(round((x - lo[0]) / paso)); j = int(round((y - lo[1]) / paso)); col = D[i, j]; k = np.nonzero(col < 0)[0].max(); return lo[2] + paso * (k + col[k] / (col[k] - col[k + 1]))
    zo = frente(0.0, 1.100); sl, P = local((0, 1.100, zo), 0.03)
    D[sl] = smax(D[sl], -Elip((0, 1.100, zo - 0.002), (0.0070, 0.0058, 0.011))(P).astype(np.float32), 0.006)
    D[sl] = smax(D[sl], -Elip((0, 1.106, zo + 0.001), (0.010, 0.011, 0.0035))(P).astype(np.float32), 0.008)
    for sx in (1, -1):
        zt = frente(sx * 0.098, 1.318); sl, P = local((sx * 0.098, 1.318, zt), 0.025)
        D[sl] = smin(D[sl], Elip((sx * 0.098, 1.318, zt - 0.0006), (0.0100, 0.0100, 0.0014))(P).astype(np.float32), 0.004)
        D[sl] = smin(D[sl], Elip((sx * 0.098, 1.318, zt + 0.0006), (0.0030, 0.0030, 0.0026))(P).astype(np.float32), 0.002)
    return D

def construir(pasada=2, paso=0.0025, definicion=0.85, grasa=1.0):
    """devuelve (campo de todo el cuerpo, origen). pasada 1 = solo la silueta."""
    D, lo = silueta(paso)
    if pasada == 1: return D, lo
    n = D.shape; ax_ = [lo[k] + paso * np.arange(n[k]) for k in range(3)]
    idx = np.nonzero(np.abs(D) < 0.03); x = ax_[0][idx[0]]; y = ax_[1][idx[1]]; z = ax_[2][idx[2]]
    H = np.zeros(D.shape, np.float32); H[idx] = relieve(x, y, z, definicion, grasa)
    D = D - H
    D = gaussian_filter(D, 0.0016 / paso)
    return detalles_piel(D, lo, paso), lo
