#!/usr/bin/env python3
"""Datos de la mano para pes_hands.hlsli (t126) en la mano nueva (06/12).
Filas por vertice 0-4 = las de la mano de TorsoBody llevadas por el punto mas cercano de su superficie (baricentricas;
dedo y vecino del vertice mas cercano de ese triangulo). Filas 6-10 = tablas por hueso (la paleta es la misma: copiadas).
La fila 5 (venas) la rehace hand_veins.py despues.
uso: datos_mano.py <tb hand_X.fmdl> <pes_hand_X.dds de TorsoBody> <mano nueva hand_X.fmdl> <salida.dds>"""
import sys, struct
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, '/home/user/repo/tools/fox')
from fmdl import Fmdl, meshes

def closest_on_tris(p, a, b, c):
    """punto mas cercano de p en el triangulo abc (vectorizado, Ericson); devuelve baricentricas (u, v, w) de a, b, c"""
    ab = b - a; ac = c - a; ap = p - a
    d1 = (ab * ap).sum(-1); d2 = (ac * ap).sum(-1)
    bp = p - b; d3 = (ab * bp).sum(-1); d4 = (ac * bp).sum(-1)
    cp = p - c; d5 = (ab * cp).sum(-1); d6 = (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-30, 1e-30, va + vb + vc)
    v = vb / den; w = vc / den; u = 1 - v - w
    bary = np.stack([u, v, w], -1)
    # regiones fuera del triangulo
    def setr(mask, uu, vv, ww):
        bary[mask] = np.stack([uu[mask], vv[mask], ww[mask]], -1)
    one = np.ones_like(d1); zero = np.zeros_like(d1)
    m = (d1 <= 0) & (d2 <= 0); setr(m, one, zero, zero)
    m2 = (d3 >= 0) & (d4 <= d3) & ~m; setr(m2, zero, one, zero); m |= m2
    m2 = (d6 >= 0) & (d5 <= d6) & ~m; setr(m2, zero, zero, one); m |= m2
    t = d1 / np.where(np.abs(d1 - d3) < 1e-30, 1e-30, d1 - d3)
    m2 = (vc <= 0) & (d1 >= 0) & (d3 <= 0) & ~m; setr(m2, 1 - t, t, zero); m |= m2
    t = d2 / np.where(np.abs(d2 - d6) < 1e-30, 1e-30, d2 - d6)
    m2 = (vb <= 0) & (d2 >= 0) & (d6 <= 0) & ~m; setr(m2, 1 - t, zero, t); m |= m2
    t = (d4 - d3) / np.where(np.abs((d4 - d3) + (d5 - d6)) < 1e-30, 1e-30, (d4 - d3) + (d5 - d6))
    m2 = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0) & ~m; setr(m2, zero, 1 - t, t); m |= m2
    q = bary[..., :1] * a + bary[..., 1:2] * b + bary[..., 2:] * c
    return bary, np.linalg.norm(q - p, axis=-1)

def transfer(Ps, Ts, Q, K=24):
    cen = Ps[Ts].mean(1)
    _, cand = cKDTree(cen).query(Q, k=K)
    A, B, C = Ps[Ts[cand, 0]], Ps[Ts[cand, 1]], Ps[Ts[cand, 2]]
    bary, d = closest_on_tris(Q[:, None, :], A, B, C)
    j = d.argmin(1); r = np.arange(len(Q))
    return cand[r, j], bary[r, j], d[r, j]

def main(tb_fmdl, tb_dds, new_fmdl, out):
    ft = meshes(Fmdl(tb_fmdl))[0]; fn = meshes(Fmdl(new_fmdl))[0]
    raw = open(tb_dds, 'rb').read(); base = 148
    nt = ft['nvert']; H0 = np.frombuffer(raw, np.float32, count=nt * 11 * 4, offset=base).reshape(11, nt, 4)
    Ps = ft['pos'].astype(float); Ts = np.asarray(ft['faces']).reshape(-1, 3)
    Q = fn['pos'].astype(float); nv = fn['nvert']
    tri, bary, dist = transfer(Ps, Ts, Q)
    vid = Ts[tri]                                   # (nv, 3)
    H = np.zeros((11, nv, 4), np.float32)
    H[0, :, 0] = 1.0
    H[0, :, 1] = (bary * H0[0, vid, 1]).sum(1)
    near = vid[np.arange(nv), bary.argmax(1)]
    H[0, :, 2:] = H0[0, near, 2:]
    for r in (1, 2, 3, 4):
        H[r] = (bary[..., None] * H0[r][vid]).sum(1)
    for r in (6, 7, 8, 9, 10):
        H[r, :32] = H0[r, :32]
    hdr = bytearray(raw[:base])
    struct.pack_into('<I', hdr, 16, nv); struct.pack_into('<I', hdr, 20, nv * 16)
    open(out, 'wb').write(bytes(hdr) + H.tobytes())
    mm = dist * 1000
    print('%s: %d vertices; distancia a la mano de TorsoBody mm: mediana %.2f, p95 %.2f, max %.2f' % (out, nv, np.median(mm), np.percentile(mm, 95), mm.max()))
    print('  dedo por vertice: %s; correctiva puno max %.2f mm, contacto max %.2f mm' % (np.bincount(H[0, :, 2].astype(int)), 1000 * np.linalg.norm(H[1, :, :3], axis=1).max(), 1000 * np.linalg.norm(H[3, :, :3], axis=1).max()))

if __name__ == '__main__':
    main(*sys.argv[1:5])
