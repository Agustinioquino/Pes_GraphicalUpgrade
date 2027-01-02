# RENDER META DE MESSI (24/12 tc7k1c), version 10. Agustin 20:45: "los dientes y como haces la sonrisa me parece que sigue estando mal".
# La malla del juego nunca se penso para abrir la boca: trae los labios pegados por dentro, 48 bordes abiertos y puntas rotas en las comisuras, y al estirarla salian retazos y se perdia el labio
# de arriba. Aca se RECORTA esa zona y se modela una boca nueva como la haria un modelador: anillos ordenados que nacen en la piel, pasan por el borde del labio, dan la vuelta al filo y siguen
# por dentro hasta la garganta, en una sola superficie sin costuras. Solo para el render: no toca la boca del juego.
# Medidas: su foto de frente con la camiseta rosa (Inter Miami; 24/12 21:17), en milimetros con 57.8 entre los ojos.
import numpy as np

import dientes as di

_s = di._s
XC, XW = 0.0006, 0.0262                                                                     # boca cerrada: centro y media boca (igual que labios.py)
# ---- la sonrisa de la foto, en metros. t = 0 en el medio, 1 en la comisura; y medido desde la linea que une las comisuras
YC, CEN, MED = 1.6418, 0.0004, 0.0305
T = np.array([0.0, 0.15, 0.28, 0.45, 0.60, 0.72, 0.82, 0.90, 0.96, 1.0])
ARR_FILO = np.array([-1.8, -1.6, -1.0, -0.1, 0.55, 0.85, 0.85, 0.60, 0.25, 0.0]) * 1e-3    # borde de abajo del labio de arriba: casi recto, apenas caido en el medio
ARR_BORDE = np.array([2.3, 2.5, 2.7, 2.7, 2.6, 2.45, 2.15, 1.6, 0.9, 0.3]) * 1e-3          # donde el labio de arriba se junta con la piel
ZA, ZB = 0.1625, 0.1567                                                                      # frente de los dientes de arriba, y de los de abajo con la mandibula abierta


def filo_abajo(t, abre):
    return -abre * (1 - np.abs(t) ** 2.3)


def arco(x, h, z=ZA):
    """frente de los dientes corrido h hacia afuera"""
    return z - 0.042 + (0.042 + h) * np.sqrt(np.clip(1 - ((x - 0.0008) / (0.0302 + h)) ** 2, 0.02, 1))


def _curva(t, y):
    a = np.abs(t)
    f = np.polynomial.polynomial.Polynomial.fit(np.r_[-T[::-1], T], np.r_[y[::-1], y], 8)
    return np.where(a > 0.93, np.interp(a, T, y), f(a))


def frente(T3, U3, X, tanda=400):
    """z de la piel vista de frente en cada (x, y), con su UV"""
    a, b, c = T3[:, 0, :2], T3[:, 1, :2], T3[:, 2, :2]
    det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(det) > 1e-13
    a, b, c, det, T3, U3 = a[ok], b[ok], c[ok], det[ok], T3[ok], U3[ok]
    Z, W = np.full(len(X), np.nan), np.zeros((len(X), 2))
    for i in range(0, len(X), tanda):
        q = X[i:i + tanda]
        dx, dy = q[:, :1] - c[None, :, 0], q[:, 1:2] - c[None, :, 1]
        u = ((b[:, 1] - c[:, 1]) * dx + (c[:, 0] - b[:, 0]) * dy) / det
        v = ((c[:, 1] - a[:, 1]) * dx + (a[:, 0] - c[:, 0]) * dy) / det
        w = 1 - u - v
        z = np.where((u > -1e-5) & (v > -1e-5) & (w > -1e-5), u * T3[:, 0, 2] + v * T3[:, 1, 2] + w * T3[:, 2, 2], -9)
        k = z.argmax(1)
        r = np.arange(len(q))
        Z[i:i + tanda] = np.where(z[r, k] > -1, z[r, k], np.nan)
        W[i:i + tanda] = u[r, k, None] * U3[k, 0] + v[r, k, None] * U3[k, 1] + w[r, k, None] * U3[k, 2]
    return Z, W


def recorte(V, F):
    """saca de la malla del juego la boca entera (labios, puntas y lo de adentro) y devuelve que triangulos quedan y el contorno ordenado, en vertices de V"""
    _, uno, inv = np.unique(np.round(V / 2e-5).astype(int), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    P, G = V[uno], inv[F]
    x, y = P[:, 0] - XC, P[:, 1] - 1.6325
    adentro = ((np.abs(x) / 0.0350) ** 2.3 + (np.abs(y) / np.where(y > 0, 0.0145, 0.0170)) ** 2.3 < 1) & (P[:, 2] > 0.100)
    queda = ~adentro[G].any(1) & (G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 0] != G[:, 2])
    # se queda solo lo que sigue unido al resto de la cara (afuera los pedazos sueltos del interior de la boca)
    et = np.arange(len(P))
    g = G[queda]
    while True:
        m = et[g].min(1)
        n = et.copy()
        for k in range(3):
            np.minimum.at(n, g[:, k], m)
        n = n[n]
        if (n == et).all():
            break
        et = n
    caja = (np.abs(P[:, 0]) < 0.045) & (P[:, 1] > 1.590) & (P[:, 1] < 1.672) & (P[:, 2] > 0.095)
    grandes = [e for e in np.unique(et[g]) if not caja[(et == e)].all()]
    queda &= np.isin(et[G[:, 0]], grandes)
    g = G[queda]
    e = np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]])
    u, c = np.unique(np.sort(e, 1), axis=0, return_counts=True)
    b = u[(c == 1) & caja[u].all(1)]
    vec = {}
    for q, r in b:
        vec.setdefault(int(q), []).append(int(r))
        vec.setdefault(int(r), []).append(int(q))
    mejor, visto = [], set()
    for a in vec:
        if a in visto:
            continue
        orden, ant = [a], -1
        visto.add(a)
        while True:
            s = [k for k in vec[orden[-1]] if k != ant and k not in visto]
            if not s:
                break
            ant = orden[-1]
            orden.append(s[0])
            visto.add(s[0])
        if len(orden) > len(mejor):
            mejor = orden
    cierra = mejor[0] in vec[mejor[-1]]
    L = P[mejor]
    if (L[:, 0] * np.roll(L[:, 1], -1) - np.roll(L[:, 0], -1) * L[:, 1]).sum() < 0:          # en contra del reloj, visto de frente
        mejor = mejor[::-1]
    print("boca nueva: %d triangulos afuera, contorno de %d puntos, cerrado %s, dobles %d" % ((~queda).sum(), len(mejor), cierra, sum(len(k) != 2 for k in vec.values())))
    return queda, uno, inv, np.array(mejor)


def curvas(an, abre):
    """filo y borde del labio en la sonrisa, por columna (an = angulo alrededor de la boca, 0 = comisura izquierda de el)"""
    t, sup = np.cos(an), np.sin(an) >= 0
    fx = CEN + MED * t
    fy = np.where(sup, _curva(t, ARR_FILO), filo_abajo(t, abre))
    grueso = 0.0056 * (1 - np.abs(t) ** 5) + 0.0004
    bx = CEN + (MED + 0.0010) * t
    by = np.where(sup, _curva(t, ARR_BORDE), fy - grueso)
    return t, sup, np.c_[fx, YC + fy], np.c_[bx, YC + by]


def armar(V, F, U, N, campo, abre=0.0165, filas=22):
    """V, F, U, N = cara con la boca cerrada; campo(borde cerrado, borde en la sonrisa) da mover(P) = cuanto se corre la piel de alrededor. Devuelve los triangulos que quedan y el parche: V0 (cerrada), V1 (sonrisa), F, U y su fila"""
    V = V.astype(np.float64)
    queda, uno, inv, orden = recorte(V, F)
    P, G = V[uno], inv[F]
    B = P[orden]
    n = len(B)
    ce = np.array([XC, 1.6325])
    q = (B[:, :2] - ce) / np.where((B[:, 1] > ce[1])[:, None], [0.0350, 0.0145], [0.0350, 0.0170])
    an = np.unwrap(np.arctan2(q[:, 1], q[:, 0]))
    an = np.maximum.accumulate(an - 1e-9 * np.arange(n)[::-1])
    for _ in range(12):                                                                      # angulos parejos: el contorno va en zigzag por los triangulos
        a = np.r_[an[-1] - 2 * np.pi, an, an[0] + 2 * np.pi]
        an = 0.5 * an + 0.25 * (a[:-2] + a[2:])
    # ---- cerrada: el borde del labio de labios.py
    t, sup, Fs, Os = curvas(an, abre)
    c = (1 - t**2).clip(0, 1)
    x0 = XC + XW * t
    ys = 1.6333 - 0.0010 * (XW * t / 0.024) ** 2
    H = np.where(sup, 0.0061 * c**0.62, 0.0080 * c**0.80) + 0.0002
    O0 = np.c_[XC + (XW + 0.0006) * t, ys + np.where(sup, H, -H)]
    F0 = np.c_[x0, ys + np.where(sup, 1e-5, -1e-5)]
    r = np.linspace(0, 1, filas)
    xy = B[None, :, :2] + (O0 - B[:, :2])[None] * r[:, None, None]
    cerca = (np.abs(V[F][:, :, 0]) < 0.045).all(1) & (V[F][:, :, 1] > 1.600).all(1) & (V[F][:, :, 1] < 1.662).all(1)
    z, uv = frente(V[F][cerca], U[F][cerca].astype(np.float64), xy.reshape(-1, 2))
    z = z.reshape(filas, n)
    uv = uv.reshape(filas, n, 2)
    z[0] = B[:, 2]
    iv = uno[orden]
    uv[0] = U[iv]
    for i in range(1, filas):
        z[i] = np.where(np.isnan(z[i]), z[i - 1], z[i])
    R = np.concatenate([xy, z[..., None]], 2)
    # ---- sonrisa. La piel entre el contorno y el labio: sale con la misma pendiente que la piel de afuera y llega al borde del labio de la foto
    a_ = 1 - np.abs(t) ** 3
    hO = np.where(sup, 0.0088 + (0.0062 - 0.0088) * a_, 0.0088 + (-0.0004 - 0.0088) * a_)
    hF = np.where(sup, 0.0080 + (0.0036 - 0.0080) * a_, 0.0080 + (-0.0016 - 0.0080) * a_)
    SO = np.c_[Os, arco(Os[:, 0], hO)]
    SF = np.c_[Fs, arco(Fs[:, 0], hF)]
    mover = campo(R[-1], SO)
    DB = mover(B)
    af = B - (R[3] - B) * (0.0025 / np.maximum(np.linalg.norm(R[3] - B, axis=1), 1e-6))[:, None]
    dB = (DB - mover(af)) / 0.0025
    lar = np.linalg.norm(R[-1] - R[0], axis=1)[:, None]
    pa = lambda M, k: np.stack([sum(np.roll(M[:, j], i) for i in range(-k, k + 1)) / (2 * k + 1) for j in range(M.shape[1])], 1)  # noqa: E731
    dB = pa(dB, 6)
    DO = SO - R[-1]
    u = r[:, None, None]
    sal = np.stack([0 * t, 0 * t, np.where(sup, -0.0030, -0.0085) * a_], 1)                       # debajo del labio la piel sube de a poco hasta el borde: con un escalon el labio parecia un tubo pegado
    D = (2 * u**3 - 3 * u**2 + 1) * DB + (u**3 - 2 * u**2 + u) * lar * dB + (3 * u**2 - 2 * u**3) * DO + (u**3 - u**2) * (0.6 * (DO - DB) + sal)
    S = R + D
    for _ in range(40):                                                                      # sin los pellizcos de la malla vieja
        m = 0.25 * (np.roll(S, 1, 1) + np.roll(S, -1, 1))[1:-1] + 0.25 * (S[:-2] + S[2:])
        k = (_s(np.arange(1, filas - 1) / 5.0) * 0.6)[:, None, None]
        S[1:-1] += (m - S[1:-1]) * k
    # ---- el labio: del borde al filo, abombado, y da la vuelta para adentro
    fu = np.stack([np.cos(an) * 0.55, np.sin(an)], 1)
    fu /= np.linalg.norm(fu, axis=1, keepdims=True)                                          # se aleja de la abertura
    nor = np.stack([(Fs[:, 0] - 0.0008) / 0.0352**2, 0 * t, (arco(Fs[:, 0], 0.005) - (ZA - 0.042)) / 0.047**2], 1)
    nor /= np.linalg.norm(nor, axis=1, keepdims=True)
    k = np.linspace(0, 1, 15)[1:]                                                            # 0 = borde con la piel, 1 = filo
    ab = np.where(sup, 0.0013, 0.0015) * a_ + 0.0003
    lab1 = SO + (SF - SO) * k[:, None, None] + nor * (ab[None, :] * (6.75 * k**2 * (1 - k))[:, None])[..., None]
    lab1[..., 1] += ((k**2 - k)[:, None] * np.where(sup, -0.0006, 0.0008) * a_)               # el filo es redondo, no una cunia
    lab0 = R[-1] + (np.c_[F0, z[-1] - 0.0065] - R[-1]) * k[:, None, None]
    atras = np.array([0, 0, -1.0]) * (t**2)[:, None] - nor * (1 - t**2)[:, None]
    atras /= np.linalg.norm(atras, axis=1, keepdims=True)
    f3 = np.c_[fu, 0 * t]
    vu = np.radians(np.array([25, 50, 75, 100]))
    ra = np.where(sup, 0.0013, 0.0014)[:, None]
    ded = np.stack([SF + ra * (atras * np.sin(v) + f3 * (1 - np.cos(v))) for v in vu])       # filo redondeado
    S1 = np.c_[CEN + 0.0345 * np.cos(an), YC + np.where(sup, 0.0190 * np.sin(an), -0.0060 * np.abs(np.sin(an)) + 0.0225 * np.sin(an))]
    zs = np.where(sup, 0.0022, -0.0090) * np.abs(np.sin(an)) + 0.0036 * (1 - np.abs(np.sin(an)))
    S1 = np.c_[S1, arco(S1[:, 0], zs)]
    q = np.linspace(0, 1, 12)[1:, None, None]
    w = 3 * q**2 - 2 * q**3
    baj = ded[-1] + (S1 - ded[-1]) * q + (atras + 0 * f3) * 0.0006 * np.sin(np.pi * q)
    g_ = np.linspace(0, 1, 26)[1:, None]
    cie = 1 - 0.90 * _s((g_ - 0.55) / 0.45)
    fon = np.stack([CEN + (S1[:, 0] - CEN) * cie, YC - 0.004 + (S1[:, 1] - YC + 0.004) * cie, S1[:, 2] + (0.066 - S1[:, 2]) * g_**1.1], 2)
    S = np.concatenate([S, lab1, ded, baj, fon])
    nin = len(ded) + len(baj) + len(fon)
    F0z = np.c_[F0, z[-1] - 0.0065]
    inn = np.stack([F0z + f3 * 0.0002 * (i + 1) + np.array([0, 0, -0.0015 * (i + 1)]) for i in range(nin)])
    R = np.concatenate([R, lab0, inn])
    uv = np.concatenate([uv, np.repeat(uv[-1:], len(S) - filas, 0)])
    m = len(S)
    f = di._tira(m, n, True)
    nn = di.normales(S.reshape(-1, 3), f)
    mira = np.sign((di.normales(V, F)[iv] * N[iv]).sum())                                    # la malla del juego gira al reves que sus normales: el parche tiene que ir igual
    if nn[: n * filas, 2].mean() * mira < 0:
        f = f[:, ::-1]
    nn0 = di.normales(R.reshape(-1, 3), f) * mira
    print("boca nueva: %d x %d, ancho %.1f mm, abertura %.1f mm, comisuras %.1f mm bajo los ojos" % (m, n, 1e3 * np.ptp(SF[:, 0]), 1e3 * (SF[sup][np.abs(t[sup]).argmin(), 1] - SF[~sup][np.abs(t[~sup]).argmin(), 1]), 1e3 * (1.7035 - YC)))
    return dict(queda=queda, contorno=iv, V0=R.reshape(-1, 3), V1=S.reshape(-1, 3), F=f, U=uv.reshape(-1, 2).astype(np.float32), N0=nn0, N1=di.normales(S.reshape(-1, 3), f) * mira,
                fila=np.repeat(np.arange(m), n), filas=filas, nlab=len(lab1), n=n, an=an, O0=np.c_[O0, z[-1]], SO=SO)


def piel_que_sigue(V, F, mandibula, risa):
    """campo de la piel de alrededor: la sonrisa de musculos de dientes.py, corregida para que en el borde de los labios coincida con la foto, mas nariz, pomulos y cejas"""
    P, o, inv, zona, e = di.sonrisa(V, F, mandibula, risa, 0.0, base=True)
    from mathutils.kdtree import KDTree

    kd = KDTree(len(P))
    for i, q in enumerate(P):
        kd.insert(q, i)
    kd.balance()

    def leer(X):
        r = np.zeros((len(X), 3))
        for i, x in enumerate(X):
            v = kd.find_n(x, 6)
            w = np.array([1 / (a[2] + 2e-4) ** 2 for a in v])
            r[i] = (o[[a[1] for a in v]] * w[:, None]).sum(0) / w.sum()
        return r

    # el resto de la cara tambien sonrie (Agustin 20:46: "falta que la sonrisa deforme la nariz, los ojos mas achinados las cejas")
    x, y, z = P.T
    ade = _s((z - 0.095) / 0.03)
    k_ = risa / 1.75
    for s, q in ((1, 1.05), (-1, 0.95)):
        g = lambda c, r: np.exp(-(((P - np.array([s * c[0], c[1], c[2]])) / np.array(r)) ** 2).sum(1)) * q * k_  # noqa: E731
        o += g((0.0165, 1.6640, 0.1600), (0.0070, 0.0085, 0.0120))[:, None] * np.array([s * 0.0022, 0.0016, -0.0010])          # ala de la nariz: se ensancha y sube
        o += g((0.0390, 1.6760, 0.1430), (0.0150, 0.0120, 0.0220))[:, None] * np.array([s * 0.0014, 0.0040, 0.0036])          # pomulo que sube y se adelanta
        o += g((0.0310, 1.6885, 0.1500), (0.0150, 0.0050, 0.0160))[:, None] * np.array([0.0, 0.0022, 0.0020])                # bolsa debajo del ojo
        o += g((0.0450, 1.7230, 0.1400), (0.0140, 0.0080, 0.0250))[:, None] * np.array([0.0, 0.0004, 0.0])                   # cola de la ceja
    o[:, 1] -= 0.0011 * k_ * np.exp(-((x / 0.009) ** 2) - (((y - 1.6600) / 0.0080) ** 2)) * ade                              # la punta de la nariz baja
    base = o.copy()

    def campo(O0, SO):
        j = np.arange(0, len(O0), 5)
        p = O0[j]
        r = SO[j] - p - leer(p)
        nu = lambda a, b: np.exp(-((np.linalg.norm(a[:, None] - b[None], axis=2) / 0.0125) ** 2))  # noqa: E731
        w = np.linalg.solve(nu(p, p) + 0.06 * np.eye(len(p)), r)
        c = np.flatnonzero(zona & (np.linalg.norm(P - np.array([0, 1.632, 0.155]), axis=1) < 0.065))
        o[c] += nu(P[c], p) @ w
        return leer

    return campo, (lambda: o[inv].astype(np.float32)), base
