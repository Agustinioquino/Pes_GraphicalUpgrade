#!/usr/bin/env python3
"""Pasa "un poco" las formas del escaneo real (Artec 3D Hand.ply, CC BY 3.0 "by Artec 3D") a nuestra mano.
bake_scan.py dejo por vertice D = mm a lo largo de la normal para tener la forma del escaneo (con nuestra mano en su pose).
Aca: D suavizado (solo forma, el relieve fino ya esta en el normal), por la confianza del ajuste, fuerza k (0.5), tope suave
+-TOPE mm, y caida a 0 hacia la muneca (el anillo de la union con el brazo no se mueve). Igual en arm_mat y skin_dirt.
uso: formas_escaneo.py <hand entrada> <bake.npz> <salida> [k=0.5] [tope=1.8]"""
import sys, types
import numpy as np
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild
from fmdl import Fmdl
from handframe import frame
from sculpt_mano import welded, vnormals, smooth_scalar, rot_min
from scipy.spatial import cKDTree

def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def main():
    srcp, bakep, dst = sys.argv[1:4]
    k = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
    tope = float(sys.argv[5]) if len(sys.argv) > 5 else 1.8
    H = frame(srcp); F = Fmdl(srcp); B = np.load(bakep)
    M0 = read_mesh(F, 0)
    pk0 = [vf for vf in M0['vfs'] if vf['usage'] == 0][0]
    P0 = decode(pk0, get_attr(M0, pk0))
    assert len(P0) == len(B['D']) and np.abs(P0 - H['P']).max() < 1e-6
    inv, Pw, Tw = welded(P0, M0['faces'])
    Nw = vnormals(Pw, Tw)
    nvf = [vf for vf in M0['vfs'] if vf['usage'] == 2][0]
    sgn = np.sign(np.mean((Nw[inv] * decode(nvf, get_attr(M0, nvf))[:, :3]).sum(1)))
    Nw *= sgn
    nW = len(Pw)
    def weld(v):
        acc = np.zeros(nW); cnt = np.zeros(nW); np.add.at(acc, inv, v); np.add.at(cnt, inv, 1); return acc / cnt
    D = weld(B['D'].astype(float)); C = weld(B['conf'].astype(float))
    C = ss((C - 0.55) / 0.35)
    # promedio pesado por confianza, 8 pasadas: forma (nudillos, tendones, almohadillas), no relieve
    num = smooth_scalar(D * C, Tw, 8); den = smooth_scalar(C, Tw, 8)
    Ds = np.where(den > 0.05, num / np.maximum(den, 1e-6), 0.0) * ss(den / 0.6)
    # caida hacia la muneca: 0 hasta 10 mm del anillo, completo a 35 mm (distancia al anillo, no solo a lo largo del eje)
    dr = cKDTree(H['ring']).query(Pw)[0] * 1000.0
    fall = ss((dr - 10.0) / 25.0)
    Df = tope * np.tanh(k * Ds / tope) * fall
    Df = smooth_scalar(Df, Tw, 1) * (dr > 0.5)
    Pn = Pw + Nw * (Df[:, None] * 1e-3)
    Nn = vnormals(Pn, Tw) * sgn
    key = {tuple(r): i for i, r in enumerate(np.round(Pw / 1e-5).astype(np.int64))}
    new = {}
    for mi in range(F.b0[3][0]):
        M = read_mesh(F, mi)
        pvf = [vf for vf in M['vfs'] if vf['usage'] == 0][0]
        P = decode(pvf, get_attr(M, pvf))
        ids = np.array([key.get(tuple(r), -1) for r in np.round(P / 1e-5).astype(np.int64)])
        miss = (ids < 0).sum()
        if miss: ids[ids < 0] = cKDTree(Pw).query(P[ids < 0])[1]
        streams = [dict(st, raw=st['raw'].copy()) for st in M['streams']]
        streams[pvf['s']]['raw'][:, pvf['voff']:pvf['voff'] + 12] = encode(pvf, Pn[ids])
        a, b = Nw[ids], Nn[ids]
        for vf in M['vfs']:
            if vf['usage'] in (2, 14):
                v = decode(vf, get_attr(M, vf)); v[:, :3] = rot_min(a, b, v[:, :3])
                v[:, :3] /= np.maximum(np.linalg.norm(v[:, :3], axis=1, keepdims=True), 1e-9)
                streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + 8] = encode(vf, v)
        new[mi] = (M['nvert'], M['faces'], streams)
        print('malla %d: %d v (sin par exacto %d); movido %.2f .. %.2f mm, |medio| %.2f mm' % (mi, M['nvert'], miss, Df[ids].min(), Df[ids].max(), np.abs(Df[ids]).mean()))
    open(dst, 'wb').write(rebuild(F, new))
    np.save(dst + '.formas.npy', Df[inv])
    ringmove = np.abs(Df[dr < 0.5]).max() if (dr < 0.5).any() else -1
    print('anillo de la muneca: %d v, movimiento maximo %.4f mm' % ((dr < 0.5).sum(), ringmove))
    print('->', dst)

if __name__ == '__main__': main()
