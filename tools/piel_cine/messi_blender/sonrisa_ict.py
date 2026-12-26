# RENDER META DE MESSI, version 11 (25/12 tc7k1c). La sonrisa ya no sale de formulas: sale de los gestos del ICT-FaceKit (USC ICT, licencia MIT), hechos con escaneos de personas reales,
# que ict_a_messi.py dejo ajustados a la cara de Messi en datos/ict_messi.npz. Aca se mezclan los gestos, se pasan a la piel del juego y se arma la boca abierta con los labios,
# la boca por dentro, las encias, la lengua y los dientes de ese modelo. boca_nueva.py (version 10) queda para comparar con boca=v10.
import os

import numpy as np
from mathutils.bvhtree import BVHTree

import boca_nueva as bn
import dientes as di

# sonrisa de su foto de frente con la camiseta rosa (Inter Miami): pesos de cada gesto, 0 a 1. Sin lado = los dos lados; con _L (su izquierda) o _R, uno solo: ninguna sonrisa es pareja
# 25/12, Agustin: "la foto real esta un poco desde arriba y la cara mirando paraa abajo", "la forma de los ojhos, las cejas, y las arrugas, de la nariz tambien". Los pesos de antes
# salian de medir la foto a mano como si fuera de frente (ict_pesos.py) y por eso la boca, las cejas y los ojos caian mal. Ahora salen de medir_foto.py: una red (MediaPipe Face
# Landmarker) lee 478 puntos de la cara en su foto y en nuestro render sacado con la MISMA camara (toma risa_foto), y los pesos son los que llevan cada punto a donde cae en la foto
# (minimos cuadrados con tope 0 a 1, boca atada izquierda = derecha). Quedo a 0.7 mm de media. A mano: la mandibula (el menton leido la abria de mas y dejaba un hueco negro entre los
# dientes), los cachetes parejos entre los dos lados y las cejas 1 mm mas abajo (contra el parpado, no contra la frente)
# Prueba 2 (Agustin 25/12): "la mueca de la sonrisa es muy falsa como si estuviera fingiendo sonreir". La receta sacada solo de los puntos daba labio de arriba enrollado
# (mouthShrugUpper 0.67) y labio de abajo tirado hacia abajo (mouthLowerDown 0.90): una mueca. La red lee en su foto mouthSmile 0.93, mouthUpperUp 0.54, mouthLowerDown 0.24,
# jawOpen 0.17 y eyeSquint 0.67, y en ese render mouthUpperUp 0.25. Sonrisa de verdad (Duchenne): tira el cigomatico, el labio de arriba sube fino y estirado, y el musculo de
# alrededor del ojo sube la mejilla y achina el ojo. Un lado sube un poco mas que el otro, como en la foto
SONRISA = {"mouthSmile_L": 0.90, "mouthSmile_R": 0.84, "mouthUpperUp_L": 0.60, "mouthUpperUp_R": 0.55, "mouthShrugUpper": 0.12, "mouthRollUpper": 0.08, "mouthLowerDown_L": 0.78, "mouthLowerDown_R": 0.74, "jawOpen": 0.14,
           "mouthStretch_L": 0.14, "mouthStretch_R": 0.10, "mouthDimple_L": 0.30, "mouthDimple_R": 0.26,
           "cheekSquint_L": 0.88, "cheekSquint_R": 0.80, "cheekRaiser": 0.32, "eyeSquint_L": 0.40, "eyeSquint_R": 0.36, "noseSneer_L": 0.20, "noseSneer_R": 0.16,
           "browInnerUp_L": 0.20, "browInnerUp_R": 0.20, "browOuterUp_L": 0.26, "browOuterUp_R": 0.24}
DIENTES_Y = 0.0005                                                                          # la dentadura del ICT quedaba algo alta contra su foto (borde de los de arriba a 10 mm de la linea de las comisuras)
ABAJO_SUBE = 0.0022                                                                         # prueba 3: en su foto los dientes de abajo asoman 3.5 mm por debajo del borde de los de arriba; los del ICT quedaban tapados por el labio de abajo
ENCIA_SUBE = 0.0014                                                                         # en su foto el labio tapa la encia entera: no asoma ningun triangulo rosado entre los dientes de arriba
# alto de la corona (lo que asoma de la encia), en mm, del tercer molar al incisivo central: arriba y abajo
CORONA = [6.5, 7.0, 7.5, 8.0, 8.5, 10.0, 9.3, 10.6], [7.0, 7.0, 7.5, 8.0, 8.5, 10.5, 9.2, 8.8]
# cuanto queda del largo y del ancho de cada corona (del tercer molar al incisivo central; arriba y abajo)
DIENTE_LARGO = [1.0, 1.0, 1.0, 0.90, 0.88, 0.90, 0.84, 0.85], [1.0, 1.0, 1.0, 0.92, 0.90, 0.88, 0.86, 0.86]
DIENTE_ANCHO = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.95], [1.0, 1.0, 1.0, 1.0, 0.96, 0.92, 0.88, 0.86]
TONO = [0.40, 0.42, 0.46, 0.52, 0.56, 0.30, 0.66, 0.74]                                     # claro (1) u oscuro y amarillo (0): el colmillo es el mas amarillo, el central el mas claro


def _cr(a, b, c, d, u):
    return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u**3)


def muestra(G, rho, c, a0):
    """punto de la rejilla de la boca (anillo rho, columna c, los dos con decimales): curva suave en las dos direcciones"""
    rho, c = np.broadcast_arrays(np.asarray(rho, float), np.asarray(c, float))
    ci = np.floor(c).astype(int)
    r = np.clip(rho + a0, 0, G.shape[0] - 1 - 1e-6)
    ri = np.floor(r).astype(int)
    cu, ru = (c - ci)[..., None], (r - ri)[..., None]
    fil = [np.clip(ri + k, 0, G.shape[0] - 1) for k in (-1, 0, 1, 2)]
    return _cr(*[_cr(*[G[f, (ci + k) % G.shape[1]] for k in (-1, 0, 1, 2)], cu) for f in fil], ru)


class Ict:
    def __init__(self, datos):
        if not os.path.exists(os.path.join(datos, "ict_messi.npz")):
            raise SystemExit("Falta %s: se genera una sola vez con  ict_a_messi.py -- ict=<ICT-FaceKit/FaceXModel> datos=%s  (o usar boca=v10)" % (os.path.join(datos, "ict_messi.npz"), datos))
        Z = np.load(os.path.join(datos, "ict_messi.npz"))
        self.Z, self.P, self.TRI, self.E, self.gestos = Z, Z["P"].astype(np.float64), Z["TRI"], Z["E"], [str(g) for g in Z["gestos"]]
        self.ani, self.a0, self.sup, self.borde, self.filo = Z["anillos"], int(Z["anillo0"]), Z["sup"], Z["borde"], Z["filo"]
        self.mueve = [str(g) for g in Z["mueve"]]
        col, enr = np.full(len(self.P), -1), np.zeros(len(self.P), bool)
        for f in self.ani:
            col[f], enr[f] = np.arange(self.ani.shape[1]), True
        t = self.TRI[Z["sano"]] if "sano" in Z.files else self.TRI                          # sin los triangulos que la envoltura dejo dados vuelta
        den = enr[t].all(1)
        arr, aba = den & self.sup[col[t]].all(1), den & (~self.sup[col[t]]).all(1)            # triangulos del labio de arriba y del de abajo
        self._t = {None: t, True: t[~aba], False: t[~arr]}
        self._b = {k: BVHTree.FromPolygons([tuple(p) for p in self.P], [tuple(int(i) for i in f) for f in v]) for k, v in self._t.items()}

    def _pesos(self, W, nombres):
        w = np.zeros(len(nombres))
        for k, x in W.items():
            for n in ([k] if k in nombres else [k + "_L", k + "_R"]):
                if n in nombres:
                    w[nombres.index(n)] += x
        return w

    def mezcla(self, W):
        """cuanto se mueve cada punto del modelo ICT (ya en metros y en la postura de Messi) con esos pesos"""
        return np.tensordot(self._pesos(W, self.gestos), self.E, 1).astype(np.float64)

    def mover(self, X, D, lado=None, lejos=0.004, cae=0.008):
        """lo que se corre cada punto X de la piel: el del punto mas cercano de la cara ICT envuelta sobre Messi. lado (True labio de arriba, False el de abajo) evita que con la boca cerrada
        un punto de un labio copie al otro"""
        X = np.asarray(X, np.float64)
        f, q, d = np.zeros((len(X), 3), int), np.zeros((len(X), 3)), np.full(len(X), 9.0)
        for i, p in enumerate(X):
            k = None if lado is None else bool(lado[i])
            r = self._b[k].find_nearest(tuple(p), 0.03)
            if r[0] is not None:
                f[i], q[i], d[i] = self._t[k][r[2]], r[0], r[3]
        a, b, c = self.P[f[:, 0]], self.P[f[:, 1]], self.P[f[:, 2]]
        v0, v1, v2 = b - a, c - a, q - a
        d00, d01, d11, d20, d21 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1), (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = np.where(np.abs(d00 * d11 - d01 * d01) < 1e-20, 1.0, d00 * d11 - d01 * d01)
        b1, b2 = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
        o = (1 - b1 - b2)[:, None] * D[f[:, 0]] + b1[:, None] * D[f[:, 1]] + b2[:, None] * D[f[:, 2]]
        return o * np.clip(1 - (d - lejos) / cae, 0, 1)[:, None]

    @staticmethod
    def alisar(V, F, o, salto=0.0012, vueltas=4):
        """campo de movimiento sin saltos entre vecinos: un punto que se corre mas de 1.2 mm distinto que los de al lado toma el promedio, y despues se empareja un poco"""
        _, uno, inv = np.unique(np.round(np.asarray(V) / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        inv = inv.ravel()
        g = inv[F]
        e = np.unique(np.sort(np.concatenate([g[:, [0, 1]], g[:, [1, 2]], g[:, [2, 0]]]), 1), axis=0)
        e = e[e[:, 0] != e[:, 1]]
        n = np.maximum(np.bincount(e.ravel(), minlength=len(uno)), 1)[:, None]
        q = o[uno].astype(np.float64)

        def medio(q):
            s = np.zeros_like(q)
            np.add.at(s, e[:, 0], q[e[:, 1]])
            np.add.at(s, e[:, 1], q[e[:, 0]])
            return s / n

        for _ in range(3):
            m = medio(q)
            q = np.where((np.linalg.norm(q - m, axis=1) > salto)[:, None], m, q)
        for _ in range(vueltas):
            q = 0.5 * q + 0.5 * medio(q)
        return q[inv]

    def rejilla(self, D):
        return self.P[self.ani], self.P[self.ani] + D[self.ani]

    def piezas(self, W):
        """encias con lengua y los 32 dientes con esos pesos: nombre, puntos, triangulos y UV (u = 0 en el cuello y 1 en el borde que muerde; v = tono de ese diente)"""
        w = self._pesos(W, self.mueve)
        for n in ["encia"] + ["d%02d" % i for i in range(32)]:
            V = self.Z[n + "_V"].astype(np.float64) + np.tensordot(w, self.Z[n + "_E"], 1)
            V[:, 1] += DIENTES_Y
            if n == "encia":
                E = self.Z[n + "_E"]
                fija = np.linalg.norm(E[self.mueve.index("jawOpen")], axis=1) < 1e-4          # la de arriba no se mueve con la mandibula
                V[:, 1] += ENCIA_SUBE * fija * np.clip((V[:, 2] - 0.118) / 0.012, 0, 1)        # solo adelante, donde se ve
                # la lengua viene en la misma malla, baja y en sombra: no se veia ("la lengua no esta presente"). Se marca (va en el UV, para darle su color), se levanta y se
                # adelanta hasta apoyar detras de los dientes de abajo, que es donde descansa al sonreir
                R0 = self.Z[n + "_V"].astype(np.float64)
                s_ = lambda q: np.clip(q, 0, 1) ** 2 * (3 - 2 * np.clip(q, 0, 1))  # noqa: E731
                le = (~fija) * s_((R0[:, 1] - 1.6265) / 0.0060) * s_((0.0235 - np.abs(R0[:, 0])) / 0.0050) * s_((R0[:, 2] - 0.084) / 0.010) * s_((0.1525 - R0[:, 2]) / 0.0050)
                V[:, 1] += ABAJO_SUBE * (~fija) * (1 - le)                                      # la encia de abajo sube con sus dientes; la lengua no
                V[:, 1] += (0.0008 * (0.55 + 0.45 * np.cos(R0[:, 0] / 0.0235 * 1.3)) - 0.0016) * le   # lomo redondo; queda por debajo del borde de los dientes de abajo (mas alta los tapaba y llenaba la boca de rosa)
                V[:, 2] += 0.0012 * le * s_((R0[:, 2] - 0.118) / 0.030)
                V[:, 1] -= 0.0009 * le * np.exp(-((R0[:, 0] / 0.0030) ** 2))                    # surco del medio
                yield n, V, self.Z[n + "_F"], np.stack([le, np.zeros(len(V))], 1).astype(np.float32)
                continue
            i = int(n[1:])
            arriba, j = i < 16, (i % 16 if i % 16 < 8 else 15 - i % 16)
            if not arriba:
                V[:, 1] += ABAJO_SUBE
            c = V.mean(0)
            eje = np.linalg.svd(V - c, full_matrices=False)[2][0]
            eje = eje * (-1 if (eje[1] > 0) == arriba else 1)                                # hacia la punta: los de arriba miran para abajo
            h = (V - c) @ eje
            largo = CORONA[0 if arriba else 1][j] * 1e-3 * 0.96
            u = np.clip(1 - (h.max() - h) / largo, 0, 1)
            # Prueba 2 (Agustin 25/12): "los dientes son menos largos", "los dientes de abajo parecen mas pequeños que la paleta de arriba", "se ven todos muy perfectos",
            # "con el mismo largo". Cada pieza con lo suyo y sin espejo: corona mas corta (las de al lado de las paletas, mas), los de abajo mas angostos y juntos, y un poco de
            # giro, de adelanto y de altura distinto en cada uno. Son decimas de milimetro: lo que tiene cualquier boca que no paso por ortodoncia
            g = np.random.default_rng(4100 + i)
            k = (DIENTE_LARGO[0][j] if arriba else DIENTE_LARGO[1][j]) + g.normal(0, 0.022)
            cuello = h.max() - largo
            V = V + eje * (np.where(h > cuello, (h - cuello) * (k - 1), 0.0))[:, None]
            c = V.mean(0)
            r = (V - c) - ((V - c) @ eje)[:, None] * eje                                       # lo que se aparta del eje del diente
            an = DIENTE_ANCHO[0 if arriba else 1][j]
            ga = np.radians(g.normal(0, 3.2) if j >= 4 else 0.0)                                # giro sobre su eje
            V = V + r * (an - 1) + (np.cross(eje, r) * np.sin(ga) + r * (np.cos(ga) - 1)) * an
            af = np.array([c[0], 0.0, c[2] - 0.105])                                            # hacia afuera del arco
            af /= np.linalg.norm(af)
            V = V + af * (g.normal(0, 0.00022) if j >= 4 else 0.0) + np.array([0, g.normal(0, 0.00016) if j >= 4 else 0.0, 0])
            if not arriba and j >= 4:                                                           # los de abajo, mas angostos: se arriman al medio para no dejar huecos
                V[:, 0] -= c[0] * (1 - 0.90)
            yield n, V, self.Z[n + "_F"], np.stack([u, np.full(len(V), np.clip(TONO[j] + g.normal(0, 0.07), 0.05, 0.95))], 1).astype(np.float32)


def _banda(B, R):
    """triangulos entre el contorno del recorte (B: va en zigzag por los triangulos del juego y en algunos escalones vuelve para atras) y la primera fila pareja del parche (R).
    Las dos son curvas cerradas de n puntos (x, y). Unidas en tira, punto con punto, cada escalon que vuelve dejaba un triangulo dado vuelta: se veia una fila de puntitos negros
    en la mejilla. Aca se avanza por una curva o por la otra, segun cual deja el triangulo derecho. Indices: B = 0..n-1, R = n..2n-1; mismo giro que dientes._tira"""
    n = len(B)

    def ar(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    t1 = np.array([ar(B[j], R[j], R[(j + 1) % n]) for j in range(n)])
    t2 = np.array([ar(B[j], R[(j + 1) % n], B[(j + 1) % n]) for j in range(n)])
    s = np.sign(t1.sum() + t2.sum())
    q = np.minimum(t1, t2) * s
    j0 = int(np.argmax(np.min([np.roll(q, k) for k in range(-3, 4)], 0)))                  # se empieza donde el contorno viene parejo
    i = k = mal = 0
    T = []
    while i < n or k < n:
        bi, rk = (j0 + i) % n, (j0 + k) % n
        b1, r1 = (j0 + i + 1) % n, (j0 + k + 1) % n
        ab = s * ar(B[bi], R[rk], B[b1]) if i < n and i - k < 6 else -np.inf                 # avanzar por el contorno
        ak = s * ar(B[bi], R[rk], R[r1]) if k < n and k - i < 6 else -np.inf                 # avanzar por la fila pareja
        if ab > 1e-13 and ak > 1e-13:
            por_b = np.linalg.norm(B[b1] - R[rk]) < np.linalg.norm(B[bi] - R[r1])           # las dos valen: la diagonal mas corta
        else:
            por_b = ab > ak
            mal += max(ab, ak) <= 1e-13
        if por_b:
            T.append((bi, n + rk, b1))
            i += 1
        else:
            T.append((bi, n + rk, n + r1))
            k += 1
    return np.array(T), mal


def armar(V, F, U, N, ic, D, dv=None, filas=22, nlab=14, nin=40, ncie=10, une=10):
    """como boca_nueva.armar, pero la forma sale del ICT: la piel de alrededor copia el gesto, y del borde del labio para adentro son los anillos del modelo escaneado.
    V, F, U, N = cara con la boca cerrada; D = ic.mezcla(pesos); dv = lo que se mueve cada punto de la piel del juego (si falta, se calcula y vuelve en "piel").
    Devuelve los triangulos que quedan y el parche: V0 (cerrada), V1 (con el gesto), F, U y su fila"""
    V = V.astype(np.float64)
    if dv is None:
        dv = ic.alisar(V, F, ic.mover(V, D))
    queda, uno, inv, orden = bn.recorte(V, F)
    P = V[uno]
    B = P[orden]
    n = len(B)
    ce = np.array([bn.XC, 1.6325])

    def angulo(xy):
        q = (xy - ce) / np.where((xy[:, 1] > ce[1])[:, None], [0.0350, 0.0145], [0.0350, 0.0170])
        return np.arctan2(q[:, 1], q[:, 0])

    an = np.unwrap(angulo(B[:, :2]))
    an = np.maximum.accumulate(an - 1e-9 * np.arange(n)[::-1])
    for _ in range(12):                                                                      # angulos parejos: el contorno va en zigzag por los triangulos
        a = np.r_[an[-1] - 2 * np.pi, an, an[0] + 2 * np.pi]
        an = 0.5 * an + 0.25 * (a[:-2] + a[2:])
    G0, G1 = ic.rejilla(D)
    nc, a0 = G0.shape[1], ic.a0
    # que columna del ICT le toca a cada columna del parche: la que en el anillo de mas afuera cae en el mismo angulo
    cc = np.arange(0, nc, 0.05)
    ae = angulo(muestra(G0, np.full(len(cc), float(G0.shape[0] - 1 - a0)), cc, a0)[:, :2])
    o = np.argsort(np.mod(ae, 2 * np.pi))
    fa = 2 * np.pi * cc[o] / nc
    c = np.mod(np.arctan2(np.interp(np.mod(an, 2 * np.pi), np.mod(ae, 2 * np.pi)[o], np.sin(fa), period=2 * np.pi), np.interp(np.mod(an, 2 * np.pi), np.mod(ae, 2 * np.pi)[o], np.cos(fa), period=2 * np.pi)) * nc / (2 * np.pi), nc)
    cd, ci = int(np.flatnonzero(ic.sup)[0]), int(np.flatnonzero(~np.roll(ic.sup, 1) & ic.sup)[0])
    cd = int(np.flatnonzero(ic.sup & ~np.roll(ic.sup, 1))[0])                                 # comisura derecha de el: donde empieza el labio de arriba
    ci = int(np.flatnonzero(~ic.sup & np.roll(ic.sup, 1))[0])                                 # comisura izquierda: donde termina
    sup = np.mod(c - cd, nc) < np.mod(ci - cd, nc)
    per = lambda y: np.interp(c, np.arange(nc), y, period=nc)                                # noqa: E731
    borde, filo = per(ic.borde), per(ic.filo)
    O0, O1 = muestra(G0, borde, c, a0), muestra(G1, borde, c, a0)
    # ---- piel entre el contorno y el borde del labio: sobre la cara del juego, y copia el gesto
    r = np.linspace(0, 1, filas)
    # el contorno del recorte va en zigzag por los triangulos del juego: la fila 1 es una curva pareja que pasa 0.3 mm por dentro de todas las puntas (medido a lo ancho del contorno,
    # no hacia el labio: bajo la nariz esa direccion va muy de costado y una punta quedaba a la misma altura que la fila)
    Bs = B[:, :2].copy()
    for _ in range(6):
        Bs = 0.5 * Bs + 0.25 * (np.roll(Bs, 1, 0) + np.roll(Bs, -1, 0))
    tg = np.roll(Bs, -1, 0) - np.roll(Bs, 1, 0)
    u = np.stack([-tg[:, 1], tg[:, 0]], 1) / np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
    u *= np.sign((u * (O0[:, :2] - Bs)).sum())                                               # hacia adentro
    dev = ((B[:, :2] - Bs) * u).sum(1)
    Bi = Bs + u * (np.max([np.roll(dev, k) for k in range(-4, 5)], 0).clip(0) + 0.00030)[:, None]
    xy = Bi[None] + (O0[:, :2] - Bi)[None] * (np.r_[0.0, np.linspace(0, 1, filas - 1)])[:, None, None]
    xy[0] = B[:, :2]
    cerca = (np.abs(V[F][:, :, 0]) < 0.045).all(1) & (V[F][:, :, 1] > 1.600).all(1) & (V[F][:, :, 1] < 1.662).all(1)
    z, uv = bn.frente(V[F][cerca], U[F][cerca].astype(np.float64), xy.reshape(-1, 2))
    z, uv = z.reshape(filas, n), uv.reshape(filas, n, 2)
    iv = uno[orden]
    z[0], uv[0] = B[:, 2], U[iv]
    for i in range(1, filas):
        z[i] = np.where(np.isnan(z[i]), z[i - 1], z[i])
    z += (O0[:, 2] - z[-1])[None] * (r**3)[:, None]                                          # llega justo al borde del labio del ICT
    R = np.concatenate([xy, z[..., None]], 2)
    S = R + ic.mover(R.reshape(-1, 3), D, np.tile(sup, filas)).reshape(filas, n, 3)
    # pegado al contorno el parche se mueve EXACTAMENTE como la piel del juego que habia ahi (su mismo campo, leido en esos puntos) y de a poco pasa al del ICT, que tiene mas detalle.
    # Con los dos campos distintos a cada lado, el pliegue de la mejilla caia justo sobre el contorno, que va en zigzag, y se veia una escalerita de grietas oscuras
    q = xy[:une].reshape(-1, 2)
    zz, d01 = bn.frente(V[F][cerca], dv[F][cerca][:, :, :2], q)
    d2 = bn.frente(V[F][cerca], dv[F][cerca][:, :, [2, 2]], q)[1]
    dj = np.concatenate([d01, d2[:, :1]], 1).reshape(une, n, 3)
    dj[0] = dv[iv]
    w = di._s(np.arange(une) / (une - 1.0))[:, None, None]
    S[:une] = np.where(np.isnan(zz).reshape(une, n, 1), S[:une], R[:une] + dj * (1 - w) + (S[:une] - R[:une]) * w)
    S += (O1 - S[-1])[None] * (r**3)[:, None, None]
    for _ in range(8):
        m = 0.25 * (np.roll(S, 1, 1) + np.roll(S, -1, 1))[1:-1] + 0.25 * (S[:-2] + S[2:])
        S[1:-1] += (m - S[1:-1]) * (di._s(np.arange(1, filas - 1) / 5.0) * di._s((filas - 1 - np.arange(1, filas - 1)) / 3.0) * 0.5)[:, None, None]
    # ---- el labio (del borde con la piel al filo) y la boca por dentro, de los anillos del ICT
    k = np.linspace(0, 1, nlab + 1)[1:, None]
    q = np.linspace(0, 1, nin + 1)[1:, None] ** 1.25
    rl, rd = borde[None] + (filo - borde)[None] * k, filo[None] + (-float(a0) - filo)[None] * q
    lab0, lab1, den0, den1 = muestra(G0, rl, c[None], a0), muestra(G1, rl, c[None], a0), muestra(G0, rd, c[None], a0), muestra(G1, rd, c[None], a0)
    g = np.linspace(0, 1, ncie + 1)[1:, None, None]                                           # cierre del fondo: sin esto entraba luz por atras de la cabeza

    def cierre(u):
        cen = np.array([u[:, 0].mean(), u[:, 1].mean(), 0.058])
        return np.concatenate([(cen[:2] + (u[:, :2] - cen[:2]) * (1 - 0.93 * di._s(g)))[..., :], (u[:, 2] + (cen[2] - u[:, 2]) * g[..., 0])[..., None]], 2)

    R, S = np.concatenate([R, lab0, den0, cierre(den0[-1])]), np.concatenate([S, lab1, den1, cierre(den1[-1])])
    uv = np.concatenate([uv, np.repeat(uv[-1:], len(S) - filas, 0)])
    m = len(S)
    f = di._tira(m, n, True)
    ban, mal = _banda(R[0, :, :2], R[1, :, :2])
    f = np.concatenate([ban, f[f.min(1) >= n]])
    f = f[np.argsort(f.min(1) // n, kind="stable")]                                          # por fila: los primeros 2 n (filas - 1) son la piel (lo usa labios.con_boca_nueva)
    if mal:
        print("OJO: %d triangulos de la union con la piel no quedaron derechos" % mal)
    nn = di.normales(S.reshape(-1, 3), f)
    mira = np.sign((di.normales(V, F)[iv] * N[iv]).sum())                                    # la malla del juego gira al reves que sus normales: el parche tiene que ir igual
    if nn[: n * filas, 2].mean() * mira < 0:
        f = f[:, ::-1]
    # angulo "de labio" para el color (labios.py): +1 en su comisura izquierda, -1 en la derecha
    x0, x1 = muestra(G0, ic.borde[cd], float(cd), a0)[0], muestra(G0, ic.borde[ci], float(ci), a0)[0]
    t = np.clip((O0[:, 0] - 0.5 * (x0 + x1)) / (0.5 * (x1 - x0)), -1, 1)
    anl = np.where(sup, np.arccos(t), 2 * np.pi - np.arccos(t))
    fi = np.flatnonzero(np.abs(t) < 0.12)
    ab = (muestra(G1, filo, c, a0)[fi][sup[fi]][:, 1].mean() - muestra(G1, filo, c, a0)[fi][~sup[fi]][:, 1].mean()) if sup[fi].any() and (~sup[fi]).any() else 0.0
    com = muestra(G1, np.array([ic.borde[cd], ic.borde[ci]]), np.array([float(cd), float(ci)]), a0)
    print("boca del ICT: %d x %d, ancho %.1f mm, abertura al medio %.1f mm, comisuras %.1f y %.1f mm bajo los ojos" % (m, n, 1e3 * (com[1, 0] - com[0, 0]), 1e3 * ab, 1e3 * (1.7035 - com[0, 1]), 1e3 * (1.7035 - com[1, 1])))
    return dict(queda=queda, contorno=iv, piel=dv, V0=R.reshape(-1, 3), V1=S.reshape(-1, 3), F=f, U=uv.reshape(-1, 2).astype(np.float32), N0=di.normales(R.reshape(-1, 3), f) * mira,
                N1=di.normales(S.reshape(-1, 3), f) * mira, fila=np.repeat(np.arange(m), n), filas=filas, nlab=nlab, n=n, an=anl, O0=O0, SO=O1)
