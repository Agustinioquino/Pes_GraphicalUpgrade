# RENDER META DE MESSI (24/12 tc7k1c, Agustin: "quiero que uses toda la fuerza bruta de mi PC y que trates de dar el resultado mas realista")
# Paso 1: junta la cara del juego, las hebras aprobadas (v36c / v36e, textura v40f), la ropa y los poros del mod en archivos que lee escena.py.
# Uso: python armar_datos.py carpeta_origen carpeta_salida    (los datos del juego NO van al repo)
import os
import struct
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(RAIZ, "tools", "fox")]
import fmdl  # noqa: E402
import fpk_edit  # noqa: E402

ORI, SAL = sys.argv[1], sys.argv[2]
TEX = os.path.join(RAIZ, "package", "PES21FX", "textures")
os.makedirs(SAL, exist_ok=True)


def borroso(a, s):
    return gaussian_filter(a, (s, s) + (0,) * (a.ndim - 2))


def nz(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


# ------------------------------------------------------------------ mallas: triangulos PN (pasan por los vertices del juego y redondean)
def soldar(P, N):
    """misma normal en los vertices repetidos por la costura de la UV, para que no se abra al redondear"""
    _, inv = np.unique((P / 2e-5).round().astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    S = np.zeros((inv.max() + 1, 3))
    np.add.at(S, inv, N)
    return nz(S)[inv]


def pn(P, N, U, F, n):
    P, N, U = P.astype(np.float64), nz(N.astype(np.float64)), U.astype(np.float64)
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    na, nb, nc = N[F[:, 0]], N[F[:, 1]], N[F[:, 2]]

    def w(p, q, m):
        return ((q - p) * m).sum(-1, keepdims=True)

    b210, b120 = (2 * a + b - w(a, b, na) * na) / 3, (2 * b + a - w(b, a, nb) * nb) / 3
    b021, b012 = (2 * b + c - w(b, c, nb) * nb) / 3, (2 * c + b - w(c, b, nc) * nc) / 3
    b102, b201 = (2 * c + a - w(c, a, nc) * nc) / 3, (2 * a + c - w(a, c, na) * na) / 3
    e = (b210 + b120 + b021 + b012 + b102 + b201) / 6
    b111 = e + (e - (a + b + c) / 3) / 2
    ij = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]
    idx = {t: k for k, t in enumerate(ij)}
    V = np.empty((len(F), len(ij), 3))
    M = np.empty_like(V)
    T = np.empty((len(F), len(ij), 2))
    for k, (i, j) in enumerate(ij):
        u, v = i / n, j / n
        s = 1 - u - v
        V[:, k] = (a * s**3 + b * u**3 + c * v**3 + 3 * (b210 * s * s * u + b120 * s * u * u + b201 * s * s * v + b021 * u * u * v
                   + b102 * s * v * v + b012 * u * v * v) + 6 * b111 * s * u * v)
        M[:, k] = nz(na * s + nb * u + nc * v)
        T[:, k] = U[F[:, 0]] * s + U[F[:, 1]] * u + U[F[:, 2]] * v
    t = []
    for i in range(n):
        for j in range(n - i):
            t.append((idx[i, j], idx[i + 1, j], idx[i, j + 1]))
            if i + j < n - 1:
                t.append((idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]))
    G = (np.array(t)[None] + (np.arange(len(F)) * len(ij))[:, None, None]).reshape(-1, 3)
    V, M, T = V.reshape(-1, 3), M.reshape(-1, 3), T.reshape(-1, 2)
    _, p, inv = np.unique(np.c_[(V / 1e-6).round(), (T / 1e-5).round()].astype(np.int64), axis=0, return_index=True, return_inverse=True)
    G = inv.ravel()[G]
    G = G[(G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])]
    return V[p].astype(np.float32), M[p].astype(np.float32), T[p].astype(np.float32), G.astype(np.int32)


def mallas(blob):
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "m.fmdl")
        with open(p, "wb") as f:
            f.write(blob)
        f = fmdl.Fmdl(p)
        n, off = f.b0[4]
        mat = [f.strings[struct.unpack_from("<H", f.d, off + i * 16)[0]] for i in range(n)]
        return [(mat[m["mat"]], m) for m in fmdl.meshes(f) if m["faces"] is not None]


def juntar(ms):
    P, N, U, F, o = [], [], [], [], 0
    for m in ms:
        P.append(m["pos"])
        N.append(m["nrm"][:, :3])
        U.append(m["uv"])
        F.append(m["faces"] + o)
        o += len(m["pos"])
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(F)


def obj(p):
    V, T, F, H = [], [], [], {}
    for ln in open(p, encoding="utf-8", errors="replace"):
        s = ln.split()
        if not s:
            continue
        if s[0] == "v":
            V.append([float(x) for x in s[1:4]])
        elif s[0] == "vt":
            T.append([float(x) for x in s[1:3]])
        elif s[0] == "f":
            q = []
            for c in s[1:]:
                i = c.split("/")
                q.append(H.setdefault((int(i[0]) - 1, int(i[1]) - 1), len(H)))
            F += [[q[0], q[k], q[k + 1]] for k in range(1, len(q) - 1)]
    k = np.array(list(H))
    P, U, F = np.array(V)[k[:, 0]], np.array(T)[k[:, 1]], np.array(F)
    _, inv = np.unique((P / 2e-5).round().astype(np.int64), axis=0, return_inverse=True)
    S = np.zeros((inv.max() + 1, 3))
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for i in range(3):
        np.add.at(S, inv.ravel()[F[:, i]], fn)
    return P, nz(S)[inv.ravel()], U, F


with open(os.path.join(ORI, "_win_face.fpk"), "rb") as a:
    ents = {n.split("/")[-1]: b for n, b, _ in fpk_edit.read(a.read())["ents"]}
cara = mallas(ents["face_high.fmdl"])
P, N, U, F = juntar([m for mat, m in cara if mat == "fox_skin_mat"])
N = soldar(P, nz(N))
pV, pN, pU, pF = pn(P, N, U, F, 6)
out = dict(piel_V=pV, piel_N=pN, piel_U=np.c_[pU[:, 0], 1 - pU[:, 1]], piel_F=pF)
print("piel", len(pV), len(pF))
for mat, nom in (("eyeline_SG", "lagrima"),):
    p, n, u, f = juntar([m for a, m in cara if a == mat])
    v, m, t, g = pn(p, soldar(p, nz(n)), u, f, 4)
    out.update({nom + "_V": v, nom + "_N": m, nom + "_U": t, nom + "_F": g})
OB = os.path.join(ORI, "ropa")
for nom, fn in (("remera", "shirt_out.fmdl"), ("manga", "sleeve_short_001.fmdl"), ("cuello", "collar_038_nueva.obj")):
    if fn.endswith(".obj"):
        p, n, u, f = obj(os.path.join(OB, fn))
    else:
        with open(os.path.join(OB, fn), "rb") as a:
            p, n, u, f = juntar([m for _, m in mallas(a.read())])
        n, u = soldar(p, nz(n)), np.c_[u[:, 0], 1 - u[:, 1]]
    out.update({nom + "_V": p.astype(np.float32), nom + "_N": n.astype(np.float32), nom + "_U": u.astype(np.float32), nom + "_F": f.astype(np.int32)})
    print(nom, len(p), len(f), p.min(0).round(3), p.max(0).round(3), "uv", u.min(0).round(3), u.max(0).round(3))

br = []
for fn in ("cuerpo_u_1.fmdl", "hand_l.fmdl", "hand_r.fmdl"):
    with open(os.path.join(ORI, fn), "rb") as a:
        br += [m for mat, m in mallas(a.read()) if mat == "arm_mat"]
p, n, u, f = juntar(br)
v, m, t, g_ = pn(p, soldar(p, nz(n)), u, f, 2)
out.update(brazo_V=v, brazo_N=m, brazo_U=np.c_[t[:, 0], 1 - t[:, 1]], brazo_F=g_)
print("brazos", len(v), len(g_))

# ------------------------------------------------------------------ pelo: las hebras aprobadas, con sus pelos hijos (pelo_hijos.py)
tp = cKDTree(pV)


def armar(Z):
    """cintas de pares de vertices -> linea del medio y medio ancho"""
    st = np.flatnonzero(np.r_[True, np.diff(Z["sid"]) != 0])
    nn = (np.r_[st[1:], len(Z["sid"])] - st) // 2
    M = int(nn.max())
    j = np.minimum(np.arange(M)[None], nn[:, None] - 1)
    ix = st[:, None] + 2 * j
    V = Z["V"]
    return (V[ix] + V[ix + 1]) / 2, np.linalg.norm(V[ix + 1] - V[ix], axis=2) / 2, nn, st


def suavizar(X, nn, it):
    X = X.copy()
    M = X.shape[1]
    j = np.arange(M)[None]
    q = np.where((j >= 1) & (j < nn[:, None] - 1), np.where(j == 1, 0.25, 0.5), 0.0)[..., None]
    for _ in range(it):
        m = 0.5 * (np.roll(X, 1, 1) + np.roll(X, -1, 1))
        X = X + q * (m - X)
    f = X[np.arange(len(X)), nn - 1]
    return np.where((j < nn[:, None])[..., None], X, f[:, None])


def lineal(X, nn, f):
    """X[N,M,3] leida en la fraccion f[N,K] de cada hebra"""
    u = f * np.maximum(nn - 1, 1)[:, None]
    a = np.minimum(u.astype(int), np.maximum(nn - 2, 0)[:, None])
    t = (u - a)[..., None]
    r = np.arange(len(X))[:, None]
    return X[r, a] * (1 - t) + X[r, np.minimum(a + 1, X.shape[1] - 1)] * t


def hebras(NH=4, K=10, seed=7):
    Z = np.load(os.path.join(ORI, "strands_v36c.npz"), allow_pickle=True)
    X, HW, nn, st = armar(Z)
    X = suavizar(X, nn, 4)
    cid = Z["cid"]
    Ns = len(X)
    g = np.random.default_rng(seed)
    root = X[:, 0]
    L = np.linalg.norm(np.diff(X, axis=1), axis=-1).sum(1)
    nor = pN[tp.query(root)[1]].astype(np.float64)
    ii = cKDTree(np.c_[root, cid[:, None] * 10.0]).query(np.c_[root, cid[:, None] * 10.0], k=7)[1]
    ig = (cid[np.minimum(ii, Ns - 1)] == cid[:, None]) & (nn[ii] >= 3) & (np.abs(L[ii] - L[:, None]) < 0.35 * L[:, None])
    ii = np.where(ig, ii, np.arange(Ns)[:, None])
    p = np.repeat(np.arange(Ns), NH)
    k = np.tile(np.arange(NH), Ns)
    n = len(p)
    A, B = ii[p, 1 + g.integers(0, 3, n)], ii[p, 4 + g.integers(0, 3, n)]
    w = g.dirichlet((2.2, 1, 1), n)
    w[k == 0] = (1, 0, 0)
    am = 0.9e-3 * np.clip(L[p] / 0.03, 0.2, 1.2)[:, None]
    d1 = g.normal(size=(n, 3)) * np.where(k > 0, 0.6, 0.25)[:, None] * am
    d2 = g.normal(size=(n, 3)) * 0.3 * am
    # nacimiento: raices repartidas, mechones apretados abiertos a ~2.3 mm, borde ralo
    d8 = cKDTree(root).query(root, k=9)[0][:, 8]
    r0 = g.normal(size=(n, 3))
    r0 -= nor[p] * (r0 * nor[p]).sum(1, keepdims=True)
    gr = np.unique((root / 1.5e-3).round(), axis=0) * 1.5e-3
    dn, ni = cKDTree(gr).query(root, k=25)
    bo = np.linalg.norm(gr[ni].mean(1) - root, axis=1) / np.maximum(dn[:, -1], 1e-5)
    borde = np.clip((bo - 0.22) / 0.22, 0, 1)
    eb = borde[p]
    nc = cid.max() + 1
    ct = np.bincount(cid, minlength=nc) + 1e-9
    mc = np.stack([np.bincount(cid, root[:, q], nc) / ct for q in range(3)], 1)
    sd = np.sqrt(np.bincount(cid, ((root - mc[cid]) ** 2).sum(1), nc) / ct / 2)
    ab = np.sqrt(np.clip(2.3e-3**2 - sd[cid] ** 2, 0, None))
    r1 = g.normal(size=(Ns, 3))
    ad = nz(gr[ni].mean(1) - root)
    r1 -= nor * (r1 * nor).sum(1, keepdims=True)
    pr = (r1 * ad).sum(1, keepdims=True)
    r1 += ad * (np.abs(pr) - pr) * np.clip(borde * 3, 0, 1)[:, None]
    d0 = r0 * (0.2e-3 + 0.6 * np.clip(1.4e-3 - d8, 0, None)[p] + 0.2e-3 * eb)[:, None] + (r1 * ab[:, None])[p]
    hc = np.array([-0.0061, 1.7846, -0.0045]) - root
    mv = (g.random(n) * np.clip((0.016 - np.linalg.norm(hc, axis=1)) / 0.006, 0, 1)[p])[:, None] * hc[p]
    d0 += mv - nor[p] * (mv * nor[p]).sum(1, keepdims=True)
    pa = (k > 0) & (g.random(n) < 0.08)
    d1 += nor[p] * (pa * g.uniform(1.0, 5.0, n) * 1e-3 * np.clip(L[p] / 0.03, 0.3, 1.0))[:, None]
    ll = np.where(k > 0, 1 - 0.30 * g.random(n) ** 1.5, 1.0)
    fl = X[np.arange(Ns), nn - 1] - root
    fl = nz(fl - nor * (fl * nor).sum(1, keepdims=True))
    co = np.clip((0.035 - L) / 0.015, 0, 1)[p]
    la = np.cross(nor, fl)
    de = cKDTree(root[bo > 0.33]).query(root)[0]
    dt = (fl[p] * g.normal(size=(n, 1)) + la[p] * g.normal(size=(n, 1))) * (3e-3 * np.minimum(1, L[p] / 0.010) * (0.3 + 0.7 * co)
                                                                          * np.clip(de[p] / 7.5e-3 - 0.2, 0, 1))[:, None]
    ll *= 1 - 0.25 * co * g.random(n)
    un = np.clip((root[:, 1] - 1.640) / 0.016, 0, 1)
    un = np.where(root[:, 2] < 0.02, un * un * (3 - 2 * un), 1.0)[p]
    ll *= 0.5 + 0.5 * un
    vive = g.random(n) < 0.08 + 0.92 * un
    up = np.clip((root[:, 1] - 1.688) / 0.040, 0, 1)
    up = (1 - (1 - up * up * (3 - 2 * up)) * np.clip((root[:, 2] - 0.045) / 0.015, 0, 1) * (np.abs(root[:, 0]) > 0.055))[p]
    ll *= 1 - 0.6 * (1 - up) * g.random(n)
    vive &= g.random(n) < 0.45 + 0.55 * up
    vive &= ~((eb > 0.3) & (g.random(n) < 0.35))
    f = np.linspace(0, 1, K)[None] * ll[:, None]
    fa = g.uniform(0, 6.28, n)[:, None]
    w = w[..., None, None]
    ju = (1 - 0.4 * f)[..., None]
    wa, wb = w[:, 1] * ju, w[:, 2] * ju
    Y = lineal(X[p], nn[p], f) * (1 - wa - wb) + lineal(X[A], nn[A], f) * wa + lineal(X[B], nn[B], f) * wb
    Y += (f * (0.6 + 0.4 * np.sin(4 * f + fa)))[..., None] * d1[:, None] + (f * np.sin(7 * f + 1.7 * fa))[..., None] * d2[:, None]
    Y += (1 - np.linspace(0, 1, K)[None, :, None]) * d0[:, None] + dt[:, None]
    # radio real de un pelo: 55 a 95 micrones de diametro; el borde y las puntas, mas finos
    r = 38e-6 * np.exp(g.normal(0, 0.18, n)) * (1 - 0.25 * eb) * (0.8 + 0.2 * un)
    return Y[vive].astype(np.float32), r[vive].astype(np.float32)


H, hr = hebras(int(os.environ.get("HIJOS", "4")))
out.update(pelo_X=H, pelo_R=hr)
print("pelo", H.shape, "diametro medio %.0f micrones" % (hr.mean() * 2e6))

Z = np.load(os.path.join(ORI, "fill_v36e.npz"), allow_pickle=True)
X, HW, nn, st = armar(Z)
kd = Z["kind"][st]
g = np.random.default_rng(21)
raiz = X[:, 0]
cab = cKDTree(np.r_[H[:, 0], raiz[kd == 1]])
for nom, tipos, K, rad in (("barba", (0,), 6, 42e-6), ("nuca", (1,), 5, 32e-6), ("ceja", (2,), 6, 33e-6), ("pestana", (3,), 7, 40e-6), ("pelusa", (4, 5), 5, 9e-6)):
    q = np.flatnonzero(np.isin(kd, tipos))
    if nom == "barba":      # menton tupido, cachete ralo (fotos 2026)
        me = q[(np.abs(raiz[q, 0]) < 0.034) & (raiz[q, 1] < 1.655 - 0.018)]
        q = np.r_[q, me]
    if nom == "nuca":
        q = np.repeat(q, 3)
    n = len(q)
    lar = np.ones(n)
    viv = np.ones(n, bool)
    r = rad * np.exp(g.normal(0, 0.2, n))
    if nom in ("barba", "ceja"):
        paso, l_ = (1.5e-3, 9e-3) if nom == "barba" else (0.8e-3, 1.1e-3)
        p = raiz[q]
        gr = np.unique((p / paso).round(), axis=0) * paso
        dn, ni = cKDTree(gr).query(gr, k=25)
        bd = gr[np.linalg.norm(gr[ni].mean(1) - gr, axis=1) / dn[:, -1] > 0.35]
        if nom == "barba":
            bd = bd[cab.query(bd)[0] > 8e-3]
        u = np.clip(cKDTree(bd).query(p)[0] / (np.where(np.abs(p[:, 0]) < 0.030, 3e-3, l_) if nom == "barba" else l_), 0, 1)
        u = u * u * (3 - 2 * u)
        viv &= g.random(n) < 0.25 + 0.75 * u
        lar *= 0.45 + 0.55 * u
        lar *= np.clip(np.exp(g.normal(-0.15, 0.30, n)), 0.4, 1.3)
        r *= 0.7 + 0.3 * u
        if nom == "ceja":
            viv &= g.random(n) < 0.85
    if nom == "nuca":
        un = np.clip((raiz[q, 1] - 1.640) / 0.016, 0, 1)
        un = np.where(raiz[q, 2] < 0.02, un * un * (3 - 2 * un), 1.0)
        lar *= 0.5 + 0.5 * un
        viv &= g.random(n) < 0.08 + 0.92 * un
        v = np.clip((raiz[q, 1] - 1.688) / 0.040, 0, 1)
        v = 1 - (1 - v * v * (3 - 2 * v)) * np.clip((raiz[q, 2] - 0.045) / 0.015, 0, 1) * (np.abs(raiz[q, 0]) > 0.055)
        lar *= 0.45 + 0.55 * v
        viv &= g.random(n) < 0.45 + 0.55 * v
    f = np.repeat(np.linspace(0, 1, K)[None], n, 0) * np.minimum(lar, 1)[:, None]
    Y = lineal(X[q], nn[q], f)
    Y = Y[:, :1] + (Y - Y[:, :1]) * np.maximum(lar, 1)[:, None, None]
    if nom in ("barba", "nuca"):
        no = pN[tp.query(raiz[q])[1]]
        t = g.normal(size=(n, 3)) * (0.35e-3 if nom == "barba" else 0.5e-3)
        Y += (t - no * (t * no).sum(1, keepdims=True))[:, None]
        Y += (np.linspace(0, 1, K)[None, :, None] ** 2) * (g.normal(size=(n, 3)) * 0.10 * np.linalg.norm(Y[:, -1] - Y[:, 0], axis=1)[:, None])[:, None]
    # ninguna raiz flotando: baja hasta la piel
    d, i = tp.query(Y[:, 0])
    al = ((Y[:, 0] - pV[i]) * pN[i]).sum(1)
    if nom != "pestana":
        Y -= (pN[i] * np.clip(al + 0.15e-3, 0, 2e-3)[:, None])[:, None]
    out.update({nom + "_X": Y[viv].astype(np.float32), nom + "_R": r[viv].astype(np.float32)})
    print(nom, viv.sum(), "largo medio %.1f mm" % (np.linalg.norm(np.diff(Y[viv], axis=1), axis=2).sum(1).mean() * 1e3))
pel = {k: v for k, v in out.items() if k.startswith("pelo_")}
np.savez_compressed(os.path.join(SAL, "pelo.npz"), **pel)
np.savez_compressed(os.path.join(SAL, "messi.npz"), **{k: v for k, v in out.items() if k not in pel})


# ------------------------------------------------------------------ texturas
def guardar(n, a, m=None):
    Image.fromarray(a, m).save(os.path.join(SAL, n), compress_level=3)


im = np.asarray(Image.open(os.path.join(ORI, "face_bsm_v40f.png")).convert("RGB"))
guardar("cara_color.png", im)
srm = np.asarray(Image.open(os.path.join(ORI, "face_srm.png")).convert("RGB")).astype(np.float32) / 255
nr = np.asarray(Image.open(os.path.join(ORI, "face_nrm.png")).convert("RGB")).astype(np.float32) / 255 * 2 - 1
# donde el mapa viejo trae pelo dibujado (barba, cejas, cabeza) queda solo la forma suave: el pelo ahora es de verdad
pelo = np.clip((borroso(srm[..., 1], 9) - 0.72) / 0.08, 0, 1)[..., None]
nx = nr[..., :2]
suave = borroso(nx, 7)
nx = nx * (1 - pelo) + suave * pelo
z = np.sqrt(np.clip(1 - (nx**2).sum(-1), 0.05, 1))
guardar("cara_normal.png", ((np.dstack([nx, z]) * 0.5 + 0.5) * 255 + 0.5).clip(0, 255).astype(np.uint8))
ro = srm[..., 1]
piel = pelo[..., 0] < 0.05
med = np.median(ro[piel])
ro = 0.42 + (borroso(ro, 2) - med) * 0.55
ro = ro * (1 - pelo[..., 0]) + 0.46 * pelo[..., 0]
guardar("cara_rugosidad.png", (ro.clip(0.26, 0.62) * 255).astype(np.uint8))


# poros del mod: de normal a altura (el mosaico se repite, asi que se integra exacto con Fourier)
def altura(n):
    """hacia afuera de la piel = positivo; el alfa del mosaico es cuanto se hunde el poro"""
    a = np.asarray(Image.open(os.path.join(TEX, n + ".dds")).convert("RGBA")).astype(np.float64) / 255
    x, y = a[..., 0] * 2 - 1, a[..., 1] * 2 - 1
    s = len(x)
    k = np.fft.fftfreq(s) * 2 * np.pi
    kx, ky = np.meshgrid(k, k)
    d = kx**2 + ky**2
    d[0, 0] = 1
    h = np.real(np.fft.ifft2((-1j * kx * np.fft.fft2(-x) - 1j * ky * np.fft.fft2(-y)) / d))
    hueco = a[..., 3]
    if np.corrcoef(h.ravel(), hueco.ravel())[0, 1] > 0:
        h = -h
    return h - h.mean()


for n in ("pores_round", "pores_large", "forehead", "crepe", "lips", "neck"):
    h = altura("pes_skin_" + n)
    e = np.percentile(np.abs(h), 99.8)
    print("poro", n, "altura p99.8 = %.2f pixeles = %.3f mm" % (e, e * 20 / 1024))
    guardar("poro_%s.png" % n, ((h / e * 0.5 + 0.5).clip(0, 1) * 65535).astype(np.uint16))
h = altura("pes_knit_normal")
guardar("tela_punto.png", ((h / np.percentile(np.abs(h), 99.8) * 0.5 + 0.5).clip(0, 1) * 65535).astype(np.uint16))
g1, g2 = [np.asarray(Image.open(os.path.join(TEX, n + ".dds")).convert("RGBA")).astype(np.float32) / 255 for n in ("pes_face_pores", "pes_face_pores2")]
rem = np.ones(g1.shape[:2], np.float32)
wL = 1 - g2[..., 3]
rem = rem - wL
wN = g2[..., 2] * rem
rem = rem - wN
wC = g1[..., 3] * rem
rem = rem - wC
wF = np.clip(g2[..., 0] + 0.5 * g2[..., 1], 0, 1) * rem
rem = rem - wF
wG = np.clip(g1[..., 1] + 0.5 * g2[..., 1], 0, 1) * rem
wR = np.maximum(rem - wG, 0)
guardar("peso_a.png", (np.dstack([wR, wG, wF]) * 255).astype(np.uint8))
guardar("peso_b.png", (np.dstack([wC, wL, wN]) * 255).astype(np.uint8))
for a, b in (("iris_messi_1024.png", "iris.png"), ("arm_bsm_messi_nuevo.png", "brazo_color.png"), ("k7a611c691e23_bsm_4k.dds", "kit_color.png")):
    Image.open(os.path.join(ORI, a)).convert("RGB").save(os.path.join(SAL, b), compress_level=3)
