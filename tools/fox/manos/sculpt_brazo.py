#!/usr/bin/env python3
"""Esculpido del brazo nuevo (06/12, Agustin: "que el biceps se marque mas"). Referencias: Proko "How to draw biceps", Goldfinger
"Human Anatomy for Artists" (biceps = ovalo largo en el frente del brazo, mas lleno abajo, termina en tendon en el pliegue del codo;
braquial asomando a los costados abajo; surcos bicipitales medial y lateral; triceps en herradura atras: cabeza larga (medial) y
lateral, placa del tendon abajo; insercion del deltoides al costado a media altura).
Desplazamiento a lo largo de la normal, en coordenadas del humero: s 0 (boca de la manga) .. 1 (codo), angulo alrededor del eje
desde el frente (0) hacia afuera (+90), atras (180), adentro (-90). Cae a 0 cerca de la boca (union con el torso intacta) y del codo.
uso: sculpt_brazo.py entrada.fmdl salida.fmdl [escala del biceps = 1]"""
import sys, types
import numpy as np
sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso'); sys.path.insert(0, '/home/user/w/scripts')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild, SIZE
from fmdl import Fmdl, meshes
from torso_mesh import rotate_min
from handframe import bone_w
from pose_mano import rodrigues
from scipy.spatial import cKDTree
from ajustar_hombro import welded, vnorm, ring

def g(x): return np.exp(-0.5 * x * x)
def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def frame_side(P, W, nm, sd, sh_ring):
    sel = (P[:, 0] > 0) if sd == 'l' else (P[:, 0] < 0)
    U = W[:, nm['sk_upperarm_' + sd]] + W[:, nm['dsk_upperarm_skin_' + sd]] + W[:, nm['dsk_upperarm_skin_t_' + sd]]
    Fo = W[:, nm['dsk_forearm_t_' + sd]] + W[:, nm['dsk_forearm_' + sd]] + W[:, nm['sk_forearm_' + sd]]
    s = np.clip(np.minimum(U, Fo) - 0.1, 0, None) * sel; E = (P * s[:, None]).sum(0) / s.sum()
    S = sh_ring[(sh_ring[:, 0] > 0) == (sd == 'l')].mean(0)
    a = E - S; Lh = np.linalg.norm(a); a /= Lh
    ax = np.cross(a, np.array([0, 0, 1.0])); ax /= np.linalg.norm(ax)
    f90 = rodrigues(ax, np.radians(90)) @ a          # hacia donde va el antebrazo al doblar: el frente del brazo
    ant = f90 - (f90 @ a) * a; ant /= np.linalg.norm(ant)
    lat0 = np.array([1.0 if sd == 'l' else -1.0, 0, 0]); lat = lat0 - (lat0 @ a) * a - (lat0 @ ant) * ant; lat /= np.linalg.norm(lat)
    return sel, S, E, a, Lh, ant, lat

def field(P, S, a, Lh, ant, lat, k=1.0):
    d = P - S; s = (d @ a) / Lh; r = d - np.outer(d @ a, a)
    th = np.degrees(np.arctan2(r @ lat, r @ ant))          # 0 frente, +90 afuera, 180 atras, -90 adentro
    def ang(c, w): return g(((th - c + 180) % 360 - 180) / w)
    h = np.zeros(len(P))
    # biceps: ovalo largo, mas lleno abajo (pico en s 0.62), angosto arriba, tendon al pliegue del codo
    sb = np.where(s < 0.62, (s - 0.62) / 0.24, (s - 0.62) / 0.17)
    h += 5.2 * k * g(sb) * ang(-6, 30)
    h += -0.9 * g((s - 0.97) / 0.05) * ang(-5, 18)          # pliegue del codo donde entra el tendon
    # surcos bicipitales
    h += -1.3 * k ** 0.7 * g((s - 0.62) / 0.22) * (ang(-72, 9) + ang(70, 9))
    # braquial asomando abajo a los costados
    h += 1.6 * g((s - 0.78) / 0.12) * ang(88, 18) + 0.9 * g((s - 0.78) / 0.10) * ang(-92, 14)
    # triceps: cabeza larga (adentro-atras), lateral (afuera-atras), placa del tendon abajo atras
    h += k ** 0.5 * (2.6 * g((s - 0.45) / 0.2) * ang(-150, 26) + 2.4 * g((s - 0.42) / 0.17) * ang(135, 22))
    h += -0.9 * g((s - 0.8) / 0.08) * ang(180, 30)
    # insercion del deltoides (V al costado, a media altura)
    h += -0.8 * g((s - 0.4) / 0.05) * ang(85, 12)
    fade = ss((s - 0.10) / 0.12) * (1 - ss((s - 1.0) / 0.06))
    return 1e-3 * h * fade, s, th

def main(src, dst, k=1.0):
    F = Fmdl(src); M = read_mesh(F, 0); att = {vf['usage']: vf for vf in M['vfs']}
    P = decode(att[0], get_attr(M, att[0])).astype(float); T = np.asarray(M['faces']).reshape(-1, 3)
    Nf = decode(att[2], get_attr(M, att[2])).astype(float); Tf = decode(att[14], get_attr(M, att[14])).astype(float)
    m = meshes(F)[0]; W = bone_w(F, m); nm = {b['name']: i for i, b in enumerate(F.bones)}
    inv, Pw, Tw, be, an = ring(P, T)
    n0 = vnorm(Pw, Tw); first = np.unique(inv, return_index=True)[1]
    if (n0 * Nf[first, :3]).sum(1).mean() < 0: n0 = -n0
    Dw = np.zeros_like(Pw)
    for sd in 'lr':
        sel, S, E, a, Lh, ant, lat = frame_side(P, W, nm, sd, P[an])
        h, s, th = field(Pw, S, a, Lh, ant, lat, k)
        selw = np.zeros(len(Pw), bool); selw[inv[sel]] = True
        Dw[selw] = (n0 * h[:, None])[selw]
        print('lado %s: humero %.1f cm, frente %s, afuera %s; relieve max %.1f mm, min %.1f mm' % (sd, Lh * 100, np.round(ant, 2), np.round(lat, 2), h[selw].max() * 1e3, h[selw].min() * 1e3))
    # suavizado corto del desplazamiento (2 pasadas) y bordes fijos
    E_ = np.unique(np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), 1), axis=0)
    bset = np.zeros(len(Pw), bool); bset[np.unique(be)] = True
    for _ in range(2):
        acc = np.zeros_like(Dw); cnt = np.zeros(len(Pw))
        np.add.at(acc, E_[:, 0], Dw[E_[:, 1]]); np.add.at(acc, E_[:, 1], Dw[E_[:, 0]]); np.add.at(cnt, E_[:, 0], 1); np.add.at(cnt, E_[:, 1], 1)
        Dn = 0.5 * Dw + 0.5 * acc / np.maximum(cnt, 1)[:, None]; Dn[bset] = 0; Dw = Dn
    n1 = vnorm(Pw + Dw, Tw)
    if (n1 * n0).sum(1).mean() < 0: n1 = -n1
    newN = rotate_min(n0[inv], n1[inv], Nf[:, :3]); newN /= np.linalg.norm(newN, axis=1, keepdims=True)
    newT = rotate_min(n0[inv], n1[inv], Tf[:, :3]); newT -= newN * (newT * newN).sum(1, keepdims=True); newT /= np.linalg.norm(newT, axis=1, keepdims=True)
    streams = [dict(st, raw=st['raw'].copy()) for st in M['streams']]
    for u_, arr in {0: P + Dw[inv], 2: np.concatenate([newN, Nf[:, 3:]], 1), 14: np.concatenate([newT, Tf[:, 3:]], 1)}.items():
        vf = att[u_]; streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + SIZE[vf['fmt']]] = encode(vf, arr)
    new = {0: (M['nvert'], T, streams)}
    if F.b0[3][0] > 1:
        M1 = read_mesh(F, 1); a1 = {vf['usage']: vf for vf in M1['vfs']}
        P1 = decode(a1[0], get_attr(M1, a1[0])).astype(float); d1, j1 = cKDTree(P).query(P1)
        N1 = decode(a1[2], get_attr(M1, a1[2])).astype(float); T1 = decode(a1[14], get_attr(M1, a1[14])).astype(float)
        nn = rotate_min(n0[inv[j1]], n1[inv[j1]], N1[:, :3]); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        tt = rotate_min(n0[inv[j1]], n1[inv[j1]], T1[:, :3]); tt -= nn * (tt * nn).sum(1, keepdims=True); tt /= np.linalg.norm(tt, axis=1, keepdims=True)
        st1 = [dict(st, raw=st['raw'].copy()) for st in M1['streams']]
        for u_, arr in {0: P1 + Dw[inv[j1]], 2: np.concatenate([nn, N1[:, 3:]], 1), 14: np.concatenate([tt, T1[:, 3:]], 1)}.items():
            vf = a1[u_]; st1[vf['s']]['raw'][:, vf['voff']:vf['voff'] + SIZE[vf['fmt']]] = encode(vf, arr)
        new[1] = (M1['nvert'], np.asarray(M1['faces']).reshape(-1, 3), st1)
    open(dst, 'wb').write(rebuild(F, new)); print('->', dst, 'borde movido max %.4f mm' % (np.linalg.norm(Dw[bset], axis=1).max() * 1e3))

if __name__ == '__main__':
    a = sys.argv; main(a[1], a[2], float(a[3]) if len(a) > 3 else 1.0)
