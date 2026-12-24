# RENDER META DE MESSI (24/12 tc7k1c): saca lo de muneco. Un solo campo de movimiento (metros, ejes del juego: x costado, y alto, z adelante) que corre
# igual la piel, la barba, las cejas y la pelusa, asi nada se separa. No toca el interior de la boca ni la linea de los parpados.
# Anatomia: esternocleidomastoideo de la mastoides al manubrio, nuez a media altura del cuello, hueco sobre el esternon (Gray, lamina del cuello).
import numpy as np


def _bulto(P, c, r):
    return np.exp(-0.5 * (((P - np.array(c)) / np.array(r)) ** 2).sum(-1))


def _musculo(ang, y, r, ancho, corre=0.0):
    """esternocleidomastoideo: baja desde atras de la oreja y da la vuelta al cuello hasta el esternon. Distancia medida sobre la piel"""
    t = np.clip((Y0 - y) / (Y0 - Y1), -0.2, 1.2)
    lin = np.radians(A0 + (A1 - A0) * t)
    pend = np.radians(A0 - A1) * r / (Y0 - Y1)
    d = (ang - lin) * r / np.sqrt(1 + pend**2) - corre
    pu = np.clip((t + 0.02) / 0.6, 0, 1) * np.clip((1.10 - t) / 0.2, 0, 1)
    pu = pu * pu * (3 - 2 * pu)
    return np.exp(-0.5 * (d / ancho) ** 2) * pu


def campo(P, cuello=1.0, gesto=1.0):
    P = np.asarray(P, np.float64)
    o = np.zeros_like(P)
    f = np.stack([P[..., 0], np.zeros(P.shape[:-1]), P[..., 2] - (0.045 + np.clip(1.56 - P[..., 1], -0.05, 0.10) * 0.35)], -1)      # hacia afuera del cuello, que va inclinado
    r = np.maximum(np.linalg.norm(f, axis=-1), 1e-6)
    f /= r[..., None]
    for s, k in ((1, 1.15), (-1, 0.9)):                    # el lado hacia donde mira se marca un poco mas
        a = np.arctan2(s * P[..., 0], P[..., 2] - (0.045 + np.clip(1.56 - P[..., 1], -0.05, 0.10) * 0.35))
        m = _musculo(a, P[..., 1], r, 0.0075)
        v = _musculo(a, P[..., 1], r, 0.0065, -0.016) + 0.7 * _musculo(a, P[..., 1], r, 0.008, 0.018)      # el surco de adelante y el de atras
        o += f * ((0.0036 * m - 0.0021 * v) * k * cuello)[..., None]
    o += f * ((0.0040 * _bulto(P, NUEZ, (0.0085, 0.0095, 0.03)) - 0.0050 * _bulto(P, HUECO, (0.010, 0.010, 0.03))) * cuello)[..., None]
    # gesto: ninguna cara es pareja. Comisura izquierda un milimetro mas alta, ceja derecha mas baja, mandibula apenas corrida, entrecejo por el sol
    y = np.zeros(P.shape[:-1])
    y += 0.0011 * _bulto(P, (0.026, 1.628, 0.150), (0.013, 0.010, 0.03)) - 0.0003 * _bulto(P, (-0.026, 1.628, 0.150), (0.013, 0.010, 0.03))
    y += -0.0016 * _bulto(P, (-0.026, 1.722, 0.160), (0.020, 0.006, 0.04)) - 0.0007 * _bulto(P, (0.026, 1.722, 0.160), (0.020, 0.006, 0.04))
    o[..., 1] += y * gesto
    o[..., 0] += gesto * 0.0011 * _bulto(P, (0.0, 1.590, 0.130), (0.050, 0.022, 0.06))
    o[..., 2] += gesto * 0.0009 * _bulto(P, (0.040, 1.650, 0.140), (0.014, 0.014, 0.03))
    return o.astype(np.float32)


# medido en la malla (cabeza inclinada hacia adelante): lobulo a 1.655, menton 1.58, quiebre del cuello con el pecho 1.52
Y0, Y1, A0, A1 = 1.628, 1.492, 105.0, 10.0       # altura y angulo (0 = adelante) de las dos puntas del musculo
NUEZ, HUECO = (0.0, 1.547, 0.108), (0.0, 1.488, 0.106)


def comisura(V, F, c=(0.0285, 1.6305, 0.148), radio=0.0058, vueltas=70):
    """la malla de la cara trae bultos y puntas en la comisura izquierda (el lado derecho esta bien): los alisa sin mover el resto"""
    V = np.asarray(V, np.float64)
    _, i0, k = np.unique((V * 2e5).round().astype(np.int64), axis=0, return_index=True, return_inverse=True)
    k = k.ravel()
    P = V[i0]
    w = np.clip(1.6 - np.linalg.norm((P - np.array(c)) * [1, 1, 0.6], axis=1) / radio, 0, 1)
    w = w * w * (3 - 2 * w)
    f = k[F]
    f = f[(w[f] > 0).any(1)]
    e = np.unique(np.sort(np.r_[f[:, :2], f[:, 1:], f[:, ::2]], 1), axis=0)
    e = e[e[:, 0] != e[:, 1]]
    # los bordes abiertos (labio contra labio, si los hay) se alisan solo a lo largo
    n = np.bincount(e.ravel(), minlength=len(P)).astype(float)
    Q = P.copy()
    for i in range(vueltas):
        for g in ((0.5,) if i % 6 else (0.5, -0.3)):
            s = np.zeros_like(Q)
            for a, b in ((0, 1), (1, 0)):
                for q in range(3):
                    s[:, q] += np.bincount(e[:, a], Q[e[:, b], q], len(P))
            Q += (w * g)[:, None] * np.where(n[:, None] > 0, s / np.maximum(n, 1)[:, None] - Q, 0)
    return (V + (Q - P)[k]).astype(np.float32)


def normales(V, F, V2, N):
    """normales nuevas = las del juego mas lo que giro la superficie"""
    k = np.unique((np.asarray(V, np.float64) * 2e5).round().astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    r = []
    for q in (V, V2):
        fn = np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]).astype(np.float64)
        s = np.stack([sum(np.bincount(k[F[:, i]], fn[:, j], k.max() + 1) for i in range(3)) for j in range(3)], -1)
        r.append((s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-20))[k])
    if (r[0] * N).sum() < 0:
        r = [-x for x in r]
    M = N + r[1] - r[0]
    q = np.linalg.norm(r[1] - r[0], axis=1) > 0.25           # donde cambio mucho (la comisura rota) manda la superficie
    M[q] = r[1][q]
    return (M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)).astype(np.float32)


def boca_sana(V, F):
    """los dos lugares rotos del lado izquierdo: la comisura y el tramo del labio de abajo que llega a ella"""
    V = comisura(V, F, (0.0295, 1.6295, 0.150), 0.0062, 110)
    return comisura(V, F, (0.0220, 1.6308, 0.1590), 0.0036, 60)
