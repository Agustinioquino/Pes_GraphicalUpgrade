"""Pose de prueba de la mano con los pesos del modelo (skinning lineal como el juego): puno y medio puno.
Las articulaciones salen de los pesos de la mano de Konami (handframe)."""
import sys; sys.path.insert(0, '/home/user/w/scripts')
import numpy as np
from handframe import frame, FING, bone_w
from fmdl import Fmdl, meshes

def rodrigues(ax, ang):
    ax = ax / np.linalg.norm(ax); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K

FIST = {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}
def pose_mats(H, amount=1.0, angles=FIST):
    """devuelve {id de hueso: (R 3x3, t)} en mundo: p' = R p + t"""
    J, palm = H['J'], H['palm']
    M = {}
    for f in FING:
        ids = J[f]['ids']; js = J[f]['joints']; segs = J[f]['segs']
        Rc = np.eye(3); tc = np.zeros(3)
        angs = angles[f]
        for k, jid in enumerate(ids[1:]):
            jpos = js[k]
            # eje de flexion: perpendicular al dedo y a la normal de la palma
            nxt = js[k + 1] if k + 1 < len(js) else J[f]['tip']
            d = nxt - jpos; d /= np.linalg.norm(d)
            if f == 'thumb':
                ax = np.cross(d, palm + 0.6 * H['lat'])
            else:
                ax = np.cross(d, palm)
            Rk = rodrigues(ax, np.radians(angs[k] * amount))
            # rotar alrededor de la articulacion (ya movida por los padres)
            jw = Rc @ jpos + tc
            axw = Rc @ ax
            Rk = rodrigues(axw, np.radians(angs[k] * amount))
            Rc = Rk @ Rc; tc = Rk @ (tc - jw) + jw
            M[jid] = (Rc.copy(), tc.copy())
    return M

def skin(P, N, W, M):
    out = np.zeros_like(P); on = np.zeros_like(N); tot = np.zeros(len(P))
    for b in range(W.shape[1]):
        w = W[:, b]; sel = w > 0
        if not sel.any(): continue
        R, t = M.get(b, (np.eye(3), np.zeros(3)))
        out[sel] += w[sel, None] * (P[sel] @ R.T + t); on[sel] += w[sel, None] * (N[sel] @ R.T); tot[sel] += w[sel]
    out /= tot[:, None]; on /= np.maximum(np.linalg.norm(on, axis=1, keepdims=True), 1e-9)
    return out, on

def posed_part(path, H, amount=1.0, mesh=0, Wover=None):
    F = Fmdl(path); m = meshes(F)[mesh]
    W = bone_w(F, m) if Wover is None else Wover
    P, N = skin(m['pos'].astype(float), m['nrm'][:, :3].astype(float), W, pose_mats(H, amount))
    return (P, m['faces'], N, m['uv'].astype(float))
