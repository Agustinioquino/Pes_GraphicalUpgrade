"""(14/12 azl302) Geometria por texel en el espacio UV de cuerpo_u: posicion, normal, tangente, binormal (como el VS 1c02a92a:
B = cross(N, T) * signo) y a que malla pertenece. Sirve para llevar detalle por 3D y para orientar el relieve fino del torso.
uso como modulo: geo(fmdl, mallas, W, H) -> dict"""
import sys, os
import numpy as np
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fmdl import Fmdl, meshes
from uvbake import rasterize

def geo(path, mis, W, H, vmax=1.0):
    F = Fmdl(path); M = meshes(F); tris = []; own = []; parts = []
    for k, mi in enumerate(mis):
        m = M[mi]; uv = m['uv'][:, :2].astype(float); f = np.asarray(m['faces']).reshape(-1, 3)
        xy = np.stack([uv[:, 0] * W, uv[:, 1] / vmax * H, np.zeros(len(uv))], 1)
        tris.append(xy[f]); own.append(np.stack([np.full(len(f), k), np.arange(len(f))], 1))
        parts.append(dict(P=m['pos'].astype(float), N=m['nrm'][:, :3].astype(float), T=m['tan'].astype(float), f=f))
    tris = np.concatenate(tris); own = np.concatenate(own)
    idv, b0, b1 = rasterize(W, H, tris, '/tmp/_geo_uv%d' % os.getpid())
    mask = idv >= 0; ii = np.where(mask); o = own[idv[ii]]
    w0 = b0[ii][:, None]; w1 = b1[ii][:, None]; w2 = 1 - w0 - w1
    P = np.zeros((H, W, 3), np.float32); N = np.zeros((H, W, 3), np.float32); T = np.zeros((H, W, 4), np.float32); part = np.full((H, W), -1, np.int8)
    for k, p in enumerate(parts):
        s = o[:, 0] == k
        if not s.any(): continue
        f = p['f'][o[s, 1]]; sel = (ii[0][s], ii[1][s])
        it = lambda a: a[f[:, 0]] * w0[s] + a[f[:, 1]] * w1[s] + a[f[:, 2]] * w2[s]
        P[sel] = it(p['P']); N[sel] = it(p['N']); T[sel] = it(p['T']); part[sel] = k
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    t3 = T[..., :3] - N * np.sum(T[..., :3] * N, 2, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=2, keepdims=True), 1e-9)
    sg = np.where(T[..., 3] < 0, -1.0, 1.0)[..., None].astype(np.float32)
    return dict(mask=mask, P=P, N=N, T=t3, B=np.cross(N, t3) * sg, part=part)
