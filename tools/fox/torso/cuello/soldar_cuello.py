#!/usr/bin/env python3
"""(14/12 azl302) v2: suelda el torso del modelo unico (cuerpo_u, mallas 1 y 2 = mitades de arriba) al ULTIMO anillo del
cuello de las caras con una retopologia LIMPIA. Pedidos de Agustin 14/12: "la cantidad de poligonos en la zona del cuello no
coincide con las caras con la teselacion ... deberia unirse con las ultimas caras del cuello" (v1) y "la retopologia sigue
estando mal ... igualar mas la cantidad de poligonos y la union hacerla limpia" (v2).

Medido: el borde de abajo del cuello de la cara (face_high malla 0, y la 4) es un anillo de 24 vertices IGUAL en todas las caras
(52836, 7511 y 55649: < 0.4 mm) con lados de 11 a 55 mm; las caras del cuello miden 18-46 mm de alto. El torso tiene aristas de
6.6 mm. La v1 unia 24 vertices con ~130 del torso en abanicos largos.

v2, sobre las dos mitades juntas (asi la linea del medio queda igual en las dos):
1. Acerca el torso al anillo (corrimiento de cada punto del anillo hasta la piel, caida 4.5 cm), como la v1.
2. Columnas: desde cada vertice del anillo (y desde puntos intermedios del anillo) baja una linea por la piel, siempre alejandose
   del anillo (gradiente de la distancia al anillo: las lineas no se cruzan).
3. Anillos nuevos a 16, 29, 39 y 46 mm del anillo de la cara (alto de fila 16 -> 13 -> 10 -> 7 mm, de la cara al torso). Cada anillo
   tiene los MISMOS vertices que el de arriba; un lado se parte en 2 solo si queda mas largo que 1.4 x el lado buscado
   (16, 13, 10, 7 mm): transiciones limpias 1 -> 2 (3 triangulos), el resto quads partidos por la diagonal corta.
   La primera fila tiene los 24 vertices de la cara: la union con el cuello es quad con quad.
4. Saca el torso viejo hasta 2 mm debajo del ultimo anillo (y todo lo que tapaba el cuello de la cara) y cose ese ultimo anillo
   (~7 mm por lado) con el borde del torso (6.6 mm) con una tira de triangulos.
5. Atributos: anillo de la cara = posicion, normal y pesos de la cara (los dos bordes se mueven igual: sin grietas al animar ni al
   teselar). Filas nuevas: posicion en la piel; normal y pesos mezclados con los del anillo (1, 0.5, 0.25, 0.1, 0 de arriba a abajo).
   UV y tangente: de la ISLA de UV del torso que esta debajo de cada triangulo (frente / espalda: la costura del hombro no se
   cruza; los vertices se duplican por isla como en cualquier costura).
6. Rellena con triangulos degenerados hasta la MISMA cantidad de indices de antes (26634 / 27201): la DLL reconoce el torso por eso.
uso: soldar_cuello.py <cuerpo_u.fmdl> <face_high.fmdl> <salida.fmdl>"""
import sys, os, types
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [os.path.join(TOOLS, 'crowd'), os.path.join(TOOLS, 'fox')]
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
import numpy as np
from collections import Counter, defaultdict
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild
from fmdl import Fmdl

FALL = 0.045                          # caida del acercamiento al anillo
DELTA = 0.010                         # lo que tapaba el cuello: hasta 1 cm debajo del anillo (como la v1)
RMAX = 0.015
LEVELS = [0.020, 0.031, 0.039, 0.045, 0.050]  # distancia de cada anillo nuevo al anillo de la cara
TARGET = [1.0, 0.013, 0.010, 0.008, 0.0068] # lado buscado en cada anillo (el primero no se parte: 24 -> 24 como la cara)
SNAP = 0.006                          # el borde del torso viejo se lleva a una fila (6 mm) debajo del ultimo anillo
RELAX = 3                             # pasadas de alisado de cada anillo
SPLIT = 1.4
CUT = 0.002                           # el torso viejo se saca hasta 2 mm debajo del ultimo anillo
WMIX = [1.0, 0.5, 0.25, 0.12, 0.05, 0.0] # mezcla de normal / pesos de la cara: anillo, L1..L4
SUB = 16                              # resolucion de las columnas sobre cada lado del anillo
MESHES = (1, 2)


def attrs_of(M):
    return {vf['usage']: (vf, decode(vf, get_attr(M, vf))) for vf in M['vfs']}

def weld(P):
    key = np.round(P * 1e5).astype(np.int64); u, inv = np.unique(key, axis=0, return_inverse=True); return u / 1e5, inv.ravel()

def edge_count(Fw):
    E = Counter()
    for a, b, c in Fw:
        for e in ((a, b), (b, c), (c, a)): E[(min(e), max(e))] += 1
    return E

def border_loops(F_w):
    E = edge_count(F_w); adj = defaultdict(list)
    for (a, b), n in E.items():
        if n == 1: adj[a].append(b); adj[b].append(a)
    seen = set(); loops = []
    for s in adj:
        if s in seen: continue
        L = [s]; seen.add(s); cur = s
        while True:
            nx = [x for x in adj[cur] if x not in seen]
            if not nx: break
            cur = nx[0]; L.append(cur); seen.add(cur)
        loops.append(L)
    return loops

def cp_tri(p, a, b, c):
    """baricentricas del punto mas cercano de p sobre el triangulo abc (Ericson 5.1.5), vectorizado"""
    ab = b - a; ac = c - a; ap = p - a; d1 = (ab * ap).sum(1); d2 = (ac * ap).sum(1)
    bp = p - b; d3 = (ab * bp).sum(1); d4 = (ac * bp).sum(1); cp = p - c; d5 = (ab * cp).sum(1); d6 = (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-20, 1e-20, den); v = vb / den; w = vc / den
    out = np.stack([1 - v - w, v, w], 1); z = np.zeros_like(d1)
    def sd(x): return np.where(x == 0, 1, x)
    m = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0); t = (d4 - d3) / sd((d4 - d3) + (d5 - d6)); out[m] = np.stack([z, 1 - t, t], 1)[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0); t = d2 / sd(d2 - d6); out[m] = np.stack([1 - t, z, t], 1)[m]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0); t = d1 / sd(d1 - d3); out[m] = np.stack([1 - t, t, z], 1)[m]
    out[(d6 >= 0) & (d5 <= d6)] = np.array([0, 0, 1.0]); out[(d3 >= 0) & (d4 <= d3)] = np.array([0, 1.0, 0])
    out[(d1 <= 0) & (d2 <= 0)] = np.array([1.0, 0, 0])
    return out

def closest(P, F, Q, k=24, tree=None):
    C = P[F].mean(1); tree = tree or cKDTree(C); _, cand = tree.query(Q, k=min(k, len(F)))
    cand = cand.reshape(len(Q), -1)
    best = np.full(len(Q), np.inf); bt = np.zeros(len(Q), int); bb = np.zeros((len(Q), 3))
    for j in range(cand.shape[1]):
        t = cand[:, j]; bc = cp_tri(Q, P[F[t, 0]], P[F[t, 1]], P[F[t, 2]])
        pt = (bc[:, :, None] * P[F[t]]).sum(1); d = np.linalg.norm(Q - pt, axis=1); s = d < best
        best[s] = d[s]; bt[s] = t[s]; bb[s] = bc[s]
    return bt, bb, best

def vnormals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); out = np.zeros_like(P)
    for k in range(3): np.add.at(out, F[:, k], n)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

def face_ring(path):
    """anillo de abajo del cuello de la cara: posicion, normal, pesos {hueso: peso} y direccion 'arriba' por el cuello"""
    Ff = Fmdl(path); M = read_mesh(Ff, 0); A = attrs_of(M); P = A[0][1]
    U, inv = weld(P); loops = border_loops(inv[M['faces']])
    L = min(loops, key=lambda L: U[L, 1].min())
    pal = [Ff.bones[b]['name'] for b in Ff.groups[M['bgroup']]]
    E = defaultdict(set)
    for f in inv[M['faces']]:
        for x in f: E[x].update(f)
    R, N, W, UP = [], [], [], []
    Lset = set(L); n_ = len(L)
    for q, r in enumerate(L):
        tg = unit(U[L[(q + 1) % n_]] - U[L[q - 1]])
        up = np.mean([U[x] - U[r] for x in E[r] if x not in Lset], 0); up -= tg * (up @ tg); UP.append(unit(up))
        vs = np.nonzero(inv == r)[0]; v = vs[0]
        N.append(unit(A[2][1][vs, :3].mean(0))); R.append(P[v])
        w = {}
        for j in range(4):
            if A[1][1][v, j] > 0: w[pal[int(A[7][1][v, j])]] = w.get(pal[int(A[7][1][v, j])], 0) + A[1][1][v, j]
        W.append(w)
    return np.array(R), np.array(N), W, np.array(UP)

def wmix(ws, cs):
    out = defaultdict(float)
    for w, c in zip(ws, cs):
        s = sum(w.values()) or 1
        for k, v in w.items(): out[k] += c * v / s
    return dict(out)


def main():
    src, facep, dst = sys.argv[1:4]
    R, NR, WR, UPR = face_ring(facep); nR = len(R)
    print('anillo de la cara: %d vertices, y %.3f..%.3f' % (nR, R[:, 1].min(), R[:, 1].max()))
    A0 = R; seg = np.roll(R, -1, 0) - R; sl2 = (seg * seg).sum(1)
    def ring_near(Q):
        """punto mas cercano de cada Q sobre el anillo (polilinea cerrada): punto, distancia, parametro global (lado + t)"""
        best = np.full(len(Q), np.inf); bi = np.zeros(len(Q), int); bt = np.zeros(len(Q))
        for i in range(nR):
            t_ = np.clip(((Q - A0[i]) @ seg[i]) / sl2[i], 0, 1); d_ = np.linalg.norm(Q - (A0[i] + t_[:, None] * seg[i]), axis=1)
            s_ = d_ < best; best[s_] = d_[s_]; bi[s_] = i; bt[s_] = t_[s_]
        return A0[bi] + bt[:, None] * seg[bi], best, bi + bt
    def ring_at(g, vals):
        i = np.floor(g).astype(int) % nR; t = (g - np.floor(g))[:, None]
        return [(1 - t) * v[i] + t * v[(i + 1) % nR] for v in vals]

    F = Fmdl(src)
    Ms = {k: read_mesh(F, k) for k in MESHES}; As = {k: attrs_of(Ms[k]) for k in MESHES}
    pals = {k: [F.bones[b]['name'] for b in F.groups[Ms[k]['bgroup']]] for k in MESHES}
    off = {k: o for k, o in zip(MESHES, np.cumsum([0] + [Ms[k]['nvert'] for k in MESHES]))}
    P0 = np.vstack([As[k][0][1] for k in MESHES]); NV0 = len(P0)
    FF = np.vstack([Ms[k]['faces'] + off[k] for k in MESHES])
    fmesh = np.concatenate([np.full(Ms[k]['fcount'] // 3, k) for k in MESHES])
    vmesh = np.concatenate([np.full(Ms[k]['nvert'], k) for k in MESHES])
    ALL = {u: np.vstack([As[k][u][1] for k in MESHES]) for u in As[MESHES[0]]}
    # islas de UV: componentes por vertices compartidos (sin soldar), por malla
    ncomp, lab = connected_components(coo_matrix((np.ones(len(FF) * 2), (np.r_[FF[:, 0], FF[:, 1]], np.r_[FF[:, 1], FF[:, 2]])), shape=(NV0, NV0)), directed=False)
    fisl = lab[FF[:, 0]]
    # pesos por nombre de cada vertice del torso
    def wdict(gv):
        k = vmesh[gv]; w = {}
        for j in range(4):
            x = ALL[1][gv, j]
            if x > 0: n_ = pals[k][int(ALL[7][gv, j])]; w[n_] = w.get(n_, 0) + x
        return w
    # 1. acercar el torso al anillo
    t, bc, d = closest(P0, FF, R); D = R - (bc[:, :, None] * P0[FF[t]]).sum(1)
    print('anillo adentro del torso: mm', np.round((D * NR).sum(1) * 1e3, 1).tolist())
    Qp, dist, g = ring_near(P0); (Dv,) = ring_at(g, [D])
    w = np.clip(1 - dist / FALL, 0, 1); w = w * w * (3 - 2 * w)
    P = P0 + w[:, None] * Dv
    Uw, inv = weld(P); Fw_all = inv[FF]
    Uw0 = np.zeros_like(Uw); Uw0[inv] = P0
    g0 = vnormals(Uw0, Fw_all); g1 = vnormals(Uw, Fw_all)
    N = ALL[2].copy()
    sg = 1.0 if (g0[inv] * N[:, :3]).sum() > 0 else -1.0   # los triangulos van al reves: la normal geometrica sale hacia adentro
    n3 = N[:, :3] + sg * (g1 - g0)[inv] * (w > 0)[:, None]; N[:, :3] = unit(n3)
    GN = g1                                            # normal geometrica (soldada) para caminar por la piel
    s_orig = np.sign(np.sign((np.cross(P[FF[:, 1]] - P[FF[:, 0]], P[FF[:, 2]] - P[FF[:, 0]]) * N[FF[:, 0], :3]).sum(1)).mean())
    tree = cKDTree(P[FF].mean(1))
    def project(Q):
        tt, bb, _ = closest(P, FF, Q, tree=tree)
        return (bb[:, :, None] * P[FF[tt]]).sum(1), unit((bb[:, :, None] * GN[inv[FF[tt]]]).sum(1)), tt, bb

    # 2. columnas: lineas que bajan desde el anillo alejandose de el
    cols = {}
    def trace(gs):
        gs = np.array(sorted(set(gs) - set(cols)), float)
        if not len(gs): return
        q, up = ring_at(gs / SUB, [R, UPR]); up = unit(up)
        mid = np.abs(q[:, 0]) < 1e-4
        rec = np.full((len(gs), len(LEVELS), 3), np.nan); dprev = np.zeros(len(gs)); qprev = q.copy(); dirv = -up
        for it in range(200):
            Qn, dq, _ = ring_near(q)
            for L, s in enumerate(LEVELS):
                m = np.isnan(rec[:, L, 0]) & (dq >= s)
                if m.any():
                    a = ((s - dprev[m]) / np.maximum(dq[m] - dprev[m], 1e-9))[:, None]; rec[m, L] = qprev[m] + a * (q[m] - qprev[m])
            if not np.isnan(rec[:, -1, 0]).any(): break
            _, n, _, _ = project(q)
            # arranca en la direccion 'abajo' del cuello (varia suave a lo largo del anillo: sin abanicos en las puntas de la V)
            # y pasa de a poco al gradiente de la distancia al anillo (las columnas no se cruzan en los rincones)
            b_ = np.clip((dq - 0.008) / 0.022, 0, 1)[:, None]; b_ = b_ * b_ * (3 - 2 * b_)
            dirv = unit((1 - b_) * dirv + b_ * unit(q - Qn))
            dirv = unit(dirv - n * (dirv * n).sum(1, keepdims=True))
            qprev = q; dprev = dq
            q = q + 0.001 * dirv; q[mid, 0] = 0
            q, _, _, _ = project(q); q[mid, 0] = 0
        assert not np.isnan(rec).any(), 'columna sin terminar'
        for gi, r in zip(gs, rec): cols[gi] = r
    # niveles: listas de parametros (en 1/SUB de lado del anillo); nivel 0 = vertices del anillo
    lev = [list(range(0, nR * SUB, SUB))]
    trace(lev[0])
    def pos(L, gi):   # L = 0 anillo, 1.. = anillos nuevos
        return ring_at(np.array([gi / SUB]), [R])[0][0] if L == 0 else cols[gi][L - 1]
    for L in range(1, len(LEVELS) + 1):
        up_ = lev[L - 1]; nxt = []
        for a, b in zip(up_, up_[1:] + [up_[0] + nR * SUB]):
            nxt.append(a)
            if b - a > 1:
                ln = np.linalg.norm(pos(L, a % (nR * SUB)) - pos(L, b % (nR * SUB)))
                if ln > SPLIT * TARGET[L - 1]:
                    m_ = (a + b) // 2; trace([m_ % (nR * SUB)]); nxt.append(m_)
        lev.append([x % (nR * SUB) for x in nxt])
    # alisado de cada anillo nuevo (sobre la piel; los puntos de la linea del medio quedan en x = 0)
    for L in range(1, len(lev)):
        p = np.array([pos(L, x) for x in lev[L]]); mid = np.abs(p[:, 0]) < 1e-4
        for _ in range(RELAX):
            avg = 0.5 * (np.roll(p, 1, 0) + np.roll(p, -1, 0)); q = p + 0.35 * (avg - p); q[mid, 0] = 0
            q, _, _, _ = project(q); q[mid, 0] = 0; p = q
        for x, pp in zip(lev[L], p): cols[x] = cols[x].copy(); cols[x][L - 1] = pp
    for L in range(1, len(lev)):
        p = np.array([pos(L, x) for x in lev[L]]); e = np.linalg.norm(p - np.roll(p, -1, 0), axis=1)
        print('anillo %d (a %2.0f mm): %3d vertices, lado mm min %.1f med %.1f max %.1f' % (L, LEVELS[L - 1] * 1e3, len(lev[L]), e.min() * 1e3, np.median(e) * 1e3, e.max() * 1e3))
        if os.environ.get("DBG"): print("     largos:", [(lev[L][q] / SUB, round(e[q] * 1e3, 1)) for q in np.nonzero(e > 1.6 * TARGET[L - 1])[0]])

    # vertices abstractos del parche: (pos, normal, pesos, B = vertice soldado del torso o -1)
    PV = []; key = {}
    def pv(L, gi):
        if (L, gi) in key: return key[(L, gi)]
        gg = np.array([gi / SUB])
        if L == 0:
            i = gi // SUB; p = R[i]; n = NR[i]; wd = WR[i]
        else:
            p = pos(L, gi); _, nn, tt, bb = project(p[None]); p = p
            ns = unit((bb[0][:, None] * N[FF[tt[0]], :3]).sum(0))
            (nr_,) = ring_at(gg, [NR]); a = WMIX[L]
            n = unit(a * unit(nr_[0]) + (1 - a) * ns)
            i0 = int(np.floor(gi / SUB)); tf = gi / SUB - i0
            wr = wmix([WR[i0 % nR], WR[(i0 + 1) % nR]], [1 - tf, tf])
            wt = wmix([wdict(v) for v in FF[tt[0]]], bb[0])
            wd = wmix([wr, wt], [a, 1 - a])
        key[(L, gi)] = len(PV); PV.append((p, n, wd, -1)); return key[(L, gi)]
    tris = []
    def quad(a, b, B, A):   # a b de arriba, A B de abajo (mismo sentido)
        pa, pb, pB, pA = (PV[x][0] for x in (a, b, B, A))
        if np.linalg.norm(pa - pB) <= np.linalg.norm(pb - pA): tris.extend([(a, A, B), (a, B, b)])
        else: tris.extend([(a, A, b), (b, A, B)])
    for L in range(len(lev) - 1):
        up_ = lev[L]; dn = set(lev[L + 1])
        for a, b in zip(up_, up_[1:] + [up_[0]]):
            bb_ = b if b > a else b + nR * SUB; m_ = (a + bb_) // 2
            va, vb, vA, vB = pv(L, a), pv(L, b), pv(L + 1, a), pv(L + 1, b)
            if bb_ - a > 1 and (m_ % (nR * SUB)) in dn:
                vM = pv(L + 1, m_ % (nR * SUB)); tris.extend([(va, vA, vM), (va, vM, vb), (vb, vM, vB)])
            else: quad(va, vb, vB, vA)
    nring = len(tris)
    last = [pv(len(lev) - 1, x) for x in lev[-1]]; LP = np.array([PV[x][0] for x in last])

    # 3. sacar el torso viejo: lo que tapaba el cuello (v1) y todo hasta 2 mm debajo del ultimo anillo
    Qp, dq, gq = ring_near(Uw)
    upq, nrq = ring_at(gq, [UPR, NR]); rel = Uw - Qp
    sup = (rel * upq).sum(1); sout = (rel * nrq).sum(1)
    cov = ((sup > -DELTA) & (sout < RMAX) & (dq < 0.12)) | (dq < LEVELS[-1] + CUT)
    E0 = edge_count(Fw_all)
    while True:
        keep = ~cov[Fw_all].any(1); Fk = Fw_all[keep]; E = edge_count(Fk)
        nb = [e for e, n in E.items() if n == 1 and E0[e] == 2]
        deg = Counter([v for e in nb for v in e]); bad = [v for v, n in deg.items() if n > 2]
        onb = set(deg); ear = [f for f in Fk if all(v in onb for v in f)]
        if not bad and not ear: break
        for v in bad: cov[v] = True
        for f in ear: cov[min(f, key=lambda v: dq[v])] = True
    adj = defaultdict(list)
    for x, y in nb: adj[x].append(y); adj[y].append(x)
    assert all(len(v) == 2 for v in adj.values()), 'el borde nuevo no es un anillo'
    B = [nb[0][0]]; prev = None
    while True:
        nx = [x for x in adj[B[-1]] if x != prev][0]; prev = B[-1]
        if nx == B[0]: break
        B.append(nx)
    assert len(B) == len(adj), ('el borde nuevo tiene mas de un anillo', len(B), len(adj))
    # parametro de cada punto del borde sobre el ultimo anillo
    nL = len(LP); sgL = np.roll(LP, -1, 0) - LP; lL = np.linalg.norm(sgL, axis=1); cL = np.r_[0, np.cumsum(lL)]; tot = cL[-1]
    def lparam(Q, point=False):
        best = np.full(len(Q), np.inf); pp = np.zeros(len(Q)); cp = np.zeros_like(Q)
        for q in range(nL):
            t_ = np.clip(((Q - LP[q]) @ sgL[q]) / (lL[q] ** 2), 0, 1); c_ = LP[q] + t_[:, None] * sgL[q]; d_ = np.linalg.norm(Q - c_, axis=1)
            m_ = d_ < best; best[m_] = d_[m_]; pp[m_] = cL[q] + t_[m_] * lL[q]; cp[m_] = c_[m_]
        return (pp, best, cp) if point else (pp, best)
    # 3b. el borde del torso (dentado: se corto por vertices) se lleva a SNAP del ultimo anillo, por la piel; el corrimiento se
    # reparte suave hacia adentro del torso (2 cm) y la UV / tangente / normal de lo movido se vuelven a leer de su isla en el
    # punto nuevo: la textura queda quieta en el espacio
    _, dAll = lparam(Uw); Bset = np.array(B)
    print('borde del torso cortado: %d vertices, distancia al ultimo anillo mm min %.1f med %.1f max %.1f' % (len(B), dAll[Bset].min() * 1e3, np.median(dAll[Bset]) * 1e3, dAll[Bset].max() * 1e3))
    kv = np.zeros(len(Uw), bool); kv[np.unique(Fk)] = True
    sh = np.zeros(len(Uw)); sh[Bset] = SNAP - dAll[Bset]
    region = kv & (dAll < SNAP + 0.02); region[Bset] = False; ridx = np.nonzero(region)[0]
    ee = np.r_[Fk[:, [0, 1]], Fk[:, [1, 2]], Fk[:, [2, 0]]]; ee = np.unique(np.sort(ee, 1), axis=0)
    Wm = coo_matrix((np.ones(len(ee) * 2), (np.r_[ee[:, 0], ee[:, 1]], np.r_[ee[:, 1], ee[:, 0]])), shape=(len(Uw), len(Uw))).tocsr()
    dg = np.maximum(np.asarray(Wm.sum(1)).ravel(), 1)
    for _ in range(80): sh[ridx] = (Wm @ sh / dg)[ridx]
    mv = np.nonzero(np.abs(sh) > 1e-5)[0]
    _, _, cpL = lparam(Uw[mv], True); _, nmv, _, _ = project(Uw[mv])
    dv = Uw[mv] - cpL; dv = unit(dv - nmv * (dv * nmv).sum(1, keepdims=True))
    Uw0s = Uw.copy(); Uw = Uw.copy(); Uw[mv] = project(Uw[mv] + sh[mv, None] * dv)[0]
    Pf = Uw[inv]; Nf = N.copy(); ALLf = {u: ALL[u].copy() for u in ALL}
    rv = np.nonzero(np.isin(inv, mv))[0]
    for isl in np.unique(lab[rv]):
        r_ = rv[lab[rv] == isl]; fi = np.nonzero(fisl == isl)[0]
        t1, b1, _ = closest(P, FF[fi], Pf[r_]); f1 = FF[fi][t1]
        for u_ in (8, 14):
            if u_ in ALLf: ALLf[u_][r_] = (b1[:, :, None] * ALL[u_][f1]).sum(1)
        n_ = unit((b1[:, :, None] * N[f1, :3]).sum(1)); Nf[r_, :3] = n_
        tg = ALLf[14][r_, :3]; tg = unit(tg - n_ * (tg * n_).sum(1, keepdims=True)); ALLf[14][r_, :3] = tg; ALLf[14][r_, 3] = ALL[14][r_, 3]
    print('   corrimiento del borde: %d vertices movidos, max %.1f mm' % (len(mv), np.abs(sh).max() * 1e3))
    pB, dB = lparam(Uw[B])
    s0 = int(np.argmin(np.minimum(pB, tot - pB))); B = B[s0:] + B[:s0]; pB = np.r_[pB[s0:], pB[:s0]]; dB = np.r_[dB[s0:], dB[:s0]]
    fwd = ((pB[1] - pB[0]) % tot) < tot / 2
    if not fwd: B = [B[0]] + B[1:][::-1]; pB = np.r_[pB[0], pB[1:][::-1]]
    pB = (pB - pB[0]) % tot; pB[pB > tot * 0.9] -= tot * (np.arange(len(pB))[pB > tot * 0.9] < len(pB) // 2)
    pB = np.clip(np.maximum.accumulate(pB), 0, tot)
    print('borde del torso: %d vertices, distancia al ultimo anillo mm min %.1f med %.1f max %.1f' % (len(B), dB.min() * 1e3, np.median(dB) * 1e3, dB.max() * 1e3))
    bv = []
    for x in B:
        gv = np.nonzero(inv == x)[0][0]; bv.append(len(PV)); PV.append((Uw[x], Nf[gv, :3], wdict(gv), x))
    # 4. tira entre el ultimo anillo y el borde del torso (anillos cerrados, orden por la proyeccion)
    nBv = len(B); i = j = 0
    while i < nBv or j < nL:
        nb_ = pB[i + 1] if i + 1 < nBv else tot; nl_ = cL[j + 1]
        if j >= nL or (i < nBv and nb_ <= nl_): tris.append((bv[i], bv[(i + 1) % nBv], last[j % nL])); i += 1
        else: tris.append((last[j], bv[i % nBv], last[(j + 1) % nL])); j += 1
    tris = np.array(tris)
    PVp = np.array([x[0] for x in PV]); PVn = np.array([x[1] for x in PV])
    # sentido de cada triangulo segun las normales (mismo criterio que el torso)
    tn = np.cross(PVp[tris[:, 1]] - PVp[tris[:, 0]], PVp[tris[:, 2]] - PVp[tris[:, 0]])
    nref = PVn[tris].sum(1); fl = (tn * nref).sum(1) * s_orig < 0
    tris[fl] = tris[fl][:, ::-1]; tn[fl] *= -1
    cosn = (tn * nref).sum(1) * s_orig / np.maximum(np.linalg.norm(tn, axis=1) * np.linalg.norm(nref, axis=1), 1e-12)
    ang = []
    for q in range(3):
        u_ = PVp[tris[:, q - 1]] - PVp[tris[:, q]]; v_ = PVp[tris[:, (q + 1) % 3]] - PVp[tris[:, q]]
        ang.append(np.degrees(np.arccos(np.clip((u_ * v_).sum(1) / np.maximum(np.linalg.norm(u_, axis=1) * np.linalg.norm(v_, axis=1), 1e-12), -1, 1))))
    amin = np.min(ang, 0)
    print('parche: %d triangulos (%d en los anillos, %d en la tira); angulo minimo grados p5 %.0f p50 %.0f min %.0f; inclinacion contra las normales max %.0f grados' % (
        len(tris), nring, len(tris) - nring, np.percentile(amin, 5), np.median(amin), amin.min(), np.degrees(np.arccos(np.clip(cosn.min(), -1, 1)))))

    # 5. cada triangulo va a la malla e isla de UV del torso que tiene debajo
    _, _, ftri = None, None, None
    tt, _, _ = closest(P, FF, PVp[tris].mean(1), tree=tree); tm = fmesh[tt]; ti = fisl[tt]
    isl_faces = {}
    newv = {k: [] for k in MESHES}; vid = {}
    def corner(a, k, isl):
        if (a, k, isl) in vid: return vid[(a, k, isl)]
        p, n, wd, x = PV[a]
        if x >= 0:   # vertice del torso: si ya existe en esa malla e isla se usa ese
            cand = np.nonzero((inv == x) & (vmesh == k) & (lab == isl))[0]
            if len(cand): vid[(a, k, isl)] = int(cand[0] - off[k]); return vid[(a, k, isl)]
        if isl not in isl_faces:
            fi = np.nonzero(fisl == isl)[0]; isl_faces[isl] = (FF[fi], cKDTree(P[FF[fi]].mean(1)))
        fI, trI = isl_faces[isl]; t1, b1, _ = closest(P, fI, p[None], tree=trI); f = fI[t1[0]]; b1 = b1[0]
        rec = {}
        for u_ in ALL:
            if u_ in (1, 7): continue
            base = N if u_ == 2 else (P if u_ == 0 else ALL[u_])
            rec[u_] = (b1[:, None] * base[f]).sum(0)
        rec[0] = p; rec[2] = np.r_[n, ALL[2][f[np.argmax(b1)], 3]]
        tg = rec[14][:3] - n * (rec[14][:3] @ n); rec[14] = np.r_[unit(tg), np.sign(ALL[14][f[np.argmax(b1)], 3])]
        items = [(nm, v) for nm, v in sorted(wd.items(), key=lambda kv: -kv[1]) if nm in pals[k]][:4]
        ws = np.array([v for _, v in items], float); qw = np.floor(ws / ws.sum() * 255); qw[0] += 255 - qw.sum()
        rec[1] = np.r_[qw, np.zeros(4 - len(qw))]; rec[7] = np.r_[[pals[k].index(nm) for nm, _ in items], np.zeros(4 - len(items))]
        rawsrc = int(f[np.argmax(b1)]); rawsrc = rawsrc if vmesh[rawsrc] == k else int(np.nonzero((vmesh == k))[0][0])
        newv[k].append((rec, rawsrc)); vid[(a, k, isl)] = Ms[k]['nvert'] + len(newv[k]) - 1
        return vid[(a, k, isl)]
    ptri = {k: [] for k in MESHES}
    for tri, k, isl in zip(tris, tm, ti):
        ptri[k].append([corner(int(a), int(k), int(isl)) for a in tri])
    new = {}
    for k in MESHES:
        M = Ms[k]; V = M['nvert']; o = off[k]; kf = keep[fmesh == k]
        NT = np.concatenate([M['faces'][kf], np.array(ptri[k], int).reshape(-1, 3)])
        pad = M['fcount'] // 3 - len(NT); assert pad >= 0, ('mas triangulos que antes', -pad)
        NT = np.concatenate([NT, np.full((pad, 3), NT[-1, 0])])
        NVk = V + len(newv[k]); assert NVk <= 65535
        out = {}
        for u_ in As[k]:
            base = ALLf[u_][o:o + V].copy()
            if u_ == 0: base = Pf[o:o + V]
            if u_ == 2: base = Nf[o:o + V]
            out[u_] = np.concatenate([base, np.array([r[u_] for r, _ in newv[k]]).reshape(-1, base.shape[1])])
        streams = []
        for st in M['streams']:
            raw = np.zeros((NVk, st['stride']), np.uint8); raw[:V] = st['raw']
            if newv[k]: raw[V:] = np.vstack([st['raw'][s - o] for _, s in newv[k]])
            streams.append(dict(st, raw=raw))
        for u_, (vf, _) in As[k].items():
            streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + {1: 12, 6: 8, 7: 4, 8: 4, 9: 4}[vf['fmt']]] = encode(vf, out[u_])
        new[k] = (NVk, NT, streams)
        print('malla %d: sacados %d triangulos del torso, parche %d triangulos, vertices %d -> %d, relleno %d degenerados, indices %d (antes %d)' % (
            k, int((~kf).sum()), len(ptri[k]), V, NVk, pad, len(NT) * 3, M['fcount']))
    open(dst, 'wb').write(rebuild(F, new))
    F2 = Fmdl(dst); allp = []
    for k in MESHES:
        M2 = read_mesh(F2, k); A2 = attrs_of(M2); allp.append(A2[0][1]); assert M2['fcount'] == Ms[k]['fcount']
    dmin, _ = cKDTree(np.vstack(allp)).query(R)
    print('comprobacion: anillo de la cara en el torso, distancia max %.4f mm' % (dmin.max() * 1e3))
    print('ok', dst, os.path.getsize(dst), 'B')

if __name__ == '__main__':
    main()
