#!/usr/bin/env python3
"""Pasada 2 (06/12): esculpido de la mano sobre la malla de la pasada 1 (referencias: anatomia de la mano para escultores:
cabezas de metacarpianos que sobresalen en el dorso, articulaciones medias mas grandes, falanges de seccion cuadrada,
almohadillas palmares casi iguales, yema mas llena, tenar / hipotenar en la palma, hueco central, tendones extensores).
Todo en mm, a lo largo de la normal soldada, con caida a 0 cerca de la muneca (la union con el brazo no se mueve).
Se aplica igual a arm_mat y a skin_dirt (por posicion). Normales y tangentes giradas con el cambio de la normal.
uso: sculpt_mano.py <hand de Konami> <hand pasada 1> <salida> [fuerza=1]"""
import sys, os, types
import numpy as np
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild, SIZE
from fmdl import Fmdl
from handframe import frame, FING

def g(x): return np.exp(-0.5 * x * x)

def welded(P, T):
    q = np.round(P / 1e-5).astype(np.int64)
    _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); Pw = P[first]; Tw = inv[T]
    return inv, Pw, Tw

def vnormals(Pw, Tw):
    fn = np.cross(Pw[Tw[:, 1]] - Pw[Tw[:, 0]], Pw[Tw[:, 2]] - Pw[Tw[:, 0]])
    N = np.zeros_like(Pw)
    for j in range(3): np.add.at(N, Tw[:, j], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

def smooth_scalar(s, Tw, it, keep=None):
    n = len(s)
    E = np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]); E = np.concatenate([E, E[:, ::-1]])
    deg = np.bincount(E[:, 0], minlength=n).astype(float)
    for _ in range(it):
        acc = np.zeros(n); np.add.at(acc, E[:, 0], s[E[:, 1]])
        s = 0.5 * s + 0.5 * acc / np.maximum(deg, 1)
    return s

def field(H, Pw, Nw, k=1.0):
    J, palm, up, lat = H['J'], H['palm'], H['up'], H['lat']
    dors = np.clip(-(Nw @ palm), 0, 1); palmf = np.clip(Nw @ palm, 0, 1)
    D = np.zeros(len(Pw))
    amp_mcp = {'index': 1.6, 'middle': 1.8, 'ring': 1.5, 'pinky': 1.1}
    rad = {'thumb': 10.5, 'index': 9.0, 'middle': 9.2, 'ring': 8.6, 'pinky': 7.6}   # radio aprox. del dedo (mm)
    for f in FING:
        js = J[f]['joints'] + [J[f]['tip']]
        axes = [(js[i], js[i + 1]) for i in range(len(js) - 1)]
        # posicion a lo largo de cada falange (t 0..1) y distancia al eje
        for si, (a, b) in enumerate(axes):
            L = np.linalg.norm(b - a); d = (b - a) / L
            t = (Pw - a) @ d / L
            r = np.linalg.norm((Pw - a) - np.outer(t * L, d), axis=1) * 1e3
            near = g((r - rad[f]) / 6.0) * (t > -0.15) * (t < 1.15)
            # almohadilla palmar de cada falange (las del medio iguales, la yema mas llena y corrida a la punta)
            last = si == len(axes) - 1
            if not (f == 'thumb' and si == 0):
                c, s, A = (0.62, 0.26, 0.9) if last else (0.5, 0.28, 0.6)
                D += A * g((t - c) / s) * palmf * near
                # pliegue palmar en la articulacion (empieza cada falange)
                if si > 0 or f == 'thumb': D -= 0.35 * g(t / 0.07) * palmf ** 1.5 * near
            # dorso: falanges de seccion algo cuadrada -> lomo plano: nada; articulacion media mas grande que la distal
            if si >= 1:
                A = 0.5 if si == 1 else 0.28
                if f == 'thumb': A = 0.6
                D += A * g(t / 0.14) * dors ** 2.5 * near
        # cabeza del metacarpiano (nudillo) en el dorso
        if f != 'thumb':
            jm = J[f]['joints'][0]
            top = jm - palm * rad[f] * 1.1e-3          # punto del dorso sobre la cabeza del metacarpiano
            dist = np.linalg.norm(Pw - top, axis=1) * 1e3
            D += amp_mcp[f] * g(dist / 6.5) * dors
            bot = jm + palm * rad[f] * 1.1e-3
            D += 0.7 * g(np.linalg.norm(Pw - bot, axis=1) * 1e3 / 7.5) * palmf
    # palma: tenar, hipotenar, hueco central
    c = H['mcpc']; w = H['wrist']
    th0 = J['thumb']['joints'][0]
    thenar_c = 0.55 * th0 + 0.45 * (w + 0.35 * (c - w)) 
    D += 2.0 * g(np.linalg.norm(Pw - thenar_c, axis=1) * 1e3 / 14.0) * palmf ** 1.2
    hyp_c = w + 0.45 * (c - w) - lat * 0.028
    D += 1.2 * g(np.linalg.norm(Pw - hyp_c, axis=1) * 1e3 / 13.0) * palmf ** 1.2
    hol_c = w + 0.62 * (c - w) + lat * 0.004
    D -= 1.0 * g(np.linalg.norm(Pw - hol_c, axis=1) * 1e3 / 11.0) * palmf ** 1.5
    # dorso: tendones extensores muneca -> nudillo (mas marcados a media mano) y canales entre metacarpianos
    wd = w + 0.12 * (c - w)
    for f in ('index', 'middle', 'ring', 'pinky'):
        a, b = wd, J[f]['joints'][0]
        L = np.linalg.norm(b - a); d = (b - a) / L
        t = (Pw - a) @ d / L
        perp = (Pw - a) - np.outer(t * L, d)
        # distancia lateral sobre el dorso (sin la componente hacia la palma)
        lateral = np.linalg.norm(perp - np.outer(perp @ palm, palm), axis=1) * 1e3
        prof = np.clip(np.sin(np.clip(t, 0, 1) * np.pi), 0, 1) ** 0.8
        D += 0.42 * g(lateral / 2.2) * prof * dors ** 2
        D -= 0.22 * g((lateral - 6.5) / 2.5) * prof * dors ** 2
    # caida en la muneca
    dw = np.min(np.linalg.norm(Pw[:, None, :] - H['ring'][None], axis=2), axis=1) * 1e3
    fade = np.clip((dw - 12.0) / 22.0, 0, 1); fade = fade * fade * (3 - 2 * fade)
    return k * D * fade

def rot_min(a, b, v):
    """gira v (N,3) con la rotacion minima que lleva a -> b (N,3 unitarios)"""
    ax = np.cross(a, b); s = np.linalg.norm(ax, axis=1, keepdims=True); c = (a * b).sum(1, keepdims=True)
    ax = ax / np.maximum(s, 1e-12)
    return v * c + np.cross(ax, v) * s + ax * (ax * v).sum(1, keepdims=True) * (1 - c)

def main():
    konp, srcp, dst = sys.argv[1:4]
    k = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
    H = frame(konp)
    F = Fmdl(srcp)
    # campo sobre la malla de piel (malla 0), soldada
    M0 = read_mesh(F, 0)
    pk0 = [vf for vf in M0['vfs'] if vf['usage'] == 0][0]
    P0 = decode(pk0, get_attr(M0, pk0))
    inv, Pw, Tw = welded(P0, M0['faces'])
    Nw = vnormals(Pw, Tw)
    nvf = [vf for vf in M0['vfs'] if vf['usage'] == 2][0]
    sgn = np.sign(np.mean((Nw[inv] * decode(nvf, get_attr(M0, nvf))[:, :3]).sum(1)))   # la malla de Konami gira al reves
    Nw *= sgn
    D = field(H, Pw, Nw, k)
    D = smooth_scalar(D, Tw, 2)
    Pn = Pw + Nw * (D[:, None] * 1e-3)
    Nn = vnormals(Pn, Tw) * sgn
    key = {tuple(r): i for i, r in enumerate(np.round(Pw / 1e-5).astype(np.int64))}
    new = {}
    for mi in range(F.b0[3][0]):
        M = read_mesh(F, mi)
        attrs = {(vf['usage'], vf['fmt'], vf['voff'], vf['s']): vf for vf in M['vfs']}
        pvf = [vf for vf in M['vfs'] if vf['usage'] == 0][0]
        P = decode(pvf, get_attr(M, pvf))
        ids = np.array([key.get(tuple(r), -1) for r in np.round(P / 1e-5).astype(np.int64)])
        miss = (ids < 0).sum()
        if miss:   # vertices de skin_dirt que no coinciden exacto: el mas cercano
            from scipy.spatial import cKDTree
            ids[ids < 0] = cKDTree(Pw).query(P[ids < 0])[1]
        Pnew = Pn[ids]
        streams = [dict(st, raw=st['raw'].copy()) for st in M['streams']]
        streams[pvf['s']]['raw'][:, pvf['voff']:pvf['voff'] + 12] = encode(pvf, Pnew)
        a, b = Nw[ids], Nn[ids]
        for vf in M['vfs']:
            if vf['usage'] in (2, 14):
                v = decode(vf, get_attr(M, vf)); v[:, :3] = rot_min(a, b, v[:, :3])
                v[:, :3] /= np.maximum(np.linalg.norm(v[:, :3], axis=1, keepdims=True), 1e-9)
                streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + 8] = encode(vf, v)
        new[mi] = (M['nvert'], M['faces'], streams)
        print('malla %d: %d v (sin par exacto %d); desplazamiento %.2f .. %.2f mm' % (mi, M['nvert'], miss, D[ids].min(), D[ids].max()))
    open(dst, 'wb').write(rebuild(F, new))
    np.save(dst + '.disp.npy', D)
    print('->', dst)

if __name__ == '__main__': main()
