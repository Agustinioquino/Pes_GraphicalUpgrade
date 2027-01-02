# PES21 FX (02/01/2027 vcc50i) - lista de PRENDAS para el recorte por tramos: que parte del cuerpo tapa cada modelo de ropa,
# en la misma coordenada que los tramos de la piel (tramos.py): pierna y torso = altura en reposo (m), brazo = largo del
# brazo desde la costura del hombro (m).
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


def medir(zona, ruta):
    Ms = [m for m in meshes(Fmdl(ruta)) if m['pos'] is not None and m['faces'] is not None and m['faces'].size]
    P = np.concatenate([m['pos'] for m in Ms]).astype(np.float64)
    q = np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]]
    if zona == 'brazo':
        s = T.coord_brazo(P); eje = T.BRAZO[-1] - T.BRAZO[0]; eje /= np.linalg.norm(eje)
        # punto de la linea central mas cercano: se aproxima con la recta entre los extremos corrida al centro de la rodaja
        e1 = np.cross(eje, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(eje, e1)
        t = np.clip(s / 0.427, 0, 1); cen = np.array([np.interp(t, np.linspace(0, 1, len(T.BRAZO)), T.BRAZO[:, i]) for i in range(3)]).T
        r = q - cen; ang = np.arctan2(r @ e2, r @ e1)
    elif zona == 'pierna':
        s = q[:, 1]; c = q[:, [0, 2]].mean(0); ang = np.arctan2(q[:, 2] - c[1], q[:, 0] - c[0])
    else:
        s = P[:, 1]; ang = np.arctan2(P[:, 2] - P[:, 2].mean(), P[:, 0])
    a, b, c, d, n = perfil(s, ang)
    return dict(indices=[m['faces'].size for m in Ms], lo=float(s.min()), hi=float(s.max()), menor=(a, b), mayor=(c, d), gajos=n)


if __name__ == '__main__':
    L = ['# PES21 FX - prendas para el recorte por tramos (tools/fox/tramos/prendas.py)',
         '# prenda <modelo> zona <pierna|brazo|torso> indices <n de cada malla> cubre <desde> <hasta> menor <min> <max> mayor <min> <max>',
         '#   zona pierna / torso: altura en reposo (m). zona brazo: largo del brazo desde la costura del hombro (m), muneca ~0.43',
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
