# RENDER META DE MESSI (24/12 tc7k1c) version 4: relieve de la oreja. La del juego tiene el borde, el hueco del medio y el lobulo, pero le falta el antihelix (el pliegue en
# forma de Y de adentro) y el canal que lo separa del borde: por eso "la oreja esta lisa" (Agustin 24/12). Anatomia: Gray, lamina del pabellon. Lugar de cada pliegue: medido
# en la malla vista de costado (z adelante, y arriba, milimetros desde z = 5, y = 1745) y comparado con sus fotos.
import numpy as np

E = 0.1571                                     # mm por punto del dibujo de medida (oreja de costado, 700 puntos)
ANTIHELIX = [(412, 508), (372, 500), (330, 478), (300, 440), (288, 395), (292, 350), (304, 318)]
CRUS_ARRIBA = [(304, 318), (314, 285), (332, 250)]
CRUS_ADELANTE = [(304, 318), (340, 318), (378, 330), (405, 342)]
CANAL = [(330, 545), (290, 500), (262, 440), (250, 380), (250, 325), (264, 275), (292, 238), (330, 222)]
FOSA = [(338, 292), (366, 288), (388, 300)]
CONCHA = [(350, 430), (385, 455), (365, 470)]
CYMBA = [(345, 352), (385, 358)]
ANTITRAGO = [(404, 512), (424, 520)]
BORDE = [(450, 545), (430, 600), (380, 604), (310, 548), (250, 470), (222, 380), (222, 305), (256, 225), (318, 196), (372, 215), (408, 262), (420, 330)]


def _dist(q, c):
    """distancia en mm de cada punto a una linea quebrada, y cuanto avanzo (0 a 1)"""
    c = np.asarray(c, float) * E
    d, t = np.full(len(q), 1e9), np.zeros(len(q))
    la = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    for i in range(len(c) - 1):
        v = c[i + 1] - c[i]
        u = np.clip(((q - c[i]) @ v) / (v @ v), 0, 1)
        e = np.linalg.norm(q - c[i] - u[:, None] * v, axis=1)
        s = e < d
        d[s], t[s] = e[s], ((la[i] + u * (la[i + 1] - la[i])) / la[-1])[s]
    return d, t


def _dentro(q, c):
    c = np.asarray(c, float) * E
    s = np.zeros(len(q), bool)
    for a, b in zip(c, np.roll(c, -1, 0)):
        k = (a[1] > q[:, 1]) != (b[1] > q[:, 1])
        s ^= k & (q[:, 0] < (b[0] - a[0]) * (q[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    return s


def _alisar(P, e, w, vueltas):
    n = np.maximum(np.bincount(e.ravel(), minlength=len(P)), 1).astype(float)
    for i in range(vueltas):
        g = 0.5 if i % 2 == 0 else -0.52                        # Taubin: saca las caras planas sin achicar
        s = np.stack([np.bincount(e[:, 0], P[e[:, 1], q], len(P)) + np.bincount(e[:, 1], P[e[:, 0], q], len(P)) for q in range(3)], -1)
        P = P + (w * g)[:, None] * (s / n[:, None] - P)
    return P


def relieve(V, F, N, fuerza=1.0, vueltas=26):
    V, N = V.astype(np.float64), N.astype(np.float64).copy()
    _, i0, k = np.unique((V * 2e5).round().astype(np.int64), axis=0, return_index=True, return_inverse=True)
    k = k.ravel()
    P = V[i0].copy()
    f = k[F]
    e = np.unique(np.sort(np.r_[f[:, :2], f[:, 1:], f[:, ::2]], 1), axis=0)
    e = e[e[:, 0] != e[:, 1]]

    def normal(P):
        c = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
        s = np.stack([sum(np.bincount(f[:, i], c[:, j], len(P)) for i in range(3)) for j in range(3)], -1)
        return s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-20)
    signo = np.sign((normal(P)[k] * N).sum())
    toca = np.zeros(len(P))
    for lado, corre, fu in ((1, 0.0, 1.0), (-1, 0.5, 0.92)):    # las dos orejas de una persona nunca son iguales
        q = np.stack([(P[:, 2] - 0.005) * 1000 + corre, (1.745 - P[:, 1]) * 1000 - corre * 0.6], -1)
        x = lado * P[:, 0]
        zona = (x > 0.060) & (q[:, 0] > 28) & (q[:, 0] < 74) & (q[:, 1] > 26) & (q[:, 1] < 98)
        db, _ = _dist(q, BORDE)
        den = _dentro(q, BORDE)
        w = np.where(zona & (x > 0.066), np.clip(np.where(den, 1.0, 1 - db / 5.0), 0, 1), 0)
        P = _alisar(P, e, w * 0.9, vueltas)
        n = normal(P) * signo
        x = lado * P[:, 0]
        mira = np.clip((lado * n[:, 0] - 0.05) / 0.35, 0, 1)      # solo la cara de afuera; atras no se toca
        h = np.zeros(len(P))
        for c, alto, an, p0, p1 in ((ANTIHELIX, 2.5, 1.75, 0.10, 1.0), (CRUS_ARRIBA, 1.7, 2.1, 1.0, 0.25), (CRUS_ADELANTE, 2.0, 1.45, 1.0, 0.45), (ANTITRAGO, 1.3, 1.6, 1.0, 1.0),
                                    (CANAL, -1.0, 2.0, 0.15, 0.7), (FOSA, -1.5, 1.7, 0.9, 0.9), (CONCHA, -1.8, 3.6, 1.0, 1.0), (CYMBA, -1.2, 1.9, 1.0, 1.0)):
            d, t = _dist(q, c)
            g = alto * np.exp(-0.5 * (d / an) ** 2) * np.interp(t, (0, 0.25, 0.75, 1), (p0, 1, 1, p1))
            h = np.maximum(h, g) if alto > 0 else h
            h = h + (g if alto < 0 else 0)
        h *= np.clip(db / 2.6, 0, 1) * den * zona * mira * fu * fuerza
        P = P + h[:, None] * 1e-3 * (0.75 * np.array([lado, 0, 0]) + 0.25 * n)
        P = _alisar(P, e, w * 0.7, 10)
        # donde la oreja se pega a la cara (Agustin 24/12 18:24: "esta parte de la oreja se ve rara"): la malla trae un filo y una muesca en punta que brillaba como una astilla.
        # Se funde con la mejilla y se le pone el trago, el botoncito que tapa el canal
        b = lambda c, r_: np.exp(-0.5 * (((P[:, 1:] - np.array(c)) / np.array(r_)) ** 2).sum(1)) * (lado * P[:, 0] > 0.058)  # noqa: E731
        une = np.clip(1.25 * b((1.6640, 0.0790), (0.0075, 0.0050)) + 1.0 * b((1.6820, 0.0790), (0.0120, 0.0045)) + 0.8 * b((1.7010, 0.0780), (0.0060, 0.0060)), 0, 1)
        for _ in range(26):
            s = np.stack([np.bincount(e[:, 0], P[e[:, 1], q_], len(P)) + np.bincount(e[:, 1], P[e[:, 0], q_], len(P)) for q_ in range(3)], -1)
            P = P + (une * 0.5)[:, None] * (s / np.maximum(np.bincount(e.ravel(), minlength=len(P)), 1)[:, None] - P)
        tr = b((1.6765, 0.0745), (0.0036, 0.0030)) * fu
        P = P + tr[:, None] * np.array([lado * 0.0022, 0, -0.0026])
        P = _alisar(P, e, np.clip(une + tr, 0, 1) * 0.6, 6)
        q = np.stack([(P[:, 2] - 0.005) * 1000 + corre, (1.745 - P[:, 1]) * 1000 - corre * 0.6], -1)          # un poco mas pegada a la cabeza, como en sus fotos de perfil
        ce = np.where(_dentro(q, BORDE), 1.0, 1 - _dist(q, BORDE)[0] / 12.0).clip(0, 1) * np.clip((lado * P[:, 0] - 0.050) / 0.010, 0, 1)
        P[:, 0] -= lado * 0.0032 * np.clip((0.076 - P[:, 2]) / 0.034, 0, 1.1) * ce * ce * (3 - 2 * ce)
        toca = np.maximum(toca, np.maximum(w, une))
    n = normal(P) * signo
    t = np.clip(toca[k] * 1.5, 0, 1)[:, None]
    M = N * (1 - t) + n[k] * t
    return (V + (P - V[i0])[k]).astype(np.float32), (M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)).astype(np.float32)
