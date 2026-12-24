# RENDER META DE MESSI (24/12 tc7k1c): gotas de sudor o de lluvia sobre la piel, hilos que corren, pelo mojado y lluvia cayendo. Ejes del juego (y arriba), metros.
import numpy as np
from mathutils.kdtree import KDTree


def _kd(P):
    k = KDTree(len(P))
    for i, v in enumerate(P):
        k.insert(v, i)
    k.balance()
    return k


def _lado(M, K, luz):
    """donde cae cada punto del agua respecto del sol, en el plano de la piel: x = -1 del lado del sol, 1 del lado opuesto; con esto escena.py dibuja la luz que la gota junta"""
    s = np.asarray(luz, float) - K * (K @ np.asarray(luz, float))[..., None]
    s /= np.maximum(np.linalg.norm(s, axis=-1, keepdims=True), 1e-6)
    return np.stack([-(M * s).sum(-1), (M * np.cross(K, s)).sum(-1)], -1)


def _peso(P, N, ojos, tipo):
    """donde puede haber gotas: nada sobre el ojo, la boca ni el cuero cabelludo; el sudor junta en frente, sienes, nariz, bigote y cuello"""
    x, y, z = P.T
    w = np.ones(len(P))
    for q in ojos:
        w *= np.hypot(np.abs(x - q[0]) / 0.020, (y - q[1]) / 0.013) > 1
    w *= ~((np.abs(x) < 0.034) & (np.abs(y - 1.632) < 0.011))
    w *= (y > 1.50) & (z > -0.01 + (1.70 - y) * 0.1)
    w *= ~((y < 1.66) & (np.abs(x) < 0.03) & (z < 0.135) & (y > 1.60))            # adentro de la boca
    w *= ~((np.abs(x) < 0.017) & (np.abs(y - 1.662) < 0.009) & (N[:, 1] < -0.1))      # fosas nasales
    if tipo == "sudor":
        w *= 0.25 + 1.6 * (y > 1.725) + 1.2 * ((np.abs(x) > 0.045) & (y > 1.69)) + 1.0 * ((np.abs(x) < 0.02) & (y > 1.66) & (y < 1.70)) + 1.3 * ((np.abs(x) < 0.025) & (np.abs(y - 1.650) < 0.008)) + 0.6 * (y < 1.57)
    else:
        w *= 0.35 + np.clip(N[:, 1] + 0.6, 0, 1.4)            # la lluvia pega mas donde la cara mira para arriba
    return w


def gotas(V, F, N, ojos, tipo, cuantas, r0, r1, luz, semilla=3):
    g = np.random.default_rng(semilla)
    c = V[F].mean(1)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    ar = np.linalg.norm(fn, axis=1)
    w = _peso(c, N[F].mean(1), ojos, tipo) * ar
    # no parejo: manchones de 1 a 2 cm con muchas y otros casi secos
    q = sum(np.sin((c @ g.normal(size=3)) * k + g.uniform(0, 6.28)) for k in (90, 140, 210, 300))
    w *= np.clip(0.5 + 0.45 * q, 0.03, None)
    i = g.choice(len(F), cuantas, p=w / w.sum())
    b = g.dirichlet((1, 1, 1), cuantas)
    P = (V[F[i]] * b[..., None]).sum(1)
    n = (N[F[i]] * b[..., None]).sum(1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    r = np.exp(g.uniform(np.log(r0), np.log(r1), cuantas) - np.abs(g.normal(0, 0.25, cuantas)))
    o = np.argsort(-r)                              # si dos se tocan queda la grande
    kd, si = _kd(P), []
    viva = np.ones(cuantas, bool)
    for j in o:
        if viva[j]:
            si.append(j)
            for _, t, d in kd.find_range(P[j], r[j] * 2.2):
                if t != j and d < (r[j] + r[t]) * 1.05:
                    viva[t] = False
    P, n, r = P[si], n[si], r[si]
    baja = np.array([0, -1.0, 0]) - n * (-n[:, 1:2])
    s = np.linalg.norm(baja, axis=1, keepdims=True)
    a = np.where(s > 0.05, baja / np.maximum(s, 1e-6), np.cross(n, [1.0, 0, 0]))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    l = np.cross(n, a)
    A, B = 9, 20
    al, be = np.meshgrid(np.linspace(0, np.pi / 2 * 1.12, A), np.linspace(0, 2 * np.pi, B, endpoint=False), indexing="ij")
    ca, sa = np.cos(al).ravel(), np.sin(al).ravel()
    cb, sb = np.cos(be).ravel(), np.sin(be).ravel()
    estira = 1 + np.clip(r / r1, 0, 1) * 0.35 * s[:, 0]                 # las grandes se descuelgan
    borde = 1 + 0.10 * np.sin(2 * be.ravel()[None] + g.uniform(0, 6.28, (len(P), 1))) + 0.06 * np.sin(3 * be.ravel()[None] + g.uniform(0, 6.28, (len(P), 1)))
    X = (P[:, None] + (r * estira)[:, None, None] * (sa * cb * borde)[..., None] * a[:, None] + r[:, None, None] * (sa * sb * borde)[..., None] * l[:, None]
         + (r * 0.62)[:, None, None] * ca[None, :, None] * n[:, None])
    M = (sa * cb)[None, :, None] * a[:, None] + (sa * sb)[None, :, None] * l[:, None] + (ca / 0.62)[None, :, None] * n[:, None]
    f = []
    for u in range(A - 1):
        for v in range(B):
            p, q_ = u * B + v, u * B + (v + 1) % B
            f += [[p, p + B, q_ + B], [p, q_ + B, q_]]
    f = np.array(f)
    G = (f[None] + np.arange(len(P))[:, None, None] * A * B).reshape(-1, 3)
    M /= np.linalg.norm(M, axis=2, keepdims=True)
    U = _lado(M, np.repeat(n[:, None], M.shape[1], 1), luz)
    return X.reshape(-1, 3).astype(np.float32), G.astype(np.int32), M.reshape(-1, 3).astype(np.float32), U.reshape(-1, 2)


def hilos(V, N, ojos, tipo, cuantos, ancho, luz, semilla=5):
    """gotas que corren: siguen la piel hacia abajo, con la cabeza gorda y la cola fina"""
    g = np.random.default_rng(semilla)
    kd = _kd(V)
    w = _peso(V, N, ojos, tipo) * (V[:, 1] > 1.60)
    X, G, M, U, base = [], [], [], [], 0
    for i in g.choice(len(V), cuantos, p=w / w.sum()):
        p, cam, nor = V[i].astype(float), [], []
        for paso in range(int(g.integers(14, 60))):
            v = [k for _, k, _ in kd.find_n(p, 8)]
            n = N[v].mean(0)
            n /= np.linalg.norm(n)
            p = p - n * ((p - V[v].mean(0)) @ n)
            if min(np.hypot((p[0] - q[0]) / 0.021, (p[1] - q[1]) / 0.014) for q in ojos) < 1 or (abs(p[0]) < 0.034 and abs(p[1] - 1.632) < 0.012):
                break
            cam.append(p.copy())
            nor.append(n)
            d = np.array([0, -1.0, 0]) + g.normal(0, 0.22, 3)
            d -= n * (d @ n)
            if np.linalg.norm(d) < 0.15:
                break
            p = p + d / np.linalg.norm(d) * 0.0009
        if len(cam) < 10:
            continue
        C, K = np.array(cam), np.array(nor)
        for _ in range(3):
            C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        S = np.cross(T, K)
        S /= np.linalg.norm(S, axis=1, keepdims=True)
        u = np.linspace(0, 1, len(C))
        an = ancho * g.uniform(0.7, 1.3) * (0.25 + 0.30 * u + 0.75 * np.exp(-(((u - 0.93) / 0.05) ** 2))) * np.clip((1 - u) / 0.04, 0.05, 1) ** 0.5 * np.clip(u / 0.1, 0.05, 1)
        an *= 1 + 0.18 * np.sin(u * 40 + g.uniform(0, 6))
        a = np.linspace(-0.12, np.pi + 0.12, 11)
        X.append((C[:, None] + an[:, None, None] * (np.cos(a)[None, :, None] * S[:, None] + 0.55 * np.sin(a)[None, :, None] * K[:, None])).reshape(-1, 3))
        m = np.cos(a)[None, :, None] * S[:, None] + np.sin(a)[None, :, None] / 0.55 * K[:, None]
        m /= np.linalg.norm(m, axis=2, keepdims=True)
        M.append(m.reshape(-1, 3))
        U.append(_lado(m, np.repeat(K[:, None], m.shape[1], 1), luz).reshape(-1, 2) * [1, 0.4])
        r, c = np.meshgrid(np.arange(len(C) - 1), np.arange(10), indexing="ij")
        q = (r * 11 + c).ravel() + base
        G += [np.stack([q, q + 1, q + 12], -1), np.stack([q, q + 12, q + 11], -1)]
        base += len(C) * 11
    return np.concatenate(X).astype(np.float32), np.concatenate(G).astype(np.int32), np.concatenate(M).astype(np.float32), np.concatenate(U)


def mojar(X, mechones, fuerza, semilla=7):
    """pelo mojado: los pelos vecinos se pegan en mechones, mas hacia la punta"""
    g = np.random.default_rng(semilla)
    c = g.choice(len(X), min(mechones, len(X)), replace=False)
    kd = _kd(X[c, 0])
    j = np.array([kd.find(p)[1] for p in X[:, 0]])
    u = np.linspace(0, 1, X.shape[1])[None, :, None] ** 1.3
    k = fuerza * g.uniform(0.75, 1.0, (len(X), 1, 1))
    largo = np.linalg.norm(X[:, -1] - X[:, 0], axis=1) / np.maximum(np.linalg.norm(X[c[j], -1] - X[c[j], 0], axis=1), 1e-4)
    meta = X[c[j]][:, :1] + (X[c[j]] - X[c[j]][:, :1]) * np.clip(largo, 0.5, 1.3)[:, None, None]
    return (X + (meta - X) * u * k).astype(np.float32)


def lluvia(centro, hacia_camara, cuantas, semilla=11):
    """trazos de lluvia: 8 m/s con obturador 1/250 = 3 cm, algo inclinados por el viento"""
    g = np.random.default_rng(semilla)
    d = np.array([0.10, -1.0, 0.04])
    d /= np.linalg.norm(d)
    lado = np.cross([0, 1.0, 0], hacia_camara)
    prof = g.uniform(-2.5, 1.6, cuantas)
    p = centro + hacia_camara * prof[:, None] + lado * g.uniform(-0.5, 0.5, cuantas)[:, None] * 1.0 + np.array([0, 1.0, 0]) * g.uniform(-0.32, 0.32, cuantas)[:, None]
    p = p[np.linalg.norm((p - centro) * [1, 0.3, 1], axis=1) > 0.16]
    l = g.uniform(0.022, 0.036, len(p))
    r = g.uniform(0.00025, 0.00055, len(p))
    return np.stack([p, p + d * (l * 0.5)[:, None], p + d * l[:, None]], 1).astype(np.float32), r.astype(np.float32)


def pestanas(X, R, semilla=9):
    """las del juego eran un peine: todas iguales y separadas igual. Largos distintos, de a 2 a 4 juntas en la punta, y punta fina"""
    g = np.random.default_rng(semilla)
    X = X.copy()
    abajo = X[:, -1, 1] < X[:, 0, 1] - 0.0005
    u = np.linspace(0, 1, X.shape[1])[None, :, None]
    for lado in (-1, 1):
        for ab in (True, False):
            s = np.flatnonzero((np.sign(X[:, 0, 0]) == lado) & (abajo == ab))
            s = s[np.argsort(X[s, 0, 0])]
            i = 0
            while i < len(s):
                n = int(g.integers(1, 5))
                q = s[i:i + n]
                m = X[q].mean(0, keepdims=True)
                X[q] += (m - X[q]) * u**1.5 * g.uniform(0.25, 0.75)
                i += n
    e = np.where(abajo, g.uniform(0.45, 0.85, len(X)), g.uniform(0.70, 1.05, len(X)))[:, None, None]
    X = X[:, :1] + (X - X[:, :1]) * e
    X += np.cumsum(g.normal(0, 0.00005, X.shape), axis=1) * u
    return X.astype(np.float32), (R * np.where(abajo, 0.75, 1.05)).astype(np.float32)
