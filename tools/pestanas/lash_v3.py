# PES21 FX (13/12 68b8mw) PESTANAS CON HEBRAS v3: la misma cuenta que hacen la DLL (lashprofile.cpp, perfil de la textura de
# pestanas de cada cara) y el GS (pes_lashhair_gs.hlsl), en Python, sobre la tira REAL de la cara 111009, para la vista previa.
# Pedido de Agustin 13/12: "esas texturas y modelo 3d nuevo tenes que acomodarlo para que se sienta mas natural en caida cantidad.
# reactividad. grosor" + "toma mas de inspiracion las pestanas originales del juego y investiga en la web modelos 3d de ojos".
#
# Que toma de las ORIGINALES del juego (la textura de pestanas de cada cara, leida por la DLL una sola vez):
#  - DONDE hay mechones: los picos del alfa a lo largo del parpado -> las puntas de cada mechon se juntan ahi (canal B)
#  - CUANTOS pelos: la cobertura pintada en cada lugar del parpado (canal R) -> mas ralas en el lagrimal, como el juego
#  - CUANTO miden: el largo pintado debajo de cada raiz (canal G)
# Que toma de la anatomia (Aumond y Bitton 2018, J Optom, PMC6147748; Nature Sci Rep 2023 s41598-023-41739-5; anatomia de la
# raiz, read.qxmd 37995151): arriba 90-160 pestanas en 5-6 filas, abajo 75-80 en 3-4; largo ~1/3 del ancho del ojo, no mas de
# 12 mm; salen a ~75 grados de la piel; bulbo 0.17-0.20 mm, tallo ~0.1 mm; mas cortas en el lagrimal y abajo.
# Y de los ojos 3D de referencia (MetaHuman / hair cards de pestanas): mechones de 3-6 que se cruzan, abanico hacia la sien en el
# rabillo y hacia la nariz en el lagrimal, punta muy afinada en el ultimo 40 %, raiz casi negra y punta translucida.
import math
import numpy as np

PW, PH = 256, 128            # tamano del perfil que arma la DLL (en el espacio UV de la textura, sirve para cualquier trazado)


def box(a, rx, ry):
    """promedio en una caja de (2rx+1) x (2ry+1) pixeles, con borde repetido"""
    out = a.copy()
    if rx:
        p = np.pad(out, ((0, 0), (rx, rx)), mode="edge"); c = np.cumsum(np.pad(p, ((0, 0), (1, 0))), 1)
        out = (c[:, 2 * rx + 1:] - c[:, :-2 * rx - 1]) / (2 * rx + 1)
    if ry:
        p = np.pad(out, ((ry, ry), (0, 0)), mode="edge"); c = np.cumsum(np.pad(p, ((1, 0), (0, 0))), 0)
        out = (c[2 * ry + 1:] - c[:-2 * ry - 1]) / (2 * ry + 1)
    return out


def profile(alpha):
    """alfa de la textura de pestanas (cualquier tamano, 0..1) -> perfil RGBA 256x128 float:
    R = cobertura pintada alrededor (caja de +-6 px en u, +-1 en v)
    G = largo pintado desde este lugar hacia abajo (en v / 0.5)
    B = 0.5 + 16 * (u del pico de mechon mas cercano - u)   (las puntas de un mechon van al pico)
    A = 1"""
    h, w = alpha.shape
    ys = (np.arange(PH) + 0.5) / PH * h; xs = (np.arange(PW) + 0.5) / PW * w
    a = alpha[np.clip(ys.astype(int), 0, h - 1)][:, np.clip(xs.astype(int), 0, w - 1)]
    if h > PH * 1.5 or w > PW * 1.5:   # textura grande: promedio de la caja en lugar de un punto
        fy, fx = max(1, int(h / PH)), max(1, int(w / PW))
        a = alpha[:PH * fy, :PW * fx].reshape(PH, fy, PW, fx).mean((1, 3)) if (h >= PH * fy and w >= PW * fx) else a
    R = box(a, 6, 1)
    col = box(a, 3, 1)                     # para el largo: columna un poco mas ancha que un pelo
    step = max(1, int(round(0.02 * PH)))   # pasos de 0.02 en v
    # largo: mientras la columna siga pintada (>= 0.05) bajando de a 0.02
    G = np.zeros_like(a)
    alive = np.ones_like(a, bool)
    for s in range(1, 25):
        sh = np.full_like(a, 0.0); k = s * step
        if k < PH: sh[:PH - k] = col[k:]
        alive &= sh >= 0.05
        G += alive * 0.02
    G = G / 0.5
    # picos de mechones: el cuerpo de los pelos debajo de cada fila (v .. v + 0.06), con un poco de suavizado en u
    body = np.zeros_like(a); nb = max(1, int(0.06 * PH))
    for k in range(1, nb + 1):
        sh = np.zeros_like(a); sh[:PH - k] = a[k:]; body += sh
    body = box(box(body / nb, 3, 0), 3, 0)   # mechones de ~1 mm (cada pelo pintado solo no cuenta)
    B = np.full_like(a, 0.5)
    for y in range(PH):
        r = body[y]
        if r.max() < 0.05: continue
        pk = [x for x in range(1, PW - 1) if r[x] >= r[x - 1] and r[x] > r[x + 1] and r[x] > 0.08 and r[x] - min(r[max(0, x - 8):x + 9]) > 0.02]
        if not pk: continue
        pk = np.array(pk)
        for x in range(PW):
            j = pk[np.argmin(np.abs(pk - x))]
            off = (j - x) / PW
            B[y, x] = 0.5 + np.clip(off * 16, -0.5, 0.5) if abs(off) < 0.031 else 0.5
    # A = 1 - distancia en v hasta el borde de arriba de la banda pintada (0 fuera de banda): ahi van las raices
    D = np.zeros_like(a)
    Rw = box(a, 24, 2)                     # banda = pintado a lo ancho (un hueco entre dos pelos no corta la banda)
    for x in range(PW):
        run = 0
        for y in range(PH):
            run = run + 1 if Rw[y, x] > 0.02 else 0
            D[y, x] = (run - 0.5) / PH if run else 0.0
    return np.stack([R, np.clip(G, 0, 1), B, 1.0 - np.minimum(D, 0.49)], -1)


def samp(P, u, v):
    h, w = P.shape[:2]
    x = np.clip(u * w - 0.5, 0, w - 1.001); y = np.clip(v * h - 0.5, 0, h - 1.001)
    x0, y0 = int(x), int(y); fx, fy = x - x0, y - y0
    return (P[y0, x0] * (1 - fx) + P[y0, x0 + 1] * fx) * (1 - fy) + (P[y0 + 1, x0] * (1 - fx) + P[y0 + 1, x0 + 1] * fx) * fy


class Rng:   # mismo hash que el GS (PesHash)
    def __init__(self, s): self.s = s & 0xffffffff
    @staticmethod
    def h(v):
        s = (v * 747796405 + 2891336453) & 0xffffffff
        w = (((s >> ((s >> 28) + 4)) ^ s) * 277803737) & 0xffffffff
        return ((w >> 22) ^ w) & 0xffffffff
    def r(self): self.s = Rng.h(self.s); return (self.s & 0xffffff) / 16777216.0
    def g(self): a, b = self.r(), self.r(); return (a + b - 1.0) * 1.73


def nrm(v): return v / (np.linalg.norm(v) + 1e-12)


# (14/12 07:02, Agustin: "las pestanas no me convencen, se ven pobres, pequenas, de baja calidad y poca cantidad") v3b:
LASH_DENS = 2.4                  # 07:05 "el largo y la cantidad es mucho, la original es mejor": entre la v3 (2.7) y la v3c (1.7)
LASH_EXT_UP, LASH_EXT_LO = 1.00, 1.15   # largo sobre el pintado: la tira del juego corta las puntas
LASH_W_UP, LASH_W_LO = 0.000085, 0.000065   # medio ancho en la raiz: mas grueso para que se lea de frente (v3 0.055 / 0.037 mm)
LASH_CURL_UP, LASH_CURL_LO = 0.18, 0.08      # cuanto se despega la punta de la tira
KSLOT = 267.0   # lugares de pelo por unidad de u (5.2 por mm x ~19 mm de parpado x 1.35 x 2 de margen)


def hairs_v3(V, T, P, up=np.array([0, 1.0, 0]), amount=0.0, curlK=0.74):
    """la cuenta del GS v3. (13/12, Agustin: "que las pestanas nuevas respeten la posicion y orientacion de los vertices de los eye
    lash originales") cada pelo es una curva en el espacio UV de la tira del juego y se dibuja SOBRE la tira: cada celda de la malla
    (triangulo con 2 vertices en su fila de arriba) dibuja el tramo de cada pelo que pasa por sus filas, con su propio mapa UV ->
    posicion. Asi el pelo copia la posicion, la inclinacion y los quiebres de la malla original de esa cara.
    Devuelve [(puntos Nx3, medio ancho N, cobertura N, abajo)] (un tramo por celda)"""
    out = []
    for tri in T:
        v = [V[i] for i in tri]
        uv = [x[6:8] for x in v]; Pp = [x[:3] for x in v]
        vmin = min(x[1] for x in uv)
        top = [i for i in range(3) if abs(uv[i][1] - vmin) < 0.004]
        if len(top) != 2: continue
        ia, ib = top; ic = 3 - ia - ib
        uA, uB = uv[ia][0], uv[ib][0]
        if abs(uB - uA) < 1e-4: continue
        u0, u1 = min(uA, uB), max(uA, uB)
        dvT = uv[ic][1] - vmin
        if dvT < 0.02: continue
        vBot = vmin + dvT
        e1, e2 = Pp[1] - Pp[0], Pp[2] - Pp[0]
        d1, d2 = uv[1] - uv[0], uv[2] - uv[0]
        det = d1[0] * d2[1] - d2[0] * d1[1]
        dPdu = (e1 * d2[1] - e2 * d1[1]) / det; dPdv = (e2 * d1[0] - e1 * d2[0]) / det
        lenU, lenV = np.linalg.norm(dPdu), np.linalg.norm(dPdv)
        fn = nrm(np.cross(dPdu, dPdv))                                   # normal de la celda (para el poco volumen fuera de la tira)
        lower = float(nrm(dPdv) @ up) < -0.15
        pos = lambda u, vv: Pp[0] + dPdu * (u - uv[0][0]) + dPdv * (vv - uv[0][1])
        k0, k1 = int(math.ceil(u0 * KSLOT)), int(math.ceil(u1 * KSLOT))
        for k in range(k0, k1):
            seed = Rng(Rng.h(k * 7919 + (104729 if lower else 0) + 17))
            uR = (k + 0.5 + (seed.r() - 0.5) * 0.8) / KSLOT
            vS = vmin + 0.5 * dvT
            pr = samp(P, uR, vS)
            dist = 1.0 - pr[3]
            if dist <= 0.0: continue
            vTop = vS - dist                                             # fila de raices de la banda (igual desde cualquier celda)
            pt = samp(P, uR, vTop + 0.03)
            keep = (1.0 if not lower else 0.85) * float(np.clip(pt[0] / 0.32, 0.45, 1.35)) * float(np.clip(1 + 0.25 * amount, 0.5, 2.0)) / LASH_DENS
            keep *= 1.0 - 0.6 * float(np.clip((uR - 0.78) / 0.2, 0, 1))  # lagrimal: mas ralas
            if seed.r() > keep: continue
            vLen0 = max(pt[1] * 0.5 + 0.02, 0.04)                        # largo pintado de la original (v)
            off = (pt[2] - 0.5) / 16.0                                   # al pico del mechon (u)
            stray = seed.r() < 0.08
            cl = Rng(Rng.h(int(round((uR + off) * 400)) * 31 + (1 if lower else 0)))
            lenC = 0.85 + 0.3 * cl.r(); clumpS = 0.45 + 0.2 * cl.r()
            medial = float(np.clip((uR - 0.75) / 0.25, 0, 1))
            vLenS = (1.0 - 0.45 * medial) * vLen0 * lenC * (0.78 + 0.3 * seed.r()) * (0.75 if stray else 1.0)   # largo pintado
            vLen = vLenS * (LASH_EXT_LO if lower else LASH_EXT_UP)                # (14/12) mas largas: pasan el borde de la tira
            wB = (LASH_W_LO if lower else LASH_W_UP) * (0.8 + 0.4 * seed.r())
            fanS = (uR - 0.5) * 2.0
            fan = math.copysign(abs(fanS) ** 1.4, fanS) * 0.30
            twist = seed.g() * (0.12 if not stray else 0.3)
            jit = seed.g() * (0.05 if not stray else 0.12)
            lift = 0.00012 * seed.r()                                    # filas: algunas raices apenas mas afuera de la tira
            if vmin - vTop >= 0.98 * vLenS: continue                     # despues de la punta pintada: lo dibuja la celda de la punta
            tA = min(max((vmin - vTop) / vLen, 0.0), 1.0); tB = min(max((vBot - vTop) / vLen, 0.0), 1.0)
            if vBot - vTop >= 0.98 * vLenS: tB = 1.0                       # celda de la punta: sigue derecho fuera de la tira
            if vmin - vTop < 0.012: tA = 0.0                             # la celda de la raiz dibuja desde la raiz
            if tB - tA < 1e-3: continue
            asp = lenV / max(lenU, 1e-9)                                 # de v a u con la misma distancia en la tira
            SEGC = 4
            pts = []; ts = []
            for j in range(SEGC + 1):
                t = tA + (tB - tA) * j / SEGC
                s = min(max((t - 0.3) / 0.7, 0.0), 1.0); sm = s * s * (3 - 2 * s)
                du = vLen * asp * (fan * (0.25 * t + 0.5 * t * t) + twist * (0.3 * t + 0.5 * t * t))
                if not stray: du += off * clumpS * sm
                curlO = (LASH_CURL_LO if lower else LASH_CURL_UP) * t * t * vLen * lenV      # la punta se curva hacia arriba (abajo: hacia abajo), como una pestana real
                pts.append(pos(uR + du, vTop + t * vLen) + fn * (lift + jit * t * vLen * lenV) + (-up if lower else up) * curlO); ts.append(t)
            pts = np.array(pts); ts = np.array(ts)
            wid = np.maximum(wB * np.clip((1 - ts) / 0.4, 0, 1) ** 0.7 * (1 - 0.12 * ts), 0.000004)
            out.append((pts, wid, 0.92 - 0.6 * ts ** 1.5, lower))
    return out


def hairs_v2(V, T, A, up=np.array([0, 1.0, 0]), amount=2.0, curlK=0.74):
    """la cuenta del GS INSTALADO (pes_lashhair_gs 06-08/12) para comparar: muestras directas del alfa"""
    def LA(u, v):
        h, w = A.shape
        return A[int(np.clip(v, 0, 0.999) * h), int(np.clip(u % 1.0, 0, 0.999) * w)]
    def BandA(u0, u1, v): return np.mean([LA(u0 + (u1 - u0) * (k + 0.5) / 12, v + dv) for k in range(12) for dv in (-0.003, 0.003)])
    def SpotA(u, v): return np.mean([LA(u + (k - 2.5) * 0.004, v) for k in range(6)])
    out = []
    for pid, tri in enumerate(T):
        v = [V[i] for i in tri]
        uv = [x[6:8] for x in v]; Pp = [x[:3] for x in v]; Nn = [x[3:6] for x in v]
        vmin = min(x[1] for x in uv)
        top = [i for i in range(3) if abs(uv[i][1] - vmin) < 0.004]
        if len(top) != 2: continue
        ia, ib = top; ic = 3 - ia - ib
        uA, uB = uv[ia][0], uv[ib][0]; u0, u1 = min(uA, uB), max(uA, uB)
        dvT = uv[ic][1] - vmin
        if dvT < 0.02: continue
        if BandA(u0, u1, vmin - 0.012) > 0.12 or BandA(u0, u1, vmin + 0.25 * dvT) < 0.08: continue
        e1, e2 = Pp[1] - Pp[0], Pp[2] - Pp[0]; d1, d2 = uv[1] - uv[0], uv[2] - uv[0]
        det = d1[0] * d2[1] - d2[0] * d1[1]
        dPdu = (e1 * d2[1] - e2 * d1[1]) / det; dPdv = (e2 * d1[0] - e1 * d2[0]) / det
        lenRoot = np.linalg.norm(dPdu) * (u1 - u0)
        vPaint = 0.0
        for s in range(1, 25):
            if BandA(u0, u1, vmin + 0.02 * s) < 0.06: break
            vPaint = 0.02 * s
        vPaint = max(vPaint, 0.04); paintLen = np.linalg.norm(dPdv) * vPaint
        dS = nrm(dPdv); lower = float(dS @ up) < -0.15
        spacing = (0.00042 if lower else 0.00029) / np.clip(1 + 0.25 * amount, 0.5, 2.0)
        nSlots = int(np.clip(round(lenRoot / spacing), 1, 12))
        for inst in range(nSlots):
            seed = Rng(Rng.h(pid * 7919 + inst * 104729 + 17))
            uS = (inst + 0.5 + (seed.r() - 0.5) * 0.7) / nSlots
            root0 = Pp[ia] * (1 - uS) + Pp[ib] * uS
            n = nrm(Nn[ia] * (1 - uS) + Nn[ib] * uS)
            uTex = uA * (1 - uS) + uB * uS
            ph = 0.0
            for s in range(1, 25):
                if SpotA(uTex, vmin + 0.02 * s) < 0.05: break
                ph = 0.02 * s
            baseLen = (paintLen + np.linalg.norm(dPdv) * max(ph, 0.04)) * 0.5 * 0.75
            dirLid = nrm((1 if ia < ib else -1) * (Pp[ib] - Pp[ia]))
            sideHead = nrm(dS - n * float(dS @ n))
            r = seed.r(); nH = (2 if r < 0.25 else 1) if lower else (1 if r < 0.4 else (2 if r < 0.8 else 3))
            lean = seed.g() * 0.15
            tip = None
            for h in range(nH):
                L = baseLen * (0.7 + 0.42 * seed.r())
                wB = (0.000035 if lower else 0.0000525) * (0.85 + 0.3 * seed.r())
                depth = seed.r() * (0.00015 if lower else 0.00035)
                root = root0 + dirLid * (h * 0.4 * spacing) - n * depth + dS * 0.0002
                jit, twist = seed.g() * 0.22, seed.g() * 0.18
                curl = (0.55 + 0.5 * seed.r()) * (0.5 if lower else 1.0) * curlK
                seed.r(); seed.r()
                p = root.copy(); pts = [root.copy()]
                for k in range(6):
                    t = (k + 0.5) / 6
                    d = nrm(dS + sideHead * (curl * 0.9 * t ** 1.6) + n * (0.3 * t + jit * 0.35) + dirLid * (lean * t + twist * (0.4 + t)))
                    p = p + d * L / 6
                    if tip is not None and t > 0.45: p = p + (tip - p) * 0.06 * (t - 0.45)
                    pts.append(p.copy())
                if tip is None: tip = pts[-1]
                pts = np.array(pts); ts = np.linspace(0, 1, 7)
                out.append((pts, np.maximum(wB * (1 - ts) ** 0.85, 0.000006), np.ones(7), lower))
    return out


# (14/12 07:43, Agustin: "que sea un modelo 3d real y no un plano en textura, fijate que algunos pelos quedaron flotando") v4:
# la v3 dibujaba cada pelo POR TRAMOS sobre cada celda de la tira (el plano de la textura), y cada celda usaba solo su triangulo de
# arriba extrapolado: entre fila y fila el tramo no empalmaba (pelos cortados / flotando) y todos quedaban en la sabana de la tira.
# Ahora cada pelo es un tubo 3D ENTERO que sale de la celda de su raiz: raiz pegada al borde de la tira (el borde del parpado, no
# fuera de la malla), sale en la direccion de la tira original en ese lugar (asi respeta posicion y orientacion de la original y
# sigue el parpadeo), cada pelo con su propio angulo de salida (filas a distinta altura), abanico, y se curva en 3D hacia arriba
# (abajo: hacia abajo) cada vez mas hacia la punta. Las otras celdas no dibujan nada.
LASH_ANG_UP, LASH_ANG_LO = 0.45, 0.35   # cuanto gira la punta (radianes en todo el largo: ~26 / ~17 grados)
LASH_ELEV_UP, LASH_ELEV_LO = 0.12, 0.08 # desvio del angulo de salida entre pelos (filas)
LASH_SEG4 = 8
# (14/12 07:55, Agustin: "las pestanas de abajo no me convencen, mira las originales y adaptalas al 3d tomando eso como inspiracion")
# las de abajo originales: mechones en cuna (4-7 pelos que se juntan en la punta) cada ~1.5 mm, todos inclinados hacia la sien,
# mas tupidas y oscuras; las v4 salian ralas, sueltas y paradas
LASH_LO_KEEP = 1.6      # cantidad abajo (antes 0.85)
LASH_LO_CLUMP = 0.35    # se suma a la fuerza del mechon (0.45..0.65 -> 0.80..0.95)
LASH_LO_SLANT = 0.35    # inclinacion hacia la sien (u = 0)


def hairs_v4(V, T, P, up=np.array([0, 1.0, 0]), amount=0.0):
    out = []; slots = []
    for tri in T:
        v = [V[i] for i in tri]
        uv = [x[6:8] for x in v]; Pp = [x[:3] for x in v]
        vmin = min(x[1] for x in uv)
        top = [i for i in range(3) if abs(uv[i][1] - vmin) < 0.004]
        if len(top) != 2: continue
        ia, ib = top; ic = 3 - ia - ib
        uA, uB = uv[ia][0], uv[ib][0]
        if abs(uB - uA) < 1e-4: continue
        u0, u1 = min(uA, uB), max(uA, uB)
        dvT = uv[ic][1] - vmin
        if dvT < 0.02: continue
        vBot = vmin + dvT
        e1, e2 = Pp[1] - Pp[0], Pp[2] - Pp[0]
        d1, d2 = uv[1] - uv[0], uv[2] - uv[0]
        det = d1[0] * d2[1] - d2[0] * d1[1]
        dPdu = (e1 * d2[1] - e2 * d1[1]) / det; dPdv = (e2 * d1[0] - e1 * d2[0]) / det
        lenU, lenV = np.linalg.norm(dPdu), np.linalg.norm(dPdv)
        tL = dPdu / lenU; d0 = dPdv / lenV
        fn = nrm(np.cross(dPdu, dPdv))
        lower = float(d0 @ up) < -0.15
        pos = lambda u, vv: Pp[0] + dPdu * (u - uv[0][0]) + dPdv * (vv - uv[0][1])
        k0, k1 = int(math.ceil(u0 * KSLOT)), int(math.ceil(u1 * KSLOT))
        n = 0
        for k in range(k0, k1):
            seed = Rng(Rng.h(k * 7919 + (104729 if lower else 0) + 17))
            uR = (k + 0.5 + (seed.r() - 0.5) * 0.8) / KSLOT
            vS = vmin + 0.5 * dvT
            dist = 1.0 - samp(P, uR, vS)[3]
            if dist <= 0.0: continue
            vTop = vS - dist
            if not (vTop <= vmin + 0.03 and vmin - vTop < 0.06): continue   # solo la celda de la raiz dibuja el pelo entero
            # y solo bandas que empiezan en el BORDE de la tira (el parpado): arriba de la raiz tiene que haber hueco sin pintar. Una banda
            # que arranca en medio de otra (huecos pintados en la 2a fila de la tira, p. ej. el lagrimal) = pelos flotando: fuera
            if vTop > 0.04 and samp(P, uR, vTop - 0.04)[0] > 0.10: continue
            n += 1
            pt = samp(P, uR, vTop + 0.03)
            keep = (1.0 if not lower else LASH_LO_KEEP) * float(np.clip(pt[0] / 0.32, 0.45, 1.35)) * float(np.clip(1 + 0.25 * amount, 0.5, 2.0)) / LASH_DENS
            keep *= 1.0 - (0.3 if lower else 0.6) * float(np.clip((uR - 0.78) / 0.2, 0, 1))   # lagrimal: mas ralas (abajo menos: la original sigue con mechones)
            if seed.r() > keep: continue
            vLen0 = max(pt[1] * 0.5 + 0.02, 0.04)
            off = (pt[2] - 0.5) / 16.0
            stray = seed.r() < 0.08
            cl = Rng(Rng.h(int(round((uR + off) * 400)) * 31 + (1 if lower else 0)))
            lenC = 0.85 + 0.3 * cl.r(); clumpS = 0.45 + 0.2 * cl.r()
            if lower: clumpS = min(clumpS + LASH_LO_CLUMP, 0.95)         # abajo: mechones en cuna como la original
            medial = float(np.clip((uR - 0.75) / 0.25, 0, 1))
            vLenS = (1.0 - (0.25 if lower else 0.45) * medial) * vLen0 * lenC * (0.78 + 0.3 * seed.r()) * (0.75 if stray else 1.0)
            Lm = vLenS * (LASH_EXT_LO if lower else LASH_EXT_UP) * lenV         # largo en metros
            wB = (LASH_W_LO if lower else LASH_W_UP) * (0.8 + 0.4 * seed.r())
            wB *= float(np.clip(Lm / 0.003, 0.5, 1.0))                    # los cortos (lagrimal) tambien mas finos: no quedan puntos
            fanS = (uR - 0.5) * 2.0
            fan = math.copysign(abs(fanS) ** 1.4, fanS) * 0.30
            twist = seed.g() * (0.12 if not stray else 0.3)
            elev = seed.g() * (LASH_ELEV_LO if lower else LASH_ELEV_UP) * (2.0 if stray else 1.0)
            ang = (LASH_ANG_LO if lower else LASH_ANG_UP) * (0.75 + 0.5 * seed.r())
            depth = seed.r() * (0.00025 if lower else 0.0004)             # filas: raices un poco mas adentro del borde
            root = pos(uR, max(vTop, vmin)) - fn * (0.3 * depth)
            d = nrm(d0 * math.cos(elev) + fn * math.sin(elev) + tL * (0.55 * fan + 0.45 * twist - (LASH_LO_SLANT if lower else 0.0)))
            cdir = -up if lower else up
            cdir = nrm(cdir - d * float(cdir @ d))
            pull = tL * (off * clumpS * lenU) if not stray else np.zeros(3)
            p = root.copy(); pts = [root.copy()]; ts = [0.0]
            for j in range(1, LASH_SEG4 + 1):
                tm = (j - 0.5) / LASH_SEG4; t = j / LASH_SEG4
                a = ang * tm ** 1.5
                p = p + nrm(d * math.cos(a) + cdir * math.sin(a)) * (Lm / LASH_SEG4)
                s = min(max((t - 0.3) / 0.7, 0.0), 1.0)
                pts.append(p + pull * (s * s * (3 - 2 * s))); ts.append(t)
            pts = np.array(pts); ts = np.array(ts)
            wid = np.maximum(wB * np.clip((1 - ts) / 0.4, 0, 1) ** 0.7 * (1 - 0.12 * ts), 0.000004)
            out.append((pts, wid, 0.92 - 0.6 * ts ** 1.5, lower))
        slots.append(k1 - k0)
    hairs_v4.max_slots = max(slots) if slots else 0
    return out
