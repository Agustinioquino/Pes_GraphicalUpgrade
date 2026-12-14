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
        js = J[f]['joints']
        angs = angles[f]
        if f == 'thumb' and (angles.get('op') or angles.get('abd', {}).get('thumb')):
            # (06/12) base del pulgar (trapecio-metacarpiano): 'op' = oposicion (el pulgar barre hacia la palma, eje largo de la mano),
            # abd = se abre del indice (eje normal de la palma). Mueve el metacarpiano (ids[0]) y todo lo que cuelga.
            wr = H['wrist'] + 0.025 * H['lat'] - js[0]; cmc = js[0] + 0.045 * wr / np.linalg.norm(wr); dm = js[0] - cmc
            Ro = rodrigues(H['up'], np.radians(angles.get('op', 0.0) * amount))
            if ((Ro @ dm - dm) @ palm) < 0: Ro = Ro.T
            Ra = rodrigues(palm, np.radians(angles.get('abd', {}).get('thumb', 0.0) * amount))
            if ((Ra @ dm - dm) @ (js[0] - J['index']['joints'][0])) < 0: Ra = Ra.T
            Rc = Ro @ Ra; tc = cmc - Rc @ cmc; M[ids[0]] = (Rc.copy(), tc.copy())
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
            if k == 0 and f != 'thumb' and isinstance(angles, dict) and angles.get('abd'):
                # (06/12) poses reales: abduccion (grados, + = se separa del dedo medio; pulgar: + = se abre de la palma) alrededor de la
                # normal de la palma, y oposicion del pulgar ('op', + = cruza hacia la palma) alrededor del eje de la mano
                ab = angles.get('abd', {}).get(f, 0.0) * amount
                if ab:
                    o = (js[0] - J['middle']['joints'][0]) if f != 'thumb' else (J['thumb']['joints'][0] - J['index']['joints'][0])
                    if f == 'middle': o = H['lat']
                    Ra = rodrigues(Rc @ palm, np.radians(ab))
                    if ((Ra @ d - d) @ o) < 0: Ra = rodrigues(Rc @ palm, np.radians(-ab))
                    Rk = Rk @ Ra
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
