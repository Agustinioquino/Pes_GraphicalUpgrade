# (14/12 q6o44g) Mas detalle para el pelo de la cabeza del Messi del juego (Agustin: "un mejor detalle al pelo de la cabeza"), sobre las
# hebras de la v4 (strands3.py), sin subir casi los triangulos:
#   1. MECHONES: las hebras vecinas que van para el mismo lado se juntan hacia la punta alrededor de una hebra guia (el pelo real, y mas
#      con el pelo corto y algo de producto, no es una alfombra pareja: forma puntas). Da sombra propia entre mechones y un borde con dientes.
#   2. HEBRAS SUELTAS: un 6 % de pelos finos que se despegan del peinado 2 a 7 mm con algo de rulo. Son los que se encienden a contraluz
#      y rompen la silueta de "casco".
# Solo toca hebras largas (pelo de la cabeza); barba, patillas cortas, cejas y pestanas quedan como en la v4.
# Uso: python3 detalle5.py entrada.npz salida.npz [largo minimo m = 0.012] [parte de sueltas = 0.06]
import sys, numpy as np
from scipy.spatial import cKDTree
src, dst = sys.argv[1], sys.argv[2]; LMIN = float(sys.argv[3]) if len(sys.argv) > 3 else 0.012; FLY = float(sys.argv[4]) if len(sys.argv) > 4 else 0.06
D = dict(np.load(src)); V = D['V'].copy(); N = D['N']; sid = D['sid']; F = D['F']
rng = np.random.default_rng(75115); nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
st = np.flatnonzero(np.r_[True, np.diff(sid) != 0]); en = np.r_[st[1:], len(sid)]; ns = len(st)
P = (V[0::2] + V[1::2]) * 0.5; HW = (V[1::2] - V[0::2]) * 0.5; NS = nz(N[0::2] + N[1::2]); a = st // 2; b = en // 2       # nodos de cada hebra
S = np.zeros(len(P)); LEN = np.zeros(ns); ROOT = P[a]; DIR = nz(P[b - 1] - P[a])
for i in range(ns):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[a[i]:b[i]], axis=0), axis=1))]; LEN[i] = d[-1]; S[a[i]:b[i]] = d / max(d[-1], 1e-9)
largo = np.flatnonzero(LEN > LMIN); print('%d hebras, %d largas (mas de %.0f mm)' % (ns, len(largo), LMIN * 1000))
# ---- 1. mechones
guia = largo[rng.random(len(largo)) < 0.11]; tr = cKDTree(ROOT[guia]); dd, gi = tr.query(ROOT[largo]); nclump = 0; P2 = P.copy()
cst = rng.uniform(0.35, 0.70, len(guia))
for i, d, g in zip(largo, dd, gi):
    G = guia[g]
    if G == i or d > 0.0028 or (DIR[i] * DIR[G]).sum() < 0.8: continue
    s = S[a[i]:b[i]]; sg = S[a[G]:b[G]]; pg = np.stack([np.interp(s, sg, P[a[G]:b[G], k]) for k in range(3)], 1)
    P2[a[i]:b[i]] = pg + (P[a[i]:b[i]] - pg) * (1 - cst[g] * s ** 1.5)[:, None]; nclump += 1
V[0::2] = P2 - HW; V[1::2] = P2 + HW; D['V'] = V
print('%d hebras juntadas en %d mechones' % (nclump, len(guia)))
# ---- 2. hebras sueltas
sel = largo[rng.random(len(largo)) < FLY]; add = {k: [] for k in ('V', 'N', 'T', 'UV', 'UV2', 'C', 'W', 'sid')}; FF = []; nv = len(V); nid = int(sid.max()) + 1
fs = sid[F[:, 0]]; assert (np.diff(fs) >= 0).all()                           # las caras de cada hebra van seguidas, en el orden de las hebras
fst = np.searchsorted(fs, sid[st]); fen = np.r_[fst[1:], len(F)]
for i in sel:
    s = S[a[i]:b[i]][:, None]; p = P2[a[i]:b[i]]; n = NS[a[i]:b[i]]; hw = HW[a[i]:b[i]]; sd = nz(hw)
    lift = rng.uniform(0.002, 0.0055) * (1.6 if rng.random() < 0.12 else 1.0); curl = rng.uniform(0.0004, 0.0016); ph = rng.uniform(0, 6.28); fr = rng.uniform(1.0, 2.6)
    q = p + n * (0.0003 + lift * s ** 1.6) + sd * (curl * np.sin(ph + fr * np.pi * s) * s + rng.normal(0, 0.0008) * s); w = hw * 0.55
    add['V'].append(np.stack([q - w, q + w], 1).reshape(-1, 3))
    for k in ('N', 'T', 'UV', 'UV2', 'C', 'W'): add[k].append(D[k][st[i]:en[i]])
    add['sid'].append(np.full(en[i] - st[i], nid)); nid += 1
    f = F[fst[i]:fen[i]]; assert f.min() >= st[i] and f.max() < en[i]; FF.append(f - st[i] + nv); nv += en[i] - st[i]
for k in add: D[k] = np.concatenate([D[k]] + add[k])
D['F'] = np.concatenate([F] + FF); D['cid'] = np.r_[D['cid'], np.full(len(sel), -1)]
print('%d hebras sueltas; total %d hebras, %d vertices, %d triangulos' % (len(sel), nid, len(D['V']), len(D['F'])))
np.savez(dst, **D)
