# Horneado de la malla nueva (UV de Konami) al atlas del brazo: por texel = pieza, posicion de reposo, normal, tangente y pesos por grupo.
# Uso: python3 bake4k.py <hand_l.fmdl> <hand_r.fmdl> <arm.fmdl> <salida.npz> [lado=4096]
import sys, numpy as np
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso'); sys.path.insert(0, '/home/user/repo/tools/fox')
from fmdl import Fmdl, meshes
from uvbake import rasterize
from handframe import bone_w
FING = ['thumb', 'index', 'middle', 'ring', 'pinky']

def groups(F, W):
    """columnas: 0..4 falanges de cada dedo, 5..9 metacarpiano de cada dedo, 10 mano + muneca, 11 antebrazo / brazo"""
    nm = [b['name'] for b in F.bones]; G = np.zeros((W.shape[0], 12))
    for j, n in enumerate(nm):
        k = 11
        for fi, f in enumerate(FING):
            if '_%s_' % f in n: k = 5 + fi if '_mata_' in n else fi
        if n.startswith('sk_hand') or 'wrist' in n: k = 10
        G[:, k] += W[:, j]
    return G

def main(hl, hr, arm, out, S=4096):
    parts = []
    for owner, p in ((1, hl), (2, hr), (3, arm)):
        F = Fmdl(p); m = meshes(F)[0]; W = bone_w(F, m)
        f = np.asarray(m['faces']).reshape(-1, 3); f = f[(f[:, 0] != f[:, 1]) | (f[:, 1] != f[:, 2])]
        parts.append(dict(owner=owner, P=m['pos'].astype(np.float64), N=m['nrm'][:, :3].astype(np.float64), T=m['tan'].astype(np.float64),
                          UV=m['uv'][:, :2].astype(np.float64), f=f, G=groups(F, W)))
    tris = []; own = []
    for pi, p in enumerate(parts):
        xy = np.stack([p['UV'][:, 0] * S, p['UV'][:, 1] * S, np.zeros(len(p['UV']))], 1)
        tris.append(xy[p['f']]); own.append(np.stack([np.full(len(p['f']), pi), np.arange(len(p['f']))], 1))
    tris = np.concatenate(tris); own = np.concatenate(own)
    idv, b0, b1 = rasterize(S, S, tris, '/tmp/_bake4k')
    ys, xs = np.nonzero(idv >= 0); o = own[idv[ys, xs]]
    w = np.stack([b0[ys, xs], b1[ys, xs], 1 - b0[ys, xs] - b1[ys, xs]], 1).astype(np.float64)
    R = dict(ys=ys.astype(np.int16), xs=xs.astype(np.int16), owner=np.zeros(len(ys), np.int8))
    acc = {k: np.zeros((len(ys), d), np.float32) for k, d in (('P', 3), ('N', 3), ('T', 4), ('G', 12))}
    for pi, p in enumerate(parts):
        sel = o[:, 0] == pi; fc = p['f'][o[sel, 1]]; ww = w[sel]
        R['owner'][sel] = p['owner']
        for k in acc:
            A = p[k]; acc[k][sel] = (A[fc[:, 0]] * ww[:, 0:1] + A[fc[:, 1]] * ww[:, 1:2] + A[fc[:, 2]] * ww[:, 2:3])
    acc['N'] /= np.linalg.norm(acc['N'], axis=1, keepdims=True)
    np.savez_compressed(out, S=S, **R, **acc)
    for k in (1, 2, 3): print('pieza', k, 'texels', int((R['owner'] == k).sum()))
if __name__ == '__main__':
    main(*sys.argv[1:5], *(int(a) for a in sys.argv[5:]))
