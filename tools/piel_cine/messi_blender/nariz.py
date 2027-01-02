# RENDER META DE MESSI (24/12 tc7k1c), pedido de Agustin 18:24: "a la nariz tambien hay que darle un poco mas de trabajo". La del juego tiene pocos triangulos: la punta es un disco plano y el ala
# termina sin surco. Se redondea y se le suman los volumenes que se ven en sus fotos: dos cartilagos en la punta con un hundido apenas marcado en el medio, surco del ala, ala con
# cuerpo, columela mas angosta que la punta y el ensanche chico de los huesos a media nariz (Gray, cartilagos de la nariz). Medido sobre la malla, en metros
import numpy as np

import oreja as orj

SURCO = [(0.0142, 1.6738, 0.1745), (0.0168, 1.6757, 0.1700), (0.0194, 1.6728, 0.1642), (0.0206, 1.6670, 0.1606), (0.0192, 1.6602, 0.1628)]


def _linea(P, c):
    c = np.asarray(c, float)
    d, t = np.full(len(P), 1.0), np.zeros(len(P))
    for i in range(len(c) - 1):
        v = c[i + 1] - c[i]
        u = np.clip((P - c[i]) @ v / (v @ v), 0, 1)
        e = np.linalg.norm(P - c[i] - u[:, None] * v, axis=1)
        s = e < d
        d[s], t[s] = e[s], (i + u[s]) / (len(c) - 1)
    return d, t


def relieve(V, F, N, fuerza=1.0):
    """devuelve V, N y donde van los poros grandes y la piel mas roja (0 a 1)"""
    V, N = V.astype(np.float64), N.astype(np.float64)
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
    x, y, z = P.T
    caja = np.clip((0.027 - np.abs(x)) / 0.006, 0, 1) * np.clip((y - 1.6525) / 0.004, 0, 1) * np.clip((1.712 - y) / 0.010, 0, 1) * np.clip((z - 0.150) / 0.006, 0, 1)
    P = orj._alisar(P, e, caja * 0.9, 22)
    n = normal(P) * signo
    x, y, z = P.T
    fuera = np.clip((n[:, 2] + 0.25) / 0.4, 0, 1) + np.clip(np.abs(n[:, 0]) - 0.3, 0, 0.5)
    fuera = np.clip(fuera, 0, 1) * np.clip((z - 0.152) / 0.006, 0, 1)                             # no adentro de la fosa
    b = lambda c, r: np.exp(-0.5 * (((P - np.array(c)) / np.array(r)) ** 2).sum(1))  # noqa: E731
    h = np.zeros(len(P))
    for s, q in ((-1, 0.92), (1, 1.05)):
        m = np.array([s, 1, 1])
        h += q * 0.70 * b((s * 0.0044 + 0.0004, 1.6685, 0.1890), (0.0030, 0.0034, 0.010))          # cartilago de la punta
        d, t = _linea(P, np.array(SURCO) * m)
        an = np.interp(t, (0, 0.3, 1), (0.0024, 0.0017, 0.0015))
        h -= q * 0.95 * np.exp(-0.5 * (d / an) ** 2) * np.interp(t, (0, 0.35, 0.8, 1), (0.0, 0.75, 1, 0.6)) * (x * s > 0)
        h += q * 0.35 * b((s * 0.0172, 1.6675, 0.1690), (0.0040, 0.0042, 0.0055)) * (x * s > 0)         # cuerpo del ala
        h -= q * 0.40 * b((s * 0.0105, 1.6735, 0.1800), (0.0028, 0.0045, 0.0060))                      # hundido entre punta y ala
        h += q * 0.10 * b((s * 0.0060, 1.6950, 0.1760), (0.0045, 0.0085, 0.0120))                      # huesos
    h -= 0.38 * b((0.0004, 1.6680, 0.1890), (0.0013, 0.0050, 0.010))                               # hundido del medio
    h -= 0.35 * b((0.0004, 1.6790, 0.1830), (0.0050, 0.0022, 0.010))                               # quiebre arriba de la punta
    P = P + n * (h * fuera * caja * fuerza * 1e-3)[:, None]
    for s in (-1, 1):                                                                            # fosas mas hondas: desde abajo se veia el fondo enseguida
        c = np.array([s * 0.0110 + 0.0004, 1.6665, 0.1715])
        w = np.exp(-0.5 * (((P - c) / np.array([0.0030, 0.0036, 0.0055])) ** 2).sum(1)) * np.clip(-n[:, 1] / 0.4, 0, 1) * (1 - fuera)
        P = P + w[:, None] * np.array([-s * 0.0005, 0.0068, -0.0018]) * fuerza          # prueba 3: 7 mm (eran 4): "deberian ser agujeros de verdad"
    P = orj._alisar(P, e, caja * 0.5, 8)
    n = normal(P) * signo
    t = np.clip(caja[k] * 1.4, 0, 1)[:, None]
    M = N * (1 - t) + n[k] * t
    x, y, z = P.T
    po = np.clip((0.0235 - np.abs(x)) / 0.005, 0, 1) * np.clip((y - 1.655) / 0.004, 0, 1) * np.clip((1.690 - y) / 0.012, 0, 1) * np.clip((z - 0.158) / 0.006, 0, 1) * fuera
    return (V + (P - V[i0])[k]).astype(np.float32), (M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-9)).astype(np.float32), po[k].astype(np.float32)
