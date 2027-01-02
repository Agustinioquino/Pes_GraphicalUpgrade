# (19/12 q6o44g, Agustin: "puedes jugar un poco mas con los modelos y texturas?", "me gustaria mas ese detalle de hair strands")
# v13: MECHONES Y PELOS SUELTOS sobre las hebras curvas de la v12, sin cambiar la cantidad de vertices ni de triangulos.
#   1. Mechones: una hebra guia cada ~3.5 mm de cuero cabelludo (la mas larga de su celda). Cada hebra se acerca a su guia
#      de la raiz (nada) a la punta (hasta CL), como hacen los pelos de hebras de los motores nuevos (clumping).
#   2. Pelos sueltos: una parte FLY de las hebras largas no entra al mechon y se despega un poco hacia afuera.
# El ancho, el color, los pesos de hueso y el lado de la cinta (N . T) se conservan; la raiz no se mueve.
# uso: mechon13.py entrada.npz salida.npz [CL=0.55] [FLY=0.03] [celda_mm=3.5]
import sys, numpy as np
from scipy.spatial import cKDTree
A = dict(np.load(sys.argv[1])); CL = float(sys.argv[3]) if len(sys.argv) > 3 else 0.55; FLY = float(sys.argv[4]) if len(sys.argv) > 4 else 0.03
CEL = (float(sys.argv[5]) if len(sys.argv) > 5 else 3.5) * 1e-3
V, N, T, sid = A['V'].copy(), A['N'].copy(), A['T'].copy(), A['sid']; n = len(sid)
st = np.flatnonzero(np.r_[True, np.diff(sid) != 0]); en = np.r_[st[1:], n]; ns = len(st)
rng = np.random.default_rng(1913)
Cs = [0.5 * (V[a:z:2] + V[a + 1:z:2]) for a, z in zip(st, en)]
Ss = []; Ls = np.zeros(ns)
for i, C in enumerate(Cs):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; Ls[i] = s[-1]; Ss.append(s / max(s[-1], 1e-9))
R0 = np.array([C[0] for C in Cs]); D0 = np.array([C[min(1, len(C) - 1)] - C[0] for C in Cs]); D0 /= np.maximum(np.linalg.norm(D0, axis=1, keepdims=True), 1e-9)
cen = R0.mean(0)
# guias: la hebra mas larga de cada celda de CEL
cell = np.floor(R0 / CEL).astype(np.int64); key = (cell[:, 0] * 73856093) ^ (cell[:, 1] * 19349663) ^ (cell[:, 2] * 83492791)
o = np.lexsort((-Ls, key)); gi = o[np.r_[True, np.diff(key[o]) != 0]]; gi = gi[Ls[gi] > 0.008]
tr = cKDTree(R0[gi]); dd, jj = tr.query(R0, k=3)
fly = (rng.random(ns) < FLY) & (Ls > 0.015); isg = np.zeros(ns, bool); isg[gi] = True; fly &= ~isg
mov = 0; dmax = []
for i, (a, z) in enumerate(zip(st, en)):
    C = Cs[i]; k = len(C); s = Ss[i][:, None]; H = 0.5 * (V[a + 1:z:2] - V[a:z:2]); hl = np.linalg.norm(H, axis=1, keepdims=True)
    Cn = C.copy()
    if fly[i]:
        out = C - cen; out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        lat = rng.normal(size=3); lat -= D0[i] * (lat @ D0[i]); lat /= max(np.linalg.norm(lat), 1e-9)
        amp = rng.uniform(0.0012, 0.0035) * min(Ls[i] / 0.03, 1.0)
        Cn = C + amp * s ** 2 * out + 0.5 * amp * s ** 2 * lat
    elif not isg[i] and CL > 0:
        # la guia mas cercana que apunte para el mismo lado y tenga un largo parecido
        g = -1
        for d, j in zip(dd[i], jj[i]):
            G = gi[j]
            if d < 2.2 * CEL and D0[G] @ D0[i] > 0.55 and 0.5 < Ls[G] / max(Ls[i], 1e-9) < 2.5: g = G; w0 = CL * np.exp(-(d / (1.6 * CEL)) ** 2) * rng.uniform(0.75, 1.0); break
        if g >= 0:
            Gc = Cs[g]; Gs = Ss[g]; tgt = np.stack([np.interp(s[:, 0], Gs, Gc[:, c]) for c in range(3)], 1)
            dv = w0 * s ** 1.3 * (tgt - C); dl = np.linalg.norm(dv, axis=1, keepdims=True); dv *= np.minimum(1.0, 1.5 * CEL * s / np.maximum(dl, 1e-9))   # tope: la punta no viaja mas de 1.5 celdas
            Cn = C + dv; mov += 1; dmax.append(np.linalg.norm(Cn[-1] - C[-1]))
    if Cn is C or k < 2: continue
    tg = np.gradient(Cn, axis=0); tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-12)
    Hn = H - tg * (H * tg).sum(1, keepdims=True); Hn = Hn / np.maximum(np.linalg.norm(Hn, axis=1, keepdims=True), 1e-12) * hl
    hu = Hn / np.maximum(hl, 1e-12)
    def fixn(X, sg):
        X = X - hu * (X * hu).sum(1, keepdims=True); X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
        return X * 0.876216 + hu * (0.481919 * sg)
    V[a:z:2] = Cn - Hn; V[a + 1:z:2] = Cn + Hn; N[a:z:2] = fixn(N[a:z:2], -1.0); N[a + 1:z:2] = fixn(N[a + 1:z:2], 1.0); T[a:z:2, :3] = hu; T[a + 1:z:2, :3] = hu
A['V'], A['N'], A['T'] = V, N, T; np.savez(sys.argv[2], **A)
print('%s: %d hebras, %d guias (1 cada %.1f), %d en mechon (punta corrida %.1f / %.1f mm mediana / p90), %d sueltas' % (
    sys.argv[1], ns, len(gi), ns / max(len(gi), 1), mov, 1e3 * np.median(dmax) if dmax else 0, 1e3 * np.percentile(dmax, 90) if dmax else 0, int(fly.sum())))
