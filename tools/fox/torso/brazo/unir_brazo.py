#!/usr/bin/env python3
"""(14/12 azl302) Union limpia del brazo con el torso del modelo unico (cuerpo_u). Pedido de Agustin 14/12: "puedes hacer lo mismo
en las uniones de los brazos, y en la forma del bicep esta cortado no se une con el hombro de manera natural".

Medido (cuerpo_u, cada lado): el brazo (malla 4) termina en un anillo de 52 vertices alrededor del brazo, debajo del deltoides; el
torso (mallas 1 / 2) tiene ahi solo 26 (uno si, uno no): los 26 del medio del brazo son uniones en T (grieta al teselar, cantidad de
poligonos distinta). Ademas el contorno hace un pellizco en el anillo: el radio del brazo es minimo justo ahi (37-40 mm) y crece
hacia los dos lados (deltoides arriba, biceps / triceps abajo): el biceps se ve cortado.

Que hace (cada lado):
1. Perfil: eje del brazo (PCA del brazo cerca del anillo), radio medio por angulo y por altura sobre el eje. Entre T1 (3 cm del lado
   del torso) y T2 (4 cm del lado del brazo) el radio medio se reemplaza por una curva de Hermite con el radio y la pendiente de
   cada punta: el contorno pasa liso del deltoides al biceps / triceps, sin pellizco. Se mueve todo vertice de torso y brazo en esa
   franja (la misma funcion de la posicion: los vertices del anillo, compartidos, se mueven igual en las dos mallas). El detalle
   de cada vertice queda (se corrige el radio medio, no el del vertice).
2. Union: cada triangulo del borde del torso se parte en 2 por el vertice del medio del brazo: el torso pasa a tener los mismos 52
   del brazo (posicion, normal y pesos del brazo; UV y tangente interpolados en la arista del torso).
3. Los 26 compartidos toman los pesos exactos del brazo (diferian en 1-2 / 255).
4. Mismas cantidades de indices (relleno degenerado; las mallas 1 / 2 tienen lugar de sobra desde la soldadura del cuello).
El brazo cambia de forma: hay que rehacer pes_var_arm_u / pes_limb_arm_u con tools/fox/manos/datos_brazo.py.
uso: unir_brazo.py <cuerpo_u.fmdl> <salida.fmdl>"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'cuello'))
from soldar_cuello import *     # read_mesh, attrs_of, weld, border_loops, vnormals, unit, rebuild, encode, Fmdl ...

T1, T2 = -0.030, 0.040     # franja del perfil sobre el eje (negativo = torso / hombro)
RMAX = 0.085               # solo la parte "brazo" (no el pecho ni la espalda)
NB = 24                    # angulos del perfil

def profile_fix(P_all, side, Rp):
    """desplazamiento (n x 3) de cada punto de P_all para el lado 'side' (+1 izq / -1 der)"""
    c = Rp.mean(0); m = (P_all[:, 0] * side > 0.05) & (np.linalg.norm(P_all - c, axis=1) < 0.25)
    A = P_all[m & (((P_all - c) @ np.array([side * 0.76, -0.65, 0])) > 0.0)]
    _, _, vt = np.linalg.svd(A - A.mean(0)); a = vt[0]; a = a if (A.mean(0) - c) @ a > 0 else -a
    e1 = unit(np.cross(a, [0, 0, 1.0])); e2 = np.cross(a, e1)
    d = P_all - c; t = d @ a; x = d @ e1; y = d @ e2; th = np.arctan2(y, x); r = np.hypot(x, y)
    # radio medio por (angulo, t): mediana en ventanas de 6 mm y 30 grados (circular), sobre los puntos del brazo / hombro
    ts = np.arange(T1 - 0.012, T2 + 0.0121, 0.003); ths = np.linspace(-np.pi, np.pi, NB, endpoint=False)
    sel = m & (r < RMAX) & (t > T1 - 0.02) & (t < T2 + 0.02)
    Rm = np.full((NB, len(ts)), np.nan)
    for i, a0 in enumerate(ths):
        dth = np.abs((th - a0 + np.pi) % (2 * np.pi) - np.pi)
        for j, t0 in enumerate(ts):
            mm = sel & (dth < np.radians(15)) & (np.abs(t - t0) < 0.003)
            if mm.sum() >= 2: Rm[i, j] = np.median(r[mm])
    # huecos: interpolar por t
    for i in range(NB):
        ok = ~np.isnan(Rm[i]); Rm[i] = np.interp(ts, ts[ok], Rm[i][ok])
    # suavizado en t y en angulo (el perfil medio no tiene que tener el detalle)
    for _ in range(3):
        Rm[:, 1:-1] = 0.25 * Rm[:, :-2] + 0.5 * Rm[:, 1:-1] + 0.25 * Rm[:, 2:]
        Rm = 0.25 * np.roll(Rm, 1, 0) + 0.5 * Rm + 0.25 * np.roll(Rm, -1, 0)
    j1 = np.argmin(np.abs(ts - T1)); j2 = np.argmin(np.abs(ts - T2)); h = 0.006
    H = Rm.copy()
    for i in range(NB):
        r1, r2 = Rm[i, j1], Rm[i, j2]
        s1 = (np.interp(T1 + h, ts, Rm[i]) - np.interp(T1 - h, ts, Rm[i])) / (2 * h)
        s2 = (np.interp(T2 + h, ts, Rm[i]) - np.interp(T2 - h, ts, Rm[i])) / (2 * h)
        u = (ts[j1:j2 + 1] - T1) / (T2 - T1); L = T2 - T1
        h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u; h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
        H[i, j1:j2 + 1] = h00 * r1 + h10 * L * s1 + h01 * r2 + h11 * L * s2
    DR = H - Rm; DR[:, :j1] = 0; DR[:, j2 + 1:] = 0
    # desplazamiento de cada punto: bilineal en (angulo, t), radial; se apaga suave hacia RMAX (pecho / espalda)
    fi = ((th + np.pi) / (2 * np.pi) * NB) % NB; i0 = np.floor(fi).astype(int) % NB; fw = fi - np.floor(fi)
    tj = np.clip((t - ts[0]) / (ts[1] - ts[0]), 0, len(ts) - 1.001); j0 = np.floor(tj).astype(int); tw = tj - j0
    def at(I, J): return DR[I % NB, J]
    dr = ((1 - fw) * ((1 - tw) * at(i0, j0) + tw * at(i0, j0 + 1)) + fw * ((1 - tw) * at(i0 + 1, j0) + tw * at(i0 + 1, j0 + 1)))
    k = np.clip((RMAX + 0.01 - r) / 0.02, 0, 1); k = k * k * (3 - 2 * k)
    dr = np.where(m & (t > T1) & (t < T2), dr * k, 0.0)
    radial = unit(x[:, None] * e1 + y[:, None] * e2)
    rep = []
    for i in range(0, NB, 3):
        rep.append('%4.0f:%+.1f' % (np.degrees(ths[i]), DR[i, j1:j2 + 1].max() * 1e3 if abs(DR[i].max()) > abs(DR[i].min()) else DR[i].min() * 1e3))
    print('   perfil lado %+d: eje %s; cambio del radio medio mm por angulo (0 = abajo, 90 = atras, -90 = adelante): %s' % (side, np.round(a, 3), ' '.join(rep)))
    return radial * dr[:, None], (c, a, e1, e2)

def main():
    src, dst = sys.argv[1:3]
    F = Fmdl(src); K = (1, 2, 4)
    Ms = {k: read_mesh(F, k) for k in K}; As = {k: attrs_of(Ms[k]) for k in K}
    pals = {k: [F.bones[b]['name'] for b in F.groups[Ms[k]['bgroup']]] for k in K}
    off = dict(zip(K, np.cumsum([0] + [Ms[k]['nvert'] for k in K])))
    P0 = np.vstack([As[k][0][1] for k in K]); FF = np.vstack([Ms[k]['faces'] + off[k] for k in K]); FF = FF[(FF[:, 0] != FF[:, 1])]
    vm = np.concatenate([np.full(Ms[k]['nvert'], k) for k in K])
    U4, inv4 = weld(As[4][0][1]); f4 = Ms[4]['faces']
    rings = {}
    for L in border_loops(inv4[f4]):
        if len(L) == 52: rings[1 if U4[L][:, 0].mean() > 0 else -1] = L
    # 1. perfil
    D = np.zeros_like(P0)
    for side in (1, -1):
        d_, _ = profile_fix(P0, side, U4[rings[side]]); D += d_
    P = P0 + D
    print('   corrimiento max %.1f mm, vertices movidos %d (torso %d, brazo %d)' % (np.linalg.norm(D, axis=1).max() * 1e3, int((np.abs(D).sum(1) > 0).sum()),
          int(((np.abs(D).sum(1) > 0) & (vm != 4)).sum()), int(((np.abs(D).sum(1) > 0) & (vm == 4)).sum())))
    Uw, inv = weld(P0); Fw = inv[FF]
    Uw1 = np.zeros_like(Uw); Uw1[inv] = P
    g0 = vnormals(Uw, Fw); g1 = vnormals(Uw1, Fw)
    N = np.vstack([As[k][2][1] for k in K]).copy()
    sg = 1.0 if (g0[inv] * N[:, :3]).sum() > 0 else -1.0   # los triangulos van al reves: la normal geometrica sale hacia adentro
    N[:, :3] = unit(N[:, :3] + sg * (g1 - g0)[inv])
    new = {}
    for k in K:
        o = off[k]; V = Ms[k]['nvert']; out = {u: As[k][u][1].copy() for u in As[k]}
        out[0] = P[o:o + V]; out[2] = N[o:o + V]
        faces = Ms[k]['faces'].copy(); extra = []; raw_src = []
        if k in (1, 2):
            side = 1 if k == 1 else -1; R = rings[side]; Rp = U4[R]
            # vertices del brazo en el anillo (reales) para copiar atributos
            a_idx = [np.nonzero(inv4 == r)[0][0] for r in R]
            Pk = As[k][0][1]; key = {tuple(np.round(p * 1e5).astype(int)): i for i, p in enumerate(Rp)}
            onring = np.array([key.get(tuple(np.round(p * 1e5).astype(int)), -1) for p in Pk])
            # 3. pesos / normal exactos del brazo en los compartidos
            for v in np.nonzero(onring >= 0)[0]:
                av = a_idx[onring[v]]; out[2][v] = np.r_[N[off[4] + av, :3], out[2][v, 3]]
                out[0][v] = P[off[4] + av]
                wn = {pals[4][int(As[4][7][1][av, j])]: As[4][1][1][av, j] for j in range(4) if As[4][1][1][av, j] > 0}
                ii = [pals[k].index(n_) for n_ in wn]; out[1][v] = np.r_[list(wn.values()), np.zeros(4 - len(wn))]; out[7][v] = np.r_[ii, np.zeros(4 - len(ii))]
            # 2. partir los triangulos del borde
            nR = len(R); nf = []; nsplit = 0; mid_v = {}
            for f in faces:
                if f[0] == f[1]: continue
                done = False
                for q in range(3):
                    a_, b_ = f[q], f[(q + 1) % 3]; c_ = f[(q + 2) % 3]
                    ia, ib = onring[a_], onring[b_]
                    if ia >= 0 and ib >= 0 and ((ia - ib) % nR == 2 or (ib - ia) % nR == 2):
                        im = (ia + 1) % nR if (ib - ia) % nR == 2 else (ib + 1) % nR
                        if (a_, b_, im) not in mid_v and (b_, a_, im) not in mid_v:
                            av = a_idx[im]; rec = {}
                            for u in out:
                                rec[u] = 0.5 * (out[u][a_] + out[u][b_])
                            rec[0] = P[off[4] + av]; rec[2] = np.r_[N[off[4] + av, :3], out[2][a_, 3]]
                            tg = rec[14][:3] - rec[2][:3] * (rec[14][:3] @ rec[2][:3]); rec[14] = np.r_[unit(tg), out[14][a_, 3]]
                            wn = {pals[4][int(As[4][7][1][av, j])]: As[4][1][1][av, j] for j in range(4) if As[4][1][1][av, j] > 0}
                            rec[1] = np.r_[list(wn.values()), np.zeros(4 - len(wn))]; rec[7] = np.r_[[pals[k].index(n_) for n_ in wn], np.zeros(4 - len(wn))]
                            mid_v[(a_, b_, im)] = V + len(extra); extra.append(rec); raw_src.append(a_)
                        mv = mid_v.get((a_, b_, im), mid_v.get((b_, a_, im)))
                        nf += [[a_, mv, c_], [mv, b_, c_]]; nsplit += 1; done = True; break
                if not done: nf.append(list(f))
            NT = np.array(nf)
            pad = Ms[k]['fcount'] // 3 - len(NT); assert pad >= 0
            NT = np.concatenate([NT, np.full((pad, 3), NT[-1, 0])])
            print('malla %d: %d triangulos del borde partidos, %d vertices nuevos (borde del torso 26 -> %d), relleno %d' % (k, nsplit, len(extra), 26 + len(extra), pad))
        else:
            NT = faces
        NV = V + len(extra)
        for u in out:
            if extra: out[u] = np.concatenate([out[u], np.array([e[u] for e in extra]).reshape(-1, out[u].shape[1])])
        streams = []
        for st in Ms[k]['streams']:
            raw = np.zeros((NV, st['stride']), np.uint8); raw[:V] = st['raw']
            if extra: raw[V:] = st['raw'][raw_src]
            streams.append(dict(st, raw=raw))
        for u, (vf, _) in As[k].items():
            streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + {1: 12, 6: 8, 7: 4, 8: 4, 9: 4}[vf['fmt']]] = encode(vf, out[u])
        new[k] = (NV, NT, streams)
    open(dst, 'wb').write(rebuild(F, new))
    # comprobacion: borde del torso = anillo del brazo, vertice por vertice
    F2 = Fmdl(dst); M4b = read_mesh(F2, 4); P4b = attrs_of(M4b)[0][1]; U4b, i4b = weld(P4b)
    for k, side in ((1, 1), (2, -1)):
        Mk = read_mesh(F2, k); Pk = attrs_of(Mk)[0][1]; fk = Mk['faces']; fk = fk[fk[:, 0] != fk[:, 1]]
        Uk, ik = weld(Pk); Lk = [L for L in border_loops(ik[fk]) if abs(Uk[L].mean(0)[0] - side * 0.264) < 0.03 and Uk[L].mean(0)[1] > 1.3]
        Ra = [L for L in border_loops(i4b[M4b['faces']]) if len(L) == 52 and U4b[L].mean(0)[0] * side > 0][0]
        dd, _ = cKDTree(Uk[Lk[0]]).query(U4b[Ra])
        print('comprobacion malla %d: borde %d vertices, anillo del brazo %d, distancia max %.4f mm; indices %d (antes %d)' % (k, len(Lk[0]), len(Ra), dd.max() * 1e3, Mk['fcount'], Ms[k]['fcount']))
    print('ok', dst)

if __name__ == '__main__':
    main()
