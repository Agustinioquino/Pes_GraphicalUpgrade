# Por cada texel de las manos nuevas (UV de Konami): punto mas cercano de la mano de TorsoBody -> su UV y su marco tangente.
import sys, numpy as np
sys.path.insert(0, '/home/user/w/hd/scripts'); sys.path.insert(0, '/home/user/repo/tools/fox')
from datos_mano import transfer
from fmdl import Fmdl, meshes
Z = np.load('/home/user/w/tex/bake4k.npz'); ow = Z['owner']; P = Z['P'].astype(float)
out = {}
for o, sd in ((1, 'l'), (2, 'r')):
    m = meshes(Fmdl('/home/user/w/tb/hand_%s.fmdl' % sd))[0]
    Ps = m['pos'].astype(float); Ts = np.asarray(m['faces']).reshape(-1, 3); Ts = Ts[(Ts[:, 0] != Ts[:, 1]) | (Ts[:, 1] != Ts[:, 2])]
    UV = m['uv'][:, :2].astype(float); N = m['nrm'][:, :3].astype(float); T = m['tan'].astype(float)
    sel = np.nonzero(ow == o)[0]; Q = P[sel]
    tri = np.zeros(len(sel), np.int64); bar = np.zeros((len(sel), 3)); dist = np.zeros(len(sel))
    for i in range(0, len(sel), 60000):
        t, b, d = transfer(Ps, Ts, Q[i:i + 60000], K=16); tri[i:i + 60000] = t; bar[i:i + 60000] = b; dist[i:i + 60000] = d
    f = Ts[tri]
    def ip(A): return (A[f[:, 0]] * bar[:, 0:1] + A[f[:, 1]] * bar[:, 1:2] + A[f[:, 2]] * bar[:, 2:3])
    uv = ip(UV); n = ip(N); n /= np.linalg.norm(n, axis=1, keepdims=True); t = ip(T)
    t3 = t[:, :3] - n * (t[:, :3] * n).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9)
    b3 = np.cross(n, t3) * np.where(t[:, 3:4] < 0, -1.0, 1.0)
    out['sel%d' % o] = sel; out['uv%d' % o] = uv.astype(np.float32); out['n%d' % o] = n.astype(np.float32)
    out['t%d' % o] = t3.astype(np.float32); out['b%d' % o] = b3.astype(np.float32); out['d%d' % o] = dist.astype(np.float32)
    print(sd, 'texels', len(sel), 'distancia mm: mediana %.2f p95 %.2f max %.2f' % (np.median(dist) * 1e3, np.percentile(dist, 95) * 1e3, dist.max() * 1e3))
np.savez_compressed('/home/user/w/tex/tb_xfer.npz', **out)
