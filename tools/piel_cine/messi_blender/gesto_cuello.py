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
    pu = np.clip((t - 0.10) / 0.62, 0, 1) * np.clip((1.10 - t) / 0.2, 0, 1)          # arriba nace de a poco: antes dejaba un bulto debajo de la oreja
    pu = pu * pu * (3 - 2 * pu)
    return np.exp(-0.5 * (d / ancho) ** 2) * pu


PARPADO = 1.0           # cuanto se cierran los parpados cuando frunce el ceno
ABAJO = 1.0             # y cuanto mas sube el de abajo (al sonreir lo empuja el pomulo)
ARRIBA = 1.0            # cuanto baja el de arriba; negativo lo abre
CEJA = 1.0              # cuanto baja la ceja; negativo la sube. En su foto sonriendo la ceja esta a 15 mm del ojo: al sonreir no frunce
OJOS, R_OJO = ((-0.0288, 1.7037, 0.1408), (0.0290, 1.7032, 0.1398)), 0.0122


def ceno(P, k=1.0):
    """version 4: cara al sol como en las fotos de mediodia (frunce el ceno y entrecierra los ojos). Musculos: corrugador y procero (cejas abajo y adentro, pliegues del
    entrecejo), orbicular (parpados que se cierran un tercio y mejilla que sube). El parpado GIRA alrededor del ojo, asi no lo atraviesa"""
    P = np.asarray(P, np.float64)
    o = np.zeros_like(P)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    ade = np.clip((z - 0.095) / 0.03, 0, 1)
    for e, s, fu in ((OJOS[0], -1, 1.08), (OJOS[1], 1, 0.95)):
        c = np.array(e)
        q = P - c
        r = np.linalg.norm(q[..., 1:], axis=-1)
        R = np.sqrt(np.maximum(R_OJO**2 - np.clip(np.abs(q[..., 0]), 0, 0.0115) ** 2, 1e-8))
        pega = np.exp(-np.clip(np.abs(r - R) - 0.0012, 0, None) / 0.0042) * np.exp(-((q[..., 0] / 0.0150) ** 4)) * (q[..., 2] > -0.002)
        al = np.arctan2(q[..., 1], np.maximum(q[..., 2], 1e-5))                 # altura sobre el globo del ojo, en radianes
        gi = np.where(al > 0.10, -0.150 * ARRIBA, np.where(al < -0.18, 0.105 * ABAJO, np.interp(al, (-0.18, 0.10), (0.105 * ABAJO, -0.150 * ARRIBA)))) * pega * fu * k * PARPADO
        co, se = np.cos(gi), np.sin(gi)
        o[..., 1] += co * q[..., 1] + se * q[..., 2] - q[..., 1]
        o[..., 2] += co * q[..., 2] - se * q[..., 1] - q[..., 2]
        lib = 1 - pega
        ce = np.exp(-0.5 * (((y - 1.7185) / 0.0085) ** 2)) * ade * lib
        ad = np.exp(-0.5 * ((s * x - 0.013) / 0.0100) ** 2)                    # cabeza de la ceja: es lo que mas baja
        me = np.exp(-0.5 * ((s * x - 0.031) / 0.0130) ** 2)
        o[..., 1] -= ((0.0034 * ad + 0.0021 * CEJA_MEDIO * me) if CEJA > 0 else (0.0014 * ad + 0.0030 * me)) * ce * fu * k * CEJA        # al sonreir sube el arco, no la cabeza: si sube la cabeza queda cara de pena
        o[..., 0] -= s * 0.0016 * ad * ce * fu * k * max(CEJA, 0)
        o[..., 2] += max(CEJA, 0) * 0.0013 * (ad + 0.6 * me) * np.exp(-0.5 * (((y - 1.7145) / 0.0055) ** 2)) * ade * lib * k
        su = np.exp(-0.5 * ((s * x - 0.0064) / 0.0013) ** 2) * np.exp(-0.5 * (((y - 1.7215) / 0.0075) ** 2)) * ade      # los dos surcos parados del entrecejo
        o[..., 2] -= max(CEJA, 0) * 0.0008 * su * k * (1.15 if s < 0 else 0.85)
        me = np.exp(-0.5 * (((s * x - 0.036) / 0.0140) ** 2 + ((y - 1.6830) / 0.0080) ** 2)) * ade * lib                      # mejilla que sube y hace bolsa debajo del ojo
        o[..., 1] += 0.0017 * me * k
        o[..., 2] += 0.0012 * me * k
    pr = np.exp(-0.5 * ((x / 0.0075) ** 2 + ((y - 1.7075) / 0.0016) ** 2)) * ade     # raya atravesada en la raiz de la nariz (procero)
    o[..., 2] -= max(CEJA, 0.35) * 0.0008 * pr * k
    # la mandibula queda como en el juego: ensancharla 2.4 mm por lado cambiaba la cara (Agustin 24/12 19:57: "es como que se modifico la cara, cuando modificaste la mandibula")
    return o.astype(np.float32)


CEJA_SUBE = (0.0022, 0.0026)      # cuanto sube la ceja en la cara seria (su derecha, su izquierda), en metros
ENTRECEJO = 0.0                   # cuanto se corre hacia afuera la cabeza de cada ceja (en su primer plano de ojos y cejas hay 23 mm entre cabezas: no hace falta)
OJO_ABRE = (0.015, 0.030)         # radianes que gira el parpado de arriba (abre 1 mm) y el de abajo (0.6 mm): en su primer plano el ojo mide 29 x 7 mm y el del juego 25 x 5.4
OJO_ANCHO = 0.06                  # y cuanto se estira a lo ancho alrededor del centro del ojo (1.2 mm por esquina)
COMISURA_SUBE = 0.0014            # las comisuras, que en la malla del juego caen por debajo del centro de la boca
BOCA_ANGOSTA = 0.0025             # cuanto entra cada comisura hacia el medio: la boca del juego mide 59 mm cerrada y en su referencia seria 48
# prueba de forma (25/12): la cara en gris encima de su neutra de frente, con la misma camara y una reja de 1 mm. Los parpados calzan a medio milimetro del lado de afuera, pero del
# lado de la nariz la abertura termina 5 mm antes: mide 20 mm y en su imagen 25 (en la suya asoma la caruncula rosada de 10.5 a 14.5 mm de la pupila; en la malla los parpados se
# cierran a 9.5 y la esquina esta a 11.7). MediaPipe daba el ancho por bueno: no ve la esquina de adentro
LAGRIMAL = (0.0028, 0.0014)       # la esquina de adentro se corre hacia la nariz y baja (m)
LAGRIMAL_ABRE = (0.045, 0.125)    # cuanto se separan ahi el parpado de arriba y el de abajo (radianes sobre el globo)
BOCA_SUBE = 0.0012                # la raya de los labios estaba 1.2 mm mas abajo que en su imagen
CEJA_MEDIO = 1.0                  # cuanto baja el cuerpo de la ceja con el ceno (1 = como venia; enojo cerrado 1.5: en su referencia baja casi tanto como la cabeza)
NARIZ = 1.0                       # 1 = nariz de perfil como en su referencia: la punta sale 3 mm mas y cae apenas, lomo con una loma floja
LABIO = 1.0                       # 1 = labio de arriba mas fino y de abajo mas lleno, como en su referencia


def forma(P):
    """prueba 4 (Agustin 25/12): "el problema es la malla en si, la forma de la comisura de los labios y labios, el tamaño de los ojos, y la posicion de las cejas" y "por que estas
    comparando con fotos con expresion, no podes captar la expresion neutra". Correccion fija de la cara SERIA, medida con MediaPipe contra sus dos referencias de expresion normal
    (frente, luz de estudio) en unidades de distancia entre pupilas (57.8 mm): la ceja estaba 4 mm mas cerca del ojo (0.164 contra 0.236 en el medio, 0.074 contra 0.152 en la cabeza),
    el entrecejo 2 mm mas angosto, las comisuras 1 mm mas bajas y la boca cerrada 11 mm mas ancha (la raya de los labios seguia como un tajo hasta 29 mm del medio). De los 4 mm de la
    ceja, casi 3 los habia bajado yo (ceno de sol en todas las tomas, gesto desparejo y linea de la ceja corrida): eso se saco; aca va el resto. El ancho y la abertura del ojo ya
    coinciden sin el entrecerrado segun MediaPipe, pero medido en pixeles contra su primer plano de ojos y cejas el ojo del juego es 15 % mas angosto y 25 % mas bajo. OJO: parpados() vale 0.7 a 0.9 justo encima del ojo (por eso el ceno casi no movia el cuerpo de la ceja): aca la ceja no lo usa, se apaga por altura
    antes del borde del parpado. No toca mandibula ni nariz."""
    P = np.asarray(P, np.float64)
    o = np.zeros_like(P)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    ade = np.clip((z - 0.095) / 0.03, 0, 1)
    dy = y - 1.7165
    bajo = np.clip((y - 1.7118) / 0.0040, 0, 1)                                            # 0 en el pliegue del parpado de arriba, 1 en el borde de abajo de la ceja: el pliegue no sube (si sube, el ojo queda de susto)
    ce = np.where(dy < 0, bajo * bajo * (3 - 2 * bajo), np.exp(-0.5 * (dy / 0.0170) ** 2)) * ade      # hacia arriba se reparte en la frente
    ax = np.abs(x)
    lado = np.clip((0.074 - ax) / 0.018, 0, 1)
    lado = lado * lado * (3 - 2 * lado)
    iz = 1 / (1 + np.exp(-x / 0.006))                                                      # 0 = su derecha, 1 = su izquierda
    o[..., 1] += (CEJA_SUBE[0] * (1 - iz) + CEJA_SUBE[1] * iz) * ce * lado
    ad = np.exp(-0.5 * ((ax - 0.013) / 0.0080) ** 2)
    o[..., 0] += np.sign(x) * ENTRECEJO * ad * ce * np.exp(-0.5 * (np.clip(dy, 0, None) / 0.0075) ** 2)
    for e in OJOS:                                                                         # ojos mas grandes: los parpados giran sobre el globo (no lo atraviesan) y la abertura se estira a lo ancho
        q = P - np.array(e)
        r = np.linalg.norm(q[..., 1:], axis=-1)
        R = np.sqrt(np.maximum(R_OJO**2 - np.clip(np.abs(q[..., 0]), 0, 0.0115) ** 2, 1e-8))
        cerca = np.exp(-np.clip(np.abs(r - R) - 0.0012, 0, None) / 0.0042) * (q[..., 2] > -0.002)
        pega = cerca * np.exp(-((q[..., 0] / 0.0150) ** 4))
        al = np.arctan2(q[..., 1], np.maximum(q[..., 2], 1e-5))
        gi = np.where(al > 0.10, OJO_ABRE[0], np.where(al < -0.18, -OJO_ABRE[1], np.interp(al, (-0.18, 0.10), (-OJO_ABRE[1], OJO_ABRE[0])))) * pega
        co, se = np.cos(gi), np.sin(gi)
        o[..., 1] += co * q[..., 1] + se * q[..., 2] - q[..., 1]
        o[..., 2] += co * q[..., 2] - se * q[..., 1] - q[..., 2]
        o[..., 0] += OJO_ANCHO * q[..., 0] * cerca * np.exp(-((q[..., 0] / 0.0210) ** 4)) * np.exp(-0.5 * (q[..., 1] / 0.0085) ** 2)
        s_ = 1.0 if e[0] > 0 else -1.0
        u = -s_ * q[..., 0]                                                                # metros hacia la nariz desde el centro del ojo
        na = np.exp(-0.5 * ((u - 0.0102) / 0.0034) ** 2) * cerca                            # tercio de adentro de los parpados: se separan y dejan ver el blanco y la caruncula
        gi = np.where(al > 0.02, LAGRIMAL_ABRE[0], np.where(al < -0.10, -LAGRIMAL_ABRE[1], np.interp(al, (-0.10, 0.02), (-LAGRIMAL_ABRE[1], LAGRIMAL_ABRE[0])))) * na
        co, se = np.cos(gi), np.sin(gi)
        o[..., 1] += co * q[..., 1] + se * q[..., 2] - q[..., 1]
        o[..., 2] += co * q[..., 2] - se * q[..., 1] - q[..., 2]
        du = u - 0.0117
        w = np.exp(-((du / np.where(du < 0, 0.0050, 0.0055)) ** 2)) * np.exp(-0.5 * (q[..., 1] / 0.0065) ** 2) * np.clip((q[..., 2] + 0.002) / 0.004, 0, 1)
        zs = lambda a_: np.sqrt(np.maximum(R_OJO**2 - np.clip(a_, 0, 0.0118) ** 2, 1e-8))  # noqa: E731
        o[..., 0] -= s_ * LAGRIMAL[0] * w
        o[..., 1] -= LAGRIMAL[1] * w
        o[..., 2] += (zs(u + LAGRIMAL[0] * w) - zs(u)) * cerca * (u > 0)                    # la piel que se corre sigue pegada al globo
    boca = np.exp(-0.5 * ((y - 1.6315) / 0.0115) ** 2) * np.clip((z - 0.110) / 0.02, 0, 1)
    o[..., 0] -= np.sign(x) * BOCA_ANGOSTA * np.exp(-0.5 * ((ax - 0.0285) / 0.0115) ** 2) * np.clip(ax / 0.008, 0, 1) * boca      # comisuras hacia el medio: los labios se juntan y quedan mas llenos
    o[..., 2] -= 0.22 * BOCA_ANGOSTA * np.exp(-0.5 * ((ax - 0.0270) / 0.0070) ** 2) * boca                                     # y un poco hacia adentro: el rincon queda metido, no como un tajo
    o[..., 1] += BOCA_SUBE * np.exp(-0.5 * ((y - 1.6315) / 0.0090) ** 2) * np.exp(-((ax / 0.0380) ** 4)) * np.clip((z - 0.110) / 0.02, 0, 1)
    for s in (-1, 1):                                                                      # comisuras: suben apenas, sin sonrisa
        o[..., 1] += COMISURA_SUBE * _bulto(P, (s * 0.0275, 1.6315, 0.147), (0.0075, 0.0060, 0.02))
    medio = np.exp(-0.5 * (x / 0.0170) ** 2) * np.clip((z - 0.135) / 0.012, 0, 1)
    o[..., 1] -= LABIO * 0.0006 * medio * np.exp(-0.5 * ((y - 1.6385) / 0.0030) ** 2)      # borde de arriba del labio de arriba: baja (labio mas fino)
    o[..., 1] -= LABIO * 0.0007 * medio * np.exp(-0.5 * ((y - 1.6215) / 0.0035) ** 2)      # borde de abajo del labio de abajo: baja (labio mas lleno)
    o[..., 2] += LABIO * 0.0005 * medio * np.exp(-0.5 * ((y - 1.6255) / 0.0035) ** 2)
    # nariz: medida de perfil contra su referencia (largo de la punta sobre la distancia ojo - boca: 0.53 contra 0.47 nuestro, unos 4 mm; va la mitad porque su cabeza esta apenas girada)
    pu = _bulto(P, (0.0, 1.6680, 0.1860), (0.0150, 0.0125, 0.0150))
    o[..., 2] += NARIZ * 0.0030 * pu
    o[..., 1] -= NARIZ * 0.0013 * pu
    o[..., 2] += NARIZ * 0.0007 * _bulto(P, (0.0, 1.6900, 0.1720), (0.0075, 0.0085, 0.0120))
    return o.astype(np.float32)


def parpados(P):
    """1 sobre los parpados (pegado al globo del ojo) y 0 lejos: la zona que ceno() mueve girando sobre el ojo. La sonrisa escaneada (sonrisa_ict.py) no se aplica ahi: mueve los
    parpados en linea recta y podian atravesar el ojo"""
    P = np.asarray(P, np.float64)
    o = np.zeros(P.shape[:-1])
    for e in OJOS:
        q = P - np.array(e)
        r = np.linalg.norm(q[..., 1:], axis=-1)
        R = np.sqrt(np.maximum(R_OJO**2 - np.clip(np.abs(q[..., 0]), 0, 0.0115) ** 2, 1e-8))
        o = np.maximum(o, np.exp(-np.clip(np.abs(r - R) - 0.0012, 0, None) / 0.0042) * np.exp(-((q[..., 0] / 0.0150) ** 4)) * (q[..., 2] > -0.002))
    return o


def campo(P, cuello=1.0, gesto=1.0, sol=0.0):
    if sol:
        a = campo(P, cuello, gesto)
        return a + ceno(np.asarray(P) + a, sol)
    P = np.asarray(P, np.float64)
    o = np.zeros_like(P)
    f = np.stack([P[..., 0], np.zeros(P.shape[:-1]), P[..., 2] - (0.045 + np.clip(1.56 - P[..., 1], -0.05, 0.10) * 0.35)], -1)      # hacia afuera del cuello, que va inclinado
    r = np.maximum(np.linalg.norm(f, axis=-1), 1e-6)
    f /= r[..., None]
    for s, k in ((1, 1.15), (-1, 0.9)):                    # el lado hacia donde mira se marca un poco mas
        a = np.arctan2(s * P[..., 0], P[..., 2] - (0.045 + np.clip(1.56 - P[..., 1], -0.05, 0.10) * 0.35))
        m = _musculo(a, P[..., 1], r, 0.0095)
        v = 0.7 * _musculo(a, P[..., 1], r, 0.0085, -0.018)      # solo el surco de adelante: con dos parecia un tubo retorcido
        o += f * ((0.0036 * m - 0.0021 * v) * k * cuello)[..., None]
    # Agustin 24/12 18:21: "el cuello se ve un poco deforme en algunas vistas". El del juego es tan ancho como la mandibula: se angosta 7 % y se hunde debajo del hueso, asi se lee la quijada
    ax, y_, z_ = np.abs(P[..., 0]), P[..., 1], P[..., 2]
    hueso = 1.627 - 0.046 * np.clip((z_ - 0.055) / 0.090, -0.15, 1.1)
    bajo = np.clip((hueso - 0.002 - y_) / 0.020, 0, 1)
    bajo = bajo * bajo * (3 - 2 * bajo) * np.clip((y_ - 1.488) / 0.045, 0, 1) * np.clip((z_ + 0.03) / 0.03, 0, 1)
    o[..., 0] -= 0.035 * P[..., 0] * bajo * np.clip(cuello * 1.8, 0, 1)
    hu = np.exp(-0.5 * (((hueso - 0.013 - y_) / 0.0075) ** 2)) * np.clip((ax - 0.012) / 0.02, 0, 1) * np.clip((z_ - 0.035) / 0.03, 0, 1)
    o -= f * (0.0007 * hu * np.clip(cuello * 1.8, 0, 1))[..., None]
    o += f * ((0.0040 * _bulto(P, NUEZ, (0.0085, 0.0095, 0.03)) - 0.0050 * _bulto(P, HUECO, (0.010, 0.010, 0.03))) * cuello)[..., None]
    # gesto: ninguna cara es pareja. Comisura izquierda un milimetro mas alta, ceja derecha mas baja, mandibula apenas corrida, entrecejo por el sol
    y = np.zeros(P.shape[:-1])
    # prueba 4: la comisura izquierda 1.4 mm mas alta que la derecha se leia como mueca ("no me convence la forma de los ojos, ni de la boca") y las dos cejas bajaban 0.7 y 1.6 mm: queda apenas
    y += 0.0004 * _bulto(P, (0.026, 1.628, 0.150), (0.013, 0.010, 0.03))
    y += -0.0004 * _bulto(P, (-0.026, 1.722, 0.160), (0.020, 0.006, 0.04))
    o[..., 1] += y * gesto
    o[..., 0] += gesto * 0.0006 * _bulto(P, (0.0, 1.590, 0.130), (0.050, 0.022, 0.06))
    o[..., 2] += gesto * 0.0009 * _bulto(P, (0.040, 1.650, 0.140), (0.014, 0.014, 0.03))
    return o.astype(np.float32)


# medido en la malla (cabeza inclinada hacia adelante): lobulo a 1.655, menton 1.58, quiebre del cuello con el pecho 1.52
Y0, Y1, A0, A1 = 1.650, 1.492, 104.0, 12.0       # altura y angulo (0 = adelante) de las dos puntas del musculo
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
