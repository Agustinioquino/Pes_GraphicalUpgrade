#!/usr/bin/env python3
"""Unas rigidas en los datos de la mano (pes_hand_X.dds, t126; 06/12).
Cada una (99 vertices, metadatos de unas.py) recibe en las filas 1-4 (correctivas del puno y contacto) el promedio de la piel
de la yema que tiene debajo (vertices de la piel a menos de 3 mm de la placa), igual para todos sus vertices: la una se mueve
entera, sin doblarse. Fila 0: y (cuaterniones) y w (dedo vecino) iguales en toda la una. Fila 5 (venas) en 0.
La piel alrededor de la una pierde el contacto entre dedos (filas 3 / 4) de a poco: 0 hasta 1 mm del borde de la placa, completo a 4 mm,
asi el borde de la una y la piel se mueven juntos y no se abre hueco ni se mete la piel bajo la una al cerrar el puno.
uso: unas_rigidas.py <hand_X.fmdl con unas> <pes_hand_X.dds> <salida.dds>"""
import sys, pickle
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, '/home/user/repo/tools/fox')
from fmdl import Fmdl, meshes

def main(fm, dds, out):
    m = meshes(Fmdl(fm))[0]; P = m['pos'].astype(float); nv = m['nvert']
    meta = pickle.load(open(fm + '.unas.pkl', 'rb'))
    raw = open(dds, 'rb').read(); base = 148
    H = np.frombuffer(raw, np.float32, count=nv * 11 * 4, offset=base).reshape(11, nv, 4).copy()
    nail = np.zeros(nv, bool)
    for e in meta: nail[e['start']:e['start'] + e['n']] = True
    skin = np.where(~nail)[0]; kt = cKDTree(P[skin])
    for e in meta:
        ids = np.arange(e['start'], e['start'] + e['n'])
        near = np.unique(np.concatenate(kt.query_ball_point(P[ids], 0.003)))
        sk = skin[near]
        before = [np.ptp(np.linalg.norm(H[r, ids, :3], axis=1)) * 1000 for r in (1, 3)]
        for r in (1, 2, 3, 4):
            H[r, ids] = H[r, sk].mean(0)
        H[0, ids, 1] = H[0, sk, 1].mean()
        w = H[0, sk, 3].round().astype(int); vals, cnt = np.unique(w, return_counts=True)
        H[0, ids, 3] = vals[cnt.argmax()]
        H[5, ids] = 0
        fz = np.unique(H[0, ids, 2].round())
        print('%-6s piel debajo %3d v | dedo %s vecino %d | antes: puno %.2f mm, contacto %.2f mm de diferencia dentro de la una -> 0 | '
              'piel: puno %.2f mm, contacto %.2f mm' % (e['f'], len(sk), fz, vals[cnt.argmax()], before[0], before[1],
              1000 * np.linalg.norm(H[1, ids[0], :3]), 1000 * np.linalg.norm(H[3, ids[0], :3])))
    # muestras densas de la placa (caras de arriba de cada una)
    bs = np.array([(a, b, 1 - a - b) for a in np.linspace(0, 1, 7) for b in np.linspace(0, 1, 7) if a + b <= 1.0001])
    pts = []
    for e in meta:
        F = e['faces'] + e['start']
        pts.append((P[F][:, None, :, :] * bs[None, :, :, None]).sum(2).reshape(-1, 3))
    d = cKDTree(np.concatenate(pts)).query(P[skin])[0]
    x = np.clip((d - 0.001) / 0.003, 0, 1); f = x * x * (3 - 2 * x)
    ch = (f < 1) & (np.linalg.norm(H[3, skin, :3], axis=1) > 1e-6)
    print('  piel cerca de las unas con contacto atenuado: %d vertices (max antes %.2f mm)' % (ch.sum(), 1000 * np.linalg.norm(H[3, skin[ch], :3], axis=1).max() if ch.any() else 0))
    for r in (3, 4):
        H[r, skin, :3] *= f[:, None]
    open(out, 'wb').write(raw[:base] + H.astype(np.float32).tobytes())

if __name__ == '__main__':
    main(*sys.argv[1:4])
