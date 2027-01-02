# -*- coding: utf-8 -*-
# (21/12 20:41, Agustin, con captura de la pierna izquierda de atras: "otra vez problemas de costura, pq te paso dos veces ahora en la
# otra pierna") COSTURA DE LA UV DE LA PIERNA. La piel de cada pierna es un cilindro abierto por atras: los dos bordes del corte son
# el mismo lugar de la pierna pero caen en dos lugares de la textura. Cada mapa (color, relieve, brillo, luz, venas, grosor, forma) se
# hornea o se sintetiza en la textura, asi que el grano fino no coincide de un borde al otro (medido 21/12: relieve 17 de 255 de
# media y hasta 135, venas hasta 100, grosor 42, forma 18) y de cerca se ve una linea de puntos. Antes se arreglaba mapa por mapa
# (micro_costura para el color, FORMA_D); esto lo hace para CUALQUIER mapa:
#   1) por cada fila de la textura mide la diferencia entre los dos bordes y la reparte mitad y mitad en una rampa de W texeles
#      hacia adentro: en la linea de la costura los dos lados valen exactamente lo mismo;
#   2) rellena lo de afuera de cada borde con lo que hay del otro lado (la pierna sigue), para que el filtrado y los mips no mezclen
#      con el relleno ni con la otra pierna.
# Uso: C = costuras(P, UV, F); img = igualar(img, C, mascara(UV, F, N))      (img: alto x ancho x canales, cuadrada)
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

def costuras(P, UV, F):
    """pares de vertices duplicados (mismo lugar, distinta UV) por pierna: lista de dict(v, ua, ub, sa, sb)"""
    P = np.asarray(P, np.float64); UV = np.asarray(UV, np.float64); F = np.asarray(F).reshape(-1, 3)
    pr = np.array(sorted(cKDTree(P).query_pairs(1e-6)))
    pr = pr[np.abs(UV[pr[:, 0]] - UV[pr[:, 1]]).max(1) > 1e-4]
    es = np.zeros(len(P), bool); es[pr.ravel()] = True
    su = np.zeros(len(P)); cn = np.zeros(len(P))                       # hacia donde queda la piel desde cada vertice de la costura
    for a, b in ((0, 1), (1, 2), (2, 0), (1, 0), (2, 1), (0, 2)):
        m = ~es[F[:, b]]; np.add.at(su, F[m, a], UV[F[m, b], 0]); np.add.at(cn, F[m, a], 1)
    lado = np.sign(su / np.maximum(cn, 1) - UV[:, 0])
    out = []
    for sx in (1, -1):
        q = pr[np.sign(P[pr[:, 0], 0]) == sx]
        if not len(q): continue
        q = q[np.argsort(UV[q[:, 0], 1])]; a, b = q[:, 0], q[:, 1]
        assert np.abs(UV[a, 1] - UV[b, 1]).max() < 1e-4, 'la costura no va fila contra fila'
        out.append(dict(v=UV[a, 1].copy(), ua=UV[a, 0].copy(), ub=UV[b, 0].copy(), sa=float(np.median(lado[a])), sb=float(np.median(lado[b]))))
    return out

def mascara(UV, F, N):
    m = Image.new('L', (N, N), 0); d = ImageDraw.Draw(m); UV = np.asarray(UV, np.float64)
    for t in np.asarray(F).reshape(-1, 3): d.polygon([(UV[i, 0] * N, UV[i, 1] * N) for i in t], fill=255)
    return np.asarray(m) > 0

def igualar(img, C, M=None, W=None, PAD=None):
    A = np.asarray(img); ent = A.dtype == np.uint8; A = A.astype(np.float32).copy(); N = A.shape[0]; assert A.shape[1] == N
    if A.ndim == 2: A = A[..., None]
    W = W or max(4, int(round(12 * N / 4096))); PAD = PAD or max(6, int(round(28 * N / 4096)))
    for c in C:
        y = np.arange(int(np.ceil(c['v'].min() * N - 0.5)), int(np.floor(c['v'].max() * N - 0.5)) + 1); v = (y + 0.5) / N
        xa = np.interp(v, c['v'], c['ua']) * N; xb = np.interp(v, c['v'], c['ub']) * N; d = np.arange(max(W, PAD)) + 0.5
        ja = np.floor(xa[:, None] + c['sa'] * d[None]).astype(int); jb = np.floor(xb[:, None] + c['sb'] * d[None]).astype(int)      # hacia adentro
        oa = np.floor(xa[:, None] - c['sa'] * d[None]).astype(int); ob = np.floor(xb[:, None] - c['sb'] * d[None]).astype(int)      # hacia afuera
        ok = lambda j: (j >= 0) & (j < N)
        Y = np.repeat(y[:, None], len(d), 1); cl = lambda j: np.clip(j, 0, N - 1)
        fa = A[Y, cl(ja)]; fb = A[Y, cl(jb)]
        dl = fa[:, 0] - fb[:, 0]                                                              # (filas, canales): el primer texel de cada lado
        r = np.clip(1 - d / W, 0, 1)[None, :, None]
        fa = fa - 0.5 * dl[:, None] * r; fb = fb + 0.5 * dl[:, None] * r
        m = ok(ja[:, :W]); A[Y[:, :W][m], ja[:, :W][m]] = fa[:, :W][m]
        m = ok(jb[:, :W]); A[Y[:, :W][m], jb[:, :W][m]] = fb[:, :W][m]
        for o, f in ((oa, fb), (ob, fa)):                                                     # afuera de un borde = adentro del otro
            m = ok(o[:, :PAD]); 
            if M is not None: m &= ~M[Y[:, :PAD], cl(o[:, :PAD])]
            A[Y[:, :PAD][m], o[:, :PAD][m]] = f[:, :PAD][m]
    if img.ndim == 2 if hasattr(img, 'ndim') else False: A = A[..., 0]
    return np.clip(A + 0.5, 0, 255).astype(np.uint8) if ent else A

def salto(img, C):
    """diferencia media y maxima entre los dos bordes (primer texel de cada lado), para medir antes y despues"""
    A = np.asarray(img).astype(np.float32); N = A.shape[0]; o = []
    if A.ndim == 2: A = A[..., None]
    for c in C:
        y = np.arange(int(np.ceil(c['v'].min() * N - 0.5)), int(np.floor(c['v'].max() * N - 0.5)) + 1); v = (y + 0.5) / N
        ja = np.clip(np.floor(np.interp(v, c['v'], c['ua']) * N + c['sa'] * 0.5).astype(int), 0, N - 1); jb = np.clip(np.floor(np.interp(v, c['v'], c['ub']) * N + c['sb'] * 0.5).astype(int), 0, N - 1)
        d = np.abs(A[y, ja] - A[y, jb]); o.append((round(float(d.mean()), 1), round(float(d.max()), 1)))
    return o
