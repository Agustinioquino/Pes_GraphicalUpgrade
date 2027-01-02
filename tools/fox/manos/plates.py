# Placas de las unas v2 en el atlas (UV de Konami): por texel, que una (0..4, -1 nada), mano (1 izq, 2 der) y coordenadas de la placa
# u (-1 borde lateral .. 1) y v (0 cuticula .. 1 fin de la parte apoyada, 1..2 borde libre). Sale de las caras de arriba de cada una
# (las 7 x 9 primeras de los metadatos de unas.py), asi el dibujo de la una coincide texel a texel con los poligonos.
import sys, pickle, numpy as np
sys.path.insert(0, '/home/user/w/sg/tools/fox/torso'); sys.path.insert(0, '/home/user/repo/tools/fox')
from fmdl import Fmdl, meshes
from uvbake import rasterize
NTOP = 45   # solo la parte apoyada (5 filas x 9); el borde libre usa la franja v 0.96..0.99 de la misma placa
def plates(paths, S=4096):
    tris = []; info = []
    for owner, p in paths:
        m = meshes(Fmdl(p))[0]; UV = m['uv'][:, :2].astype(np.float64)
        for k, e in enumerate(pickle.load(open(p + '.unas.pkl', 'rb'))):
            ff = e['faces']; ff = ff[(ff < NTOP).all(1)]
            g = ff + e['start']
            xy = np.stack([UV[:, 0] * S, UV[:, 1] * S, np.zeros(len(UV))], 1)
            tris.append(xy[g])
            for t in ff: info.append((owner, k, e['u'][t], e['v'][t]))
    tris = np.concatenate(tris)
    idv, b0, b1 = rasterize(S, S, tris, '/tmp/_plates')
    ys, xs = np.nonzero(idv >= 0); t = idv[ys, xs]
    w = np.stack([b0[ys, xs], b1[ys, xs], 1 - b0[ys, xs] - b1[ys, xs]], 1)
    own = np.array([i[0] for i in info], np.int8); fk = np.array([i[1] for i in info], np.int8)
    U = np.array([i[2] for i in info]); V = np.array([i[3] for i in info])
    R = dict(ys=ys, xs=xs, owner=own[t], finger=fk[t], u=(U[t] * w).sum(1), v=(V[t] * w).sum(1))
    return R
if __name__ == '__main__':
    R = plates([(1, '/home/user/w/unas/mesh/hand_l.fmdl'), (2, '/home/user/w/unas/mesh/hand_r.fmdl')])
    np.savez_compressed('/home/user/w/tex/plates.npz', **R)
    for o in (1, 2):
        for k in range(5):
            s = (R['owner'] == o) & (R['finger'] == k)
            print(o, k, 'texels', s.sum(), 'apoyada', (s & (R['v'] <= 1)).sum(), 'borde libre', (s & (R['v'] > 1)).sum())
