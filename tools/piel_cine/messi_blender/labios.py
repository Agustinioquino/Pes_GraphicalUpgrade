# RENDER META DE MESSI (24/12 tc7k1c), pedido de Agustin 18:16: "las texturas de los labios no es muy buena".
# La textura del juego trae los labios malva, con la sombra de las comisuras y rayas estiradas pintadas encima. Aca se borran y se hacen de nuevo por cuenta, sobre la malla (no se estiran al
# abrir la boca). Color medido en una foto real: labio de abajo R/G 2.9 y G/B 1.2, labio de arriba R/G 3.1 y G/B 1.6, borde humedo de adentro R/G 5.2 y la mitad de luz; la piel de al lado 2.6 y 1.8.
import numpy as np

import dientes as di

XW = 0.0262                                                                                  # media boca, cerrada


def _s(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def labios(V, F, U, N, color):
    """V = cara con la boca cerrada; color(uv) = textura en lineal. Devuelve por vertice: color nuevo, cuanto tapa a la textura, labio (0 a 1), humedo (0 a 1), reborde y (a lo ancho, hacia afuera, lado)"""
    V = V.astype(np.float64)
    _, uno, inv = np.unique(np.round(V / 2e-5).astype(int), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    P = V[uno]
    n = di.normales(P, inv[F])
    n *= np.sign((n * N[uno]).sum())
    x, y = P[:, 0] - 0.0006, P[:, 1]
    zona = (np.abs(x) < 0.045) & (y > 1.590) & (y < 1.665) & (P[:, 2] > 0.110)
    ys = 1.6333 - 0.0010 * (x / 0.024) ** 2
    c = (1 - (x / XW) ** 2).clip(0, 1)
    ond = 0.00025 * np.sin(x * 2100 + 0.7) + 0.00018 * np.sin(x * 4700 + 2.0)               # el borde real no es una linea perfecta
    arriba = 0.0061 * c**0.62 * (1 - 0.15 * np.exp(-((x / 0.0024) ** 2)) + 0.05 * np.exp(-(((np.abs(x) - 0.0058) / 0.003) ** 2))) + ond * c
    abajo = 0.0080 * c**0.80 + ond * c
    sup = y > ys
    s = np.abs(y - ys)
    s = np.where(n[:, 2] > -0.05, s, -s - 0.0002)                                            # negativo = cara de adentro del labio
    H = np.where(sup, arriba, abajo)
    lejos = np.where(np.abs(x) < XW, s - H, np.hypot(np.abs(x) - XW, y - ys))                # metros desde el borde del labio, negativo adentro
    lejos = np.where((s < 0) & (np.abs(x) < XW), -0.004, lejos)
    labio = 1 - _s((lejos + 0.0004) / 0.0011)
    humedo = np.maximum(1 - _s((s - 0.0002) / 0.0022), (s < 0) * 1.0) * labio
    # piel limpia alrededor: se completa con la de 7 a 12 mm del borde
    C = color(U[uno])
    dep = zona & (n[:, 2] > 0.1) & (lejos > 0.0065) & (lejos < 0.012) & (y < 1.652)
    r = np.flatnonzero(dep)
    r = r[:: max(1, len(r) // 700)]
    k = np.flatnonzero(zona & (lejos < 0.012))
    d = np.linalg.norm(P[k, None] - P[None, r], axis=2)
    w = 1 / (d + 0.002) ** 3
    piel = np.zeros((len(P), 3))
    piel[k] = (w @ C[r]) / w.sum(1, keepdims=True)
    med = np.median(C[r], axis=0)
    t = _s(s / np.maximum(H, 1e-4))[:, None]
    tl = np.where(sup[:, None], np.array([0.90, 0.76, 0.84]), np.array([1.04, 0.86, 1.18]))     # respecto de la piel de al lado
    tl = tl * (1 - 0.10 * (1 - t)) * (0.94 + 0.06 * np.sin(x * 390 + 1.0)[:, None])
    pu = _s((np.abs(x) - 0.0150) / 0.0085)[:, None]                                         # en las puntas la parte humeda casi no se ve: menos roja
    hu = np.array([0.80, 0.36, 0.50]) * (1 - pu) + np.array([0.70, 0.54, 0.60]) * pu
    lab = 0.5 * (piel + med) * (tl * (1 - humedo[:, None]) + hu * humedo[:, None])
    lab = np.where(s[:, None] < -0.0025, np.array([0.24, 0.088, 0.080]), lab)
    reb = np.exp(-(((lejos - 0.0002) / 0.0007) ** 2)) * (np.abs(x) < XW) * (s > 0)              # reborde claro que marca el limite
    piel = piel * (1 + 0.07 * reb[:, None])
    q = labio[:, None]
    nuevo = piel * (1 - q) + lab * q
    tapa = np.where(zona, 1 - _s((lejos - 0.0035) / 0.0045), 0.0)
    tapa = np.where(zona & (s < 0) & (np.abs(x) < XW + 0.004) & (np.abs(y - ys) < 0.022), 1.0, tapa)
    lin = np.stack([x * 1000, s * 1000, np.where(sup, 9.0, 0.0)], 1)
    # hacia las comisuras las lineas se abren en abanico
    lin[:, 0] *= 1 - 0.018 * (s * 1000).clip(0, 9) * np.abs(x) / XW
    f = lambda a: (a * zona if a.ndim == 1 else a * zona[:, None])[inv].astype(np.float32)  # noqa: E731
    return dict(lab_color=f(nuevo), lab_tapa=f(tapa), lab_labio=f(labio), lab_humedo=f(humedo), lab_reborde=f(reb), lab_uv=f(lin))
