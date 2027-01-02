# PES21 FX (02/01/2027, hilo vcc50i) - "dibujar solo la piel que la ropa deja ver".
# Pedido de Agustin (24/12 y 02/01): el cuerpo se carga entero (la ropa choca con el), pero se dibuja solo lo que se ve:
# "si la remera se levanta se ve el torso hasta donde se pueda, al igual con los brazos", "optimizado para evitar caida de fps
# o remeras atravesando el pecho". 02/01 09:36: "estos cortes no tienen que ser solo de vertices para que no se vean puntas
# triangulares".
#
# QUE HACE ESTE ARCHIVO
#   Reordena los TRIANGULOS de una malla de piel a lo largo de una coordenada s (largo sobre la linea central de la pierna o
#   del brazo, o altura en reposo para el abdomen), en BANDAS. No cambia vertices, ni la cantidad de indices, ni nada fuera del
#   buffer de indices. Los triangulos anulados (a,a,a) quedan al final. Con eso la DLL dibuja solo un intervalo [a, b] de s:
#   un comienzo y una cantidad de indices.
#   Version 2: el limite entre dos bandas sigue una FILA de la malla (el anillo de vertices que da la vuelta al miembro), no
#   triangulos sueltos: el borde del recorte es una linea pareja, como en los modelos cortados de Konami. Donde la malla no
#   tiene filas claras se corta por el vertice mas bajo de cada triangulo (borde comun, sin garantia de parejo).
#   Dentro de cada banda los triangulos se ordenan para que el vertice recien calculado se vuelva a usar (menos trabajo del VS).
#   Escribe la tabla de cada malla (texto): indices, CRC del buffer de indices y, por banda, acumulado, minimo y maximo de s.
#
# La DLL (hilo padre), para dibujar el intervalo [a, b] de un tramo:
#   i0 = primera banda con max > a;  i1 = ultima banda con min < b;  si no hay o i1 < i0: no dibuja nada
#   DrawIndexed(acum[i1 + 1] - acum[i0], comienzo_de_la_malla + inicio + acum[i0], base). Si el CRC no coincide: dibujo entero.
#   Asi se dibuja TODO triangulo que toque [a, b] y el borde cae siempre en una fila entera.
import sys, struct, zlib, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
from fmdl import Fmdl, meshes

PASO = 0.027     # alto minimo de una banda (m), medido entre filas. Ver la medicion en el LEEME del paquete

# Linea central del brazo en reposo (lado izquierdo, x > 0), sacada de la malla del brazo de cuerpo_u (37752 indices): centro
# de rodajas cada 3 cm desde la costura del hombro hasta la muneca. El antebrazo se aparta hasta 6.8 cm del eje recto del
# hombro, por eso la coordenada del brazo es el LARGO sobre esta linea (0 = costura, ~0.43 = muneca), no una proyeccion recta.
BRAZO = np.array([[0.2636, 1.3705, 0.0234], [0.2862, 1.3503, 0.0257], [0.3090, 1.3304, 0.0270], [0.3319, 1.3109, 0.0267],
                  [0.3548, 1.2916, 0.0251], [0.3777, 1.2722, 0.0239], [0.4007, 1.2527, 0.0247], [0.4239, 1.2331, 0.0276],
                  [0.4470, 1.2134, 0.0310], [0.4699, 1.1935, 0.0342], [0.4926, 1.1732, 0.0374], [0.5151, 1.1526, 0.0415],
                  [0.5374, 1.1318, 0.0466], [0.5598, 1.1109, 0.0521], [0.5823, 1.0902, 0.0572]])


# Linea central de la pierna en reposo (lado izquierdo, x > 0): centros de las filas de 64 vertices de thigh_short, suavizados,
# un punto cada 4 cm de altura hasta 0.80 (mas arriba las filas siguen la ingle y ya no dan la vuelta). La pierna baja abierta
# 8.7 grados: medida en ALTURA una fila ocupa 2.3 cm (mediana), medida sobre esta linea 0.2 cm. Por eso la coordenada de la
# pierna es el largo sobre la linea, y se le suma la altura del primer punto para que el numero se parezca a una altura.
PIERNA = np.array([[0.1969, 0.20, 0.0339], [0.1939, 0.24, 0.0329], [0.1903, 0.28, 0.0330], [0.1859, 0.32, 0.0342],
                   [0.1806, 0.36, 0.0359], [0.1749, 0.40, 0.0379], [0.1691, 0.44, 0.0414], [0.1626, 0.48, 0.0463],
                   [0.1557, 0.52, 0.0511], [0.1488, 0.56, 0.0552], [0.1418, 0.60, 0.0587], [0.1352, 0.64, 0.0614],
                   [0.1285, 0.68, 0.0628], [0.1217, 0.72, 0.0631], [0.1145, 0.76, 0.0630], [0.1075, 0.80, 0.0628]])


def coord_linea(P, L):
    """largo (m) sobre la linea quebrada L del punto mas cercano de la linea a cada vertice. Los dos lados del cuerpo dan lo
    mismo (se usa |x|). Fuera de los extremos sigue recto con la direccion del primer / ultimo tramo."""
    q = np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]].astype(np.float64)
    a = L[:-1]; d = L[1:] - a; ln = np.linalg.norm(d, axis=1); u = d / ln[:, None]; ini = np.r_[0, np.cumsum(ln)[:-1]]
    mejor = np.full(len(q), 1e9); s = np.zeros(len(q))
    for i in range(len(a)):
        t = (q - a[i]) @ u[i]
        tc = np.minimum(t, ln[i]) if i == 0 else (np.maximum(t, 0) if i == len(a) - 1 else np.clip(t, 0, ln[i]))
        dist = np.linalg.norm(q - a[i] - tc[:, None] * u[i], axis=1)
        k = dist < mejor; mejor[k] = dist[k]; s[k] = ini[i] + tc[k]
    return s


def coord_brazo(P):
    """largo_brazo_m: 0 en la costura del hombro, crece hacia la muneca (~0.43); negativo hacia el cuello"""
    return coord_linea(P, BRAZO)


def coord_pierna(P):
    """largo_pierna_m: largo sobre la linea central de la pierna, contado desde el piso (abajo vale casi lo mismo que la
    altura en reposo; en la ingle unos 8 mm mas)"""
    return PIERNA[0, 1] + coord_linea(P, PIERNA)


COORD = {'largo_brazo_m': coord_brazo, 'largo_pierna_m': coord_pierna, 'altura_reposo_m': lambda P: np.asarray(P, np.float64)[:, 1].copy()}


def soldar(P):
    """vertices en el mismo lugar (costuras de UV) = un solo punto. Devuelve el numero de punto de cada vertice."""
    key = np.round(np.asarray(P, np.float64) * 20000).astype(np.int64)
    return np.unique(key, axis=0, return_inverse=True)[1].reshape(-1)


def niveles(P, F, s, min_fila=6, alto_max=0.04):
    """Nivel de cada vertice para cortar por FILAS. En una malla de cuadrados partidos en dos, cada triangulo tiene la diagonal
    (su arista mas larga), una arista que sigue la fila (casi no cambia s) y una que va a lo largo del miembro. Se unen los
    vertices por las aristas de fila: cada grupo es un anillo. Todos los vertices de un anillo reciben el mismo nivel (el s
    medio del anillo); un vertice sin anillo claro, o de un grupo mas alto que alto_max, se queda con su propio s."""
    inv = soldar(P); n = int(inv.max()) + 1
    Pw = np.zeros((n, 3)); Pw[inv] = P; sw = np.zeros(n); sw[inv] = s
    W = inv[F]; W = W[(W[:, 0] != W[:, 1]) & (W[:, 1] != W[:, 2]) & (W[:, 0] != W[:, 2])]
    A, B = W, W[:, [1, 2, 0]]; r = np.arange(len(W))
    L = np.linalg.norm(Pw[A] - Pw[B], axis=2); D = np.abs(sw[A] - sw[B])
    D[r, L.argmax(1)] = np.inf                                  # la diagonal no cuenta
    fila = D.argmin(1); d_fila = D[r, fila]; D[r, fila] = np.inf; d_largo = D.min(1)
    ok = (d_fila < 0.6 * d_largo) & (d_fila < 0.6 * L[r, fila])
    padre = list(range(n))
    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]; x = padre[x]
        return x
    for x, y in zip(A[r, fila][ok].tolist(), B[r, fila][ok].tolist()):
        rx, ry = raiz(x), raiz(y)
        if rx != ry: padre[rx] = ry
    g = np.unique(np.array([raiz(i) for i in range(n)]), return_inverse=True)[1].reshape(-1)
    cnt = np.bincount(g); med = np.bincount(g, sw) / cnt
    hi = np.full(len(cnt), -1e9); lo = np.full(len(cnt), 1e9); np.maximum.at(hi, g, sw); np.minimum.at(lo, g, sw)
    buena = (cnt >= min_fila) & (hi - lo <= alto_max)
    return np.where(buena[g], med[g], sw)[inv]


def cortes_bandas(key, paso, hueco=0.001):
    """key: nivel mas bajo de cada triangulo, ordenado. Devuelve las posiciones donde empieza cada banda (y el final): cada
    banda junta filas hasta tener 'paso' de alto y termina en un hueco limpio entre dos filas (un salto de nivel > hueco);
    si en el doble de 'paso' no hay ninguno (malla sin filas) corta igual."""
    n = len(key); cortes = [0]; i = 0
    while n:
        j = int(np.searchsorted(key, key[i] + paso - 1e-9))
        if j >= n: break
        lim = min(int(np.searchsorted(key, key[i] + 2 * paso)), n)
        g = next((x for x in range(j, lim) if key[x] - key[x - 1] > hueco), j)
        cortes.append(g); i = g
    return cortes + [n]


def lugar_indices(f, k):
    """(desplazamiento en el archivo del primer indice de la malla k, cantidad de indices)"""
    cnt, off = f.b0[3]; bo_cnt, bo_off = f.b0[14]; buf_base, _ = f.b1[2]
    bufs = [struct.unpack_from("<IIII", f.d, bo_off + 16 * i) for i in range(bo_cnt)]
    ib = [b for b in bufs if b[0] == 1][0]
    ff, fc = struct.unpack_from("<II", f.d, off + 0x30 * k + 0x10)
    return buf_base + ib[2] + 2 * ff, fc


def acmr(F, n=32):
    """vertices calculados por triangulo con una memoria de los ultimos n vertices (modelo simple de la placa)"""
    cache = []; miss = 0
    for v in F.reshape(-1):
        if v in cache: continue
        miss += 1; cache.append(v)
        if len(cache) > n: cache.pop(0)
    return miss / max(len(F), 1)


def ordenar_banda(F, cache=None, N=32):
    """Orden de los triangulos de una banda para volver a usar los vertices recien calculados (metodo de Tom Forsyth, 2006:
    cada vertice tiene un puntaje por su lugar en la memoria de los ultimos N y por los triangulos que le faltan; se emite
    siempre el triangulo de mayor puntaje). 'cache' llega con los vertices de la banda anterior y se devuelve actualizada."""
    n = len(F)
    cache = [] if cache is None else cache
    if n == 0: return np.arange(0), cache
    usa = {}
    for t in range(n):
        for v in F[t]: usa.setdefault(int(v), []).append(t)
    vivos = {v: len(ts) for v, ts in usa.items()}
    def punt(v, pos):
        k = vivos.get(v, 0)
        if k == 0: return -1.0
        p = 0.0 if pos < 0 else (0.75 if pos < 3 else (1.0 - (pos - 3) / (N - 3)) ** 1.5)
        return p + 2.0 * k ** -0.5
    lugar = {v: i for i, v in enumerate(cache)}
    pv = {v: punt(v, lugar.get(v, -1)) for v in usa}
    pt = np.array([pv[int(F[t, 0])] + pv[int(F[t, 1])] + pv[int(F[t, 2])] for t in range(n)])
    hecho = np.zeros(n, bool); orden = []
    mejor = int(np.argmax(pt))
    while len(orden) < n:
        if mejor < 0 or hecho[mejor]:
            q = np.where(hecho, -1e9, pt); mejor = int(np.argmax(q))
        t = mejor; hecho[t] = True; orden.append(t)
        tri = [int(v) for v in F[t]]
        for v in tri:
            vivos[v] -= 1; usa[v].remove(t)
        for v in tri:
            if v in cache: cache.remove(v)
        cache[:0] = tri
        fuera = cache[N:]; del cache[N:]
        mejor, mp = -1, -1e9
        for pos, v in enumerate(cache + fuera):
            if v not in usa: continue
            nv = punt(v, pos if pos < N else -1); dv = nv - pv[v]; pv[v] = nv
            for u in usa[v]:
                pt[u] += dv
        for v in cache:
            for u in usa.get(v, ()):
                if pt[u] > mp: mejor, mp = u, pt[u]
    return np.array(orden), cache


def reordenar(F, tramo_de, nivel, s_vert, nombres, paso=PASO, optimizar=True):
    """F: Tx3 indices. tramo_de: T enteros (numero de tramo, -1 = no se dibuja nunca). nivel y s_vert: por tramo, un valor por
    VERTICE (nivel de su fila, ver niveles(); coordenada de verdad). Devuelve (F nuevo, tramos, indices del resto); cada tramo:
    dict(nombre, inicio, cantidad, bandas, acum [bandas + 1], min [bandas], max [bandas])."""
    deg = (F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2])
    tramo_de = np.where(deg, -1, tramo_de)
    partes, tramos, pos = [], [], 0
    for n, nombre in enumerate(nombres):
        sel = np.nonzero(tramo_de == n)[0]
        tr = dict(nombre=nombre, inicio=pos, cantidad=0, bandas=0, acum=[0], min=[], max=[])
        if len(sel):
            nv = nivel[n][F[sel]]; sv = s_vert[n][F[sel]]
            o = np.lexsort((sv.mean(1), nv.max(1), nv.min(1)))       # por fila mas baja, despues fila mas alta, despues centro
            sel = sel[o]; cortes = cortes_bandas(nv.min(1)[o], paso); cache = []
            for c0, c1 in zip(cortes[:-1], cortes[1:]):
                q = sel[c0: c1]
                if optimizar:
                    oo, cache = ordenar_banda(F[q], cache); q = q[oo]
                partes.append(F[q]); tr['acum'].append(tr['acum'][-1] + 3 * len(q))
                sq = s_vert[n][F[q]]
                tr['min'].append(float(np.floor(sq.min() * 1e4) / 1e4)); tr['max'].append(float(np.ceil(sq.max() * 1e4) / 1e4))
            tr['cantidad'] = tr['acum'][-1]; tr['bandas'] = len(cortes) - 1
        tramos.append(tr); pos += tr['cantidad']
    resto = np.nonzero(tramo_de < 0)[0]
    partes.append(F[resto])
    G = np.concatenate(partes) if partes else F
    assert G.shape == F.shape
    return G, tramos, 3 * len(resto)


def comprobar(F, G):
    """mismos triangulos (cada uno con sus tres vertices en el mismo orden), solo cambia el lugar en la lista"""
    a = np.sort(F[:, 0].astype(np.int64) * (1 << 40) + F[:, 1].astype(np.int64) * (1 << 20) + F[:, 2])
    b = np.sort(G[:, 0].astype(np.int64) * (1 << 40) + G[:, 1].astype(np.int64) * (1 << 20) + G[:, 2])
    assert (a == b).all(), 'los triangulos no son los mismos'


def escribir_tabla(ruta, modelo, k, m, G, tramos, resto, coords):
    crc = zlib.crc32(G.astype('<u2').tobytes()) & 0xffffffff
    L = ['# PES21 FX - tramos de piel (tools/fox/tramos/tramos.py). Para dibujar el intervalo [a, b] de la coordenada de un tramo:',
         '#   i0 = primera banda con max > a;  i1 = ultima banda con min < b;  si no hay o i1 < i0: nada',
         '#   DrawIndexed(acum[i1 + 1] - acum[i0], comienzo de la malla + inicio + acum[i0], base). CRC distinto = dibujar entero.',
         '#   El limite entre bandas sigue una fila de la malla: el borde del recorte queda parejo.',
         'version 2',
         'modelo %s' % modelo, 'malla %d' % k, 'vertices %d' % m['nvert'], 'indices %d' % G.size,
         'crc_indices %08X' % crc, 'tramos %d' % len(tramos)]
    for t, c in zip(tramos, coords):
        L.append('tramo %s coord %s inicio %d cantidad %d bandas %d' % (t['nombre'], c, t['inicio'], t['cantidad'], t['bandas']))
        L.append('acum ' + ' '.join(str(x) for x in t['acum']))
        L.append('min ' + ' '.join('%.4f' % x for x in t['min']))
        L.append('max ' + ' '.join('%.4f' % x for x in t['max']))
    L.append('resto %d' % resto)
    open(ruta, 'w', newline='\n').write('\n'.join(L) + '\n')
    return crc


def aplicar(src, dst, plan, tabla_dir=None, nombre=None, optimizar=True, ver=True, paso=PASO):
    """plan(k, m) -> None (no tocar la malla) o (tramo_de T, s por VERTICE de cada tramo [lista de V], nombres, coords)."""
    f = Fmdl(src); d = bytearray(f.d); M = meshes(f); res = []
    nombre = nombre or src.replace('\\', '/').rsplit('/', 1)[1]
    for k, m in enumerate(M):
        if m['faces'] is None: continue
        p = plan(k, m)
        if p is None: continue
        tramo_de, s_vert, nombres, coords = p
        F = m['faces']; P = m['pos'].astype(np.float64)
        real = ~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2]))
        nivel = [niveles(P, F[real & (tramo_de == n)], s_vert[n]) for n in range(len(nombres))]
        G, tramos, resto = reordenar(F, tramo_de, nivel, s_vert, nombres, paso=paso, optimizar=optimizar)
        comprobar(F, G)
        o, fc = lugar_indices(f, k); assert fc == G.size
        d[o: o + 2 * fc] = G.astype('<u2').tobytes()
        crc = None
        if tabla_dir:
            crc = escribir_tabla('%s/tramos_%s_m%d.txt' % (tabla_dir, nombre.rsplit('.', 1)[0], k), nombre, k, m, G, tramos, resto, coords)
        res.append(dict(malla=k, F=F, G=G, tramos=tramos, resto=resto, crc=crc, pos=m['pos'], s=s_vert, coords=coords))
        if ver:
            reales = G[: (G.size - resto) // 3]
            alto = [100 * (b - a) for t in tramos for a, b in zip(t['min'], t['max'])]
            print('  malla %d: %d idx, %s, resto (a,a,a) %d | vertices por triangulo antes %.3f despues %.3f | alto de una banda mediana %.1f max %.1f cm | borde en punta %.1f %%' % (
                k, G.size, ', '.join('%s %d idx en %d bandas' % (t['nombre'], t['cantidad'], t['bandas']) for t in tramos), resto,
                acmr(F[real]), acmr(reales), np.median(alto), max(alto), 100 * punta(P, reales, s_vert[0], tramos[0])))
    assert len(d) == len(f.d)
    # fuera de los buffers de indices tocados no cambia ni un byte
    dif = np.frombuffer(bytes(d), np.uint8) != np.frombuffer(f.d, np.uint8)
    for r in res:
        o, c = lugar_indices(f, r['malla']); dif[o: o + 2 * c] = False
    assert not dif.any(), 'cambio un byte fuera de los indices'
    if dst: open(dst, 'wb').write(bytes(d))
    return res


def punta(P, G, s, tramo):
    """Calidad del borde: de todas las aristas que quedan en el borde entre una banda y la siguiente, parte del largo que va
    'en punta' (la arista cambia de s mas que la mitad de su largo). Corte por triangulos sueltos: ~55 %. Por filas: ~0 %."""
    inv = soldar(P); W = inv[G]; n = int(inv.max()) + 1
    Pw = np.zeros((n, 3)); Pw[inv] = P; sw = np.zeros(n); sw[inv] = s
    banda = np.repeat(np.arange(tramo['bandas']), np.diff(tramo['acum']) // 3)
    e = np.sort(np.concatenate([W[:, [0, 1]], W[:, [1, 2]], W[:, [2, 0]]]), axis=1); b = np.tile(banda, 3)
    k = e[:, 0].astype(np.int64) * n + e[:, 1]; o = np.argsort(k, kind='stable'); k, b, e = k[o], b[o], e[o]
    par = np.nonzero((k[1:] == k[:-1]) & (b[1:] != b[:-1]))[0]                 # arista compartida por dos bandas distintas
    if not len(par): return 0.0
    L = np.linalg.norm(Pw[e[par, 0]] - Pw[e[par, 1]], axis=1); ds = np.abs(sw[e[par, 0]] - sw[e[par, 1]])
    return float(L[ds > 0.5 * L].sum() / L.sum())


def leer_tabla(ruta):
    """lee un txt de tramos -> dict(indices, crc, tramos=[dict(nombre, coord, inicio, cantidad, bandas, acum, min, max)])"""
    t = dict(tramos=[])
    for l in open(ruta):
        p = l.split()
        if not p or p[0].startswith('#'): continue
        if p[0] in ('indices', 'vertices', 'malla', 'resto', 'version'): t[p[0]] = int(p[1])
        elif p[0] == 'crc_indices': t['crc'] = int(p[1], 16)
        elif p[0] == 'modelo': t['modelo'] = p[1]
        elif p[0] == 'tramo':
            d = dict(zip(p[2::2], p[3::2]))
            t['tramos'].append(dict(nombre=p[1], coord=d['coord'], inicio=int(d['inicio']), cantidad=int(d['cantidad']), bandas=int(d['bandas'])))
        elif p[0] == 'acum': t['tramos'][-1]['acum'] = [int(x) for x in p[1:]]
        elif p[0] in ('min', 'max'): t['tramos'][-1][p[0]] = [float(x) for x in p[1:]]
    assert t.get('version') == 2, 'tabla de otra version'
    return t


def rango(tabla, tramo, a, b):
    """lo mismo que hace la DLL: (primer indice dentro de la malla, cantidad de indices) para dibujar [a, b] del tramo"""
    tr = tabla['tramos'][tramo]
    i0 = next((i for i in range(tr['bandas']) if tr['max'][i] > a), None)
    i1 = next((i for i in range(tr['bandas'] - 1, -1, -1) if tr['min'][i] < b), None)
    if i0 is None or i1 is None or i1 < i0: return tr['inicio'], 0
    return tr['inicio'] + tr['acum'][i0], tr['acum'][i1 + 1] - tr['acum'][i0]
