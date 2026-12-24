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


def borde_cuello(P, ancho=0.006):
    """linea prolija del cuello, como en sus fotos de perfil: sube desde abajo del menton hasta el angulo de la mandibula. 0 = cuello limpio, 1 = barba"""
    P = np.atleast_2d(P)
    linea = 1.5655 + 0.036 * np.clip((0.116 - P[:, 2]) / 0.032, 0, 1)
    q = np.clip((P[:, 1] - linea) / ancho, 0, 1)
    return q * q * (3 - 2 * q)


def barba(V, F, N, X0, por_cm2=135.0, largo=1.0, semilla=31):
    """pelos nuevos sembrados donde el modelo ya tenia barba, mas la patilla que la une con el pelo y pelos sueltos en el borde de la mejilla.
    Devuelve X (n, 9, 3), radio, melanina y rojez por pelo, y cuanta barba hay en cada vertice (para pintar la sombra debajo).
    24/12 18:21, Agustin: "necesitan mas trabajo mas relleno mas longitud". Largos de sus fotos: mejilla 5 a 7 mm, bigote 9 (cae sobre el labio), menton 12"""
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
        if 1.606 < p[1] < 1.626:                                  # a los costados de la mosca se ve la piel, como en sus fotos
            x *= 1 - 0.72 * np.exp(-0.5 * (((abs(p[0]) - 0.0175) / 0.0052) ** 2 + ((p[1] - 1.6175) / 0.0042) ** 2))
        ax_ = abs(p[0])
        labio_ = 1.6340 + 0.0078 * np.sqrt(max(1 - (ax_ / 0.0275) ** 2, 0))                      # borde de arriba del labio
        if ax_ < 0.036 and labio_ < p[1] < 1.660:                 # bigote cerrado tambien en el medio: el modelo lo traia ralo debajo de la nariz
            x = max(x, 0.95 * min((p[1] - labio_) / 0.0012, 1) * float(np.clip((1.6600 - ax_ * 0.18 - p[1]) / 0.0050, 0, 1)))
        x = max(x, 0.92 * np.exp(-(((ax_ - 0.0365) / 0.0068) ** 2)) * float(np.clip((1.650 - p[1]) / 0.008, 0, 1)) * float(np.clip((p[1] - 1.596) / 0.008, 0, 1)) * (p[2] > 0.115))      # puente del bigote a la barba
        if ax_ > 0.040 and p[1] < 1.655:                          # mandibula y mejilla baja: mas cerrada, el borde de arriba queda igual
            x = x ** 0.65
        if ax_ > 0.036 and p[1] > 1.632:                          # en sus fotos de 2023 a 2025 la mejilla de adelante esta limpia: la barba baja de la patilla a la comisura y arriba se deshace en pelitos
            x *= 1 - 0.80 * float(np.clip((p[1] - (1.6385 + (ax_ - 0.036) * 0.95)) / 0.010, 0, 1)) * float(np.clip((0.068 - ax_) / 0.008, 0, 1))
        w[j] = x * borde_cuello(p)[0]
    vs = np.zeros(len(V))
    cu = np.zeros(len(V))
    for k in range(3):
        np.add.at(vs, F[:, k], w)
        np.add.at(cu, F[:, k], 1)
    sombra = (vs / np.maximum(cu, 1)).astype(np.float32)
    w *= np.clip(1.0 + 0.38 * _ruido(c, g, (260, 420, 700)), 0.40, 1.6)
    ar = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2
    cuantos = int((ar * w).sum() * 1e4 * por_cm2)
    P, n, _ = sembrar(V, F, N, w, cuantos, g)
    k0 = np.array([[q[1] for q in kd.find_n(p, 5)] for p in P])
    d = _n(D0[s][k0].mean(1))
    bg = np.clip((0.034 - np.abs(P[:, 0])) / 0.004, 0, 1) * np.clip((P[:, 1] - 1.6370) / 0.002, 0, 1) * (P[:, 1] < 1.662)      # bigote: del medio para afuera y abajo
    d = _n(d * (1 - bg[:, None]) + bg[:, None] * _n(np.stack([np.sign(P[:, 0]) * (0.25 + np.abs(P[:, 0]) / 0.034 * 0.75), np.full(len(P), -0.85), np.zeros(len(P))], -1)))
    L = np.median(L0[s][k0], 1)
    pat = (np.abs(P[:, 0]) > 0.060) & (P[:, 1] > 1.645)
    d[pat] = _n(np.array([0, -1.0, 0.12]) + g.normal(0, 0.12, (pat.sum(), 3)))
    d = _n(d - n * (d * n).sum(1, keepdims=True))                 # acostado: solo la direccion del peinado
    lat = np.cross(n, d)
    d = _n(d + lat * g.normal(0, 0.42, (len(P), 1)))
    lat = np.cross(n, d)
    baja = P[:, 1] < 1.600                                        # abajo del menton y mandibula: mas largo y mas oscuro
    bigote = (np.abs(P[:, 0]) < 0.036) & (P[:, 1] > 1.636) & (P[:, 1] < 1.662)
    y, ax = P[:, 1], np.abs(P[:, 0])
    s_ = lambda q: np.clip(q, 0, 1) ** 2 * (3 - 2 * np.clip(q, 0, 1))  # noqa: E731
    L = 0.0052 + 0.0026 * s_((1.665 - y) / 0.045)                                                       # mejilla corta, mandibula mas larga
    L = L + 0.0092 * s_((1.620 - y) / 0.022) * s_((0.042 - ax) / 0.026) * s_((P[:, 2] - 0.105) / 0.03)       # menton
    L = np.where(bigote, 0.0112, L) * np.where(pat, 0.95, 1.0)
    L = L * np.exp(g.normal(0, 0.24, len(P))) * np.where(g.random(len(P)) < 0.22, 0.5, 1.0) * largo      # uno de cada cinco esta creciendo
    L = L * (0.45 + 0.55 * borde_cuello(P, 0.013))                                                       # recortada cerca de la linea del cuello
    # bigote recortado como lo lleva el: la punta llega al borde del labio y no lo tapa. Sin esto, al sonreir caia sobre los dientes y escondia el labio de arriba
    borde_ = 1.6340 + 0.0078 * np.sqrt(np.clip(1 - (ax / 0.0275) ** 2, 0, 1))
    L = np.where(bigote & (ax < 0.029), np.minimum(L, (y - borde_).clip(0, None) * 1.20 + 0.0012), L)
    L = np.clip(L, 0.0012, 0.0240)
    K = 9
    u = np.linspace(0, 1, K)
    sale = np.radians(np.where(g.random(len(P)) < 0.10, g.normal(58, 9, len(P)), g.normal(40, 11, len(P))).clip(12, 75))[:, None]      # grados que se levanta de la piel en la raiz; hacia la punta se acuesta
    a = sale * (1 - 0.72 * u[None] ** 0.8)
    giro = g.normal(0, 0.75, (len(P), 1)) * u[None]               # cada pelo dobla para su lado
    t = np.cos(a)[..., None] * (np.cos(giro)[..., None] * d[:, None] + np.sin(giro)[..., None] * lat[:, None]) + np.sin(a)[..., None] * n[:, None]
    t += np.array([0, -0.20, 0]) * u[None, :, None]
    t = _n(t)
    X = P[:, None] + np.concatenate([np.zeros((len(P), 1, 3)), np.cumsum((t[:, 1:] + t[:, :-1]) / 2, axis=1)], 1) * (L / (K - 1))[:, None, None]
    # de cerca su barba es alambre fino con onda, no pelo lacio: cada hebra ondula de costado y hacia afuera
    f1, f2 = g.uniform(4, 11, (len(P), 1)), g.uniform(0, 6.28, (len(P), 1))
    am = (np.clip(L * 0.12, 0.0003, 0.0016)[:, None] * g.random((len(P), 1)) * u[None])[..., None]
    X += (np.sin(f1 * u[None] + f2)[..., None] - np.sin(f2)[..., None]) * lat[:, None] * am
    X += (np.cos(f1 * u[None] * 0.8 + f2)[..., None] - np.cos(f2)[..., None]).clip(0, None) * n[:, None] * am * 0.6
    X = cl.mojar(X.astype(np.float32), len(P) // 6, 0.45, semilla + 1)      # de a 3 a 8 se juntan en la punta
    X = cl.mojar(X, len(P) // 45, 0.22, semilla + 2)                         # y esos, en mechones mas grandes
    r = np.clip(np.exp(g.normal(np.log(5.6e-5), 0.22, len(P))), 3.2e-5, 8.5e-5) * np.where(pat, 0.85, 1.0)
    # color: mezcla de tres pelos. En las fotos al sol los de la mejilla y la mandibula son dorados; bigote, mosca y abajo del menton, castaños oscuros
    mosca = (np.abs(P[:, 0]) < 0.014) & (P[:, 1] > 1.598) & (P[:, 1] < 1.622)
    # por zona, segun sus fotos de 2024 y 2025 (la barba larga; en las del Mundial 2026 la lleva casi al ras): menton y abajo casi negros, mejilla y costados de la boca cobrizos
    men = s_((0.034 - ax) / 0.016) * s_((1.612 - y) / 0.012)
    q = np.where(bigote, 0.60, np.where(mosca, 0.52, np.where(pat, 0.52, 0.34)))
    q = q + (0.80 - q) * np.maximum(men, 0.85 * s_((1.600 - y) / 0.012) * (P[:, 2] < 0.150))
    # foto de cerca (Inter Miami): casi negra en los costados del menton y en las puntas del bigote, cobriza en el medio del menton y en la mandibula
    ani = np.exp(-(((ax - 0.0265) / 0.0095) ** 2) - ((y - 1.6040) / 0.0170) ** 2) + 0.7 * np.exp(-(((ax - 0.0290) / 0.0060) ** 2) - ((y - 1.6370) / 0.0080) ** 2)
    med = np.exp(-((ax / 0.0125) ** 2) - ((y - 1.6010) / 0.0110) ** 2)
    q = (q + (0.97 - q) * ani.clip(0, 1)) * (1 - 0.45 * med)
    z = g.random(len(P))
    osc, cana = z < q, z > 0.985
    mel = np.where(osc, g.normal(0.74, 0.07, len(P)) + 0.11 * ani.clip(0, 1), g.normal(0.45, 0.10, len(P)))
    roj = np.where(osc, 0.36, 0.54) - 0.10 * men
    mel, roj = np.where(cana, 0.08, mel), np.where(cana, 0.3, roj)
    return X.astype(np.float32), r.astype(np.float32), mel.clip(0.05, 0.9).astype(np.float32), roj.astype(np.float32), sombra


def cejas(V, F, N, X0, semilla=61):
    """Agustin 24/12 18:22: "deberias hacer textura y despues llenar con hebras" (cejas). Primero la forma: una linea media ajustada a las raices del modelo y un ancho que se afina
    hacia la cola. De ahi salen la sombra pintada en la piel y tres capas de hebras: corta de relleno, media y larga (6 a 10 mm). Sentido real: la cabeza apunta hacia arriba, el
    cuerpo se acuesta hacia afuera, el borde de arriba peina hacia abajo y el de abajo hacia arriba, y la cola cae. Devuelve X, radio, melanina, sombra y (a lo largo, a lo ancho) por vertice"""
    g = np.random.default_rng(semilla)
    V, N = V.astype(np.float64), N.astype(np.float64)
    r0 = X0[:, 0].astype(np.float64)
    X_, R_, M_ = [], [], []
    sombra, uv = np.zeros(len(V), np.float32), np.zeros((len(V), 3), np.float32)
    A0, A1 = 0.0095, 0.0560
    for s in (-1, 1):
        q = r0[r0[:, 0] * s > 0.008]
        co = np.polyfit(q[:, 0] * s, q[:, 1], 3, w=np.ones(len(q)))
        fin = 0.0495

        def medio(a, co=co):
            y = np.polyval(co, np.clip(a, 0.012, fin))
            pe = np.polyval(np.polyder(co), fin)
            y = y + np.where(a > fin, (a - fin) * min(pe, -0.42), 0)
            y = y - 0.0016 * np.exp(-(((a - 0.034) / 0.012) ** 2)) - 0.0008                       # en sus fotos es mas recta y va mas cerca del ojo que en el modelo
            return y

        def ancho(t):                                             # media altura de la ceja
            return np.interp(t, (0, 0.10, 0.30, 0.60, 0.85, 1.0), (0.0040, 0.0058, 0.0062, 0.0053, 0.0031, 0.0012))

        def lugar(P, s=s):
            a = P[:, 0] * s
            t = (a - A0) / (A1 - A0)
            e = (P[:, 1] - medio(a)) / ancho(t.clip(0, 1))
            ok = (P[:, 2] > 0.10) & (np.abs(P[:, 1] - medio(a)) < 0.02)
            de = np.exp(-np.abs(e) ** 3.2 * 0.9) * np.clip((t + 0.05) / 0.16, 0, 1) * np.clip((1.05 - t) / 0.25, 0, 1) * ok
            return t, e, de

        t, e, de = lugar(V)
        sombra = np.maximum(sombra, de.astype(np.float32))
        m = de > 0
        uv[m] = np.stack([V[m, 0] * s * 1000, (V[m, 1] - medio(V[m, 0] * s)) * 1000, np.full(m.sum(), 5.0 * s)], 1)
        c = V[F].mean(1)
        w = lugar(c)[2] * (np.abs(c[:, 0] * s - 0.033) < 0.030)
        w *= np.clip(1 + 0.45 * _ruido(c, g, (500, 900, 1500)), 0.35, 1.6)
        for cuantos, l0, ra, me, sale in ((800, 0.0046, 2.7e-5, 0.57, 15), (620, 0.0076, 3.4e-5, 0.66, 20), (300, 0.0100, 4.1e-5, 0.74, 25)):
            P, n, _ = sembrar(V, F, N, w, cuantos, g)
            t, e, _ = lugar(P)
            gr = np.interp(t, (0, 0.12, 0.30, 0.55, 0.80, 1.0), (74, 58, 24, 8, -10, -24)) - e.clip(-1.2, 1.2) * np.interp(t, (0, 0.25, 0.6), (4, 20, 17)) + g.normal(0, 9, cuantos)
            fin_ = np.interp(t, (0, 0.12, 0.30, 0.55, 0.80, 1.0), (52, 34, 9, -4, -20, -34)) - e.clip(-1.2, 1.2) * np.interp(t, (0, 0.25, 0.6), (2, 9, 6)) + g.normal(0, 8, cuantos)
            L = l0 * np.interp(t, (0, 0.15, 0.5, 0.8, 1.0), (0.78, 0.98, 1.08, 0.95, 0.62)) * np.exp(g.normal(0, 0.17, cuantos))
            K = 8
            u = np.linspace(0, 1, K)
            al = np.radians(gr[:, None] + (fin_ - gr)[:, None] * u[None])
            d = np.stack([s * np.cos(al), np.sin(al), 0 * al], -1)
            d = _n(d - n[:, None] * (d * n[:, None]).sum(-1, keepdims=True))
            sale_ = g.normal(sale + 6, 6, cuantos) + 16 * (g.random(cuantos) < 0.16)          # uno de cada seis se separa de la piel: esos son los que se encienden con el sol de costado
            su = np.radians(sale_.clip(8, 52))[:, None] * (1 - 1.05 * u[None])
            T = np.cos(su)[..., None] * d + np.sin(su)[..., None] * n[:, None]
            X = P[:, None] + np.concatenate([np.zeros((cuantos, 1, 3)), np.cumsum((T[:, 1:] + T[:, :-1]) / 2, axis=1)], 1) * (L / (K - 1))[:, None, None]
            X_.append(X)
            R_.append(np.exp(g.normal(np.log(ra), 0.14, cuantos)) * np.interp(t, (0, 0.6, 1), (1, 1, 0.8)))
            M_.append(g.normal(me, 0.06, cuantos) - 0.12 * (g.random(cuantos) < 0.10))
    X = np.concatenate(X_).astype(np.float32)
    s_ = V[(V[:, 1] > 1.690) & (V[:, 1] < 1.740) & (V[:, 2] > 0.10)]                      # la hebra no se mete en la piel: es convexa de costado
    n_ = N[(V[:, 1] > 1.690) & (V[:, 1] < 1.740) & (V[:, 2] > 0.10)]
    kd = _kd(s_)
    for i in range(len(X)):
        for k in range(1, X.shape[1]):
            j = kd.find(X[i, k])[1]
            h = (X[i, k] - s_[j]) @ n_[j]
            piso = 0.00012 + 0.00035 * np.sin(np.pi * k / (X.shape[1] - 1))
            if h < piso:
                X[i, k:] += (n_[j] * (piso - h)).astype(np.float32)
    X = cl.mojar(X, len(X) // 4, 0.25, semilla + 1)
    return X, np.concatenate(R_).astype(np.float32), np.concatenate(M_).clip(0.3, 0.92).astype(np.float32), sombra, uv


def copete(X, R, M, V, N, semilla=71):
    """Agustin 24/12 18:21: "el pelo y su flequillo quedo pobre". En sus fotos el pelo de arriba NO cae sobre la frente: sube 1.5 a 2.5 cm en la raiz, se vuelca hacia su izquierda y apenas
    hacia atras, con la frente despejada. Se vuelve a peinar todo lo de arriba con 900 guias que no entran en la cabeza; cada pelo copia a sus 3 guias mas cercanas con su largo y su onda"""
    g = np.random.default_rng(semilla)
    X, K = X.astype(np.float64).copy(), X.shape[1]
    p = X[:, 0]
    ap = np.clip((p[:, 1] - 1.752) / 0.022, 0, 1) * np.clip((0.074 - np.abs(p[:, 0])) / 0.014, 0, 1)
    ap = np.where(p[:, 2] > 0.085, np.maximum(ap, np.clip((0.062 - np.abs(p[:, 0])) / 0.010, 0, 1)), ap)
    ap = ap * ap * (3 - 2 * ap)
    s = np.flatnonzero(ap > 0.02)
    m = V[:, 1] > 1.70
    sk, sn = V[m].astype(np.float64), N[m].astype(np.float64)
    kd = _kd(sk)
    G = 900
    gi = g.choice(s, G, replace=False)
    c0 = p[gi]
    ade = np.clip((c0[:, 2] - 0.060) / 0.075, 0, 1)                                          # 1 = borde de la frente
    lado = np.clip(c0[:, 0] / 0.055, -1, 1)
    L = np.interp(c0[:, 2], (-0.02, 0.03, 0.09, 0.14), (0.018, 0.025, 0.031, 0.027)) * (1 - 0.30 * np.abs(lado) ** 2) * np.exp(g.normal(0, 0.15, G))
    Q = np.zeros((G, K, 3))
    az, le = g.normal(0, 0.22, G), g.normal(0, 0.12, G)
    for i in range(G):
        c = c0[i].copy()
        for k in range(K):
            u = k / (K - 1)
            v = kd.find_n(c, 4)
            j = [x[1] for x in v]
            a, n = sk[j].mean(0), _n(sn[j].mean(0))
            h = (c - a) @ n
            piso = 0.0004 + 0.004 * np.sin(np.pi * min(u, 0.6))
            if h < piso and k:
                c = c + n * (piso - h)
            Q[i, k] = c
            # peinado: hacia su izquierda (+x); adelante sale un poco hacia la frente y se vuelve atras; atras de la coronilla cae
            t = np.array([0.92 + az[i] * 0.4, 0.10, -0.30 * ade[i] - 0.10 + az[i] * 0.6 + (0.30 * (1 - 2.2 * u) * ade[i] if u < 0.5 else 0)])
            t = _n(t - n * (t @ n))
            sube = (0.95 + le[i]) * (0.62 + 0.38 * ade[i]) * (1 - 0.25 * max(lado[i], 0)) * (1 - 1.22 * u ** 1.1)
            d = _n(t * np.cos(sube * 1.25) + n * np.sin(sube * 1.25) + np.array([0, -0.10 * u, 0]))
            c = c + d * L[i] / (K - 1)
    kg = _kd(c0)
    v = [kg.find_n(q, 3) for q in p[s]]
    j = np.array([[x[1] for x in q] for q in v])
    w = 1 / (np.array([[x[2] for x in q] for q in v]) + 0.0012) ** 2
    w[:, 0] *= 1.8                                                                           # manda la primera: asi quedan mechones y no una capa pareja
    w /= w.sum(1, keepdims=True)
    of = ((Q - Q[:, :1])[j] * w[..., None, None]).sum(1)
    n = np.array([sn[kd.find(q)[1]] for q in p[s]])
    u = np.linspace(0, 1, K)
    esc = np.exp(g.normal(0, 0.10, len(s))) * np.where(g.random(len(s)) < 0.25, g.uniform(0.45, 0.8, len(s)), 1.0)      # capas: uno de cada cuatro es mas corto y sostiene a los demas
    # el borde de la frente nace con pelos mas cortos y finos
    fr = p[s, 2] > 0.085
    b = np.round(p[s, 0] / 0.004).astype(int)
    ymin = {}
    for q, y in zip(b[fr], p[s, 1][fr]):
        ymin[q] = min(ymin.get(q, 9), y)
    borde = np.array([np.clip((y - ymin[q]) / 0.006, 0, 1) if f_ else 1.0 for q, y, f_ in zip(b, p[s, 1], fr)])
    esc *= 0.45 + 0.55 * borde
    # mechones de 5 a 8 mm: cada uno con su largo y su giro. Todo parejo se veia como un bloque con una cornisa sobre la frente
    cm = p[s][g.choice(len(s), 520, replace=False)]
    kc = _kd(cm)
    jm = np.array([kc.find(q)[1] for q in p[s]])
    esc *= g.uniform(0.70, 1.22, len(cm))[jm]
    gm = np.radians(g.normal(0, 15, len(cm)))[jm][:, None, None]
    n_ = n[:, None]
    of = of * np.cos(gm) + np.cross(np.broadcast_to(n_, of.shape), of) * np.sin(gm) + n_ * (of * n_).sum(-1, keepdims=True) * (1 - np.cos(gm))
    of = of + n_ * (g.normal(0, 0.16, len(cm))[jm] * np.linalg.norm(of[:, -1], axis=1))[:, None, None] * u[None, :, None]
    on = g.normal(0, 1, (len(s), 3))
    f1, f2 = g.uniform(1.5, 4.0, len(s)), g.uniform(0, 6.28, len(s))
    on = (np.sin(f1[:, None] * u[None] * 2 + f2[:, None]) - np.sin(f2)[:, None])[..., None] * on[:, None] * 0.00055
    Y = p[s][:, None] + of * esc[:, None, None] + on + (n * (g.normal(0, 0.0012, len(s)))[:, None])[:, None] * u[None, :, None]
    Y = cl.mojar(Y.astype(np.float32), len(s) // 9, 0.55, semilla + 1)                        # mechones finos
    ju = np.linspace(0, 1, K)[None, :, None] ** 1.5 * g.uniform(0.40, 0.72, (len(s), 1, 1))      # la punta de cada mechon se junta
    kg_ = np.array([kc.find(q)[1] for q in p[s]])
    ce = np.stack([np.bincount(kg_, Y[:, k_, e_], len(cm)) for e_ in range(3) for k_ in range(K)], 1).reshape(len(cm), 3, K).transpose(0, 2, 1) / np.maximum(np.bincount(kg_, minlength=len(cm)), 1)[:, None, None]
    Y = (Y + (ce[kg_] + (Y - Y.mean(1, keepdims=True)) * 0.25 + (Y.mean(1, keepdims=True) - ce[kg_].mean(1, keepdims=True)) * 0.30 - Y) * ju).astype(np.float32)
    X[s] = X[s] + (Y - X[s]) * ap[s][:, None, None]
    M = M.copy()
    M[s] = M[s] - 0.07 * ap[s] + g.normal(0, 0.05, len(s))
    R = R.copy()
    R[s] *= 0.55 + 0.45 * borde
    # nacimiento irregular, con las entradas de sus fotos: se sacan pelos de los primeros milimetros, mas en las entradas
    ro = 0.5 + 0.5 * np.clip(_ruido(p[s], g, (170, 330, 620)), -1, 1)
    ent = np.exp(-(((np.abs(p[s, 0]) - 0.043) / 0.012) ** 2))
    alto_ = np.array([y - ymin.get(q, y) if f_ else 9.0 for q, y, f_ in zip(b, p[s, 1], fr)])
    fuera = np.zeros(len(X), bool)
    fuera[s] = alto_ < (0.0035 * ro + 0.0065 * ent * (0.4 + 0.6 * ro)) * g.uniform(0.6, 1.2, len(s))
    # pelitos sueltos delante de la linea del pelo: sin ellos el borde era un corte recto de peluca. Nacen hasta 7 mm mas abajo, cada vez menos, cortos y finos
    fb = s[fr & (borde < 0.55)]
    nb = 4200
    i = g.choice(fb, nb)
    P = X[i, 0] + np.stack([g.normal(0, 0.0022, nb), -np.abs(g.normal(0, 0.0032, nb)), 0 * i], 1)
    j = np.array([[x[1] for x in kd.find_n(q, 4)] for q in P])
    a, n = sk[j].mean(1), _n(sn[j].mean(1))
    P = P - n * (((P - a) * n).sum(1) - 0.0001)[:, None]
    d = np.stack([g.normal(0.55, 0.45, nb), g.normal(0.75, 0.35, nb), 0 * i - 0.1], 1)
    d = _n(d - n * (d * n).sum(1, keepdims=True))
    lb = g.lognormal(np.log(0.0062), 0.40, nb).clip(0.002, 0.016)
    al = np.radians(g.normal(38, 14, nb).clip(8, 75))[:, None] * (1 - 0.8 * u[None])
    T = np.cos(al)[..., None] * d[:, None] + np.sin(al)[..., None] * n[:, None]
    B = P[:, None] + np.concatenate([np.zeros((nb, 1, 3)), np.cumsum((T[:, 1:] + T[:, :-1]) / 2, axis=1)], 1) * (lb / (K - 1))[:, None, None]
    X, R, M = X[~fuera], R[~fuera], M[~fuera]
    X = np.concatenate([X, B])
    R = np.concatenate([R, g.normal(2.3e-5, 0.4e-5, nb).clip(1.4e-5, 3.4e-5)])
    M = np.concatenate([M, g.normal(0.60, 0.08, nb)])
    return X.astype(np.float32), R.astype(np.float32), M.clip(0.05, 0.95).astype(np.float32)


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
    corte = 1 - frente * (0.62 * por(0.0, 1.0) ** 1.6) - costado * (0.10 + por(0.0, 0.20)) - 0.16 * g.random(len(X))
    k = np.clip(corte, 0.25, 1)[:, None] * u[None] * (K - 1)
    i = np.clip(k.astype(int), 0, K - 2)
    a = np.take_along_axis(X, np.repeat(i[..., None], 3, 2), 1)
    b = np.take_along_axis(X, np.repeat(i[..., None] + 1, 3, 2), 1)
    X = a + (b - a) * (k - i)[..., None]
    L = np.linalg.norm(X[:, -1] - X[:, 0], axis=1)
    lado = _n(np.cross(n, _n(X[:, -1] - X[:, 0])))
    # cada mechon gira y se levanta un poco; los costados, bastante
    al = (costado * (0.20 + por(-0.05, 0.16)) + frente * por(-0.05, 0.22) + 0.05 * g.random(len(X))) * L
    la = (por(-0.16, 0.16) * (1 + 0.8 * frente) + g.normal(0, 0.07, len(X))) * L
    X += (n * al[:, None])[:, None] * u[None, :, None] ** 0.9 + (lado * la[:, None])[:, None] * u[None, :, None] ** 1.4
    Y = X                                                         # mechones: finos en todos lados; en los costados casi nada, si no se ve el cuero cabelludo entre uno y otro
    Y = cl.mojar(Y.astype(np.float32), 15000, 0.62, semilla + 1).astype(np.float64)
    Y = cl.mojar(Y.astype(np.float32), 2600, 0.30, semilla + 2).astype(np.float64)
    X = X + (Y - X) * (1 - 0.70 * costado)[:, None, None]
    su = g.random(len(X)) < 0.035                                # sueltos: los que se ven a contraluz en el borde de la cabeza
    X[su] += (_n(n[su] * 0.8 + g.normal(0, 0.6, (su.sum(), 3))) * (L[su] * g.uniform(0.15, 0.45, su.sum()))[:, None])[:, None] * u[None, :, None] ** 1.3
    mel = 0.72 + por(-0.06, 0.06) + g.normal(0, 0.05, len(X)) - 0.05 * costado
    mel = np.where(g.random(len(X)) < 0.012 * (1 + costado), 0.15, mel)      # alguna cana, mas en los costados
    return X.astype(np.float32), (R * g.uniform(0.9, 1.25, len(R))).astype(np.float32), mel.clip(0.05, 0.95).astype(np.float32)


def flequillo(X, R, V, N, cuantos=7500, semilla=51):
    """puntas del flequillo que caen sobre la frente, cada mechon a otra altura (fotos de mediodia y nublado). Salen de las raices de adelante y bajan casi tocando la piel"""
    g = np.random.default_rng(semilla)
    p = X[:, 0].astype(np.float64)
    fr = V[(V[:, 2] > 0.09) & (V[:, 1] > 1.72) & (np.abs(V[:, 0]) < 0.075)].astype(np.float64)
    nf = N[(V[:, 2] > 0.09) & (V[:, 1] > 1.72) & (np.abs(V[:, 0]) < 0.075)].astype(np.float64)
    kd = _kd(fr)
    # linea del pelo: la raiz mas baja de cada franja de 3 mm
    b = np.round(p[:, 0] / 0.003).astype(int)
    s = np.flatnonzero((p[:, 2] > 0.105) & (np.abs(p[:, 0]) < 0.058))
    baja = {}
    for i in s:
        baja[b[i]] = min(baja.get(b[i], 9), p[i, 1])
    e = np.array([p[i, 1] - baja[b[i]] for i in s])
    s = s[e < 0.011]
    # 125 mechones gruesos que terminan en punta (los que se ven en las fotos) y 300 finitos sueltos
    g1, g2 = 125, 300
    m = g.choice(s, g1 + g2)
    pe = np.r_[g.lognormal(0, 0.55, g1) * 1.6, np.full(g2, 0.28)]
    j = g.choice(len(m), cuantos, p=pe / pe.sum())
    fino = j >= g1
    q = p[m[j]] + g.normal(0, 1, (cuantos, 3)) * np.where(fino, 0.0008, 0.0015)[:, None]
    lm = np.r_[np.clip(g.normal(0.0195, 0.0065, g1), 0.007, 0.033), np.clip(g.normal(0.0110, 0.0045, g2), 0.004, 0.022)]
    largo = lm[j] * g.triangular(0.35, 0.85, 1.08, cuantos)
    corre = np.r_[g.normal(-0.45, 0.32, g1), g.normal(-0.35, 0.50, g2)][j] + g.normal(0, 0.05, cuantos)       # hacia un costado, como lo peina
    alza = np.clip(np.r_[g.normal(0.0024, 0.0010, g1), g.normal(0.0014, 0.0008, g2)], 0.0004, 0.005)[j]
    K = X.shape[1]
    u = np.linspace(0, 1, K)
    Y = np.zeros((cuantos, K, 3))
    for i in range(cuantos):
        c = q[i].copy()
        for k in range(K):
            v = kd.find_n(c, 3)
            a = fr[[x[1] for x in v]].mean(0)
            n = _n(nf[[x[1] for x in v]].mean(0))
            c = c - n * ((c - a) @ n) + n * (alza[i] * np.sin(np.pi * min(0.15 + u[k] * 0.75, 1)) + 0.0002)
            Y[i, k] = c
            d = np.array([corre[i] * (0.4 + u[k]), -1.0, 0.0])
            d = _n(d - n * (d @ n))
            c = c + d * largo[i] / (K - 1)
    eje = np.stack([Y[j == i].mean(0) if (j == i).any() else np.zeros((K, 3)) for i in range(len(m))])     # el mechon se afina hacia la punta alrededor de su eje
    Y = Y + (eje[j] - Y) * (0.88 * u[None, :, None] ** 0.9) * np.where(fino, 0.3, 1.0)[:, None, None]
    Y = Y.astype(np.float32)
    return Y, g.normal(3.9e-5, 0.5e-5, cuantos).clip(2.5e-5, 5.5e-5).astype(np.float32), g.normal(0.70, 0.06, cuantos).clip(0.3, 0.9).astype(np.float32)
