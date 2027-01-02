# Detalle anatomico de la mano y el codo como funciones 3D de la posicion de reposo (sin costuras de UV: los dos lados de un corte
# evaluan la misma funcion). Alturas en metros (negativo = surco). Referencias: pliegues palmares (distal, proximal, tenar) y de
# flexion de los dedos (palmodigital, IFP doble, IFD), arrugas del dorso sobre IFP / IFD / MCP, unas (lunula, cuticula, borde libre),
# codo (piel plegada sobre el olecranon).
import sys, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts')
from coords import hand_ctx, finger_coords, FING
MM = 1e-3
NAIL = dict(thumb=(7.3, 0.36, 33.0), index=(5.8, 0.40, 0.0), middle=(6.0, 0.40, 0.0), ring=(5.6, 0.41, 0.0), pinky=(4.7, 0.42, 0.0))
LUN = dict(thumb=1.0, index=0.75, middle=0.65, ring=0.5, pinky=0.35)

def g(x): return np.exp(-0.5 * x * x)
def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def vnoise3(P, scale, seed=0):
    """ruido de valor 3D suave (trilineal con suavizado), P (n,3) en metros, scale = tamano de celda (m) -> -1..1"""
    q = P / scale; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f)
    def h(ix, iy, iz):
        x = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
        x = (x ^ (x >> 13)) * 1274126177; x = x ^ (x >> 16)
        return (x & 0xffff) / 32767.5 - 1.0
    r = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                r = r + w * h(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return r

class Hand:
    def __init__(s, path, left):
        s.H = hand_ctx(path); s.left = left; H = s.H
        s.nail = {}
        for f in FING:
            Q = H['segs'][f]; a = Q[-2]; b = Q[-1]; d = b - a; Ld = np.linalg.norm(d); d /= Ld
            pd = H['palm'] - (H['palm'] @ d) * d; pd /= np.linalg.norm(pd); dor = -pd; side = np.cross(d, dor)
            w, f0, thc = NAIL[f]; thc = np.radians(thc if left else -thc)
            dorN = np.cos(thc) * dor + np.sin(thc) * side; sideN = np.cross(d, dorN)
            s.nail[f] = dict(a=a, d=d, Ld=Ld, dorN=dorN, sideN=sideN, w=w * MM, s0=f0 * Ld, s1=Ld - 1.0 * MM)
        # palma: coordenadas en mm (u: menique -> indice, v: muneca -> nudillos)
        o = H['wrist']; s.o = o; s.lat = H['lat']; s.up = H['up']; s.palm = H['palm']
        mc = np.array([H['J'][f]['joints'][0] for f in FING[1:]]); s.mcp_uv = np.stack([(mc - o) @ s.lat, (mc - o) @ s.up], 1) / MM
        ui, um, ur, up_ = s.mcp_uv[:, 0]; vi, vm, vr, vp = s.mcp_uv[:, 1]
        sp = abs(ui - up_) / 3.0
        # pliegues palmares como polilineas (mm)
        s.creases = [
            # distal (linea del corazon): borde cubital -> entre indice y medio
            (np.array([[up_ - 0.9 * sp, vp - 16], [up_, vp - 13], [ur, vr - 12.5], [um, vm - 13.5], [0.5 * (ui + um), vi - 9]]), 0.42, 0.34),
            # proximal (cabeza): borde radial -> hacia el anular, a media palma
            (np.array([[ui + 0.9 * sp, vi - 19], [ui, vi - 22], [um, vm - 27], [ur, vr - 31]]), 0.38, 0.30),
            # tenar (vida): mismo origen, rodea la eminencia tenar hasta la muneca
            (np.array([[ui + 0.9 * sp, vi - 19], [ui + 0.1 * sp, vi - 30], [0.5 * (ui + um) - 0.1 * sp, vi - 45], [um - 0.2 * sp, 0.32 * vm], [um - 0.35 * sp, 0.10 * vm]]), 0.45, 0.36),
            # muneca (distal, del lado de la palma)
            (np.array([[up_ - 0.6 * sp, 3.0], [um, 2.0], [ui + 0.9 * sp, 3.5]]), 0.30, 0.30),
        ]

    def palm_uv(s, P): d = P - s.o; return np.stack([d @ s.lat, d @ s.up], 1) / MM

    def nail_coords(s, P, f):
        n = s.nail[f]; R = P - n['a']; sv = R @ n['d']; Rr = R - np.outer(sv, n['d'])
        th = np.arctan2(Rr @ n['sideN'], Rr @ n['dorN']); r = np.linalg.norm(Rr, axis=1); arc = th * r
        w = n['w']; wl = w * (0.9 + 0.1 * ss((sv - n['s0']) / (0.4 * (n['s1'] - n['s0']))))
        sp = n['s0'] + 2.2 * MM * np.clip(arc / wl, -1, 1) ** 2
        dl = np.abs(arc) - wl; dp = sp - sv
        out = np.maximum(dl, dp)          # > 0 afuera (costados / atras), en m
        v = (sv - sp) / np.maximum(n['s1'] - sp, 1e-4)   # 0 cuticula .. 1 borde
        u = arc / wl
        return dict(s=sv, th=th, arc=arc, out=out, v=v, u=u, wl=wl, front=np.abs(th) < np.radians(100))

def dist_poly(Q, poly):
    best = np.full(len(Q), 1e9); along = np.zeros(len(Q)); acc = 0.0; L = 0.0
    segs = [(poly[i], poly[i + 1]) for i in range(len(poly) - 1)]; tot = sum(np.linalg.norm(b - a) for a, b in segs)
    for a, b in segs:
        ab = b - a; l = np.linalg.norm(ab); t = np.clip(((Q - a) @ ab) / (l * l), 0, 1)
        d = np.linalg.norm(Q - (a + np.outer(t, ab)), axis=1); m = d < best
        best[m] = d[m]; along[m] = (acc + t[m] * l) / tot; acc += l
    return best, along

def hand_height(hd, P, fi, fw, pal, seg_len):
    """altura (m) en la mano: pliegues palmares, de flexion, arrugas de nudillos, contorno de la una. fi = dedo por texel,
    fw = peso de dedo, pal = 0 dorso .. 1 palma, seg_len = largos de falanges por dedo"""
    h = np.zeros(len(P)); H = hd.H
    # --- palma
    pm = (fw < 0.6) & (pal > 0.3)
    if pm.any():
        Q = hd.palm_uv(P[pm]); hp = np.zeros(pm.sum())
        nz = vnoise3(P[pm], 0.004, 3) * 0.35
        for k, (poly, dep, wid) in enumerate(hd.creases):
            d, al = dist_poly(Q + nz[:, None] * 0.6, poly)
            taper = ss(al / 0.12) * ss((1 - al) / 0.18)
            hp += -dep * MM * g(d / wid) * taper + 0.08 * MM * g((d - 1.1 * wid) / wid) * taper
        # red fina de lineas de la palma (cruzadas)
        hp += -0.025 * MM * np.maximum(0, np.sin(Q[:, 0] * 2.4 + 3 * nz) * np.sin(Q[:, 1] * 2.1 - 2 * nz)) ** 4
        h[pm] += hp * ss((pal[pm] - 0.3) / 0.4) * (1 - ss((fw[pm] - 0.3) / 0.3))
    # --- dedos
    for k, f in enumerate(FING):
        sel = np.nonzero((fi == k) & (fw > 0.3))[0]
        if not len(sel): continue
        Q = H['segs'][f]
        s, th, r, sg = finger_coords(P[sel], Q, H['palm'], lat=H['lat'])
        thd = np.degrees(th); L = seg_len[f]
        jn = np.cumsum([0] + L)   # 0 = MCP, L1 = IFP (o IF del pulgar), L1+L2 = IFD
        palmar = ss((np.abs(thd) - 95) / 30); dors = 1 - ss((np.abs(thd) - 45) / 25)
        arc = np.radians(np.where(thd > 0, np.minimum(thd, 180), np.maximum(thd, -180))) * r
        nz = vnoise3(P[sel], 0.003, 7 + k)
        hh = np.zeros(len(sel))
        if f == 'thumb':
            pc = [(jn[1] - 1.0 * MM, 0.30, 0.30), (jn[1] + 1.2 * MM, 0.22, 0.25), (2.5 * MM, 0.26, 0.30), (4.3 * MM, 0.18, 0.25)]
            kn = [(jn[1], 7.0, 6)]
        else:
            pc = [(0.45 * L[0], 0.30, 0.32), (0.45 * L[0] + 1.8 * MM, 0.16, 0.25), (jn[1] - 1.1 * MM, 0.30, 0.28), (jn[1] + 0.9 * MM, 0.24, 0.26),
                  (jn[2] - 0.6 * MM, 0.26, 0.26)]
            kn = [(jn[1], 6.5, 6), (jn[2], 4.0, 4)]
        for c, dep, wid in pc:
            dd = (s - c) / MM + 0.25 * nz + 0.18 * (np.abs(arc) / MM) ** 1.3 / 6.0   # se curvan un poco hacia la punta en los costados
            hh += -dep * MM * g(dd / wid) * palmar
        for c, rad, nl in kn:
            # arrugas concentricas del dorso: ovalos achatados (mas anchos que altos), 1.25 mm entre lineas
            x = (s - c) / MM; y = arc / MM
            re = np.sqrt((x / 1.0) ** 2 + (y / 2.3) ** 2) + 0.35 * nz
            env = g(re / (rad * 0.55)) * dors * (1 - ss((np.abs(y) - 5.5) / 2.0))
            wr = -np.maximum(0, np.cos(2 * np.pi * re / 1.25)) ** 3
            hh += 0.11 * MM * wr * env
        # punta: dermatoglifos (crestas finas) en la yema
        tipz = ss((s - (jn[-1] + 0.35 * (np.linalg.norm(Q[-1] - Q[-2])))) / (4 * MM)) * palmar
        hh += 0.012 * MM * np.sin(2 * np.pi * (np.sqrt(((s - (jn[-1] + 0.6 * np.linalg.norm(Q[-1] - Q[-2]))) / MM) ** 2 + (arc / MM / 1.3) ** 2) + 0.3 * nz) / 0.48) * tipz
        h[sel] += hh * np.clip(fw[sel] * 1.6 - 0.3, 0, 1)
    # --- unas: borde de la cuticula (surco fino) y relieve de la placa (estrias a lo largo)
    for k, f in enumerate(FING):
        sel = np.nonzero(fi == k)[0]
        if not len(sel): continue
        c = hd.nail_coords(P[sel], f)
        on = (c['out'] < 0) & (c['s'] < hd.nail[f]['Ld'] + 1 * MM) & c['front']
        ridge = 0.010 * MM * np.sin(2 * np.pi * c['arc'] / (0.55 * MM) + 2 * vnoise3(P[sel], 0.002, 31)) * on
        groove = -0.06 * MM * g((c['out'] - 0.15 * MM) / (0.18 * MM)) * c['front'] * (c['v'] < 1.0)
        h[sel] += ridge + groove
    return h

def elbow_height(P, E, a, ant, side_sign, seed=0):
    """codo: arrugas sobre el olecranon (atras) y pliegue suave adelante. a = eje del humero (hacia el codo)"""
    d = P - E; x = d @ a; r = d - np.outer(x, a)
    lat = np.cross(a, ant) * side_sign
    th = np.degrees(np.arctan2(r @ lat, r @ ant))       # 0 frente, 180 atras
    back = (np.abs(th) > 100)
    db = (180 - np.abs(th)) / 50.0
    nz = vnoise3(P, 0.006, 41 + seed); nz2 = vnoise3(P, 0.0025, 43 + seed)
    xm = x / MM + 2.2 * nz
    env = g(xm / 16.0) * g(db / 0.9) * back
    lines = -np.maximum(0, np.cos(2 * np.pi * (xm / (3.0 + 0.6 * nz2)))) ** 2.5
    h = 0.22 * MM * lines * env
    # piel mas gruesa y rugosa en el olecranon (micro)
    h += 0.02 * MM * nz2 * g(xm / 12) * g(db / 0.7) * back
    # pliegue del codo adelante
    fr = np.abs(th) < 70
    h += -0.16 * MM * g((x / MM - 1.5 + 1.0 * nz) / 0.6) * g(th / 45.0) * fr
    pig = g(xm / 14.0) * g(db / 0.8) * back          # pigmento del codo
    return h, pig
