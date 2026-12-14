#!/usr/bin/env python3
"""Datos del shader para el brazo nuevo del modelo unico (06/12):
  pes_var_arm_u.dds (t127, 10 filas: 0 reposo = posicion EXACTA del brazo nuevo; 1..3 robusto, 4..6 atletico, 7..9 base) y
  pes_limb_arm_u.dds (t126, 2 filas: 0 cabecera con la cantidad de vertices nueva; 1 por vertice biceps / antebrazo / deltoides / venas).
Se llevan desde los de TorsoBody (pes_var_arm / pes_limb_arm, malla del brazo de TorsoBody) por el punto mas cercano de su superficie
(baricentricas): desplazamientos interpolados; normales y tangentes = el giro que la variante le daba a la normal de TorsoBody aplicado a
la del brazo nuevo. En la boca de la manga y en la muneca el desplazamiento y el giro bajan a 0 (el torso del modelo unico y las manos
no tienen esos datos: asi no se abre ninguna costura).
uso: datos_brazo.py <tb arm.fmdl> <pes_var_arm.dds> <pes_limb_arm.dds> <cuerpo_u nuevo.fmdl> <carpeta de salida>"""
import sys, os, struct
import numpy as np
sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, '/home/user/w/hd/scripts'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso')
from fmdl import Fmdl, meshes
from datos_mano import transfer
from torso_mesh import rotate_min
from scipy.spatial import cKDTree

def rd(p, rows, nv):
    b = open(p, 'rb').read(); h, w = struct.unpack_from('<II', b, 12); assert (h, w) == (rows, nv), (p, h, w)
    return b[:148], np.frombuffer(b, np.float32, count=h * w * 4, offset=148).reshape(h, w, 4).copy()
def wr(p, hdr, D):
    h = bytearray(hdr); struct.pack_into('<I', h, 12, D.shape[0]); struct.pack_into('<I', h, 16, D.shape[1]); struct.pack_into('<I', h, 20, D.shape[1] * 16)
    open(p, 'wb').write(bytes(h) + D.astype(np.float32).tobytes())
def unit(a): return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
def rings(P, T):
    q = np.round(P / 2e-5).astype(np.int64); _, inv = np.unique(q, axis=0, return_inverse=True); inv = inv.ravel(); F = inv[T]
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True)
    bd = np.isin(inv, np.unique(u[c == 1])); return bd & (P[:, 1] > 1.28), bd & (P[:, 1] <= 1.28)
def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def main(tb, var, limb, cu, out, fade_hombro=0.035, fade_muneca=0.02):
    t = meshes(Fmdl(tb))[0]; ns = t['nvert']; Ts = np.asarray(t['faces']).reshape(-1, 3)
    hv, V = rd(var, 10, ns); hl, L = rd(limb, 2, ns)
    Ps = V[0, :, :3].astype(float)                               # donde se calcularon los datos
    Ns = unit(t['nrm'][:, :3].astype(float))
    a = meshes(Fmdl(cu))[4]; nv = a['nvert']; Pa = a['pos'].astype(float); Na = unit(a['nrm'][:, :3].astype(float)); Ta = a['tan'].astype(float)
    tri, bary, dist = transfer(Ps, Ts, Pa)
    vid = Ts[tri]
    def ip(X): return (bary[..., None] * X[vid]).sum(1)
    sh, wr_ = rings(Pa, np.asarray(a['faces']).reshape(-1, 3))
    dh = cKDTree(Pa[sh]).query(Pa)[0]; dw = cKDTree(Pa[wr_]).query(Pa)[0]
    f = ss(dh / fade_hombro) * ss(dw / fade_muneca)
    O = np.zeros((10, nv, 4), np.float32)
    O[0, :, :3] = Pa; O[0, :, 3] = V[0, 0, 3]   # w de la fila de reposo como TorsoBody (1; los vivos del 06/12 la tienen)
    ns_i = unit(ip(Ns))
    for r in (1, 4, 7):
        O[r, :, :3] = ip(V[r, :, :3]) * f[:, None]
        nr = unit(ip(V[r + 1, :, :3]))
        n1 = unit(rotate_min(ns_i, nr, Na)); n1 = unit(Na * (1 - f[:, None]) + n1 * f[:, None])
        t1 = rotate_min(Na, n1, Ta[:, :3]); t1 = unit(t1 - n1 * (t1 * n1).sum(1, keepdims=True))
        O[r + 1, :, :3] = n1; O[r + 2, :, :3] = t1
        for k in (r, r + 1, r + 2): O[k, :, 3] = V[k, vid[np.arange(nv), bary.argmax(1)], 3]
    Lo = np.zeros((2, nv, 4), np.float32)
    Lo[0, :16] = L[0, :16]; Lo[0, 0, 2] = nv
    Lo[1] = ip(L[1])
    os.makedirs(out, exist_ok=True)
    wr(os.path.join(out, 'pes_var_arm_u.dds'), hv, O); wr(os.path.join(out, 'pes_limb_arm_u.dds'), hl, Lo)
    mm = dist * 1e3
    print('brazo nuevo %d vertices; distancia a la superficie de los datos de TorsoBody: mediana %.2f mm, p95 %.2f, max %.2f' % (nv, np.median(mm), np.percentile(mm, 95), mm.max()))
    for r, nm in ((1, 'robusto'), (4, 'atletico'), (7, 'base')):
        d = np.linalg.norm(O[r, :, :3], axis=1) * 1e3
        print('  %s: desplazamiento max %.2f mm (TorsoBody %.2f); en la boca %.3f, en la muneca %.3f' % (nm, d.max(), np.linalg.norm(V[r, :, :3], axis=1).max() * 1e3, d[sh].max(), d[wr_].max()))
    print('  w de las filas (TorsoBody):', [np.unique(V[k, :, 3])[:4].tolist() for k in range(10)])
    print('  musculos fila 1 max por canal', Lo[1].max(0).round(3), '; cabecera', Lo[0, 0])

if __name__ == '__main__':
    main(*sys.argv[1:6])
