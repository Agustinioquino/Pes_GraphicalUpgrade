# Coordenadas anatomicas por texel (posicion de reposo): dedo, s a lo largo del dedo (m desde el MCP), angulo alrededor del eje
# (0 = dorso, 180 = palma), coordenadas de la palma (u: menique -> indice, v: muneca -> nudillos) y marco del brazo.
import sys, numpy as np
sys.path.insert(0, '/home/user/w/scripts')
from handframe import frame, FING

def hand_ctx(path):
    h = frame(path); J = h['J']; palm = h['palm']; lat = h['lat']; up = h['up']
    segs = {}
    for f in FING:
        Q = np.array(list(J[f]['joints']) + [J[f]['tip']])
        segs[f] = Q
    mcps = np.array([J[f]['joints'][0] for f in FING[1:]])
    o = h['wrist']; L = (mcps.mean(0) - o) @ up
    return dict(segs=segs, palm=palm, lat=lat, up=up, wrist=o, L=L, mcps=mcps, J=J)

def finger_coords(P, Q, palm, dorsal_rot=0.0, lat=None):
    """P (n,3); Q puntos del dedo [MCP, ..., punta]. Devuelve s (m), th (grados, 0 dorso), r (m), seg"""
    n = len(P); best = np.full(n, 1e9); s = np.zeros(n); th = np.zeros(n); r = np.zeros(n); sg = np.zeros(n, int)
    S0 = 0.0
    for k in range(len(Q) - 1):
        a = Q[k]; d = Q[k + 1] - a; Lk = np.linalg.norm(d); d = d / Lk
        t = (P - a) @ d / Lk
        lo = -0.9 if k == 0 else 0.0; hi = 1.0 if k < len(Q) - 2 else 1.15
        tc = np.clip(t, lo, hi); C = a + np.outer(tc * Lk, d); R = P - C; dist = np.linalg.norm(R, axis=1)
        sel = dist < best; best[sel] = dist[sel]
        pd = palm - (palm @ d) * d; pd /= np.linalg.norm(pd)
        if dorsal_rot:
            # pulgar: el dorso gira hacia afuera (lado radial)
            lt = lat - (lat @ d) * d - (lat @ pd) * pd; lt /= np.linalg.norm(lt)
            c, si = np.cos(np.radians(dorsal_rot)), np.sin(np.radians(dorsal_rot))
            pd2 = c * pd - si * lt; pd = pd2 / np.linalg.norm(pd2)
        dor = -pd; side = np.cross(d, dor)
        ang = np.degrees(np.arctan2(R @ side, R @ dor))
        s[sel] = S0 + (tc * Lk)[sel]; th[sel] = ang[sel]; r[sel] = dist[sel]; sg[sel] = k
        S0 += Lk
    return s, th, r, sg
