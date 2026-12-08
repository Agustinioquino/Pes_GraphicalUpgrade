#!/usr/bin/env python3
"""Pasada 1 (06/12): mano y brazo de Konami con mas poligonos respetando la malla original.
- Cada triangulo -> 4 (todas las aristas partidas: los lazos de Konami quedan, cada uno con un lazo nuevo al medio).
- Vertices de Konami fijos (misma forma, pesos y UV); vertice nuevo = punto medio curvo de PN (normales soldadas),
  asi la mano se redondea sin afinarse.
- Bordes (muneca, hombro): punto medio recto -> no se abre ninguna grieta con la otra pieza (aunque no este subdividida).
- Se hace en las dos mallas (arm_mat y skin_dirt) con la misma regla: la suciedad sigue pegada a la piel.
- UV / normal / tangente interpolados; pesos = union de los dos extremos (4 mayores).
uso: subdiv_mano.py entrada.fmdl salida.fmdl [alfa=1.0]"""
import sys, os, types, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox')
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild, SIZE
from fmdl import Fmdl

def weld_normals(P, T):
    q = np.round(P / 1e-5).astype(np.int64)
    _, weld, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1); Pw = P[weld]; Tw = inv[T]
    fn = np.cross(Pw[Tw[:, 1]] - Pw[Tw[:, 0]], Pw[Tw[:, 2]] - Pw[Tw[:, 0]])
    N = np.zeros_like(Pw)
    for j in range(3): np.add.at(N, Tw[:, j], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    return inv, Pw, N, Tw

def subdivide(M, alfa=1.0):
    V = M['nvert']; T = M['faces']
    attrs = {}
    for vf in M['vfs']:
        attrs[(vf['usage'], vf['fmt'], vf['voff'], vf['s'])] = (vf, decode(vf, get_attr(M, vf)))
    pk = [k for k in attrs if k[0] == 0][0]
    P = attrs[pk][1]
    inv, Pw, Nw, Tw = weld_normals(P, T)
    W = len(Pw)
    # aristas de la malla partida
    e_split = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    ue, einv = np.unique(e_split, axis=0, return_inverse=True)
    einv = einv.reshape(3, -1).T
    # borde: arista soldada con una sola cara
    ew_all = np.sort(np.concatenate([Tw[:, [0, 1]], Tw[:, [1, 2]], Tw[:, [2, 0]]]), axis=1)
    uw, cnt = np.unique(ew_all, axis=0, return_counts=True)
    bkey = set(map(tuple, uw[cnt == 1]))
    ewu = np.sort(inv[ue], axis=1)
    border = np.array([tuple(e) in bkey for e in ewu])
    p0, p1 = Pw[ewu[:, 0]], Pw[ewu[:, 1]]
    n0, n1 = Nw[ewu[:, 0]], Nw[ewu[:, 1]]
    w01 = ((p1 - p0) * n0).sum(1, keepdims=True); w10 = ((p0 - p1) * n1).sum(1, keepdims=True)
    mid = 0.5 * (p0 + p1)
    pn = mid - alfa * (w01 * n0 + w10 * n1) / 8.0
    Ep = np.where(border[:, None], mid, pn)
    out = {pk: np.concatenate([P, Ep])}
    for k, (vf, a) in attrs.items():
        if k == pk or vf['usage'] in (1, 7): continue
        m = 0.5 * (a[ue[:, 0]] + a[ue[:, 1]])
        if vf['usage'] in (2, 14):
            l = np.linalg.norm(m[:, :3], axis=1, keepdims=True); l[l < 1e-6] = 1
            m[:, :3] /= l; m[:, 3] = a[ue[:, 0], 3]
        out[k] = np.concatenate([a, m])
    kw = [k for k in attrs if k[0] == 1]; ki = [k for k in attrs if k[0] == 7]
    E = len(ue)
    if kw and ki:
        w = attrs[kw[0]][1]; ix = attrs[ki[0]][1].astype(np.int64)
        e_ix = np.concatenate([ix[ue[:, 0]], ix[ue[:, 1]]], 1)
        e_w = np.concatenate([w[ue[:, 0]], w[ue[:, 1]]], 1) * 0.5
        nb = int(ix.max()) + 1
        acc = np.zeros((E, nb))
        for j in range(8): np.add.at(acc, (np.arange(E), e_ix[:, j]), e_w[:, j])
        top = np.argsort(-acc, 1)[:, :4]; tw = np.take_along_axis(acc, top, 1)
        s = tw.sum(1, keepdims=True); s[s == 0] = 1
        q8 = np.floor(tw / s * 255).astype(np.int64); q8[:, 0] += 255 - q8.sum(1)
        top = np.where(q8 > 0, top, 0)
        out[kw[0]] = np.concatenate([w, q8.astype(float)]); out[ki[0]] = np.concatenate([ix.astype(float), top.astype(float)])
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    ab, bc, ca = V + einv[:, 0], V + einv[:, 1], V + einv[:, 2]
    NT = np.concatenate([np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1), np.stack([ca, bc, c], 1), np.stack([ab, bc, ca], 1)])
    NV = V + E
    assert NV <= 65535, NV
    streams = []
    for st in M['streams']:
        raw = np.zeros((NV, st['stride']), np.uint8); raw[:V] = st['raw']; raw[V:] = st['raw'][ue[:, 0]]
        streams.append(dict(st, raw=raw))
    for k, (vf, _) in attrs.items():
        if k in out: streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + SIZE[vf['fmt']]] = encode(vf, out[k])
    bulge = np.linalg.norm(Ep - mid, axis=1)
    return NV, NT, streams, dict(E=E, borde=int(border.sum()), bulge_mm=(bulge.mean() * 1e3, bulge.max() * 1e3))

def main():
    src, dst = sys.argv[1], sys.argv[2]
    alfa = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    F = Fmdl(src); new = {}
    for m in range(F.b0[3][0]):
        M = read_mesh(F, m)
        NV, NT, st, info = subdivide(M, alfa)
        new[m] = (NV, NT, st)
        print('%s malla %d: %d v / %d tri -> %d v / %d tri; aristas de borde %d; abombado medio %.2f mm, max %.2f mm' % (
            os.path.basename(src), m, M['nvert'], len(M['faces']), NV, len(NT), info['borde'], *info['bulge_mm']))
    open(dst, 'wb').write(rebuild(F, new))
    F2 = Fmdl(dst)
    for m in range(F2.b0[3][0]):
        M2 = read_mesh(F2, m); assert M2['nvert'] == new[m][0] and len(M2['faces']) == len(new[m][1])
    print('->', dst, os.path.getsize(dst))

if __name__ == '__main__': main()
