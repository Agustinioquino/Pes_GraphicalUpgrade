# RENDER META DE MESSI (24/12 tc7k1c), pedido de Agustin 18:16: "las texturas de los labios no es muy buena".
# La textura del juego trae los labios malva, con la sombra de las comisuras y rayas estiradas pintadas encima. Aca se borran y se hacen de nuevo por cuenta, sobre la malla (no se estiran al
# abrir la boca). Color medido en una foto real: labio de abajo R/G 2.9 y G/B 1.2, labio de arriba R/G 3.1 y G/B 1.6, borde humedo de adentro R/G 5.2 y la mitad de luz; la piel de al lado 2.6 y 1.8.
import numpy as np

import dientes as di

# color respecto de la piel de al lado, medido en su foto de frente con la camiseta rosa: el de arriba es casi piel (0.94, 0.78, 0.91), el de abajo un rosa palido (1.06, 0.93, 1.49)
ARRIBA, ABAJO, MOJADO = np.array([0.96, 0.80, 0.90]), np.array([0.95, 0.62, 1.22]), np.array([0.70, 0.36, 0.50])      # el de abajo, medido en su foto de frente: 0.87 / 0.80 / 1.10 de la piel de al lado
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
    labio = 1 - _s((lejos + 0.0020) / 0.0032)                                                # se funde en 3 mm: Agustin 24/12 20:45, "no me convencen los labios tan marcados"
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
    tl = np.where(sup[:, None], ARRIBA, ABAJO)     # respecto de la piel de al lado
    tl = tl * (1 - 0.10 * (1 - t)) * (0.94 + 0.06 * np.sin(x * 390 + 1.0)[:, None])
    pu = _s((np.abs(x) - 0.0150) / 0.0085)[:, None]                                         # en las puntas la parte humeda casi no se ve: menos roja
    hu = np.array([0.80, 0.50, 0.58]) * (1 - pu) + np.array([0.76, 0.60, 0.64]) * pu
    lab = 0.5 * (piel + med) * (tl * (1 - humedo[:, None]) + hu * humedo[:, None])
    lab = np.where(s[:, None] < -0.0025, np.array([0.24, 0.088, 0.080]), lab)
    reb = np.exp(-(((lejos - 0.0002) / 0.0007) ** 2)) * (np.abs(x) < XW) * (s > 0)              # reborde claro que marca el limite
    piel = piel * (1 + 0.015 * reb[:, None])
    q = labio[:, None]
    nuevo = piel * (1 - q) + lab * q
    tapa = np.where(zona, 1 - _s((lejos - 0.0035) / 0.0045), 0.0)
    tapa = np.where(zona & (s < 0) & (np.abs(x) < XW + 0.004) & (np.abs(y - ys) < 0.022), 1.0, tapa)
    lin = np.stack([x * 1000, s * 1000, np.where(sup, 9.0, 0.0)], 1)
    # hacia las comisuras las lineas se abren en abanico
    lin[:, 0] *= 1 - 0.018 * (s * 1000).clip(0, 9) * np.abs(x) / XW
    f = lambda a: (a * zona if a.ndim == 1 else a * zona[:, None])[inv].astype(np.float32)  # noqa: E731
    return dict(lab_color=f(nuevo), lab_tapa=f(tapa), lab_labio=f(labio), lab_humedo=f(humedo), lab_reborde=f(reb * 0.35), lab_uv=f(lin), piel_limpia=f(piel))


def tono(base, k, sup, t, x):
    """color del labio de la boca nueva. k = 0 en el borde con la piel, 1 en el filo, mas de 1 adentro. Devuelve color, labio (0 a 1) y humedo (0 a 1)"""
    u = sup[:, None]
    seco = np.where(u, ARRIBA, ABAJO) * (0.96 + 0.05 * np.sin(x * 390 + 1.0)[:, None])
    ini, largo = np.where(sup, 0.88, 0.62 + 0.20 * np.abs(t) ** 3), np.where(sup, 0.35, 0.40)                  # arriba la parte mojada empieza casi en el filo: con 0.78 quedaba una raya de brillo a todo lo largo
    h = _s((k - ini) / largo)
    b = _s((k + 0.10) / 0.62)[:, None]
    c = base * (1 + (seco - 1) * b)
    c = c * (1 - h[:, None]) + base * MOJADO * h[:, None]
    d = _s((k - 1.15) / 0.8)[:, None]
    c = c * (1 - d) + np.array([0.23, 0.075, 0.068]) * d
    d = _s((k - 2.2) / 1.6)[:, None]
    return c * (1 - d) + np.array([0.13, 0.040, 0.036]) * d, _s((k + 0.05) / 0.45), h


def con_boca_nueva(b, color):
    """lo mismo para la cara recortada mas la boca de boca_nueva.py: la piel sale de la misma cuenta, asi no se nota donde empieza el parche; del borde del labio para adentro manda la fila"""
    n = len(b["v0"])
    V = np.concatenate([b["v0"], b["V0"]]).astype(np.float32)
    F = np.concatenate([b["F_vieja"], b["F"][: 2 * b["n"] * (b["filas"] - 1)] + n])
    U = np.concatenate([b["U_vieja"], b["U"]])
    N = np.concatenate([b["N_vieja"], b["N0"]])
    d = labios(V, F, U, N, color)
    q = b["fila"].astype(float)
    t = np.cos(b["an"])[np.tile(np.arange(b["n"]), int(q.max()) + 1)]
    f0, nl = b["filas"] - 1, b["nlab"]
    k = (q - f0) / nl                                                                        # 0 = borde con la piel, 1 = filo del labio, mas = adentro
    lab = k > 0
    i = np.flatnonzero(lab)
    j = n + (f0 * b["n"] + (np.arange(len(q)) % b["n"]))[i]                                  # el punto del borde de esa misma columna
    sup = np.sin(b["an"])[np.arange(len(q)) % b["n"]] >= 0
    alto = np.where(sup, 6.1, 8.0) * (1 - t**2).clip(0.02, 1) ** 0.7
    base = d["piel_limpia"][n + f0 * b["n"] + (np.arange(len(q)) % b["n"])]
    c, l, h = tono(base, k, sup, t, V[n:, 0])
    d["lab_color"][n + i] = c[i]
    d["lab_tapa"][n + i] = 1.0
    d["lab_labio"][n + i] = l[i]
    d["lab_humedo"][n + i] = h[i]
    d["lab_reborde"][n + i] = 0.0
    d["lab_uv"][n + i] = np.stack([(XW * t * 1000), (alto * (1 - k)).clip(-30, 9), np.where(sup, 9.0, 0.0)], 1)[i]
    d.pop("piel_limpia")
    return d
