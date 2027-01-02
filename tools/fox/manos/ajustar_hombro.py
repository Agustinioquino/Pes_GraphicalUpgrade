#!/usr/bin/env python3
"""Brazo nuevo (pasada 1, de Konami) llevado a la boca de la manga del modelo unico (06/12).
El torso de cuerpo_a / cuerpo_u se armo sobre el brazo de TorsoBody: su anillo del hombro (26 + 26 vertices, mas 2 repetidos por
el corte de UV) esta hasta 14 mm del de Konami. Aca:
  - cada vertice ORIGINAL del anillo (de Konami) va a la posicion de su pareja del brazo de TorsoBody (pareja por UV: es el mismo
    vertice del atlas) y toma sus PESOS (la boca de la manga tiene que tener los mismos pesos que el torso);
  - los vertices nuevos del anillo (puntos medios) quedan en el medio de sus dos vecinos (siguen sobre la arista del torso: sin grieta);
  - el resto del brazo acompana con un desplazamiento suave (bilaplaciano, cero a mas de R cm de la boca); normales giradas con la
    superficie; la malla de suciedad (malla 1) se mueve igual (vertice de la piel en el mismo lugar).
uso: ajustar_hombro.py <arm pasada 1> <arm Konami> <arm TorsoBody> <salida> [R cm = 9]"""
import sys, types
import numpy as np
sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild, SIZE
from fmdl import Fmdl, meshes
from torso_mesh import rotate_min
from scipy.spatial import cKDTree
import scipy.sparse as sp, scipy.sparse.linalg as spl

def welded(P, T, tol=2e-5):
    q = np.round(P / tol).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    return inv, P[first], inv[T]
def vnorm(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); N = np.zeros_like(P)
    for k in range(3): np.add.at(N, T[:, k], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-20)
def ring(P, T):
    inv, Pw, Tw = welded(P, T)
    e = np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True)
    be = u[c == 1]; bw = np.unique(be)
    return inv, Pw, Tw, be, np.nonzero(np.isin(inv, bw) & (P[:, 1] > 1.28))[0]

def main(src, kon, tb, dst, R=9.0):
    F = Fmdl(src); M = read_mesh(F, 0)
    att = {vf['usage']: vf for vf in M['vfs']}
    P = decode(att[0], get_attr(M, att[0])).astype(float); T = np.asarray(M['faces']).reshape(-1, 3)
    UV = decode(att[8], get_attr(M, att[8])).astype(float)[:, :2]
    Wt = decode(att[1], get_attr(M, att[1])); Ix = decode(att[7], get_attr(M, att[7])).astype(int)
    Nf = decode(att[2], get_attr(M, att[2])).astype(float); Tf = decode(att[14], get_attr(M, att[14])).astype(float)
    inv, Pw, Tw, be, an = ring(P, T)
    mk = meshes(Fmdl(kon))[0]; mt = meshes(Fmdl(tb))[0]
    _, _, _, _, ank = ring(mk['pos'].astype(float), np.asarray(mk['faces']).reshape(-1, 3))
    _, _, _, _, ant = ring(mt['pos'].astype(float), np.asarray(mt['faces']).reshape(-1, 3))
    dk, _ = cKDTree(mk['pos'][ank].astype(float)).query(P[an]); orig = an[dk < 2e-5]; mid = an[dk >= 2e-5]
    # pareja por UV (mismo lugar del atlas) entre los vertices del anillo de TorsoBody
    du, j = cKDTree(mt['uv'][ant, :2].astype(float)).query(UV[orig]); pt = ant[j]
    print('anillo: %d originales (pareja por UV: distancia max %.2f px a 2048, repetidas %d), %d puntos medios' % (len(orig), du.max() * 2048, len(pt) - len(np.unique(pt)), len(mid)))
    assert du.max() * 2048 < 2.0
    Dw = np.zeros_like(Pw); fixed = np.zeros(len(Pw), bool)
    Dw[inv[orig]] = mt['pos'][pt].astype(float) - P[orig]; fixed[inv[orig]] = True
    print('  movimiento de la boca: medio %.1f mm, max %.1f mm' % (np.linalg.norm(Dw[inv[orig]], axis=1).mean() * 1e3, np.linalg.norm(Dw[inv[orig]], axis=1).max() * 1e3))
    # puntos medios: sus dos vecinos de borde
    nb = {}
    for a, b in be:
        nb.setdefault(a, []).append(b); nb.setdefault(b, []).append(a)
    for m in np.unique(inv[mid]):
        n2 = nb[m]; assert len(n2) == 2 and fixed[n2].all(), n2
        Dw[m] = 0.5 * (Dw[n2[0]] + Dw[n2[1]]); fixed[m] = True
    # resto: bilaplaciano con la boca fija y cero lejos
    dR = cKDTree(Pw[fixed]).query(Pw)[0]; far = dR > R * 1e-2
    ar = np.unique(np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), 1), axis=0); n = len(Pw)
    lar = 1.0 / np.maximum(np.linalg.norm(Pw[ar[:, 0]] - Pw[ar[:, 1]], axis=1), 1e-4)
    Aj = sp.coo_matrix((np.r_[lar, lar], (np.r_[ar[:, 0], ar[:, 1]], np.r_[ar[:, 1], ar[:, 0]])), shape=(n, n)).tocsr()
    L = sp.identity(n) - sp.diags(1.0 / np.maximum(np.asarray(Aj.sum(1)).ravel(), 1e-9)) @ Aj; L2 = (L @ L).tocsr()
    B = np.nonzero(~fixed & ~far)[0]; O = np.nonzero(fixed | far)[0]
    Dw[B] = spl.splu(L2[B][:, B].tocsc()).solve(-(L2[B][:, O] @ Dw[O]))
    # la muneca no se toca
    print('  franja: %d vertices movidos, medio %.1f mm' % (len(B), np.linalg.norm(Dw[B], axis=1).mean() * 1e3))
    n0 = vnorm(Pw, Tw); n1 = vnorm(Pw + Dw, Tw)
    if (n0 * Nf[np.unique(inv, return_index=True)[1]][:, :3]).sum(1).mean() < 0: n0, n1 = -n0, -n1
    newP = P + Dw[inv]
    newN = rotate_min(n0[inv], n1[inv], Nf[:, :3]); newN /= np.linalg.norm(newN, axis=1, keepdims=True)
    newT = rotate_min(n0[inv], n1[inv], Tf[:, :3]); newT -= newN * (newT * newN).sum(1, keepdims=True); newT /= np.linalg.norm(newT, axis=1, keepdims=True)
    # pesos de la boca: los del brazo de TorsoBody (misma paleta, mismo orden de huesos)
    ga = [F.bones[b]['name'] for b in F.groups[M['bgroup']]]; Ft = Fmdl(tb); gt = [Ft.bones[b]['name'] for b in Ft.groups[mt['group']]]
    assert ga == gt
    loc = {g: k for k, g in enumerate(gt)}; nmt = [Ft.bones[b]['name'] for b in range(len(Ft.bones))]
    Wn = Wt.copy(); In = Ix.copy()
    for v, p in zip(orig, pt):
        In[v] = [loc[nmt[b]] for b in mt['idx'][p]]; Wn[v] = np.round(mt['w'][p] * 255) if mt['w'].max() <= 1.0 else mt['w'][p]
    for v in mid:
        a_, b_ = nb[inv[v]]; va = orig[np.nonzero(inv[orig] == a_)[0][0]]; vb = orig[np.nonzero(inv[orig] == b_)[0][0]]
        acc = {}
        for vv in (va, vb):
            for k in range(4): acc[In[vv][k]] = acc.get(In[vv][k], 0) + Wn[vv][k] / 2.0
        top = sorted(acc.items(), key=lambda x: -x[1])[:4]; s = sum(x[1] for x in top)
        w = np.array([x[1] / s * 255 for x in top] + [0] * (4 - len(top))); wi = np.floor(w).astype(int); wi[0] += 255 - wi.sum()
        In[v] = [x[0] for x in top] + [0] * (4 - len(top)); Wn[v] = wi
    out = {0: newP, 2: np.concatenate([newN, Nf[:, 3:]], 1) if Nf.shape[1] == 4 else newN, 14: np.concatenate([newT, Tf[:, 3:]], 1) if Tf.shape[1] == 4 else newT, 1: Wn, 7: In}
    new = {}
    streams = [dict(st, raw=st['raw'].copy()) for st in M['streams']]
    for u_, arr in out.items():
        vf = att[u_]; streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + SIZE[vf['fmt']]] = encode(vf, arr)
    new[0] = (M['nvert'], T, streams)
    # malla 1 (suciedad): mismo desplazamiento que el vertice de la piel en ese lugar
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
        print('  suciedad: %d vertices, distancia a la piel max %.3f mm' % (len(P1), d1.max() * 1e3))
    open(dst, 'wb').write(rebuild(F, new))
    chk = meshes(Fmdl(dst))[0]
    print('->', dst, 'anillo contra TorsoBody: max %.4f mm' % (np.abs(chk['pos'][orig] - mt['pos'][pt]).max() * 1e3))

if __name__ == '__main__':
    a = sys.argv; main(a[1], a[2], a[3], a[4], float(a[5]) if len(a) > 5 else 9.0)
