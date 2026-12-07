#!/usr/bin/env python3
"""Pesos de Konami suavizados sobre la malla densa (06/12): la pasada 1 hereda los pesos de Konami interpolados (escalones de un
anillo de Konami a otro); aca se difunden unas pasadas sobre la malla soldada para que el doblez reparta la piel en todos los
anillos nuevos. Bordes (muneca) fijos; mismo reparto de huesos (solo huesos que el vertice o sus vecinos ya tenian).
uso: pesos_suaves.py <entrada> <salida> [pasadas=4] [fuerza=0.5]"""
import sys, types
import numpy as np
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild
from fmdl import Fmdl

def main():
    src, dst = sys.argv[1:3]
    it = int(sys.argv[3]) if len(sys.argv) > 3 else 4; lam = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
    F = Fmdl(src); new = {}
    ref = None
    for mi in range(F.b0[3][0]):
        M = read_mesh(F, mi)
        vp = [vf for vf in M['vfs'] if vf['usage'] == 0][0]; vw = [vf for vf in M['vfs'] if vf['usage'] == 1][0]; vi = [vf for vf in M['vfs'] if vf['usage'] == 7][0]
        P = decode(vp, get_attr(M, vp)); w8 = decode(vw, get_attr(M, vw)); ix = decode(vi, get_attr(M, vi)).astype(int)
        grp = np.array(F.groups[M['bgroup']]); nb = len(F.bones)
        q = np.round(P / 1e-5).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
        if mi == 0:
            nw = len(first); Tw = inv[M['faces']]
            Ww = np.zeros((nw, nb))
            for j in range(4): np.add.at(Ww, (inv, grp[ix[:, j]]), w8[:, j] / 255.0)
            cnt = np.bincount(inv, minlength=nw); Ww /= cnt[:, None]
            E = np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]); E = np.unique(np.sort(E, 1), axis=0)
            u, c = np.unique(np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), 1), axis=0, return_counts=True)
            fixed = np.zeros(nw, bool); fixed[np.unique(u[c == 1])] = True
            E2 = np.concatenate([E, E[:, ::-1]]); deg = np.bincount(E2[:, 0], minlength=nw)
            for _ in range(it):
                acc = np.zeros_like(Ww); np.add.at(acc, E2[:, 0], Ww[E2[:, 1]])
                Wn = (1 - lam) * Ww + lam * acc / deg[:, None]
                Ww = np.where(fixed[:, None], Ww, Wn)
            keyw = {tuple(k): i for i, k in enumerate(q[first])}
            ref = (keyw, Ww, P[first])
        keyw, Ww, Pw0 = ref
        ids = np.array([keyw.get(tuple(k), -1) for k in q])
        if (ids < 0).any():
            from scipy.spatial import cKDTree
            ids[ids < 0] = cKDTree(Pw0).query(P[ids < 0])[1]
            print('malla %d: %d vertices sin par exacto (el mas cercano)' % (mi, (ids < 0).sum()))
        Wv = Ww[ids]
        loc = {g: i for i, g in enumerate(grp)}
        top = np.argsort(-Wv, 1)[:, :4]; tw = np.take_along_axis(Wv, top, 1); tw /= tw.sum(1, keepdims=True)
        qq = np.floor(tw * 255).astype(int); qq[:, 0] += 255 - qq.sum(1)
        li = np.vectorize(lambda g: loc.get(g, 0))(top); li = np.where(qq > 0, li, 0)
        streams = [dict(st, raw=st['raw'].copy()) for st in M['streams']]
        streams[vw['s']]['raw'][:, vw['voff']:vw['voff'] + 4] = encode(vw, qq.astype(float))
        streams[vi['s']]['raw'][:, vi['voff']:vi['voff'] + 4] = encode(vi, li.astype(float))
        new[mi] = (M['nvert'], M['faces'], streams)
    open(dst, 'wb').write(rebuild(F, new)); print('->', dst)

if __name__ == '__main__': main()
