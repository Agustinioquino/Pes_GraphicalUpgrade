# (19/12 q6o44g, Agustin: "el resultado de las hebras siento que es pobre la forma de los pelos") v12: HEBRAS CON FORMA DE PELO.
# Medido en la v10 / v11: cada hebra es una poligonal de 5 nodos (mediana) con quiebres de 17 grados (mediana), 68 (p90) y 97 (p99) entre
# tramos de ~5 mm: se ve como alambre doblado, no como pelo. Aca cada hebra se vuelve una curva suave:
#   1. suavizado de los quiebres (3 pasadas, raiz y punta fijas), 2. curva Catmull-Rom centripeta por los puntos suavizados,
#   3. nodos nuevos cada ~3.5 mm y uno mas cada ~16 grados de giro (3 a 12 por hebra),
#   4. una onda propia y chica por hebra (0 en la raiz, hasta ~0.4 mm en la punta) para que las hebras copiadas no sean calcos.
# El ancho, el color (UV por hebra), los pesos de hueso (nodo original mas cercano) y el lado de la cinta (N . T) se conservan.
# uso: suave12.py entrada.npz salida.npz [paso_mm]
import sys, numpy as np
A = dict(np.load(sys.argv[1])); PASO = float(sys.argv[3]) * 1e-3 if len(sys.argv) > 3 else 3.5e-3; GIRO = float(sys.argv[4]) if len(sys.argv) > 4 else 16.0
V, N, T, sid = A['V'], A['N'], A['T'], A['sid']; n = len(sid)
st = np.flatnonzero(np.r_[True, np.diff(sid) != 0]); en = np.r_[st[1:], n]
assert (st % 2 == 0).all() and n % 2 == 0
rng = np.random.default_rng(1207)
def cr(P, t):   # Catmull-Rom centripeta por los puntos P (k, 3) en los parametros t (0 .. k - 1)
    k = len(P); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    i = np.clip(np.floor(t).astype(int), 0, k - 2); u = (t - i)[:, None]
    p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
    d = lambda a, b: np.maximum(np.linalg.norm(b - a, axis=1), 1e-9)[:, None] ** 0.5
    t0 = 0; t1 = d(p0, p1); t2 = t1 + d(p1, p2); t3 = t2 + d(p2, p3); tt = t1 + u * (t2 - t1)
    A1 = (t1 - tt) / (t1 - t0) * p0 + (tt - t0) / (t1 - t0) * p1; A2 = (t2 - tt) / (t2 - t1) * p1 + (tt - t1) / (t2 - t1) * p2; A3 = (t3 - tt) / (t3 - t2) * p2 + (tt - t2) / (t3 - t2) * p3
    B1 = (t2 - tt) / (t2 - t0) * A1 + (tt - t0) / (t2 - t0) * A2; B2 = (t3 - tt) / (t3 - t1) * A2 + (tt - t1) / (t3 - t1) * A3
    return (t2 - tt) / (t2 - t1) * B1 + (tt - t1) / (t2 - t1) * B2
oV, oN, oT, oSrc, oSid, oF = [], [], [], [], [], []; base = 0; angs0 = []; angs1 = []
def angs(C):
    d = np.diff(C, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    return np.degrees(np.arccos(np.clip((d[1:] * d[:-1]).sum(1), -1, 1))) if len(d) > 1 else np.zeros(0)
for si, (a, z) in enumerate(zip(st, en)):
    L_, R_ = V[a:z:2], V[a + 1:z:2]; k = len(L_); C = 0.5 * (L_ + R_); H = 0.5 * (R_ - L_); NL, NR = N[a:z:2], N[a + 1:z:2]
    if si % 20 == 0: angs0.extend(angs(C))
    if k < 3:   # dos nodos: no hay nada que curvar
        m = k; Cn = C; Hn = H; NLn, NRn = NL, NR; src = np.arange(k)
    else:
        S = C.copy()
        for _ in range(3): S[1:-1] = 0.5 * S[1:-1] + 0.25 * (S[:-2] + S[2:])
        seg = np.linalg.norm(np.diff(S, axis=0), axis=1); Lt = seg.sum()
        # parametro por largo de arco sobre una curva fina
        tf = np.linspace(0, k - 1, 8 * k); Pf = cr(S, tf); sf = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Pf, axis=0), axis=1))]
        giro = angs(Pf).sum()                                   # cuanto dobla la hebra en total (grados): las curvas cerradas llevan mas nodos
        m = int(np.clip(max(round(Lt / PASO), round(giro / GIRO)) + 1, 3, 12))
        t = np.interp(np.linspace(0, sf[-1], m), sf, tf); Cn = cr(S, t)
        i0 = np.clip(np.floor(t).astype(int), 0, k - 2); u = (t - i0)[:, None]
        lerp = lambda X: X[i0] * (1 - u) + X[i0 + 1] * u
        Hn = lerp(H); hl = np.linalg.norm(lerp(np.linalg.norm(H, axis=1, keepdims=True)), axis=1, keepdims=True)
        NLn, NRn = lerp(NL), lerp(NR); src = np.clip(np.rint(t).astype(int), 0, k - 1)
        # onda propia de la hebra: dos senos perpendiculares a la hebra, 0 en la raiz
        tg = np.gradient(Cn, axis=0); tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-12)
        e1 = Hn - tg * (Hn * tg).sum(1, keepdims=True); e1 /= np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12); e2 = np.cross(tg, e1)
        s = np.linspace(0, 1, m)[:, None]; amp = min(0.0004, 0.02 * sf[-1]) * s ** 1.5; ph = rng.uniform(0, 6.283, 2); fr = rng.uniform(0.7, 1.6, 2) * sf[-1] / 0.012
        Cn = Cn + amp * (np.sin(ph[0] + 6.283 * fr[0] * s) * e1 + np.sin(ph[1] + 6.283 * fr[1] * s) * e2)
        # costado de la cinta perpendicular a la curva nueva, con su ancho
        tg = np.gradient(Cn, axis=0); tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-12)
        Hn = Hn - tg * (Hn * tg).sum(1, keepdims=True); Hn = Hn / np.maximum(np.linalg.norm(Hn, axis=1, keepdims=True), 1e-12) * hl
    if si % 20 == 0: angs1.extend(angs(Cn))
    hu = Hn / np.maximum(np.linalg.norm(Hn, axis=1, keepdims=True), 1e-12)
    def fixn(X, sg):   # normal unitaria con el mismo lado que en la v10 (N . costado = -0.48 izquierda / +0.48 derecha)
        X = X - hu * (X * hu).sum(1, keepdims=True); X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
        return X * 0.876216 + hu * (0.481919 * sg)
    NLn = fixn(NLn, -1.0); NRn = fixn(NRn, 1.0)
    vv = np.empty((2 * m, 3)); vv[0::2] = Cn - Hn; vv[1::2] = Cn + Hn; nn = np.empty((2 * m, 3)); nn[0::2] = NLn; nn[1::2] = NRn
    tt4 = np.ones((2 * m, 4)); tt4[0::2, :3] = hu; tt4[1::2, :3] = hu
    sr = np.empty(2 * m, int); sr[0::2] = a + 2 * src; sr[1::2] = a + 2 * src + 1
    oV.append(vv); oN.append(nn); oT.append(tt4); oSrc.append(sr); oSid.append(np.full(2 * m, sid[a]))
    q = base + 2 * np.arange(m - 1); oF.append(np.stack([np.stack([q, q + 2, q + 1], 1), np.stack([q + 1, q + 2, q + 3], 1)], 1).reshape(-1, 3)); base += 2 * m
src = np.concatenate(oSrc); O = {}
for kk, X in A.items():
    if kk in ('V', 'N', 'T', 'F', 'sid'): continue
    O[kk] = X[src] if len(X) == n else X      # por vertice: del nodo original mas cercano; por hebra (cid): igual
O['V'] = np.concatenate(oV); O['N'] = np.concatenate(oN); O['T'] = np.concatenate(oT); O['sid'] = np.concatenate(oSid); O['F'] = np.concatenate(oF)
np.savez(sys.argv[2], **O)
print('%s: %d hebras, vertices %d -> %d, triangulos %d -> %d; quiebre entre tramos p50 / 90 / 99: %.0f / %.0f / %.0f -> %.0f / %.0f / %.0f grados' % (
    sys.argv[1], len(st), n, len(O['V']), len(A['F']), len(O['F']), *np.percentile(angs0, [50, 90, 99]), *np.percentile(angs1, [50, 90, 99])))
