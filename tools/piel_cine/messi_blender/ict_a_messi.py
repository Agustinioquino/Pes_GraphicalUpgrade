# RENDER META DE MESSI, version 11 (25/12 tc7k1c). Agustin 00:54 a 00:57: "esa sonrisa no es humana", "los dientes parecen pedazos de marmol", "rehacerlo apoyandote de otra ia".
# Los gestos y los dientes dejan de salir de formulas: salen del ICT-FaceKit (USC Institute for Creative Technologies, licencia MIT, github.com/ICT-VGL/ICT-FaceKit), un modelo de caras
# hecho con escaneos de personas reales en el Light Stage: 100 formas de identidad, 53 gestos (los de ARKit / FACS), dientes, encias y lengua.
# Este archivo ajusta ese modelo a la cara de Messi del juego y deja en datos/ict_messi.npz todo lo que escena.py necesita para pasarle los gestos. Solo numpy y mathutils (anda en Blender y en bpy).
# Uso:  python ict_a_messi.py -- ict=<carpeta FaceXModel> datos=<carpeta de datos>
import os
import sys
import time

import bpy  # noqa: F401  (trae mathutils)
import numpy as np
from mathutils.bvhtree import BVHTree

A = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:] if "=" in a) if "--" in sys.argv else {}
ICT, D = A.get("ict", "/home/user/ict-vgl/ict-facekit/FaceXModel"), A.get("datos", "/tmp/bl/datos")
t0 = time.time()
# indices del propio modelo (README del ICT-FaceKit): 68 marcas tipo Multi-PIE y rangos de cada pieza
LM = [1225, 1888, 1052, 367, 1719, 1722, 2199, 1447, 966, 3661, 4390, 3927, 3924, 2608, 3272, 4088, 3443, 268, 493, 1914, 2044, 1401, 3615, 4240, 4114, 2734, 2509, 978, 4527, 4942, 4857, 1140, 2075, 1147,
      4269, 3360, 1507, 1542, 1537, 1528, 1518, 1511, 3742, 3751, 3756, 3721, 3725, 3732, 5708, 5695, 2081, 0, 4275, 6200, 6213, 6346, 6461, 5518, 5957, 5841, 5702, 5711, 5533, 6216, 6207, 6470, 5517, 5966]
N_PIEL, N_FIT, N_DENT = 11248, 14062, 21451              # cara + cabeza y cuello | + boca por dentro y cuencas | + encias, lengua y dientes
POL_PIEL, POL_BOCA, POL_FIT, POL_DENT = 11144, 13226, 14034, 21496
DIENTES = [(17039, 17229), (17230, 17415), (17416, 17606), (17607, 17729), (17730, 17894), (17895, 17990), (17991, 18066), (18067, 18142), (18143, 18218), (18219, 18294), (18295, 18390),
           (18391, 18555), (18556, 18678), (18679, 18869), (18870, 19055), (19056, 19246), (19247, 19425), (19426, 19601), (19602, 19813), (19814, 19951), (19952, 20078), (20079, 20168),
           (20169, 20262), (20263, 20348), (20349, 20434), (20435, 20528), (20529, 20618), (20619, 20745), (20746, 20883), (20884, 21095), (21096, 21271), (21272, 21450)]
# puntos de Messi marcados a mano sobre la arcilla de frente de la cara del juego (numero de marca: x, y en metros). El z sale de tirar un rayo desde adelante
MARCAS = {36: (-0.0401, 1.7033), 39: (-0.0135, 1.7023), 42: (0.0146, 1.7009), 45: (0.0398, 1.7033), 48: (-0.0226, 1.6331), 54: (0.0264, 1.6320), 51: (0.0003, 1.6399), 57: (0.0003, 1.6256),
          31: (-0.0151, 1.6588), 35: (0.0165, 1.6580)}


def leer(n, todo=False):
    V, P = [], []
    with open(os.path.join(ICT, n + ".obj")) as f:
        for li in f:
            if li.startswith("v "):
                V.append(li.split()[1:4])
            elif todo and li.startswith("f "):
                P.append([int(q.split("/")[0]) - 1 for q in li.split()[1:]])
    V = np.array(V, np.float64)
    return (V, P) if todo else V


def normales(P, G):
    n = np.zeros_like(P)
    c = np.cross(P[G[:, 1]] - P[G[:, 0]], P[G[:, 2]] - P[G[:, 0]])
    for k in range(3):
        np.add.at(n, G[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def similar(X, Y, w=None):
    """s, R, t con s R X + t = Y (Umeyama)"""
    w = np.ones(len(X)) if w is None else w
    w = w / w.sum()
    ma, mb = (X * w[:, None]).sum(0), (Y * w[:, None]).sum(0)
    a, b = X - ma, Y - mb
    U, S, Vt = np.linalg.svd((b * w[:, None]).T @ a)
    d = np.sign(np.linalg.det(U @ Vt))
    R = U @ np.diag([1, 1, d]) @ Vt
    s = (S * [1, 1, d]).sum() / (w[:, None] * a * a).sum()
    return s, R, mb - s * R @ ma


def tri(pol):
    return np.array([(p[0], p[i], p[i + 1]) for p in pol for i in range(1, len(p) - 1)], np.int32)


def catmull(V, pol, capas=()):
    """una pasada de Catmull-Clark en numpy: devuelve los puntos nuevos como mezcla lineal de los viejos (matriz de pesos en indices y valores), y los cuadrados nuevos"""
    nv, nf = len(V), len(pol)
    ar = {}
    for f, p in enumerate(pol):
        for a, b in zip(p, p[1:] + p[:1]):
            ar.setdefault((min(a, b), max(a, b)), []).append(f)
    ea = list(ar)
    ie = {e: i for i, e in enumerate(ea)}
    M = np.zeros((nv + nf + len(ea), nv))                # chico: se usa pieza por pieza
    for f, p in enumerate(pol):
        M[nv + f, p] = 1.0 / len(p)
    for i, (a, b) in enumerate(ea):
        fs = ar[(a, b)]
        if len(fs) == 2:
            M[nv + nf + i] = 0.25 * (M[nv + fs[0]] + M[nv + fs[1]])
            M[nv + nf + i, a] += 0.25
            M[nv + nf + i, b] += 0.25
        else:
            M[nv + nf + i, a] = M[nv + nf + i, b] = 0.5
    caras_de, aris_de = [[] for _ in range(nv)], [[] for _ in range(nv)]
    for f, p in enumerate(pol):
        for a in p:
            caras_de[a].append(f)
    for i, (a, b) in enumerate(ea):
        aris_de[a].append(i)
        aris_de[b].append(i)
    for v in range(nv):
        n = len(caras_de[v])
        bor = [i for i in aris_de[v] if len(ar[ea[i]]) == 1]
        if bor:                                           # borde abierto: regla de la curva
            M[v, v] = 0.75
            for i in bor:
                a, b = ea[i]
                M[v, b if a == v else a] += 0.125
        elif n:
            fila = np.zeros(nv)
            for f in caras_de[v]:
                fila += M[nv + f] / n
            for i in aris_de[v]:
                a, b = ea[i]
                fila[a] += 1.0 / n
                fila[b] += 1.0 / n
            fila = fila / n                               # (F + 2 R) / n con R = medio de las aristas
            fila[v] += (n - 3.0) / n
            M[v] = fila
        else:
            M[v, v] = 1.0
    nuevo = [(p[k], nv + nf + ie[(min(p[k], p[(k + 1) % len(p)]), max(p[k], p[(k + 1) % len(p)]))], nv + f, nv + nf + ie[(min(p[k - 1], p[k]), max(p[k - 1], p[k]))]) for f, p in enumerate(pol) for k in range(len(p))]
    return M, nuevo


print("leyendo el ICT-FaceKit de", ICT)
N0, POL = leer("generic_neutral_mesh", True)
nom = sorted(x[:-4] for x in os.listdir(ICT) if x.endswith(".obj") and x != "generic_neutral_mesh.obj")
gestos = [x for x in nom if not x.startswith("identity") and not x.startswith("Pupil") and not x.startswith("eyeLook")]
EX = np.stack([leer(x)[:N_DENT] - N0[:N_DENT] for x in gestos])
ID = np.stack([leer(x)[:N_DENT] - N0[:N_DENT] for x in nom if x.startswith("identity")])
print("  %d puntos, %d gestos, %d formas de identidad (%.1f s)" % (len(N0), len(gestos), len(ID), time.time() - t0))
M = np.load(os.path.join(D, "messi.npz"))
V, VN, F = M["piel_V"].astype(np.float64), M["piel_N"].astype(np.float64), M["piel_F"]
bvh = BVHTree.FromPolygons([tuple(p) for p in V], [tuple(int(i) for i in f) for f in F])
FN = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
FN /= np.maximum(np.linalg.norm(FN, axis=1, keepdims=True), 1e-15)
if (FN * VN[F[:, 0]]).sum() < 0:                          # la malla del juego gira al reves que sus normales
    FN = -FN


def cerca(P):
    C, Nn, Di = np.zeros_like(P), np.zeros_like(P), np.full(len(P), 9.0)
    for i, p in enumerate(P):
        r = bvh.find_nearest(tuple(p), 0.05)
        if r[0] is not None:
            C[i], Nn[i], Di[i] = r[0], FN[r[2]], r[3]
    return C, Nn, Di


# ---- 1. postura, escala y forma: superficie (punto a plano) y marcas (punto a punto)
c = (np.abs(V[:, 0]) < 0.006) & (V[:, 1] > 1.650) & (V[:, 1] < 1.690)
MARCAS[30] = tuple(V[c][V[c][:, 2].argmax()][:2])       # punta de la nariz
LI = np.array([LM[k] for k in MARCAS])
LB = np.array([bvh.ray_cast((x, y, 1.0), (0, 0, -1.0))[0] for x, y in MARCAS.values()])
POLF = POL[:POL_FIT]
TRI = tri(POL[:POL_PIEL])
vec = [set() for _ in range(N_FIT)]
for p in POLF:
    for a, b in zip(p, p[1:] + p[:1]):
        vec[a].add(b)
        vec[b].add(a)
VE = np.full((N_FIT, max(len(v) for v in vec)), -1)
for i, v in enumerate(vec):
    VE[i, :len(v)] = sorted(v)
activo = np.arange(N_FIT) < N_PIEL                       # lo de adentro (boca, cuencas) no busca superficie: sigue a sus vecinos


def suave(X, ok, n):
    X, m = X.copy(), VE >= 0
    for _ in range(n):
        s_ = (np.where(m[..., None], X[VE], 0) * ok[VE][..., None]).sum(1)
        c_ = (m * ok[VE]).sum(1)
        X = np.where((c_ > 0)[:, None], s_ / np.maximum(c_, 1)[:, None], X)
        ok = ok | (c_ > 0)
    return X


s, R, t = similar(N0[LI], LB)
al, IDc, WL = np.zeros(len(ID)), ID[:, :N_FIT], 60.0
for it in range(16):
    X = N0[:N_FIT] + np.tensordot(al, IDc, 1)
    P = s * X @ R.T + t
    PN = normales(P, TRI)
    C, CN, Di = cerca(P)
    ok = activo & (Di < (0.012 if it < 6 else 0.006)) & ((PN * CN).sum(1) > 0.55) & (P[:, 2] > 0.02)
    if it % 2 == 0:
        s, R, t = similar(np.r_[X[ok], X[LI]], np.r_[C[ok], LB], np.r_[np.ones(ok.sum()), np.full(len(LI), WL * 8)])
    else:
        J = np.einsum("kij,ij->ik", s * IDc[:, ok] @ R.T, CN[ok])
        r = ((C[ok] - P[ok]) * CN[ok]).sum(1)
        J = np.r_[J, np.transpose(s * IDc[:, LI] @ R.T, (1, 2, 0)).reshape(-1, len(al)) * np.sqrt(WL)]
        r = np.r_[r, (LB - P[LI]).ravel() * np.sqrt(WL)]
        lam = 2e-7 * ok.sum() * (4.0 if it < 6 else 1.0)
        al += np.linalg.solve(J.T @ J + lam * np.eye(len(al)), J.T @ r - lam * al)
print("ajuste: escala %.5f, superficie a %.2f mm de media, marcas a %.2f mm, forma mas fuerte %.2f desvios" % (s, 1e3 * Di[ok].mean(), 1e3 * np.linalg.norm(P[LI] - LB, axis=1).mean(), np.abs(al).max()))
X = N0[:N_FIT] + np.tensordot(al, IDc, 1)
P = s * X @ R.T + t
RIG = P.copy()                                            # ajuste sin envolver
nu = lambda a_, b_: np.exp(-((np.linalg.norm(a_[:, None] - b_[None], axis=2) / 0.02) ** 2))  # noqa: E731
P = P + nu(P, P[LI]) @ np.linalg.solve(nu(P[LI], P[LI]) + 1e-3 * np.eye(len(LI)), LB - P[LI])
# ---- 2. envoltura: lo que falta se lleva sobre la piel de Messi, parejo entre vecinos
for ns in (30, 16, 8, 4, 2, 1):
    PN = normales(P, TRI)
    C, CN, Di = cerca(P)
    ok = activo & (Di < 0.008) & ((PN * CN).sum(1) > 0.3)
    P = P + suave(np.where(ok[:, None], C - P, 0), ok.copy(), ns) * (suave(ok[:, None] * 1.0, np.ones(N_FIT, bool), 12) > 0.02)
print("envoltura: %d puntos sobre la piel, a %.3f mm de media (el 90 %% a menos de %.3f)" % (ok.sum(), 1e3 * Di[ok].mean(), 1e3 * np.percentile(Di[ok], 90)))
# triangulos que la envoltura dejo dados vuelta o estirados (adentro de la nariz, pliegues): no se usan para copiar gestos, dejaban puntos sueltos al lado de la nariz
def _n(Q):
    c = np.cross(Q[TRI[:, 1]] - Q[TRI[:, 0]], Q[TRI[:, 2]] - Q[TRI[:, 0]])
    a_ = np.linalg.norm(c, axis=1)
    return c / np.maximum(a_, 1e-15)[:, None], a_


(n1, a1), (n2, a2) = _n(RIG), _n(P)
SANO = ((n1 * n2).sum(1) > 0.45) & (a2 < 5 * a1) & (a2 > 0.12 * a1)
print("triangulos sanos para copiar gestos: %d de %d" % (SANO.sum(), len(TRI)))
# ---- 3. anillos de la boca: el ICT trae 74 columnas que dan la vuelta a la boca, del fondo (anillo -16) al borde donde se tocan los labios (7 u 8), al borde con la piel (12 a 14) y dos mas
cnt = {}
for p in POL[:9230]:
    for a, b in zip(p, p[1:] + p[:1]):
        cnt[(min(a, b), max(a, b))] = cnt.get((min(a, b), max(a, b)), 0) + 1
bd = [k for k, v in cnt.items() if v == 1]
vb = {}
for a, b in bd:
    vb.setdefault(a, []).append(b)
    vb.setdefault(b, []).append(a)
ini = min((i for i in vb if abs(N0[i, 0]) < 3 and -4.5 < N0[i, 1] < -2.5 and N0[i, 2] > 9), key=lambda i: N0[i, 0])      # lazo de la boca, empezando por la comisura derecha de el
L0, ant = [ini], -1
while True:
    sig = [k for k in vb[L0[-1]] if k != ant and k != L0[0]] if len(L0) > 1 else [max(vb[ini], key=lambda k: N0[k, 1])]      # primero hacia arriba: labio de arriba
    sig = [k for k in sig if k not in L0]
    if not sig:
        break
    ant = L0[-1]
    L0.append(sig[0])


def anillos(pol, n):
    de = {}
    for p in pol:
        for i in p:
            de.setdefault(i, []).append(p)
    G = [list(L0)]
    usado = set(L0)
    for _ in range(n):
        fila = []
        for k, i in enumerate(G[-1]):                     # el vecino de i en el anillo siguiente: comparte arista con i y no esta en el anillo
            j = [b for p in de[i] for a, b in zip(p, p[1:] + p[:1]) if a == i and b not in usado] + [a for p in de[i] for a, b in zip(p, p[1:] + p[:1]) if b == i and a not in usado]
            j = [x for x in j if x not in fila]
            fila.append(max(set(j), key=j.count))
        usado |= set(fila)
        G.append(fila)
    return G


GA, GB = anillos(POL[:9230], 15), anillos(POL[POL_PIEL:POL_BOCA], 16)
ANI = np.array(GB[:0:-1] + GA)                            # fila 0 = anillo -16; fila 16 = lazo de la boca; fila 31 = anillo 15
AN0 = 16
assert all(len(set(f)) == 74 for f in ANI), "anillos rotos"
col = lambda i: int(np.argwhere(ANI == i)[0][1])         # noqa: E731
fil = lambda i: int(np.argwhere(ANI == i)[0][0]) - AN0   # noqa: E731
cd, ci = col(LM[48]), col(LM[54])
sup = (np.arange(74) - cd) % 74 < (ci - cd) % 74
borde = np.interp(np.arange(74), *zip(*sorted((col(LM[k]), fil(LM[k])) for k in range(48, 60))), period=74)
filo = np.interp(np.arange(74), *zip(*sorted((col(LM[k]), fil(LM[k])) for k in range(60, 68))), period=74)
print("anillos de la boca: %s; comisuras en columnas %d y %d; borde con la piel en anillo %.0f (arriba) y %.0f (abajo); filo en %.0f y %.0f" % (ANI.shape, cd, ci, borde[sup].max(), borde[~sup].min(), filo[sup].max(), filo[~sup].min()))
# ---- 4. encias, lengua y dientes: misma postura y forma, corridos con la boca. Dos pasadas de subdivision (los dientes del ICT traen 76 a 212 puntos cada uno)
XD = N0[N_FIT:N_DENT] + np.tensordot(al, ID[:, N_FIT:], 1)
corr = (P - RIG)[ANI[AN0:AN0 + 9].ravel()].mean(0)        # lo que la envoltura corrio los labios
XD = s * XD @ R.T + t + corr
ED = np.einsum("kij,lj->kil", s * EX[:, N_FIT:], R)
mueve = np.flatnonzero(np.abs(ED).max((1, 2)) > 5e-4)                 # medio milimetro: por debajo es ruido de los archivos
piezas = {"encia": (14062, 17038)}
piezas.update({"d%02d" % i: r for i, r in enumerate(DIENTES)})
DEN = {}
for n_, (a, b) in piezas.items():
    pol = [[i - a for i in p] for p in POL[POL_FIT:POL_DENT] if a <= p[0] <= b]
    if n_ == "encia":                                    # son varias piezas sueltas (encia de arriba, de abajo, lengua): se subdividen juntas, quedan separadas igual
        pass
    x, e = XD[a - N_FIT:b + 1 - N_FIT], ED[mueve][:, a - N_FIT:b + 1 - N_FIT]
    for _ in range(2 if n_ != "encia" else 1):
        if len(x) > 6000:
            break
        Mx, pol = catmull(x, pol)
        x, e = Mx @ x, np.einsum("vn,knj->kvj", Mx, e)
        pol = [list(p) for p in pol]
    DEN[n_ + "_V"], DEN[n_ + "_E"], DEN[n_ + "_F"] = x.astype(np.float32), e.astype(np.float32), tri(pol)
print("dientes: %d piezas, %d puntos en total; gestos que los mueven: %s (%.1f s)" % (len(piezas) - 1, sum(len(DEN[k]) for k in DEN if k.endswith("_V") and k[0] == "d"), [gestos[i] for i in mueve], time.time() - t0))
# ---- 5. guardar
E = np.einsum("kij,lj->kil", s * EX[:, :N_FIT], R).astype(np.float32)
np.savez_compressed(os.path.join(D, "ict_messi.npz"), P=P.astype(np.float32), TRI=TRI, sano=SANO, E=E, gestos=np.array(gestos), anillos=ANI.astype(np.int32), anillo0=AN0, sup=sup, borde=borde, filo=filo,
                    escala=s, R=R, t=t, alfa=al, marcas=LB, marcas_i=LI, mueve=np.array([gestos[i] for i in mueve]), licencia="ICT-FaceKit (c) 2020 USC Institute for Creative Technologies, licencia MIT", **DEN)
print("listo: %s (%.1f MB, %.1f s)" % (os.path.join(D, "ict_messi.npz"), os.path.getsize(os.path.join(D, "ict_messi.npz")) / 1e6, time.time() - t0))
