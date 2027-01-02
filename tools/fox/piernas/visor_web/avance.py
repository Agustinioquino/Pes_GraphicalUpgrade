#!/usr/bin/env python3
# (22/12 01:18 UTC, Agustin: el barro, el pasto y los raspones "deberia funcionar dinamicamente sabiendo los valores que se pueden tomar del
# juego") Velocidad de avance de cada clip. animar.py deja los clips en el lugar (cinta) y sube el cuerpo hasta que el tobillo mas bajo
# queda a 0.107: con eso una barrida no arrastra y el piso queda corrido. Aca salen los dos datos que faltan, del mismo .gani:
#   v    = velocidad de la raiz en el piso por cuadro (x, z en m/s, ejes del visor), lo que en el juego da la posicion del jugador
#   piso = altura del pasto en los ejes del visor (de pie = 0)
# Uso: python3 avance.py <carpeta de .gani> <salida.json> nombre=archivo.gani[:fuerza] ... (los mismos argumentos que animar.py)
import sys, os, json
import numpy as np
import animar as A

carpeta, salida = sys.argv[1], sys.argv[2]
res = {}; dys = {}
for arg in sys.argv[3:]:
    nombre, arch = arg.split('='); arch = arch.split(':')[0]
    B = A.GB.Base(open(os.path.join(carpeta, arch), 'rb').read()); n = B.n
    R = np.array([B.root[f] for f in range(n + 1)], float); r0 = R[0]; tob = []
    for f in range(n + 1):
        W, J = A.pose(B.rot[f], np.array([r0[0], R[f][1], r0[2]]), B.hips[f]); tob.append(min(J['footA'][1], J['footB'][1]))
    dys[nombre] = 0.107 - min(tob)
    v = np.gradient(R[:, [0, 2]], axis=0) * 30.0 if n else np.zeros((1, 2))
    res[nombre] = {'v': np.round(v, 2).tolist()}
pie = float(np.median(list(dys.values())))                       # la mayoria de los clips estan de pie: su corrimiento es el del esqueleto
for k in res: res[k]['piso'] = round(float(max(0.0, dys[k] - pie)), 3)
json.dump(res, open(salida, 'w'), separators=(',', ':'))
for k in res: print('%-18s piso %.3f  avance max %.1f m/s' % (k, res[k]['piso'], np.hypot(*np.array(res[k]['v']).T).max()))
