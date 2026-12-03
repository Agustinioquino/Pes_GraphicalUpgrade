# PES21 FX (03/12) - TORSO REHECHO, MODELADO SOBRE LA MALLA DE POLIGONOS (regla de Agustin: 'modela como un modelador profesional
# de Konami'; 'no trabajes en formas geometricas basicas, un cuerpo real no es simetrico'; 'realismo sobre todo, no exageracion').
# Flujo de un modelador de juegos:
#   1) MALLA DE JUEGO (low poly): la retopologia de Konami (mismos vertices, UV y pesos); se mueven los vertices a la forma nueva:
#      proporciones (cintura mas fina, vientre plano) + masas grandes (pectoral, dorsal, canal de la columna, escapula).
#   2) ALTO DETALLE: la misma malla subdividida + relieve fino (linea alba, cortes del recto, serrato, clavicula, surcos); eso es lo
#      que despues se hornea al normal map. El detalle fino no se guarda en los vertices del juego.
# El relieve NO usa volumenes geometricos: son masas anchas y trazos blandos (como pasadas de arcilla), con las dos mitades distintas
# (deformacion suave no simetrica + cortes del abdomen desparejos) y alturas chicas (mm).
# Todo se evalua en las coordenadas ORIGINALES de Konami, asi el relieve cae donde la textura tiene tetillas y ombligo.
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..', 'escultura')]
from fmdl import Fmdl, meshes
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

MM = 0.001
ZC = 0.060                                                     # centro del torso en z (frente = +z)
TETILLA = np.array([0.100, 1.356, 0.149]); OMBLIGO = np.array([-0.003, 1.1236, 0.1656])   # medidos en la malla / textura de Konami

def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def gau(d, s): return np.exp(-0.5 * (d / s) ** 2)
def curva(pts):
    p = np.array(pts, float); return PchipInterpolator(p[:, 0], p[:, 1], extrapolate=False)
def ev(c, x, fuera=0.0):
    v = c(x); return np.where(np.isnan(v), fuera, v)

# ---------------------------------------------------------------- malla
def cargar(fmdl, ks=(1, 2, 3)):
    """Mallas del torso -> P (todos los vertices, en orden de archivo), F hacia afuera, uv, y la soldadura (inv: vertice -> soldado)."""
    M = meshes(Fmdl(fmdl)); P = []; F = []; UV = []; n = 0; cortes = []
    for k in ks:
        m = M[k]; P.append(m["pos"].astype(np.float64)); UV.append(m["uv"][:, :2].astype(np.float64))
        F.append(m["faces"].reshape(-1, 3)[:, ::-1] + n); cortes.append((k, n, len(m["pos"]))); n += len(m["pos"])
    P = np.concatenate(P); F = np.concatenate(F); UV = np.concatenate(UV)
    _, idx, inv = np.unique(np.round(P / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    return dict(P=P, F=F, UV=UV, idx=idx, inv=inv.ravel(), cortes=cortes)

def normales(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N = np.zeros_like(P)
    for k in range(3): np.add.at(N, F[:, k], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-20)

def bordes(Pw, Fw):
    """Vertices de los bordes abiertos (cuello, mangas, cintura) de la malla soldada."""
    e = np.sort(np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), 1)
    u, c = np.unique(e, axis=0, return_counts=True); return np.unique(u[c == 1])

def subdividir(P, F, attrs=()):
    """Un nivel: cada triangulo en 4 (puntos medios). attrs: listas por vertice que se interpolan igual."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    u, inv = np.unique(e, axis=0, return_inverse=True); inv = inv.ravel(); n = len(P); m = n + inv.reshape(3, -1)
    mid = lambda A: np.concatenate([A, 0.5 * (A[u[:, 0]] + A[u[:, 1]])])
    a, b, c = F.T; ab, bc, ca = m
    F2 = np.concatenate([np.stack(t, 1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return mid(P), F2, [mid(A) for A in attrs]

# ---------------------------------------------------------------- 1) proporciones (como mover una jaula alrededor del cuerpo)
VIENTRE = curva([(1.00, 0), (1.03, 0), (1.06, 7), (1.09, 15), (1.13, 16), (1.18, 12), (1.22, 7), (1.26, 2.5), (1.30, 0), (1.34, 0)])   # mm hacia adentro en el frente
CINTURA = curva([(1.00, 0), (1.03, 0), (1.06, 7), (1.09, 11), (1.13, 11), (1.17, 9), (1.21, 6), (1.25, 2.5), (1.29, 0), (1.34, 0)])                # mm hacia adentro a cada lado
LUMBAR = curva([(1.00, 0), (1.04, 0), (1.09, 3), (1.15, 4), (1.21, 2), (1.27, 0)])                                                      # la espalda baja entra (curva lumbar)
def proporciones(P0):
    x, y, z = P0.T; P = P0.copy()
    P[:, 0] = x * (1 - ev(CINTURA, y) * MM / 0.155)
    fr = z > ZC
    P[:, 2] = np.where(fr, ZC + (z - ZC) * (1 - ev(VIENTRE, y) * MM / 0.110), ZC + (z - ZC) * (1 - ev(LUMBAR, y) * MM / 0.100))
    return P

# ---------------------------------------------------------------- asimetria natural
def deformar(P0):
    """Corrimiento suave y NO simetrico de las coordenadas donde se evalua el relieve (unos mm): las dos mitades quedan distintas."""
    x, y, z = P0.T
    dx = 2.6 * np.sin(11.0 * y + 1.3) + 1.8 * np.sin(23.0 * y + 17.0 * x + 0.4) + 1.2 * np.sin(31.0 * x - 9.0 * y + 2.2)
    dy = 3.0 * np.sin(9.0 * x + 0.7) + 2.0 * np.sin(19.0 * x + 13.0 * y + 2.9) + 1.3 * np.sin(27.0 * y - 21.0 * x + 5.1)
    return x + dx * MM, y + dy * MM

def d_trazo(x, y, pts):
    """Distancia a una linea quebrada y avance 0..1 a lo largo (para trazos que nacen y mueren suaves)."""
    p = np.array(pts, float); a = p[:-1]; b = p[1:]; ab = b - a; L = np.linalg.norm(ab, axis=1); acum = np.concatenate([[0], np.cumsum(L)])
    best = np.full(x.shape, 1e9); tt = np.zeros(x.shape)
    for i in range(len(a)):
        t = np.clip(((x - a[i, 0]) * ab[i, 0] + (y - a[i, 1]) * ab[i, 1]) / (L[i] ** 2), 0, 1)
        d = np.hypot(x - a[i, 0] - t * ab[i, 0], y - a[i, 1] - t * ab[i, 1]); m = d < best
        best = np.where(m, d, best); tt = np.where(m, (acum[i] + t * L[i]) / acum[-1], tt)
    return best, tt
def trazo(x, y, pts, ancho, fin=0.18):
    d, t = d_trazo(x, y, pts); return gau(d, ancho) * ss(0, fin, t) * ss(0, fin, 1 - t)

BORDE_PEC = curva([(0.0, 1.303), (0.03, 1.304), (0.06, 1.308), (0.09, 1.316), (0.12, 1.331), (0.15, 1.354), (0.18, 1.385), (0.30, 1.50)])

def relieve(P0, N0, wb, definicion=1.0, fino=1.2):
    """Altura sobre la superficie (m, + = afuera) en dos capas: macro (va a los vertices del juego) y fina (va al normal map).
    P0, N0: posicion y normal ORIGINALES de Konami; wb: 0 en los bordes de union (cuello, mangas, cintura), 1 lejos."""
    X, Y = deformar(P0); z = P0[:, 2]; ax = np.abs(X); lado = np.where(P0[:, 0] >= 0, 1.0, -1.0)
    fr = ss(-0.05, 0.45, N0[:, 2]); es = ss(-0.05, 0.45, -N0[:, 2]); lat = ss(0.35, 0.8, np.abs(N0[:, 0]))
    amp = np.where(lado > 0, 1.0, 0.92)                                                   # una mitad apenas menos marcada
    ma = np.zeros(len(P0)); fi = np.zeros(len(P0))
    # --- pectoral: masa ancha y chata que termina en un borde blando abajo (mas marcado hacia la axila, se pierde hacia el esternon)
    dom = gau(np.hypot((ax - 0.090) / 1.25, (Y - 1.372)), 0.046) + 0.35 * gau(np.hypot(ax - 0.140, Y - 1.395), 0.030)
    yb = ev(BORDE_PEC, ax, 1.5); wbor = (9.5 - 4.5 * ss(0.03, 0.13, ax)) * MM
    esc = 1 / (1 + np.exp(-(Y - yb) / wbor))
    ma += fr * amp * 5.8 * MM * dom * esc * ss(0.0, 0.040, ax)
    fi += fr * amp * -1.1 * MM * gau(Y - (yb - 0.004), 0.006) * ss(0.045, 0.10, ax) * (1 - ss(0.150, 0.185, ax))   # sombra bajo el pectoral
    # --- esternon: surco entre los pectorales, mas hondo abajo
    ma += fr * -2.2 * MM * gau(X, 0.013) * ss(1.295, 1.33, Y) * (1 - ss(1.40, 1.475, Y))
    # --- clavicula y hueco de arriba (fino)
    cl = [(0.022, 1.497), (0.060, 1.502), (0.105, 1.508), (0.150, 1.512)]
    fi += fr * 2.3 * MM * trazo(ax, Y, cl, 0.0062, 0.12)
    fi += fr * -1.0 * MM * trazo(ax, Y, [(0.05, 1.517), (0.09, 1.523), (0.13, 1.526)], 0.010)
    fi += fr * -0.8 * MM * trazo(ax, Y, [(0.03, 1.482), (0.08, 1.486), (0.125, 1.488)], 0.012)
    # --- surco entre el deltoides y el pectoral
    fi += fr * -1.1 * MM * trazo(ax, Y, [(0.128, 1.490), (0.146, 1.455), (0.160, 1.415), (0.168, 1.385)], 0.0065)
    # --- abdomen: recto apenas levantado, linea alba, cortes desparejos, linea semilunar
    env = ss(1.085, 1.12, Y) * (1 - ss(1.275, 1.305, Y))
    ma += fr * 1.3 * MM * gau(np.clip(ax - 0.022, 0, None), 0.020) * env
    fi += fr * -1.1 * MM * gau(X, 0.0045) * ss(1.13, 1.16, Y) * (1 - ss(1.275, 1.30, Y)) * (0.65 + 0.35 * np.sin(38 * Y) ** 2)
    fi += fr * -0.7 * MM * gau(ax - (0.062 + 0.06 * (Y - 1.20)), 0.008) * ss(1.11, 1.15, Y) * (1 - ss(1.255, 1.29, Y))
    for sd, cortes in ((1, ((1.250, +0.10, 0.9), (1.197, -0.06, 1.0), (1.141, +0.04, 0.6))), (-1, ((1.243, -0.13, 1.0), (1.188, +0.09, 0.85), (1.136, -0.05, 0.55)))):
        for y0, pend, a in cortes:
            c = gau(Y - (y0 + pend * (ax - 0.03) + 0.004 * np.sin(90 * ax)), 0.0048) * ss(0.004, 0.016, ax) * (1 - ss(0.044, 0.064, ax))
            fi += fr * (lado == sd) * -0.85 * MM * a * c
    # --- arco de las costillas (el torax apenas por delante del vientre)
    ya = 1.296 - 0.66 * np.clip(ax - 0.012, 0, None)
    ma += fr * 0.9 * MM * ss(-0.014, 0.014, Y - ya) * (1 - ss(1.30, 1.33, Y)) * ss(0.02, 0.06, ax) * (1 - ss(0.11, 0.15, ax))
    # --- serrato: tres dientes blandos en el costado del torax
    for k, (y0, a) in enumerate(((1.318, 1.0), (1.290, 0.9), (1.262, 0.7))):
        d = np.hypot((Y - y0 + 0.35 * (ax - 0.15)) / 0.0085, (z - (0.108 - 0.014 * k)) / 0.022)
        fi += lat * amp * 0.9 * MM * a * np.exp(-0.5 * d * d)
    # --- oblicuo y surco hacia el short
    ma += lat * 1.2 * MM * gau(Y - 1.125, 0.030) * ss(ZC - 0.03, ZC + 0.03, z)
    fi += fr * -0.9 * MM * trazo(ax, Y, [(0.132, 1.128), (0.105, 1.102), (0.075, 1.080), (0.05, 1.062)], 0.008)
    # --- espalda: canal de la columna, erectores, escapula, dorsal
    canal = ss(1.05, 1.10, Y) * (1 - ss(1.40, 1.485, Y)) * (0.75 + 0.25 * gau(Y - 1.16, 0.05))
    ma += es * -2.6 * MM * gau(X, 0.013) * canal
    ma += es * 1.3 * MM * gau(ax - 0.032, 0.016) * ss(1.04, 1.09, Y) * (1 - ss(1.20, 1.30, Y))
    ma += es * amp * 1.8 * MM * gau(np.hypot(ax - 0.092, (Y - 1.400) / 1.3), 0.034)                         # infraespinoso / escapula
    fi += es * -0.8 * MM * trazo(ax, Y, [(0.062, 1.335), (0.052, 1.375), (0.050, 1.415), (0.060, 1.448)], 0.007)   # borde interno de la escapula
    fi += es * 0.8 * MM * trazo(ax, Y, [(0.060, 1.452), (0.105, 1.462), (0.150, 1.478)], 0.007)                # espina de la escapula
    ang = np.degrees(np.arctan2(ax, -(z - ZC)))                                                                # 0 = columna, 90 = costado
    ma += amp * 4.2 * MM * gau(ang - (62 + 60 * (Y - 1.24)), 22) * ss(1.13, 1.22, Y) * (1 - ss(1.275, 1.315, Y)) * ss(20, 55, ang) * (1 - ss(95, 120, ang))   # dorsal ancho
    fi += es * -0.7 * MM * trazo(ax, Y, [(0.012, 1.44), (0.045, 1.40), (0.085, 1.33), (0.115, 1.27)], 0.009)   # borde bajo del trapecio / dorsal
    # --- hombro: deltoides un poco mas lleno
    ma += amp * 1.6 * MM * gau(np.linalg.norm(np.stack([ax, P0[:, 1], z], 1) - [0.212, 1.462, 0.030], axis=1), 0.032)
    # --- piel: ondulacion muy leve, sin patron
    x, y = P0[:, 0], P0[:, 1]
    fi += 0.22 * MM * (np.sin(61 * x + 47 * y + 1.0) * np.sin(53 * y - 39 * z + 2.0) + 0.6 * np.sin(97 * x - 71 * z + 0.3) * np.sin(83 * y + 1.7))
    return ma * wb * definicion, fi * wb * definicion * fino

def detalles_vista(P0, N0):
    """Solo para la vista previa: ombligo y tetillas (en el juego ya vienen en el normal map / color de Konami)."""
    fr = ss(0.0, 0.4, N0[:, 2]); h = -3.5 * MM * gau(np.hypot(P0[:, 0] - OMBLIGO[0], (P0[:, 1] - OMBLIGO[1]) / 1.2), 0.0048)
    h += 1.0 * MM * gau(np.hypot(np.abs(P0[:, 0]) - TETILLA[0], P0[:, 1] - TETILLA[1]), 0.0038)
    return fr * h

def relajar(P, F, masa, pasos=14, k=0.5):
    """Alisa la malla solo donde masa > 0 (como el pincel de relajar): saca el rollito de piel sobre el short."""
    from scipy.sparse import coo_matrix
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]])
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(P), len(P))).tocsr(); A.data[:] = 1; g = np.asarray(A.sum(1)).ravel()
    for _ in range(pasos): P = P + (k * masa)[:, None] * (A @ P / g[:, None] - P)
    return P

def peso_bordes(Pw, Fw, P):
    b = bordes(Pw, Fw); d, _ = cKDTree(Pw[b]).query(P); return ss(0.004, 0.035, d)

def modelar(fmdl, niveles=2, definicion=1.0):
    """-> dict con la malla de juego nueva (P1, mismo orden de vertices que el archivo) y la de alto detalle para ver / hornear."""
    T = cargar(fmdl); P0, F, inv, idx = T["P"], T["F"], T["inv"], T["idx"]
    Pw = P0[idx]; Fw = inv[F]; Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
    N0 = normales(Pw, Fw); wb = peso_bordes(Pw, Fw, Pw)
    ma, _ = relieve(Pw, N0, wb, definicion)
    Pb = proporciones(Pw); Pb = Pw + (Pb - Pw) * wb[:, None]                                # los bordes de union no se mueven
    Pb = relajar(Pb, Fw, wb * ss(1.035, 1.065, Pw[:, 1]) * (1 - ss(1.13, 1.17, Pw[:, 1])))
    Nb = normales(Pb, Fw); P1 = Pb + Nb * ma[:, None]
    # alto detalle: subdividir la malla de juego y sumar el relieve fino, evaluado en las coordenadas originales
    Ph, Fh, (P0h, N0h, Ns, wbh, UVh) = P1, Fw, (Pw, N0, normales(P1, Fw), wb, T["UV"][idx])
    for _ in range(niveles): Ph, Fh, (P0h, N0h, Ns, wbh, UVh) = subdividir(Ph, Fh, (P0h, N0h, Ns, wbh, UVh))
    N0h /= np.linalg.norm(N0h, axis=1, keepdims=True); Ns /= np.linalg.norm(Ns, axis=1, keepdims=True)
    _, fi = relieve(P0h, N0h, wbh, definicion); fi = fi + detalles_vista(P0h, N0h) * wbh
    Pd = Ph + Ns * fi[:, None]
    Nh = Ns + (normales(Pd, Fh) - normales(Ph, Fh)); Nh /= np.linalg.norm(Nh, axis=1, keepdims=True)   # como lo veria el juego: normal lisa + normal map
    return dict(T=T, Pw=Pw, Fw=Fw, P1w=P1, P1=P1[inv], macro=ma, Ph=Pd, Fh=Fh, Nh=Nh, UVh=UVh, P0h=P0h, fino=fi)
