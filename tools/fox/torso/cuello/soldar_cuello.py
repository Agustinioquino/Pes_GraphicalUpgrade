#!/usr/bin/env python3
"""(14/12 azl302) Suelda el torso del modelo unico (cuerpo_u, mallas 1 y 2 = mitades de arriba) al ULTIMO anillo del cuello
de las caras. Pedido de Agustin 14/12: "la cantidad de poligonos en la zona del cuello no coincide con las caras con la teselacion
por eso tambien falla, y la union esta muy arriba, deberia unirse con las ultimas caras del cuello".

Medido: el borde de abajo del cuello de la cara (face_high malla 0, y la 4) es un anillo de 24 vertices IGUAL en todas las caras
(52836, 7511 y 55649: < 0.4 mm; la 55649 trae 48 = los 24 + puntos medios). Baja en V adelante (esternon, y 1.385) y queda
0-13 mm ADENTRO del torso. El torso de antes terminaba mas arriba (y 1.51-1.56) y tapaba el cuello de la cara sin tocarlo.

Que hace, en cada mitad:
1. Acerca el torso al anillo: corrimiento de cada punto del anillo hasta la piel del torso, repartido con caida de 4.5 cm.
2. Saca los triangulos del torso que quedan arriba del anillo (todo lo que tapaba el cuello) y 1 cm mas abajo.
3. Agrega los vertices del anillo (13 por mitad, los del medio compartidos) con la MISMA posicion, normal y pesos que el
   vertice de la cara: los dos bordes son el mismo y se mueven igual (sin grietas al animar ni al teselar: el DS deja fijos
   los vertices de borde, y la arista queda recta entre los mismos dos puntos en las dos piezas).
4. Une el borde nuevo del torso (vertices cada ~1 cm) con el anillo (cada ~2.5 cm) con una tira de triangulos.
5. Rellena con triangulos degenerados hasta la MISMA cantidad de indices de antes (26634 / 27201): la DLL reconoce el torso por eso.
UV, tangente y color salen de la piel del torso en ese punto; la textura del torso no cambia.
uso: soldar_cuello.py <cuerpo_u.fmdl> <face_high.fmdl> <salida.fmdl>"""
import sys, os, types
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [os.path.join(TOOLS, 'crowd'), os.path.join(TOOLS, 'fox')]
sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
import numpy as np
from collections import Counter, defaultdict
from scipy.spatial import cKDTree
from subdividir_publico import read_mesh, get_attr, decode, encode, rebuild
from fmdl import Fmdl

DELTA = 0.010   # corte del torso: 1 cm debajo del anillo
FALL = 0.045    # caida del acercamiento al anillo
RMAX = 0.015    # solo lo que queda a menos de 1.5 cm por fuera de la piel del cuello (no tocar hombros / trapecio)
MESHES = (1, 2)

def attrs_of(M):
    return {vf['usage']: (vf, decode(vf, get_attr(M, vf))) for vf in M['vfs']}

def weld(P):
    key = np.round(P * 1e5).astype(np.int64); u, inv = np.unique(key, axis=0, return_inverse=True); return u / 1e5, inv.ravel()

def border_loops(F_w):
    E = Counter()
    for a, b, c in F_w:
        for e in ((a, b), (b, c), (c, a)): E[(min(e), max(e))] += 1
    adj = defaultdict(list)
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
    out = np.stack([1 - v - w, v, w], 1); z = np.zeros_like(d1); o = np.ones_like(d1)
    def sd(x): return np.where(x == 0, 1, x)
    m = (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0); t = (d4 - d3) / sd((d4 - d3) + (d5 - d6)); out[m] = np.stack([z, 1 - t, t], 1)[m]
    m = (vb <= 0) & (d2 >= 0) & (d6 <= 0); t = d2 / sd(d2 - d6); out[m] = np.stack([1 - t, z, t], 1)[m]
    m = (vc <= 0) & (d1 >= 0) & (d3 <= 0); t = d1 / sd(d1 - d3); out[m] = np.stack([1 - t, t, z], 1)[m]
    out[(d6 >= 0) & (d5 <= d6)] = np.array([0, 0, 1.0]); out[(d3 >= 0) & (d4 <= d3)] = np.array([0, 1.0, 0])
    out[(d1 <= 0) & (d2 <= 0)] = np.array([1.0, 0, 0])
    return out

def closest(P, F, Q, k=24):
    C = P[F].mean(1); _, cand = cKDTree(C).query(Q, k=k)
    best = np.full(len(Q), np.inf); bt = np.zeros(len(Q), int); bb = np.zeros((len(Q), 3))
    for j in range(k):
        t = cand[:, j]; bc = cp_tri(Q, P[F[t, 0]], P[F[t, 1]], P[F[t, 2]])
        pt = (bc[:, :, None] * P[F[t]]).sum(1); d = np.linalg.norm(Q - pt, axis=1); s = d < best
        best[s] = d[s]; bt[s] = t[s]; bb[s] = bc[s]
    return bt, bb, best

def vnormals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); out = np.zeros_like(P)
    for k in range(3): np.add.at(out, F[:, k], n)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

def face_ring(path):
    """anillo de abajo del cuello de la cara: posicion, normal, pesos {hueso: peso}; y el centro del anillo de arriba"""
    Ff = Fmdl(path); M = read_mesh(Ff, 0); A = attrs_of(M); P = A[0][1]
    U, inv = weld(P); loops = border_loops(inv[M['faces']])
    L = min(loops, key=lambda L: U[L, 1].min()); top = max(loops, key=lambda L: len(L))
    pal = [Ff.bones[b]['name'] for b in Ff.groups[M['bgroup']]]
    E = defaultdict(set)
    for f in inv[M['faces']]:
        for x in f: E[x].update(f)
    R, N, W, UP = [], [], [], []
    Lset = set(L); n_ = len(L)
    for q, r in enumerate(L):
        tg = U[L[(q + 1) % n_]] - U[L[q - 1]]; tg /= np.linalg.norm(tg)
        up = np.mean([U[x] - U[r] for x in E[r] if x not in Lset], 0); up -= tg * (up @ tg); UP.append(up / np.linalg.norm(up))
        vs = np.nonzero(inv == r)[0]; v = vs[0]
        n = A[2][1][vs, :3].mean(0); N.append(n / np.linalg.norm(n)); R.append(P[v])
        w = {}
        for j in range(4):
            if A[1][1][v, j] > 0: w[pal[int(A[7][1][v, j])]] = w.get(pal[int(A[7][1][v, j])], 0) + A[1][1][v, j]
        W.append(w)
    return np.array(R), np.array(N), W, np.array(UP)

def main():
    src, facep, dst = sys.argv[1:4]
    R, NR, WR, UPR = face_ring(facep)
    print('anillo de la cara: %d vertices, y %.3f..%.3f' % (len(R), R[:, 1].min(), R[:, 1].max()))
    nR = len(R)
    def ring_near(Q, vals):
        """punto mas cercano de cada Q sobre el anillo (polilinea cerrada) y los valores por vertice interpolados ahi"""
        A0 = R; A1 = np.roll(R, -1, 0); seg = A1 - A0; best = np.full(len(Q), np.inf); bi = np.zeros(len(Q), int); bt = np.zeros(len(Q))
        for i in range(nR):
            t_ = np.clip(((Q - A0[i]) @ seg[i]) / (seg[i] @ seg[i]), 0, 1); d_ = np.linalg.norm(Q - (A0[i] + t_[:, None] * seg[i]), axis=1)
            s_ = d_ < best; best[s_] = d_[s_]; bi[s_] = i; bt[s_] = t_[s_]
        Qp = A0[bi] + bt[:, None] * seg[bi]
        out = [(1 - bt)[:, None] * v[bi] + bt[:, None] * np.roll(v, -1, 0)[bi] for v in vals]
        return Qp, best, out
    # en que lado del anillo cae cada punto (para ordenar): angulo alrededor del centro del anillo, visto desde arriba
    c = R.mean(0)
    def cyl(Q): return (np.arctan2(Q[:, 0] - c[0], Q[:, 2] - c[2]),)
    F = Fmdl(src)
    Ms = {k: read_mesh(F, k) for k in MESHES}; As = {k: attrs_of(Ms[k]) for k in MESHES}
    # 1. corrimiento de cada punto del anillo hasta la piel del torso (las dos mitades juntas)
    PP = np.vstack([As[k][0][1] for k in MESHES]); off = np.cumsum([0] + [len(As[k][0][1]) for k in MESHES])
    FF = np.vstack([Ms[k]['faces'] + off[i] for i, k in enumerate(MESHES)])
    t, bc, d = closest(PP, FF, R); cpt = (bc[:, :, None] * PP[FF[t]]).sum(1); D = R - cpt
    print('anillo adentro del torso: mm', np.round(((R - cpt) * NR).sum(1) * 1e3, 1).tolist())
    new = {}; report = []
    for k in MESHES:
        M = Ms[k]; A = As[k]; V = M['nvert']; P0 = A[0][1].copy(); faces = M['faces']
        Qp, dist, (Dv,) = ring_near(P0, [D])
        w = np.clip(1 - dist / FALL, 0, 1); w = w * w * (3 - 2 * w)
        P = P0 + w[:, None] * Dv
        # normales: se suma el cambio de la normal geometrica (respeta las normales del artista)
        g0 = vnormals(P0, faces); g1 = vnormals(P, faces); N = A[2][1].copy()
        n3 = N[:, :3] + (g1 - g0) * (w > 0)[:, None]; N[:, :3] = n3 / np.linalg.norm(n3, axis=1, keepdims=True)
        # 2. triangulos tapados por el cuello de la cara
        Qp, dist, (upv, nrv) = ring_near(P, [UPR, NR])
        rel = P - Qp; sup = (rel * upv).sum(1); sout = (rel * nrv).sum(1); h = sup
        Uw, inv = weld(P); cov_w = np.zeros(len(Uw), bool)
        cv = (sup > -DELTA) & (sout < RMAX) & (dist < 0.12); cov_w[inv[cv]] = True
        while True:
            keep = ~cov_w[inv[faces]].any(1); Fw = inv[faces[keep]]
            E = Counter()
            for x, y, z in Fw:
                for e in ((x, y), (y, z), (z, x)): E[(min(e), max(e))] += 1
            E0 = Counter()
            for x, y, z in inv[faces]:
                for e in ((x, y), (y, z), (z, x)): E0[(min(e), max(e))] += 1
            nb = [e for e, n in E.items() if n == 1 and E0[e] == 2]    # borde nuevo
            deg = Counter([v for e in nb for v in e])
            bad = [v for v, n in deg.items() if n > 2]
            # orejas: triangulo con sus 3 vertices en el borde nuevo
            onb = set(deg); ear = [f for f in Fw if all(v in onb for v in f)]
            if not bad and not ear: break
            for v in bad: cov_w[v] = True
            for f in ear: cov_w[max(f, key=lambda v: h[np.nonzero(inv == v)[0][0]])] = True
        adj = defaultdict(list)
        for x, y in nb: adj[x].append(y); adj[y].append(x)
        ends = [v for v, n in deg.items() if n == 1]; assert len(ends) == 2, ('borde nuevo sin dos puntas', len(ends))
        side = 1.0 if P0[:, 0].mean() > 0 else -1.0
        def phi(Q):
            f = cyl(Q)[0] * side; return np.where(f < -0.5, f + 2 * np.pi, f)
        e0 = min(ends, key=lambda v: phi(Uw[v][None])[0])
        B = [e0]; prev = None
        while len(B) == 1 or B[-1] not in ends or len(B) < 2:
            nx = [x for x in adj[B[-1]] if x != prev]; prev = B[-1]; B.append(nx[0])
            if B[-1] in ends and len(B) > 1: break
        assert len(B) == len(deg), ('borde nuevo no es un camino simple', len(B), len(deg))
        # anillo de esta mitad (los dos del medio entran en las dos)
        sel = np.nonzero((R[:, 0] * side > -1e-3))[0]; sel = sel[np.argsort(phi(R[sel]))]
        # 3. vertices nuevos del anillo: atributos de la piel del torso en ese punto, posicion / normal / pesos de la cara
        # (la piel del torso de antes del corte, ya acercada al anillo: ahi el torso tapaba ese punto -> UV / tangente sin estirar)
        kf = faces; tt, bb, dd = closest(P, kf, R[sel])
        src_v = kf[tt, np.argmax(bb, 1)]
        out = {}
        for u_, (vf, arr) in A.items():
            base = arr.copy()
            if u_ == 0: base = P
            if u_ == 2: base = N
            if u_ in (1, 7): nwv = arr[src_v].copy()
            else:
                nwv = (bb[:, :, None] * base[kf[tt]]).sum(1)
            out[u_] = np.concatenate([base, nwv])
        nr = len(sel); idx_new = np.arange(V, V + nr)
        out[0][idx_new] = R[sel]
        out[2][idx_new, :3] = NR[sel]; out[2][idx_new, 3] = A[2][1][src_v, 3]
        tg = out[14][idx_new, :3]; tg -= NR[sel] * (tg * NR[sel]).sum(1, keepdims=True); out[14][idx_new, :3] = tg / np.linalg.norm(tg, axis=1, keepdims=True)
        out[14][idx_new, 3] = np.sign(A[14][1][src_v, 3])
        pal = [F.bones[b]['name'] for b in F.groups[M['bgroup']]]
        for i, s_ in enumerate(sel):
            items = sorted(WR[s_].items(), key=lambda kv: -kv[1])[:4]
            ws = np.array([x[1] for x in items], float); q = np.floor(ws / ws.sum() * 255); q[0] += 255 - q.sum()
            ii = [pal.index(n_) for n_, _ in items]
            out[1][V + i] = np.r_[q, np.zeros(4 - len(q))]; out[7][V + i] = np.r_[ii, np.zeros(4 - len(ii))]
        # 4. tira entre el borde nuevo del torso y el anillo
        Bp = Uw[B]; Rp = R[sel]
        tr = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Rp, axis=0), axis=1))]
        # cada punto del borde se empareja con su proyeccion sobre el anillo (no por largo recorrido): la tira no se cruza
        sg = np.diff(Rp, axis=0); bestd = np.full(len(Bp), np.inf); tb = np.zeros(len(Bp))
        for q in range(len(sg)):
            t_ = np.clip(((Bp - Rp[q]) @ sg[q]) / (sg[q] @ sg[q]), 0, 1); d_ = np.linalg.norm(Bp - (Rp[q] + t_[:, None] * sg[q]), axis=1)
            m_ = d_ < bestd; bestd[m_] = d_[m_]; tb[m_] = tr[q] + t_[m_] * np.linalg.norm(sg[q])
        tb = np.maximum.accumulate(tb); tb[0] = 0; tb[-1] = tr[-1]; tb /= tr[-1]; tr = tr / tr[-1]
        # vertice real (no soldado) de cada punto del borde: el que usa el triangulo que queda junto a esa arista
        ef = {}
        for f in faces[keep]:
            for x, y in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])): ef[(inv[x], inv[y])] = (x, y)
        def real(i, j):   # vertices reales de la arista B_i - B_j
            if (B[i], B[j]) in ef: return ef[(B[i], B[j])]
            y, x = ef[(B[j], B[i])]; return x, y
        def real1(i): return real(i, i + 1)[0] if i < len(B) - 1 else real(i - 1, i)[1]
        # sentido: el triangulo que queda junto a la arista B_i -> B_i+1 la recorre en un sentido; la tira, al reves
        rev = (B[0], B[1]) in ef
        n_orig = np.cross(P[faces[keep][:, 1]] - P[faces[keep][:, 0]], P[faces[keep][:, 2]] - P[faces[keep][:, 0]])
        s_orig = np.sign(np.sign((n_orig * N[faces[keep][:, 0], :3]).sum(1)).mean())
        PN = out[0]; NN = out[2][:, :3]
        def orient(t3): return [t3[2], t3[1], t3[0]] if rev else t3
        def quality(t3):
            """(doblado, angulo minimo): doblado = la normal del triangulo va contra las normales de sus vertices"""
            p0, p1, p2 = PN[t3[0]], PN[t3[1]], PN[t3[2]]; tn_ = np.cross(p1 - p0, p2 - p0)
            fold = (tn_ @ (NN[t3[0]] + NN[t3[1]] + NN[t3[2]])) * s_orig <= 0
            e = [p1 - p0, p2 - p1, p0 - p2]; ang = []
            for q in range(3):
                u_, v_ = -e[q - 1], e[q]; ang.append(np.arccos(np.clip(u_ @ v_ / max(np.linalg.norm(u_) * np.linalg.norm(v_), 1e-12), -1, 1)))
            return fold, min(ang)
        strip = []; i = j = 0
        while i < len(B) - 1 or j < nr - 1:
            ca = cb = None
            if i < len(B) - 1: a_, b_ = real(i, i + 1); ca = orient([a_, b_, V + j])
            if j < nr - 1: cb = orient([real1(i), V + j + 1, V + j])
            if ca is None: pick = cb
            elif cb is None: pick = ca
            else:   # el orden lo da la proyeccion sobre el anillo; solo se cambia si el elegido queda doblado y el otro no
                pick, other = (ca, cb) if tb[i + 1] <= tr[j + 1] else (cb, ca)
                if quality(pick)[0] and not quality(other)[0]: pick = other
            strip.append(pick)
            if pick is ca: i += 1
            else: j += 1
        strip = np.array(strip)
        tn = np.cross(PN[strip[:, 1]] - PN[strip[:, 0]], PN[strip[:, 2]] - PN[strip[:, 0]])
        nref = NN[strip[:, 0]] + NN[strip[:, 1]] + NN[strip[:, 2]]
        cosn = (tn * nref).sum(1) * s_orig / np.maximum(np.linalg.norm(tn, axis=1) * np.linalg.norm(nref, axis=1), 1e-12)
        nflip = int((cosn <= 0).sum())
        print('   tira: angulo con las normales grados p50 %.0f p90 %.0f max %.0f; doblados %d; area min mm2 %.2f' % (
            *np.degrees(np.arccos(np.clip(np.percentile(cosn, [50, 10]), -1, 1))), np.degrees(np.arccos(np.clip(cosn.min(), -1, 1))), nflip,
            np.linalg.norm(tn, axis=1).min() / 2 * 1e6))
        if os.environ.get('DBG'):
            for q in np.nonzero(cosn <= 0)[0]: print('     doblado', q, np.round(PN[strip[q]], 4).tolist())
        NT = np.concatenate([faces[keep], strip])
        # 5. misma cantidad de indices que antes
        pad = M['fcount'] // 3 - len(NT); assert pad >= 0, ('mas triangulos que antes', -pad)
        NT = np.concatenate([NT, np.full((pad, 3), NT[-1, 0])])
        NV = V + nr; assert NV <= 65535
        streams = []
        for st in M['streams']:
            raw = np.zeros((NV, st['stride']), np.uint8); raw[:V] = st['raw']; raw[V:] = st['raw'][src_v]; streams.append(dict(st, raw=raw))
        for u_, (vf, _) in A.items():
            streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + {1: 12, 6: 8, 7: 4, 8: 4, 9: 4}[vf['fmt']]] = encode(vf, out[u_])
        new[k] = (NV, NT, streams)
        rep = ('malla %d: corrido %d vertices (max %.1f mm), sacados %d triangulos, tira de %d triangulos (borde %d vertices -> anillo %d), '
               'relleno %d degenerados, indices %d (antes %d), vueltas corregidas %d' % (
            k, int((w > 0).sum()), np.linalg.norm(w[:, None] * Dv, axis=1).max() * 1e3, int((~keep).sum()), len(strip), len(B), nr, pad,
            len(NT) * 3, M['fcount'], nflip))
        print(rep); report.append(rep)
        _, db, (ub,) = ring_near(Uw[B], [UPR]); sb = ((Uw[B] - ring_near(Uw[B], [UPR])[0]) * ub).sum(1)
        print('   borde nuevo: distancia al anillo mm min %.1f med %.1f max %.1f; altura sobre el anillo mm min %.1f max %.1f' % (db.min() * 1e3, np.median(db) * 1e3, db.max() * 1e3, sb.min() * 1e3, sb.max() * 1e3))
    open(dst, 'wb').write(rebuild(F, new))
    # comprobacion: el anillo de la cara esta en el torso nuevo, vertice por vertice
    F2 = Fmdl(dst)
    for k in MESHES:
        M2 = read_mesh(F2, k); A2 = attrs_of(M2); dmin, _ = cKDTree(A2[0][1]).query(R[(R[:, 0] * (1 if k == 1 else -1)) > -1e-3])
        print('comprobacion malla %d: %d v, %d indices; anillo en el torso: distancia max %.4f mm' % (k, M2['nvert'], M2['fcount'], dmin.max() * 1e3))
    print('ok', dst, os.path.getsize(dst), 'B')

if __name__ == '__main__':
    main()
