"""Puno de prueba con el pulgar cerrado sobre los dedos (06/12): el pulgar de pose_mano.FIST casi no se doblaba y quedaba afuera.
Busca (grilla) la oposicion y flexion del metacarpiano (CMC), la flexion de MCP e IP del pulgar para que la yema caiga sobre las
falanges medias del indice y el mayor, sin meterse en ellos. Ejes de MCP / IP = los de los datos del shader (filas 8 / 9)."""
import sys; sys.path.insert(0, '/home/user/w/scripts')
import numpy as np
from pose_mano import rodrigues, pose_mats, FIST
from handframe import frame, joint
from scipy.spatial import cKDTree

def chain_apply(M, R, t):
    return (R @ M[0], R @ M[1] + t)

def fist_thumb(H, hand_mesh, dds, verbose=False):
    F = H['F']; nm = H['nm']; sfx = H['sfx']; P = hand_mesh.P; N = hand_mesh.N; W = hand_mesh.W
    base = pose_mats(H, 1.0, dict(FIST, thumb=(0, 0)))
    names = {i: b['name'] for i, b in enumerate(F.bones)}
    Mb = {names[k]: v for k, v in base.items()}
    # posicion de los dedos cerrados
    def skinpts(Mn, sel):
        out = np.zeros((sel.sum(), 3)); tot = np.zeros(sel.sum())
        for b in range(W.shape[1]):
            w = W[sel, b]; s = w > 0
            if not s.any(): continue
            R, t = Mn.get(names[b], (np.eye(3), np.zeros(3)))
            out[s] += w[s, None] * (P[sel][s] @ R.T + t); tot[s] += w[s]
        return out / tot[:, None]
    th_ids = [nm['skh_thumb_%s%s' % (s, sfx)] for s in ('mata', 'mcp', 'pip')]
    wth = W[:, th_ids].sum(1)
    fing = (W[:, [nm['skh_%s_%s%s' % (f, s, sfx)] for f in ('index', 'middle', 'ring', 'pinky') for s in ('mcp', 'pip', 'dip')]].sum(1) > 0.5)
    Pf = skinpts(Mb, fing); tree = cKDTree(Pf)
    Nf = None
    # normales aproximadas de los dedos posados: desde el eje de cada falange
    ci = skinpts(Mb, W[:, nm['skh_index_pip' + sfx]] > 0.6).mean(0); cm = skinpts(Mb, W[:, nm['skh_middle_pip' + sfx]] > 0.6).mean(0)
    mcp_c = skinpts(Mb, (W[:, nm['skh_middle_mata' + sfx]] > 0.5) & (W[:, nm['skh_middle_mcp' + sfx]] > 0.2)).mean(0)
    out = 0.5 * (ci + cm) - mcp_c; out /= np.linalg.norm(out)
    T = 0.5 * (ci + cm) + 0.011 * out
    # articulaciones del pulgar en reposo
    hand = nm['sk_hand' + sfx]
    cmc = joint(P, W, hand, th_ids[0]); j1 = joint(P, W, th_ids[0], th_ids[1]); j2 = joint(P, W, th_ids[1], th_ids[2])
    tip = H['J']['thumb']['tip']
    padsel = (W[:, th_ids[2]] > 0.7)
    pad_pts = P[padsel]
    palm, lat, up = H['palm'], H['lat'], H['up']
    best = None
    for a_op in np.radians(np.arange(-70, 71, 10)):
        for a_cf in np.radians(np.arange(-40, 61, 10)):
            for a_m in np.radians(np.arange(10, 71, 10)):
                for a_i in np.radians(np.arange(10, 91, 10)):
                    R0 = rodrigues(up, -a_op if sfx == '_l' else a_op)
                    d0 = j1 - cmc; d0 /= np.linalg.norm(d0)
                    R1 = rodrigues(np.cross(d0, palm + 0.6 * lat) / np.linalg.norm(np.cross(d0, palm + 0.6 * lat)), a_cf) @ R0
                    t1 = cmc - R1 @ cmc
                    jj1 = R1 @ j1 + t1; jj2 = R1 @ j2 + t1
                    d1 = jj2 - jj1; d1 /= np.linalg.norm(d1); ax1 = np.cross(d1, R1 @ (palm + 0.6 * lat)); ax1 /= np.linalg.norm(ax1)
                    R2 = rodrigues(ax1, a_m); M2 = (R2 @ R1, R2 @ t1 + jj1 - R2 @ jj1)
                    jj2b = M2[0] @ j2 + M2[1]; d2 = (M2[0] @ tip + M2[1]) - jj2b; d2 /= np.linalg.norm(d2)
                    ax2 = np.cross(d2, R2 @ R1 @ (palm + 0.6 * lat)); ax2 /= np.linalg.norm(ax2)
                    R3 = rodrigues(ax2, a_i); M3 = (R3 @ M2[0], R3 @ M2[1] + jj2b - R3 @ jj2b)
                    pad = pad_pts @ M3[0].T + M3[1]
                    d, _ = tree.query(pad)
                    pen = (d < 0.004).mean()   # dentro de los dedos (radio de la piel ~ 4 mm entre superficies)
                    cost = np.linalg.norm(pad.mean(0) - T) + 0.03 * pen
                    if best is None or cost < best[0]:
                        best = (cost, (a_op, a_cf, a_m, a_i), {'skh_thumb_mata' + sfx: (R1, t1), 'skh_thumb_mcp' + sfx: M2, 'skh_thumb_pip' + sfx: M3}, pen)
    if verbose: print('pulgar: costo %.4f, angulos (grados) %s, contacto %.2f' % (best[0], np.round(np.degrees(best[1])), best[3]))
    Mb.update(best[2])
    return Mb
