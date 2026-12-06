import sys; sys.path.insert(0,'/home/user/repo/tools/fox')
from fmdl import Fmdl, meshes
import numpy as np
FING = ['thumb', 'index', 'middle', 'ring', 'pinky']
def bone_w(F, m):
    """matriz pesos (V, nbones)"""
    V = m['nvert']; W = np.zeros((V, len(F.bones)))
    for j in range(4): np.add.at(W, (np.arange(V), m['idx'][:, j]), m['w'][:, j])
    return W
def joint(P, W, a, b):
    s = np.minimum(W[:, a], W[:, b]); s = np.clip(s - 0.15, 0, None)
    return (P * s[:, None]).sum(0) / s.sum() if s.sum() > 0 else None
def frame(path, mesh=0):
    F = Fmdl(path); m = meshes(F)[mesh]; P = m['pos'].astype(float); W = bone_w(F, m)
    side = path.split('_')[-1][0] if 'hand_' in path else 'l'
    nm = {b['name']: i for i, b in enumerate(F.bones)}
    sfx = '_' + ('l' if 'hand_l' in path else 'r')
    J = {}
    for f in FING:
        segs = [s for s in ('mata', 'mcp', 'pip', 'dip') if 'skh_%s_%s%s' % (f, s, sfx) in nm]
        ids = [nm['skh_%s_%s%s' % (f, s, sfx)] for s in segs]
        js = [joint(P, W, ids[k], ids[k + 1]) for k in range(len(ids) - 1)]
        last = ids[-1]; sel = W[:, last] > 0.6
        d = js[-1] - js[-2]; d /= np.linalg.norm(d)
        tip = P[sel][np.argmax((P[sel] - js[-1]) @ d)]
        J[f] = dict(ids=ids, joints=js, tip=tip, segs=segs)
    hand = nm['sk_hand' + sfx]; fore = nm['sk_forearm' + sfx]
    q = np.round(P, 5); _, wi = np.unique(q, axis=0, return_inverse=True); wi = wi.ravel()
    T = wi[m['faces']]; E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    u, cn = np.unique(E, axis=0, return_counts=True); bv = np.unique(u[cn == 1])
    Pw = np.zeros((wi.max() + 1, 3)); Pw[wi] = P; ring = Pw[bv]
    wrist = ring.mean(0)
    mcps = np.array([J[f]['joints'][0] for f in FING[1:]])
    c = mcps.mean(0)
    up = c - wrist; up /= np.linalg.norm(up)                 # muneca -> nudillos
    lat = mcps[0] - mcps[3]; lat -= up * (lat @ up); lat /= np.linalg.norm(lat)   # menique -> indice
    n = np.cross(up, lat); n /= np.linalg.norm(n)
    # signo: el pulgar y las puntas caen del lado de la palma
    th = J['thumb']['tip'] - c; tips = np.array([J[f]['tip'] for f in FING[1:]]).mean(0) - c
    palm = n if (th @ n + tips @ n) > 0 else -n
    return dict(ring=ring, F=F, m=m, P=P, W=W, J=J, wrist=wrist, up=up, lat=lat, palm=palm, mcpc=c, nm=nm, sfx=sfx,
                checks=(th @ n, tips @ n))
if __name__ == '__main__':
    for p in sys.argv[1:]:
        h = frame(p)
        print(p, 'wrist', np.round(h['wrist'], 4), 'palm', np.round(h['palm'], 3), 'up', np.round(h['up'], 3), 'checks', np.round(h['checks'], 4))
        for f, j in h['J'].items():
            L = [np.linalg.norm(j['joints'][k + 1] - j['joints'][k]) for k in range(len(j['joints']) - 1)] + [np.linalg.norm(j['tip'] - j['joints'][-1])]
            print('  ', f, j['segs'], 'largos mm', np.round(np.array(L) * 1e3, 1))
