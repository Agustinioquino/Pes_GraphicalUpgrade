# PES21 FX (02/01/2027 vcc50i) - lista de PRENDAS para el recorte por tramos: que parte del cuerpo tapa cada modelo de ropa,
# en la misma coordenada que los tramos de la piel (tramos.py): pierna = largo sobre la linea central de la pierna desde el
# piso (m), brazo = largo del brazo desde la costura del hombro (m), torso = altura en reposo (m).
# Por modelo: los indices de cada malla (asi la reconoce la DLL), hasta donde llega (cubre) y el PERFIL de cada extremo: la
# prenda se mira en 12 gajos alrededor del miembro; en cada gajo se toma su punto mas bajo y su punto mas alto. De cada extremo
# se escribe el minimo y el maximo entre gajos: un ruedo derecho da dos numeros casi iguales, uno inclinado no.
#   Ejemplo manga corta: "mayor 0.052 0.085" = por la axila la manga llega a 5.2 cm de la costura y por arriba a 8.5 cm:
#   la piel empieza a verse a partir de 0.052.
# Uso: python3 prendas.py salida.txt zona=modelo.fmdl [zona=modelo.fmdl ...]      zona: pierna | brazo | torso
import sys, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
from fmdl import Fmdl, meshes
import tramos as T

GAJOS = 12


def perfil(s, ang):
    g = np.floor((ang + np.pi) / (2 * np.pi) * GAJOS).astype(int) % GAJOS
    lo = [s[g == k].min() for k in range(GAJOS) if (g == k).any()]; hi = [s[g == k].max() for k in range(GAJOS) if (g == k).any()]
    return min(lo), max(lo), min(hi), max(hi), len(lo)


def alrededor(q, L, s_linea):
    """angulo de cada punto alrededor de la linea central L (s_linea = largo sobre la linea, 0 en su primer punto)"""
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    cen = np.array([np.interp(np.clip(s_linea, 0, cum[-1]), cum, L[:, i]) for i in range(3)]).T
    eje = L[-1] - L[0]; eje /= np.linalg.norm(eje)
    e1 = np.cross(eje, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(eje, e1)
    r = q - cen
    return np.arctan2(r @ e2, r @ e1)


def medir(zona, ruta):
    Ms = [m for m in meshes(Fmdl(ruta)) if m['pos'] is not None and m['faces'] is not None and m['faces'].size]
    P = np.concatenate([m['pos'] for m in Ms]).astype(np.float64)
    q = np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]]
    if zona == 'brazo':
        s = T.coord_brazo(P); ang = alrededor(q, T.BRAZO, s)
    elif zona == 'pierna':
        s = T.coord_pierna(P); ang = alrededor(q, T.PIERNA, s - T.PIERNA[0, 1])
    else:
        s = P[:, 1]; ang = np.arctan2(P[:, 2] - P[:, 2].mean(), P[:, 0])
    a, b, c, d, n = perfil(s, ang)
    return dict(indices=[m['faces'].size for m in Ms], lo=float(s.min()), hi=float(s.max()), menor=(a, b), mayor=(c, d), gajos=n)


def leer(ruta):
    """prendas.txt -> {modelo: dict(zona, indices, cubre, menor, mayor)}"""
    r = {}
    for l in open(ruta):
        p = l.split()
        if not p or p[0] != 'prenda': continue
        i, j, k, m = p.index('indices'), p.index('cubre'), p.index('menor'), p.index('mayor')
        r[p[1]] = dict(zona=p[3], indices=[int(x) for x in p[i + 1: j]], cubre=(float(p[j + 1]), float(p[j + 2])),
                       menor=(float(p[k + 1]), float(p[k + 2])), mayor=(float(p[m + 1]), float(p[m + 2])))
    return r


if __name__ == '__main__':
    L = ['# PES21 FX - prendas para el recorte por tramos (tools/fox/tramos/prendas.py)',
         '# prenda <modelo> zona <pierna|brazo|torso> indices <n de cada malla> cubre <desde> <hasta> menor <min> <max> mayor <min> <max>',
         '#   zona pierna: largo sobre la linea central de la pierna desde el piso (m), casi igual a la altura. zona torso: altura en reposo (m).',
         '#   zona brazo: largo del brazo desde la costura del hombro (m), muneca ~0.43',
         '#   REGLA: la piel se ve por ARRIBA de una media desde "mayor <min>"; por DEBAJO de un calentador hasta "menor <max>";',
         '#          pasando una manga, desde "mayor <min>". Manga larga = su "mayor <min>" pasa de 0.30.',
         '#   menor = extremo de abajo (o hacia el hombro) mirado en 12 gajos: el gajo donde llega mas lejos y donde menos',
         '#   mayor = extremo de arriba (o hacia la muneca), igual']
    n0 = len(L)
    for a in sys.argv[2:]:
        zona, ruta = a.split('=', 1); p = ruta.replace('\\', '/').split('/'); n = p[-1].rsplit('.', 1)[0]
        if 'uniform' in p: n = p[p.index('uniform') + 1] + '/' + n          # cloth/shirt_out y nocloth/shirt_out son modelos distintos
        r = medir(zona, ruta)
        L.append('prenda %s zona %s indices %s cubre %.3f %.3f menor %.3f %.3f mayor %.3f %.3f' % (
            n, zona, ' '.join(str(x) for x in r['indices']), r['lo'], r['hi'], r['menor'][0], r['menor'][1], r['mayor'][0], r['mayor'][1]))
    open(sys.argv[1], 'w', newline='\n').write('\n'.join(L) + '\n')
    print('\n'.join(L[n0:]))
