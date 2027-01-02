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
            x *= 1 - 0.90 * np.exp(-0.5 * (((abs(p[0]) - 0.0200) / 0.0058) ** 2 + ((p[1] - 1.6175) / 0.0050) ** 2))
        ax_ = abs(p[0])
        labio_ = 1.6336 + 0.0062 * np.sqrt(max(1 - (ax_ / 0.0275) ** 2, 0))                      # borde de arriba del labio
        if ax_ < 0.036 and labio_ < p[1] < 1.660:                 # bigote cerrado tambien en el medio: el modelo lo traia ralo debajo de la nariz
            x = max(x, 1.05 * min((p[1] - labio_) / 0.0012, 1) * float(np.clip((1.6600 - ax_ * 0.18 - p[1]) / 0.0050, 0, 1)))
        x = max(x, 0.62 * np.exp(-(((ax_ - 0.0355) / 0.0060) ** 2)) * float(np.clip((1.650 - p[1]) / 0.008, 0, 1)) * float(np.clip((p[1] - 1.596) / 0.008, 0, 1)) * (p[2] > 0.115))      # puente del bigote a la barba
        if ax_ > 0.036 and p[1] > 1.632:                          # en sus fotos de 2023 a 2025 la mejilla de adelante esta limpia: la barba baja de la patilla a la comisura y arriba se deshace en pelitos
            x *= 1 - 0.94 * float(np.clip((p[1] - (1.6340 + (ax_ - 0.040) * 1.35)) / 0.011, 0, 1)) * float(np.clip((0.071 - ax_) / 0.006, 0, 1))
        # foto de su cara al lado del escaneo de Eisko (la que paso Agustin 24/12 20:11): entre los pelos de la mejilla y la mandibula se ve la piel, cerrada solo en el menton
        x *= 0.74 + 0.26 * float(np.clip((0.046 - ax_) / 0.012, 0, 1)) * float(np.clip((1.624 - p[1]) / 0.012, 0, 1)) + 0.24 * (ax_ < 0.034 and p[1] > 1.634)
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
    # Agustin 24/12 19:56 sobre la version 8: "es mucho pelo en la barba", "algunos pelos son muy largos". Largos medidos en la foto del escaneo (boca cerrada = 50 mm): mejilla 5 a 9 mm, menton 10 a 14
    L = 0.0056 + 0.0022 * s_((1.665 - y) / 0.045)                                                       # mejilla corta, mandibula mas larga
    men_ = s_((1.618 - y) / 0.024) * s_((0.042 - ax) / 0.024) * s_((P[:, 2] - 0.105) / 0.03)
    L = L + 0.0056 * men_                                                                              # menton
    L = np.where(bigote, 0.0066, L) * np.where(pat, 0.85, 1.0)        # 25/12: en su foto de cerca el bigote va corto y deja ver la piel; con 8.5 mm tapaba el labio de arriba y salia casi negro
    tope = np.where(bigote, 0.0074, 0.0090 + 0.0055 * men_)                                             # tope por zona: ningun pelo suelto se escapa
    L = L * np.exp(g.normal(0, 0.17, len(P))) * np.where(g.random(len(P)) < 0.25, 0.55, 1.0) * largo     # uno de cada cuatro esta creciendo
    L = np.minimum(L, tope * largo)
    L = L * (0.45 + 0.55 * borde_cuello(P, 0.013))                                                       # recortada cerca de la linea del cuello
    # bigote recortado como lo lleva el: la punta llega al borde del labio y no lo tapa. Sin esto, al sonreir caia sobre los dientes y escondia el labio de arriba
    borde_ = 1.6340 + 0.0078 * np.sqrt(np.clip(1 - (ax / 0.0275) ** 2, 0, 1))
    L = np.where(bigote & (ax < 0.029), np.minimum(L, (y - borde_).clip(0, None) * 1.20 + 0.0012), L)
    L = np.clip(L, 0.0012, 0.0240)
    K = 9
    u = np.linspace(0, 1, K)
    sale = np.radians(np.where(g.random(len(P)) < 0.05, g.normal(46, 6, len(P)), g.normal(31, 8, len(P))).clip(12, 55))[:, None]      # grados que se levanta de la piel en la raiz; hacia la punta se acuesta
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
    q = np.where(bigote, 0.40, np.where(mosca, 0.45, np.where(pat, 0.55, 0.40)))
    q = q + (0.80 - q) * np.maximum(men, 0.95 * s_((1.602 - y) / 0.014) * (P[:, 2] < 0.156))
    # foto de cerca (Inter Miami): casi negra en los costados del menton y en las puntas del bigote, cobriza en el medio del menton y en la mandibula
    ani = np.exp(-(((ax - 0.0300) / 0.0095) ** 2) - ((y - 1.6030) / 0.0160) ** 2) + 0.5 * np.exp(-(((ax - 0.0290) / 0.0060) ** 2) - ((y - 1.6370) / 0.0080) ** 2)
    med = np.exp(-((ax / 0.0150) ** 2) - ((y - 1.5960) / 0.0130) ** 2)
    q = (q + (0.97 - q) * ani.clip(0, 1)) * (1 - 0.30 * med)
    z = g.random(len(P))
    osc, cana = z < q, z > 0.985
    mel = np.where(osc, g.normal(0.86, 0.06, len(P)) + 0.06 * ani.clip(0, 1), g.normal(0.72, 0.09, len(P)))      # prueba 4: en sus referencias la barba es castana con reflejo cobrizo, no naranja (R/G 2.15; daba 2.8 y mas clara)
    roj = np.where(osc, 0.22, 0.34) - 0.06 * men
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
    A0, A1 = 0.0080, 0.0560          # prueba 4, medido en pixeles sobre su neutra a la misma escala: entre las cabezas hay 15 mm (teniamos 31 a la vista) y la ceja mide 9 mm de alto en la cabeza
    # antes:         # prueba 3 (Agustin: "las cejas y el entrecejo se amplian mas en la vista real"): en su foto hay 26 mm entre las cabezas de las cejas, teniamos 22
    for s in (-1, 1):
        q = r0[r0[:, 0] * s > 0.008]
        co = np.polyfit(q[:, 0] * s, q[:, 1], 3, w=np.ones(len(q)))
        fin = 0.0495

        def medio(a, co=co):
            y = np.polyval(co, np.clip(a, 0.0125, fin)) - 0.0010 * np.clip((0.0125 - a) / 0.0045, 0, 1)          # la cabeza nueva baja apenas, como en su referencia
            pe = np.polyval(np.polyder(co), fin)
            y = y + np.where(a > fin, (a - fin) * min(pe, -0.42), 0)
            y = y - 0.0008 - 0.0007 * np.exp(-(((a - 0.034) / 0.012) ** 2))                       # mas recta que en el modelo; prueba 4: ya no se acerca al ojo (bajaba 1.8 mm y en su referencia seria va 4 mm mas arriba)
            return y

        def ancho(t):                                             # media altura de la ceja
            return np.interp(t, (0, 0.10, 0.30, 0.60, 0.85, 1.0), (0.0042, 0.0050, 0.0047, 0.0039, 0.0026, 0.0012))      # prueba 2 (25/12): salian como una banda gruesa de 12 mm; en su foto de cerca miden 8 a 9 en la cabeza y se afinan

        def lugar(P, s=s):
            a = P[:, 0] * s
            t = (a - A0) / (A1 - A0)
            e = (P[:, 1] - medio(a)) / ancho(t.clip(0, 1))
            ok = (P[:, 2] > 0.10) & (np.abs(P[:, 1] - medio(a)) < 0.02)
            de = np.exp(-np.abs(e) ** 3.2 * 0.9) * np.clip((t + 0.04) / 0.11, 0, 1) * np.clip((1.05 - t) / 0.25, 0, 1) * ok * (e > -0.95)      # nada por debajo del borde: "hay cejas que salen del parpado superior"
            return t, e, de

        t, e, de = lugar(V)
        sombra = np.maximum(sombra, de.astype(np.float32))
        m = de > 0
        uv[m] = np.stack([V[m, 0] * s * 1000, (V[m, 1] - medio(V[m, 0] * s)) * 1000, np.full(m.sum(), 5.0 * s)], 1)
        c = V[F].mean(1)
        w = lugar(c)[2] * (np.abs(c[:, 0] * s - 0.033) < 0.030)
        w *= np.clip(1 + 0.45 * _ruido(c, g, (500, 900, 1500)), 0.35, 1.6)
        for cuantos, l0, ra, me, sale in ((300, 0.0046, 3.2e-5, 0.84, 14), (320, 0.0072, 3.8e-5, 0.88, 18), (130, 0.0094, 4.3e-5, 0.90, 22)):          # prueba 3 ("muy tupidas, y con un color que hace que no se distingan"): menos de la mitad de pelos (una ceja real tiene 300 a 500) y mas oscuros, para que se lea pelo por pelo sobre la piel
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


def raices_patilla(p, V, F, g, por_cm2=190.0):
    """raices que faltan entre el pelo y la barba: el juego deja pelada la patilla y el borde de arriba de la oreja, y el costado parecia despegado de la cara. Se completa hasta la
    misma cantidad por cm2 que el resto y se va raleando hacia abajo, donde sigue la barba"""
    t = V[F].astype(np.float64)
    c = t.mean(1)
    ax = np.abs(c[:, 0])
    zf = np.interp(c[:, 1], (1.655, 1.670, 1.700, 1.720, 1.745, 1.765), (0.096, 0.099, 0.102, 0.107, 0.111, 0.107))
    m = (c[:, 2] < zf) & (ax > 0.045) & (c[:, 1] < 1.768) & (((c[:, 1] > 1.7185) & (c[:, 2] > 0.015)) | ((c[:, 2] > 0.0815) & (c[:, 1] > 1.660)) | ((c[:, 2] < 0.034) & (c[:, 2] > 0.018) & (c[:, 1] > 1.688)))
    a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2 * m
    k = g.choice(len(F), int(a.sum() * 1e4 * por_cm2), p=a / a.sum())
    q = g.dirichlet((1, 1, 1), len(k))
    P = (t[k] * q[:, :, None]).sum(1)
    kd = _kd(p)
    hay = np.array([len(kd.find_range(x, 0.0030)) for x in P])
    zf = np.interp(P[:, 1], (1.655, 1.670, 1.700, 1.720, 1.745, 1.765), (0.096, 0.099, 0.102, 0.107, 0.111, 0.107)) + 0.0016 * _ruido(P, g, (260, 520))
    ra = np.clip((zf - P[:, 2]) / 0.0045, 0, 1) ** 0.7 * np.interp(P[:, 1], (1.660, 1.690, 1.712), (0.25, 0.60, 1.0))
    ra = ra * np.where((P[:, 2] > 0.0815) | (P[:, 1] > 1.7185), 1.0, 0.8)
    return P[g.random(len(P)) < ra * np.clip(1 - hay / (por_cm2 * 0.283), 0, 1)]


def raices_nuca(p, V, F, g, por_cm2=170.0):
    """prueba 4 (su referencia "desde atras"): las raices del juego terminan en una linea recta a la altura del lobulo de la oreja (y 1.655). En su imagen la nuca baja en V unos
    3 cm mas en el medio, con el borde difuso. Se siembran raices nuevas en la piel de la nuca hasta esa V, cada vez mas ralas hacia el borde"""
    t = V[F].astype(np.float64)
    c = t.mean(1)
    ax = np.abs(c[:, 0])
    m = (c[:, 2] < 0.030) & (ax < 0.058) & (c[:, 1] < 1.664) & (c[:, 1] > 1.616 + 0.034 * (ax / 0.050) ** 1.6)
    a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2 * m
    k = g.choice(len(F), int(a.sum() * 1e4 * por_cm2), p=a / a.sum())
    q = g.dirichlet((1, 1, 1), len(k))
    P = (t[k] * q[:, :, None]).sum(1)
    kd = _kd(p)
    hay = np.array([len(kd.find_range(x, 0.0030)) for x in P])
    yv = 1.624 + 0.034 * (np.abs(P[:, 0]) / 0.050) ** 1.6 + 0.0030 * _ruido(P, g, (200, 420))
    ra = np.clip((P[:, 1] - yv) / 0.011, 0, 1) ** 0.8
    return P[g.random(len(P)) < ra * np.clip(1 - hay / (por_cm2 * 0.283), 0, 1)]


def melena(X, V, N, F=None, semilla=91, vol=1.0, suelto=1.0, estilo="cortina"):
    """el pelo de sus ultimos partidos (Agustin 24/12 20:17: "crear el pelo de los ulitmos partidos de messi con el inter miami"). Leido en fotos del 21 y 27 de noviembre de 2026
    contra Columbus y del 6 de octubre contra Benin: ya no lleva los costados rapados. Arriba 5 a 6 cm, sale para arriba en la frente y se va para atras y hacia su derecha, con raya
    floja del lado izquierdo; los costados van para atras y pasan por detras del borde de la oreja; la nuca es larga y la punta sale un poco hacia afuera. Mechones sueltos, nada de casco.
    estilo="cortina" (25/12, Agustin: "el pelo me sigue pareciendo muy malo", con 3 fotos suyas de diciembre de 2026: una entrevista de frente y dos del partido despedida de
    Tevez). Ahi lo lleva mas largo y caido: raya floja casi al medio, dos cortinas que bajan pegadas a la cabeza hacia los costados y atras, tapan la sien y la mitad de arriba de la
    oreja y terminan con la punta hacia afuera; la frente queda a la vista en V; nuca hasta el cuello de la camiseta. Nada parado ni en puas. estilo="atras" = el de noviembre.
    estilo="corto" (25/12, Agustin: "el pelo de corte librito no lo voy a poder hacer quizas tener un corte similar a estas fotos seria mejor"; sus imagenes de referencia de frente,
    perfil, tres cuartos, de atras y al sol). Costados y nuca cortos (1 a 2 cm) y pegados, que se acortan hacia la oreja y el cuello, con la oreja entera a la vista; arriba 3 a 4 cm:
    nace de una raya floja de SU lado derecho, levanta 1.5 a 2 cm sobre la frente y se vuelca hacia su izquierda y hacia atras en mechones lisos; entradas marcadas; nada en puas.
    Devuelve X (n, 14, 3), radio y melanina"""
    CO = estilo == "cortina"
    CR = estilo == "corto"
    g = np.random.default_rng(semilla)
    K = 14
    u = np.linspace(0, 1, K)
    s_ = lambda q: np.clip(q, 0, 1) ** 2 * (3 - 2 * np.clip(q, 0, 1))  # noqa: E731
    p = X[:, 0].astype(np.float64)
    if F is not None:
        p = np.concatenate([p, raices_patilla(p, V, F, np.random.default_rng(semilla + 7))])
        if CR:
            nq = raices_nuca(p, V, F, np.random.default_rng(semilla + 8))
            print("melena corto: raices nuevas en la nuca", len(nq))
            p = np.concatenate([p, nq])
    m = (V[:, 1] > 1.60) & ~((np.abs(V[:, 0]) > 0.0785) & (V[:, 1] < (1.727 if CO else 1.757)) & (V[:, 2] < 0.097) & (V[:, 2] > -0.012))      # sin la oreja: el pelo pasa por detras. En cortina la mitad de arriba si cuenta: el pelo se apoya encima
    sk, sn = V[m].astype(np.float64), N[m].astype(np.float64)
    kd = _kd(sk)

    def piel(c, k=4):
        j = [x[1] for x in kd.find_n(c, k)]
        return sk[j].mean(0), _n(sn[j].mean(0))

    def zonas(q, n):
        """arriba, frente, sien, detras y nuca (0 a 1) segun la raiz"""
        ar = s_((n[:, 1] - 0.30) / 0.40)
        fr = s_((q[:, 2] - 0.085) / 0.045)
        si = s_((q[:, 2] - 0.045) / 0.040) * (1 - ar)
        de = s_((0.012 - q[:, 2]) / 0.030) * (1 - ar)
        nu = s_((1.690 - q[:, 1]) / 0.030) * s_((0.030 - q[:, 2]) / 0.020)
        return ar, fr, si, de, nu

    G = 2600
    gi = g.choice(len(p), G, replace=False)
    c0 = p[gi]
    n0 = np.array([piel(q)[1] for q in c0])
    ar, fr, si, de, nu = zonas(c0, n0)
    # prueba 3 (25/12, 12 fotos de Agustin del partido despedida de Tevez: frente, perfil derecho, coronilla desde arriba, nuca y contraluz). La raya floja va de SU lado derecho:
    # todo lo de arriba sale hacia atras y un poco hacia su izquierda, con 2 a 3 cm de alto sobre la frente; el costado derecho va derecho hacia atras; algunos mechones de adelante
    # se sueltan y caen sobre la frente; los costados tapan la mitad de arriba de la oreja y la nuca llega al cuello. La raya al medio con dos alas de la prueba 2 no existe en las fotos
    raya = np.where(c0[:, 0] > (-0.027 if CO else -0.047 if CR else 0.030) + g.normal(0, 0.004, G), 1.0, -1.0)
    if CO:
        L = (0.050 + 0.010 * de) * (1 - ar) + ar * (0.068 + 0.012 * fr)
        L = L * (1 - nu) + nu * np.interp(c0[:, 1], (1.640, 1.690), (0.045, 0.070))
        L = L * (1 - 0.22 * si * s_((1.752 - c0[:, 1]) / 0.030))
    else:
        L = (0.030 + 0.008 * de) * (1 - ar) + ar * (0.056 + 0.006 * fr)
        L = L * (1 - nu) + nu * np.interp(c0[:, 1], (1.640, 1.690), (0.013, 0.025))
        L = L * (1 - 0.42 * si * s_((1.752 - c0[:, 1]) / 0.030))                             # adelante de la oreja, corto
    if CR:
        L = (0.0150 - 0.0020 * de) * (1 - ar) + ar * (0.0300 + 0.0110 * fr)
        L = L * (1 - nu) + nu * np.interp(c0[:, 1], (1.630, 1.690), (0.0070, 0.0150))
        L = L * (1 - 0.42 * si * s_((1.752 - c0[:, 1]) / 0.030))
        L = L * (1 - 0.45 * (1 - ar) * (1 - nu) * s_((1.748 - c0[:, 1]) / 0.036))             # el costado se acorta hacia la oreja (degrade)
    pa = s_((1.7240 - c0[:, 1]) / 0.022) * s_((c0[:, 2] - 0.070) / 0.012)                     # patilla: corta y para abajo
    L = L * (1 - pa) + pa * np.interp(c0[:, 1], (1.660, 1.690, 1.715), (0.0060, 0.0085, 0.0140))
    L *= np.exp(g.normal(0, 0.08, G))
    # version 11 (Agustin 25/12: "el pelo es horrible"). Contra las fotos de noviembre faltaba volumen arriba y se veia un casco liso: cada guia tenia su propio desvio y al promediar
    # tres guias vecinos se anulaban. Ahora los guias de un mismo mechon grande (2 a 3 cm) comparten giro, altura, largo y onda: los mechones se cruzan y dejan huecos con sombra
    gm_ = np.random.default_rng(semilla + 11)
    NM = 120 if CO else 230 if CR else 170
    cM = c0[gm_.choice(G, NM, replace=False)]
    kM = _kd(cM)
    mech = np.array([kM.find(q)[1] for q in c0])
    az = (gm_.normal(0, 0.27 if CO else 0.20 if CR else 0.30, NM)[mech] * (0.50 + 0.50 * ar) + g.normal(0, 0.05, G)) * suelto
    le = (gm_.normal(0, 0.10 if CO else 0.07 if CR else 0.12, NM)[mech] * (0.40 + 0.60 * ar) + g.normal(0, 0.03 if CO else 0.05, G)) * suelto      # con 0.17 algunos mechones quedaban parados como puas
    on_ = gm_.uniform(0, 6.28, NM)[mech] + g.normal(0, 0.35, G)
    L *= np.exp(gm_.normal(0, 0.08 if CO else 0.10, NM))[mech]
    # mechones de adelante que se sueltan y caen sobre la frente (en todas sus fotos de diciembre hay tres o cuatro, mas con el pelo humedo)
    frM, nM_ = zonas(cM, np.array([piel(q)[1] for q in cM]))[1], gm_.random(NM)
    caeM = CO & (frM > 0.70) & (cM[:, 0] > -0.036) & (cM[:, 0] < 0.022) & (nM_ < 0.62)
    cae = caeM[mech] & (fr > 0.55)
    print("melena: guias", G, "mechones que caen en la frente", int(caeM.sum()), "guias", int(cae.sum()))
    L = np.where(cae, gm_.uniform(0.044, 0.064, NM)[mech] * np.exp(g.normal(0, 0.05, G)), L)
    cae_x = gm_.normal(0.10, 0.22, NM)[mech]
    capa = g.random(G)                                                                       # 0 = pegado a la cabeza, 1 = la capa de afuera
    Q = np.zeros((G, K, 3))
    for i in range(G):
        c = c0[i].copy()
        a_, f_, t_, d_, w_ = ar[i], fr[i], si[i], de[i], nu[i]
        if CO:                # desde la raya, de costado y un poco hacia atras; los costados, hacia abajo y atras
            # prueba 2: con el pelo saliendo de costado quedaban una raya al medio y dos alas rectas ("corte de los 2000"). En sus fotos va hacia atras y solo un poco al costado:
            # el lado grande (su derecha) cruza la cabeza en diagonal, el lado chico se va derecho hacia atras
            arriba = np.array([0.36 + az[i], -0.05, -0.84 + az[i] * 0.4]) if raya[i] > 0 else np.array([-0.26 + az[i], -0.12, -0.90 + az[i] * 0.4])
            lado = np.array([0.0, -0.80 - 0.12 * d_, -0.58 + 0.30 * d_ + az[i] * 0.4])                # los costados caen: tapan la mitad de arriba de la oreja y recien ahi van hacia atras
        else:
            arriba = np.array([0.74 * raya[i] * (1 - 0.15 * f_) + az[i], 0.0, -0.80 + az[i] * 0.4])
            lado = np.array([0.0, -0.30 - 0.55 * d_ - 0.25 * (1 - t_) * (1 - d_), -0.95 + 0.62 * d_ + az[i] * 0.4])
            if CR:            # desde la raya de su derecha todo lo de arriba cruza hacia su izquierda y hacia atras; lo que queda del lado chico va para atras y abajo
                arriba = np.array([0.66 * (1 - 0.20 * f_) + az[i], 0.0, -0.68 + az[i] * 0.4]) if raya[i] > 0 else np.array([-0.12 + az[i], -0.40, -0.90 + az[i] * 0.4])
        base = _n(arriba * a_ + lado * (1 - a_))
        base = _n(base * (1 - w_) + np.array([-np.sign(c0[i, 0]) * 0.10, -1.0, -0.10]) * w_)
        base = _n(base * (1 - pa[i]) + np.array([0.0, -1.0, -0.30]) * pa[i])
        alza = (0.78 + 0.34 * f_) * a_ + (0.38 + 0.10 * d_) * (1 - a_) + le[i]                # arriba sale parado (45 a 65 grados) y recien despues se acuesta: en las fotos el copete levanta 2.5 a 3 cm
        if CR:                # arriba levanta en la raiz y enseguida se acuesta; costados y nuca pegados a la cabeza
            alza = (0.60 + 0.34 * f_) * a_ * (1.0 if raya[i] > 0 else 0.45) + 0.15 * (1 - a_) + 0.7 * le[i]
        if CO:                # sale casi acostado; adelante levanta 1.5 a 2 cm antes de caer (el lomo de cada cortina)
            alza = (0.50 + 0.42 * f_) * a_ + 0.18 * (1 - a_) + le[i]
            if cae[i]:
                base, alza = _n(np.array([cae_x[i], -0.50, 0.85])), 0.62 + le[i]
        alza = alza * (1 - 0.45 * pa[i])
        for k in range(K):
            v = u[k]
            a, n = piel(c)
            h = (c - a) @ n
            if CO:
                piso = 0.0003 + (0.0015 + 0.0105 * (1 - a_) * (1 - w_) + (0.0085 + 0.0125 * f_) * a_) * vol * capa[i] * np.sin(np.pi * min(v * 0.9 + 0.02, 0.62))
                if cae[i]:
                    piso = 0.0004 + 0.0045 * capa[i] * np.sin(np.pi * min(v * 1.2, 1.0))
            else:
                piso = 0.0003 + (0.0020 + 0.0055 * (1 - a_) + (0.0125 + 0.0100 * f_) * a_) * vol * capa[i] * np.sin(np.pi * min(v * 0.9 + 0.02, 0.62))
                if CR:
                    piso = 0.0003 + (0.0010 + 0.0015 * (1 - a_) + (0.0085 + 0.0095 * f_) * a_ * (1.0 if raya[i] > 0 else 0.4)) * vol * capa[i] * np.sin(np.pi * min(v * 0.9 + 0.02, 0.62))
            if k and h < piso:
                c = c + n * (piso - h)
            Q[i, k] = c
            t = base.copy()
            cos_ = abs(c[0]) > 0.060 and a_ > 0.5                                            # lo de arriba que llega al costado dobla para atras y abajo
            if CO:
                if abs(c[0]) > 0.056 and a_ > 0.5:                                           # al llegar al costado cae hacia atras y abajo, por encima de la oreja
                    t = _n(t * 0.40 + np.array([0, -0.62, -0.66]))
                if f_ > 0.2 and v < 0.36 and not cae[i]:                                     # adelante primero sube y va hacia atras: el nacimiento queda a la vista
                    t = _n(t + np.array([0.0, 0.50, -0.55]) * f_ * (1 - v / 0.36))
            else:
                if cos_:
                    t = _n(t * 0.45 + np.array([0, -0.55, -0.70]))
                if f_ > 0.2 and v < 0.30:                                                    # adelante primero sube y enseguida se va para atras: empujarlo hacia la frente hacia un casco
                    t = _n(t + (np.array([0.10, 0.42, 0.10]) if CR else np.array([-0.20, 0.38, 0.0])) * f_ * (1 - v / 0.30))
            t = _n(t - n * (t @ n))
            sube = alza * (1 - (1.42 + 0.02 * a_ - 0.10 * a_ * f_) * v ** 0.85) + 0.42 * w_ * max(v - 0.55, 0)
            if CO:
                sube += 0.60 * max(v - 0.80, 0) / 0.20 * (1 - w_)                            # la punta se abre hacia afuera
            d = t * np.cos(sube) + n * np.sin(sube) + np.array([0, ((-0.95 * v) if cae[i] else (-0.30 * v - 0.24 * a_ * v * v)) if CO else (-0.16 * v - 0.22 * a_ * v * v), 0])      # el peso: la punta de los de arriba cae
            d = d + np.cross(n, t) * 0.13 * np.sin(on_[i] + 4.2 * v)                          # onda floja, igual para todo el mechon
            c = c + _n(d) * L[i] / (K - 1)
    kg = _kd(c0)
    v = [kg.find_n(q, 3) for q in p]
    j = np.array([[x[1] for x in q] for q in v])
    w = 1 / (np.array([[x[2] for x in q] for q in v]) + 0.0014) ** 2
    w = w * np.where(raya[j] * raya[j[:, :1]] * ar[j[:, :1]] < -0.5, 0.02, 1.0)              # no mezcla los dos lados de la raya
    w = w * np.where(mech[j] != mech[j[:, :1]], 0.07 if CO else 0.22, 1.0)                    # ni dos mechones grandes: el borde entre ellos queda marcado (Agustin 25/12: "suelen ser mas mechones")
    w = w * np.where(cae[j] != cae[j[:, :1]], 0.0, 1.0)                                       # un pelo que va hacia atras no copia al mechon que cae en la frente
    w[:, 0] *= 1.8
    w /= w.sum(1, keepdims=True)
    of = ((Q - Q[:, :1])[j] * w[..., None, None]).sum(1)
    n = np.array([sn[kd.find(q)[1]] for q in p])
    ar, fr, si, de, nu = zonas(p, n)
    esc = np.exp(g.normal(0, 0.07, len(p))) * np.where(g.random(len(p)) < 0.20, g.uniform(0.40, 0.8, len(p)), 1.0)
    # borde de la frente: pelos mas cortos y finos, linea irregular con entradas
    ad = p[:, 2] > 0.085
    b = np.round(p[:, 0] / 0.004).astype(int)
    ymin = {}
    for q, y in zip(b[ad], p[ad, 1]):
        ymin[q] = min(ymin.get(q, 9), y)
    alto = np.array([y - ymin[q] if f_ else 9.0 for q, y, f_ in zip(b, p[:, 1], ad)])
    ola = 0.5 + 0.5 * np.clip(1.3 * _ruido(p * [1, 0.3, 0.3], np.random.default_rng(semilla + 3), (150, 260, 480)), -1, 1)
    alto = np.where(ad, alto - 0.0085 * ola - 0.0095 * (np.abs(p[:, 0]) / 0.045).clip(0, 1) ** 3, alto)          # nacimiento con entradas y salidas de casi un centimetro: el del juego es una linea recta
    borde = np.clip(alto / 0.006, 0, 1)
    esc *= 0.74 + 0.26 * borde                                                              # con 0.40 quedaba un cepillo corto y parado adelante
    cm = p[g.choice(len(p), 950, replace=False)]                                            # mechones de 6 a 10 mm, cada uno con su largo, su giro y su altura
    kc = _kd(cm)
    jm = np.array([kc.find(q)[1] for q in p])
    esc *= g.uniform(0.86, 1.10, len(cm))[jm]
    gm = np.radians(g.normal(0, 7, len(cm)))[jm][:, None, None]
    n_ = n[:, None]
    of = of * np.cos(gm) + np.cross(np.broadcast_to(n_, of.shape), of) * np.sin(gm) + n_ * (of * n_).sum(-1, keepdims=True) * (1 - np.cos(gm))
    of = of + n_ * ((np.abs(g.normal(0, 0.05 if CO or CR else 0.11, len(cm)))[jm] * (1 + 0.9 * ar)) * np.linalg.norm(of[:, -1], axis=1))[:, None, None] * u[None, :, None]
    on = g.normal(0, 1, (len(p), 3))
    f1, f2 = g.uniform(1.5, 4.0, len(p)), g.uniform(0, 6.28, len(p))
    on = (np.sin(f1[:, None] * u[None] * 2 + f2[:, None]) - np.sin(f2)[:, None])[..., None] * on[:, None] * 0.00042
    su = g.random(len(p)) < (0.022 if CO else 0.020 if CR else 0.026) * (0.35 + ar)                                               # sueltos: los que se prenden a contraluz arriba de la cabeza
    esc = np.where(su, esc * (g.uniform(0.45, 0.95, len(p)) if CO else g.uniform(0.75, 1.15, len(p)) if CR else g.uniform(1.0, 1.35, len(p))), esc)        # en cortina, cortos: el halo fino del contorno, no pelos largos al aire
    Y = p[:, None] + of * esc[:, None, None] + on
    Y = Y + (n * (g.normal(0, 0.0006, len(p)) + su * np.abs(g.normal(0.006 if CO or CR else 0.010, 0.004 if CO or CR else 0.006, len(p))))[:, None])[:, None] * u[None, :, None] ** 1.3
    Y = cl.mojar(Y.astype(np.float32), len(p) // 9, 0.50, semilla + 1)
    ce = np.stack([np.bincount(jm, Y[:, k_, e_], len(cm)) for e_ in range(3) for k_ in range(K)], 1).reshape(len(cm), 3, K).transpose(0, 2, 1) / np.maximum(np.bincount(jm, minlength=len(cm)), 1)[:, None, None]
    ju = u[None, :, None] ** 1.5 * np.where(su, 0.0, g.uniform(0.58, 0.93, len(p)) if CO else g.uniform(0.50, 0.88, len(p)) if CR else g.uniform(0.42, 0.78, len(p)))[:, None, None]          # la punta de cada mechon se junta
    Y = (Y + (ce[jm] + (Y - Y.mean(1, keepdims=True)) * 0.25 + (Y.mean(1, keepdims=True) - ce[jm].mean(1, keepdims=True)) * 0.30 - Y) * ju).astype(np.float32)
    R = np.clip(np.exp(g.normal(np.log(3.6e-5), 0.16, len(p))), 2.2e-5, 5.0e-5) * (0.60 + 0.40 * borde)     # 72 micras de ancho; adelante, mas finos
    M = 0.72 + g.uniform(-0.06, 0.06, len(cm))[jm] + g.normal(0, 0.05, len(p))
    M = np.where(g.random(len(p)) < 0.012 * (1.4 - ar), 0.15, M)                             # alguna cana en los costados
    ro = 0.5 + 0.5 * np.clip(_ruido(p, g, (170, 330, 620)), -1, 1)
    ent = np.exp(-(((np.abs(p[:, 0]) - 0.045) / (0.014 if CO else 0.012)) ** 2))
    fuera = alto < (0.0055 * ro + (0.0170 if CO else 0.0150 if CR else 0.0125) * ent * (0.4 + 0.6 * ro)) * g.uniform(0.6, 1.2, len(p))          # entradas: Agustin 25/12 "no se respetan las entradas"; en sus fotos suben 2 cm a cada lado
    fuera |= ad & (g.random(len(p)) > np.interp(alto, (0.0, 0.003, 0.009), (0.35, 0.70, 1.0)))      # la frente se va poblando en un centimetro: de golpe parecia una vincha
    # pelitos nuevos delante de la linea del pelo
    fb = np.flatnonzero(ad & (alto + 0.0085 * ola < 0.0035) & (np.abs(p[:, 0]) < 0.062))
    nb = 5200
    sb = 0.0150 * g.random(nb) ** 0.8 - 0.0015                                               # cuanto mas arriba nace, mas largo: une los pelitos de la frente con el pelo largo
    i = g.choice(fb, nb)
    P = p[i] + np.stack([g.normal(0, 0.0022, nb), sb * 0.80, -0.55 * sb], 1)
    pn = [piel(q) for q in P]
    a, n = np.array([q[0] for q in pn]), np.array([q[1] for q in pn])
    P = P - n * (((P - a) * n).sum(1) - 0.0001)[:, None]
    d = np.stack([g.normal(-0.35, 0.45, nb), g.normal(0.85, 0.35, nb), 0 * i - 0.1], 1)
    d = _n(d - n * (d * n).sum(1, keepdims=True))
    lb = (g.lognormal(np.log(0.0080), 0.38, nb) + 1.25 * sb.clip(0, 1)).clip(0.003, 0.034)
    al = np.radians(g.normal(26, 10, nb).clip(8, 50))[:, None] * (1 - 0.8 * u[None])
    T = np.cos(al)[..., None] * d[:, None] + np.sin(al)[..., None] * n[:, None]
    B = P[:, None] + np.concatenate([np.zeros((nb, 1, 3)), np.cumsum((T[:, 1:] + T[:, :-1]) / 2, axis=1)], 1) * (lb / (K - 1))[:, None, None]
    return (np.concatenate([Y[~fuera], B]).astype(np.float32), np.concatenate([R[~fuera], g.normal(2.2e-5, 0.4e-5, nb).clip(1.4e-5, 3.2e-5)]).astype(np.float32),
            np.concatenate([M[~fuera], g.normal(0.60, 0.08, nb)]).clip(0.05, 0.95).astype(np.float32))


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
