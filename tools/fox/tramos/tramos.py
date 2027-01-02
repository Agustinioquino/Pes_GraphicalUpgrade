# PES21 FX (02/01/2027, hilo vcc50i) - "dibujar solo la piel que la ropa deja ver".
# Pedido de Agustin (24/12 y 02/01): el cuerpo se carga entero (la ropa choca con el), pero se dibuja solo lo que se ve:
# "si la remera se levanta se ve el torso hasta donde se pueda, al igual con los brazos", "optimizado para evitar caida de fps
# o remeras atravesando el pecho".
#
# QUE HACE ESTE ARCHIVO
#   Reordena los TRIANGULOS de una malla de piel por una coordenada s (altura en reposo, o distancia a lo largo del brazo), en
#   bandas de 1 cm. No cambia vertices, ni la cantidad de indices, ni nada fuera del buffer de indices. Los triangulos anulados
#   (a,a,a) quedan al final. Con eso la DLL puede dibujar solo un intervalo [a, b] de s: un comienzo y una cantidad de indices.
#   Dentro de cada banda los triangulos se ordenan para que el vertice recien calculado se vuelva a usar (menos trabajo del VS).
#   Escribe la tabla de cada malla (texto): indices, CRC del buffer de indices y los acumulados por banda.
#
# La DLL (hilo padre): lo = piso((a - s0) / paso), hi = techo((b - s0) / paso), acotados a 0..bandas;
#   DrawIndexed(acum[hi] - acum[lo], comienzo_de_la_malla + inicio + acum[lo], base). Si el CRC no coincide: dibujo entero.
import sys, struct, zlib, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
from fmdl import Fmdl, meshes

PASO = 0.02      # bandas de 2 cm: con 1 cm el VS calcula 1.07 vertices por triangulo, con 2 cm 0.79 (el orden de hoy: 1.02)

# Linea central del brazo en reposo (lado izquierdo, x > 0), sacada de la malla del brazo de cuerpo_u (37752 indices): centro
# de rodajas cada 3 cm desde la costura del hombro hasta la muneca. El antebrazo se aparta hasta 6.8 cm del eje recto del
# hombro, por eso la coordenada del brazo es el LARGO sobre esta linea (0 = costura, ~0.43 = muneca), no una proyeccion recta.
BRAZO = np.array([[0.2636, 1.3705, 0.0234], [0.2862, 1.3503, 0.0257], [0.3090, 1.3304, 0.0270], [0.3319, 1.3109, 0.0267],
                  [0.3548, 1.2916, 0.0251], [0.3777, 1.2722, 0.0239], [0.4007, 1.2527, 0.0247], [0.4239, 1.2331, 0.0276],
                  [0.4470, 1.2134, 0.0310], [0.4699, 1.1935, 0.0342], [0.4926, 1.1732, 0.0374], [0.5151, 1.1526, 0.0415],
                  [0.5374, 1.1318, 0.0466], [0.5598, 1.1109, 0.0521], [0.5823, 1.0902, 0.0572]])


def coord_brazo(P):
    """largo sobre la linea central del brazo (m): 0 en la costura del hombro, crece hacia la muneca; negativo hacia el cuello.
    Los dos brazos dan lo mismo (se usa |x|). Fuera de los extremos sigue recto con la direccion del primer / ultimo tramo."""
    q = np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]].astype(np.float64)
    a = BRAZO[:-1]; d = BRAZO[1:] - a; L = np.linalg.norm(d, axis=1); u = d / L[:, None]; ini = np.r_[0, np.cumsum(L)[:-1]]
    mejor = np.full(len(q), 1e9); s = np.zeros(len(q))
    for i in range(len(a)):
        t = (q - a[i]) @ u[i]
        tc = t if (i == 0 and len(a) == 1) else (np.minimum(t, L[i]) if i == 0 else (np.maximum(t, 0) if i == len(a) - 1 else np.clip(t, 0, L[i])))
        dist = np.linalg.norm(q - a[i] - tc[:, None] * u[i], axis=1)
        k = dist < mejor; mejor[k] = dist[k]; s[k] = ini[i] + tc[k]
    return s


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


def reordenar(F, tramo_de, s_tri, nombres, paso=PASO, optimizar=True):
    """F: Tx3 indices. tramo_de: T enteros (numero de tramo, -1 = no se dibuja nunca). s_tri: T coordenada del triangulo.
    Devuelve (F nuevo, lista de tramos: dict(nombre, inicio, cantidad, s0, bandas, acum))."""
    deg = (F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2])
    tramo_de = np.where(deg, -1, tramo_de)
    partes, tramos, pos = [], [], 0
    for n, nombre in enumerate(nombres):
        sel = np.nonzero(tramo_de == n)[0]
        if not len(sel):
            tramos.append(dict(nombre=nombre, inicio=pos, cantidad=0, s0=0.0, bandas=0, acum=[0])); continue
        s = s_tri[sel]; s0 = np.floor(s.min() / paso) * paso
        b = np.floor((s - s0) / paso + 1e-6).astype(int); nb = int(b.max()) + 1
        acum = [0]; cache = []
        for k in range(nb):
            q = sel[b == k]                                   # sin optimizar: conserva el orden original dentro de la banda
            if optimizar and len(q):
                o, cache = ordenar_banda(F[q], cache); q = q[o]
            partes.append(F[q]); acum.append(acum[-1] + 3 * len(q))
        tramos.append(dict(nombre=nombre, inicio=pos, cantidad=acum[-1], s0=float(s0), bandas=nb, acum=acum))
        pos += acum[-1]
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


def escribir_tabla(ruta, modelo, k, m, G, tramos, resto, coords, tri_max, paso=PASO):
    crc = zlib.crc32(G.astype('<u2').tobytes()) & 0xffffffff
    L = ['# PES21 FX - tramos de piel (tools/fox/tramos/tramos.py). La DLL dibuja [a, b] de la coordenada de cada tramo:',
         '#   lo = piso((a - s0) / paso), hi = techo((b - s0) / paso), acotados a 0..bandas',
         '#   DrawIndexed(acum[hi] - acum[lo], comienzo de la malla + inicio + acum[lo], base). CRC distinto = dibujar entero.',
         'version 1',
         'modelo %s' % modelo, 'malla %d' % k, 'vertices %d' % m['nvert'], 'indices %d' % G.size,
         'crc_indices %08X' % crc, 'paso %.3f' % paso, 'tramos %d' % len(tramos)]
    for t, c, tm in zip(tramos, coords, tri_max):
        L.append('tramo %s coord %s inicio %d cantidad %d s0 %.3f bandas %d tri_max %.4f' % (t['nombre'], c, t['inicio'], t['cantidad'], t['s0'], t['bandas'], tm))
        L.append('acum ' + ' '.join(str(x) for x in t['acum']))
    L.append('resto %d' % resto)
    open(ruta, 'w', newline='\n').write('\n'.join(L) + '\n')
    return crc


def aplicar(src, dst, plan, tabla_dir=None, nombre=None, optimizar=True, ver=True):
    """plan(k, m) -> None (no tocar la malla) o (tramo_de T, s por VERTICE de cada tramo [lista de V], nombres, coords).
    La coordenada de un triangulo es el promedio de sus tres vertices."""
    f = Fmdl(src); d = bytearray(f.d); M = meshes(f); res = []
    nombre = nombre or src.replace('\\', '/').rsplit('/', 1)[1]
    for k, m in enumerate(M):
        if m['faces'] is None: continue
        p = plan(k, m)
        if p is None: continue
        tramo_de, s_vert, nombres, coords = p
        F = m['faces']
        s_tri = np.zeros(len(F)); tri_max = []
        for n in range(len(nombres)):
            q = tramo_de == n; sv = s_vert[n][F[q]]
            s_tri[q] = sv.mean(1)
            tri_max.append(float((sv.max(1) - sv.min(1)).max()) if q.any() else 0.0)
        G, tramos, resto = reordenar(F, tramo_de, s_tri, nombres, optimizar=optimizar)
        comprobar(F, G)
        o, fc = lugar_indices(f, k); assert fc == G.size
        d[o: o + 2 * fc] = G.astype('<u2').tobytes()
        crc = None
        if tabla_dir:
            crc = escribir_tabla('%s/tramos_%s_m%d.txt' % (tabla_dir, nombre.rsplit('.', 1)[0], k), nombre, k, m, G, tramos, resto, coords, tri_max)
        res.append(dict(malla=k, F=F, G=G, tramos=tramos, resto=resto, crc=crc, pos=m['pos'], tri_max=tri_max))
        if ver:
            reales = G[: (G.size - resto) // 3]
            print('  malla %d: %d idx, %s, resto (a,a,a) %d | vertices por triangulo antes %.3f despues %.3f | alto max de un triangulo %s cm' % (
                k, G.size, ', '.join('%s %d idx en %d bandas desde %.2f' % (t['nombre'], t['cantidad'], t['bandas'], t['s0']) for t in tramos), resto,
                acmr(F[~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2]))]), acmr(reales), ' / '.join('%.1f' % (100 * x) for x in tri_max)))
    assert len(d) == len(f.d)
    # fuera de los buffers de indices tocados no cambia ni un byte
    dif = np.frombuffer(bytes(d), np.uint8) != np.frombuffer(f.d, np.uint8)
    for r in res:
        o, c = lugar_indices(f, r['malla']); dif[o: o + 2 * c] = False
    assert not dif.any(), 'cambio un byte fuera de los indices'
    if dst: open(dst, 'wb').write(bytes(d))
    return res


def leer_tabla(ruta):
    """lee un txt de tramos -> dict(indices, crc, paso, tramos=[dict(nombre, coord, inicio, cantidad, s0, bandas, acum)])"""
    t = dict(tramos=[])
    for l in open(ruta):
        p = l.split()
        if not p or p[0].startswith('#'): continue
        if p[0] in ('indices', 'vertices', 'malla', 'resto', 'version'): t[p[0]] = int(p[1])
        elif p[0] == 'crc_indices': t['crc'] = int(p[1], 16)
        elif p[0] == 'paso': t['paso'] = float(p[1])
        elif p[0] == 'modelo': t['modelo'] = p[1]
        elif p[0] == 'tramo':
            d = dict(zip(p[2::2], p[3::2]))
            t['tramos'].append(dict(nombre=p[1], coord=d['coord'], inicio=int(d['inicio']), cantidad=int(d['cantidad']),
                                    s0=float(d['s0']), bandas=int(d['bandas']), tri_max=float(d['tri_max'])))
        elif p[0] == 'acum': t['tramos'][-1]['acum'] = [int(x) for x in p[1:]]
    return t


def rango(tabla, tramo, a, b):
    """lo mismo que hace la DLL: (primer indice dentro de la malla, cantidad de indices) para dibujar [a, b] del tramo"""
    tr = tabla['tramos'][tramo]; paso = tabla['paso']; nb = tr['bandas']
    lo = int(min(max(np.floor((a - tr['s0']) / paso + 1e-9), 0), nb)); hi = int(min(max(np.ceil((b - tr['s0']) / paso - 1e-9), 0), nb))
    if hi <= lo: return tr['inicio'], 0
    return tr['inicio'] + tr['acum'][lo], tr['acum'][hi] - tr['acum'][lo]
