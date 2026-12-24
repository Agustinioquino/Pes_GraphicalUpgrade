# RENDER META DE MESSI (24/12 tc7k1c) version 4: barba, flequillo y costados calcados de las fotos reales que paso Agustin. Ejes del juego (y arriba), metros.
# La barba vieja eran 33 mil pelos finos (0.08 mm), cortos (3.8 mm) y acostados: de lejos se leia como piel pintada de marron. La barba de verdad tiene 40 a 70 pelos
# por cm2, de 0.10 a 0.15 mm, que salen 30 a 50 grados de la piel, se curvan y cambian de color de uno a otro (castaño oscuro, dorado, alguna cana).
import numpy as np
from mathutils.kdtree import KDTree

import clima as cl


def _n(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _kd(P):
    k = KDTree(len(P))
    for i, v in enumerate(P):
        k.insert(v, i)
    k.balance()
    return k


def _ruido(P, g, ondas):
    return sum(np.sin((P @ g.normal(size=3)) * k + g.uniform(0, 6.28)) for k in ondas) / len(ondas)


def sembrar(V, F, N, w, cuantos, g):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    a = np.linalg.norm(fn, axis=1) * w
    i = g.choice(len(F), cuantos, p=a / a.sum())
    b = g.dirichlet((1, 1, 1), cuantos)
    return (V[F[i]] * b[..., None]).sum(1), _n((N[F[i]] * b[..., None]).sum(1)), i


def barba(V, F, N, X0, por_cm2=78.0, largo=1.0, semilla=31):
    """pelos nuevos sembrados donde el modelo ya tenia barba, mas la patilla que la une con el pelo y pelos sueltos en el borde de la mejilla.
    Devuelve X (n, 9, 3), radio, melanina por pelo y rojez por pelo"""
    g = np.random.default_rng(semilla)
    V, N = V.astype(np.float64), N.astype(np.float64)
    c = V[F].mean(1)
    cerca = np.flatnonzero((c[:, 1] > 1.525) & (c[:, 1] < 1.725) & (c[:, 2] > 0.045))
    R0, D0 = X0[:, 0].astype(np.float64), _n((X0[:, -1] - X0[:, 0]).astype(np.float64))
    L0 = np.linalg.norm(np.diff(X0, axis=1), axis=2).sum(1)
    s = g.permutation(len(R0))[:9000]                 # con 9 mil raices alcanza para saber donde hay barba
    kd = _kd(R0[s])
    esc = len(R0) / len(s)
    w = np.zeros(len(F))
    for j in cerca:
        p = c[j]
        n = len(kd.find_range(p, 0.0042)) * esc / 0.554          # pelos por cm2 que habia aca
        x = min(n / 190.0, 1.0)
        if x < 0.4:
            d = kd.find(p)[2]
            if p[1] > 1.612 and abs(p[0]) > 0.040:                # borde de la mejilla: se pierde de a poco, no termina en una linea
                x = max(x, 0.16 * np.exp(-((d / 0.007) ** 2)))
        if abs(p[0]) > 0.060 and 1.645 < p[1] < 1.722:            # patilla
            x = max(x, 0.85 * np.exp(-(((p[2] - (0.094 + (p[1] - 1.69) * 0.05)) / 0.0085) ** 2)))
        w[j] = x
    w *= np.clip(1.0 + 0.55 * _ruido(c, g, (260, 420, 700)), 0.25, 1.7)
    ar = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2
    cuantos = int((ar * w).sum() * 1e4 * por_cm2)
    P, n, _ = sembrar(V, F, N, w, cuantos, g)
    k0 = np.array([[q[1] for q in kd.find_n(p, 5)] for p in P])
    d = _n(D0[s][k0].mean(1))
    L = np.median(L0[s][k0], 1)
    pat = (np.abs(P[:, 0]) > 0.060) & (P[:, 1] > 1.645)
    d[pat] = _n(np.array([0, -1.0, 0.12]) + g.normal(0, 0.12, (pat.sum(), 3)))
    d = _n(d - n * (d * n).sum(1, keepdims=True))                 # acostado: solo la direccion del peinado
    lat = np.cross(n, d)
    d = _n(d + lat * g.normal(0, 0.42, (len(P), 1)))
    lat = np.cross(n, d)
    baja = P[:, 1] < 1.600                                        # abajo del menton y mandibula: mas largo y mas oscuro
    bigote = (np.abs(P[:, 0]) < 0.036) & (P[:, 1] > 1.636) & (P[:, 1] < 1.662)
    L = np.clip(L * 1.55, 0.0036, 0.0088) * np.where(pat, 0.95, 1.0) * np.where(bigote, 1.25, 1.0) * np.exp(g.normal(0, 0.27, len(P))) * largo
    L = np.clip(L, 0.0016, 0.0125)
    K = 9
    u = np.linspace(0, 1, K)
    sale = np.radians(g.normal(40, 11, len(P)).clip(12, 68))[:, None]      # grados que se levanta de la piel en la raiz; hacia la punta se acuesta
    a = sale * (1 - 0.72 * u[None] ** 0.8)
    giro = g.normal(0, 0.75, (len(P), 1)) * u[None]               # cada pelo dobla para su lado
    t = np.cos(a)[..., None] * (np.cos(giro)[..., None] * d[:, None] + np.sin(giro)[..., None] * lat[:, None]) + np.sin(a)[..., None] * n[:, None]
    t += np.array([0, -0.20, 0]) * u[None, :, None]
    t = _n(t)
    X = P[:, None] + np.concatenate([np.zeros((len(P), 1, 3)), np.cumsum((t[:, 1:] + t[:, :-1]) / 2, axis=1)], 1) * (L / (K - 1))[:, None, None]
    f1, f2 = g.uniform(3, 8, (len(P), 1)), g.uniform(0, 6.28, (len(P), 1))
    X += (np.sin(f1 * u[None] + f2)[..., None] - np.sin(f2)[..., None]) * lat[:, None] * (0.00030 * g.random((len(P), 1)) * u[None])[..., None]
    X = cl.mojar(X.astype(np.float32), len(P) // 5, 0.42, semilla + 1)      # de a 3 a 6 se juntan en la punta
    r = np.clip(np.exp(g.normal(np.log(5.6e-5), 0.22, len(P))), 3.2e-5, 8.5e-5) * np.where(pat, 0.85, 1.0)
    # color: mezcla de tres pelos. En las fotos al sol los de la mejilla y la mandibula son dorados; bigote, mosca y abajo del menton, castaños oscuros
    mosca = (np.abs(P[:, 0]) < 0.014) & (P[:, 1] > 1.598) & (P[:, 1] < 1.622)
    q = np.where(baja & (P[:, 2] < 0.150), 0.62, np.where(bigote | mosca, 0.58, np.where(pat, 0.55, 0.34)))
    z = g.random(len(P))
    osc, cana = z < q, z > 0.985
    mel = np.where(osc, g.normal(0.66, 0.06, len(P)), g.normal(0.43, 0.08, len(P)))
    roj = np.where(osc, 0.42, 0.62)
    mel, roj = np.where(cana, 0.08, mel), np.where(cana, 0.3, roj)
    return X.astype(np.float32), r.astype(np.float32), mel.clip(0.05, 0.9).astype(np.float32), roj.astype(np.float32)


def peinar(X, R, V, N, semilla=41):
    """el pelo del modelo es una capa peinada pareja: parecia un casco. Dos niveles de mechones, flequillo cortado a tijera (cada mechon termina en otro lado), costados
    cortos que salen de la cabeza y pelos sueltos. Devuelve X, radio y melanina por pelo"""
    g = np.random.default_rng(semilla)
    X, K = X.astype(np.float64).copy(), X.shape[1]
    u = np.linspace(0, 1, K)
    p = X[:, 0]
    s = _kd(V[(V[:, 1] > 1.63)])
    n = N[V[:, 1] > 1.63][np.array([s.find(q)[1] for q in p])].astype(np.float64)
    c = g.choice(len(X), 2600, replace=False)
    j = np.array([_i for _i in (lambda kd: [kd.find(q)[1] for q in p])(_kd(p[c]))])
    por = lambda a, b: g.uniform(a, b, len(c))[j]                 # un valor por mechon  # noqa: E731
    costado = np.clip((np.abs(p[:, 0]) - 0.052) / 0.012, 0, 1) * np.clip((1.785 - p[:, 1]) / 0.03, 0, 1)
    frente = np.clip((p[:, 2] - 0.085) / 0.03, 0, 1) * (1 - costado)
    # largo: el mechon manda y cada pelo varia un poco
    corte = 1 - frente * por(0.0, 0.42) - costado * (0.30 + por(0.0, 0.25)) - 0.16 * g.random(len(X))
    k = np.clip(corte, 0.25, 1)[:, None] * u[None] * (K - 1)
    i = np.clip(k.astype(int), 0, K - 2)
    a = np.take_along_axis(X, np.repeat(i[..., None], 3, 2), 1)
    b = np.take_along_axis(X, np.repeat(i[..., None] + 1, 3, 2), 1)
    X = a + (b - a) * (k - i)[..., None]
    L = np.linalg.norm(X[:, -1] - X[:, 0], axis=1)
    lado = _n(np.cross(n, _n(X[:, -1] - X[:, 0])))
    # cada mechon gira y se levanta un poco; los costados, bastante
    al = (costado * (0.30 + por(-0.10, 0.25)) + frente * por(-0.05, 0.22) + 0.05 * g.random(len(X))) * L
    la = (por(-0.16, 0.16) * (1 + 0.8 * frente) + g.normal(0, 0.07, len(X))) * L
    X += (n * al[:, None])[:, None] * u[None, :, None] ** 0.9 + (lado * la[:, None])[:, None] * u[None, :, None] ** 1.4
    X = cl.mojar(X.astype(np.float32), 5200, 0.60, semilla + 1).astype(np.float64)
    X = cl.mojar(X.astype(np.float32), 1500, 0.30, semilla + 2).astype(np.float64)
    su = g.random(len(X)) < 0.035                                # sueltos: los que se ven a contraluz en el borde de la cabeza
    X[su] += (_n(n[su] * 0.8 + g.normal(0, 0.6, (su.sum(), 3))) * (L[su] * g.uniform(0.15, 0.45, su.sum()))[:, None])[:, None] * u[None, :, None] ** 1.3
    mel = 0.72 + por(-0.06, 0.06) + g.normal(0, 0.05, len(X)) - 0.05 * costado
    mel = np.where(g.random(len(X)) < 0.012 * (1 + costado), 0.15, mel)      # alguna cana, mas en los costados
    return X.astype(np.float32), (R * g.uniform(0.9, 1.25, len(R))).astype(np.float32), mel.clip(0.05, 0.95).astype(np.float32)
