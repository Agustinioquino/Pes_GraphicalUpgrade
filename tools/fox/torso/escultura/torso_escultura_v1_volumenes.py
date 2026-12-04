# PES21 FX (03/12) - TORSO ESCULPIDO DESDE CERO en tres pasadas (pedido de Agustin):
#   pasada 1: modelo base, poco detalle, formas claras, union con los brazos
#   pasada 2: proporciones, volumen, grasa y piel (los musculos se separan en grupos reales y se cubren)
#   pasada 3: alta resolucion, detalle esculpido, de aca se hornea (bake) el normal map
# El cuerpo de Konami es SOLO referencia visual; los limites son: pegar con los brazos (arm.fmdl) y el cuello del juego y entrar
# bajo las camisetas. Ejes: x izquierda, y arriba, z adelante (m).
import numpy as np
from sdf_lib import Elip, Caps, Curva, Grilla, rot

# puntos del esqueleto (lado izquierdo, x > 0)
EJE_BRAZO = np.array([0.737, -0.676, 0.0])                 # el brazo del juego baja 42.5 grados (pose de armado)
HOMBRO = np.array([0.210, 1.424, 0.018])                   # cabeza del humero (sobre el eje del brazo del juego)
ACROMION = np.array([0.188, 1.468, 0.006])
ESTERNON_ARRIBA = np.array([0.0, 1.462, 0.092]); XIFOIDES = np.array([0.0, 1.285, 0.150]); OMBLIGO = np.array([0.0, 1.10, 0.165])
C7 = np.array([0.0, 1.522, -0.040])

def pasada1(g):
    """bloques grandes: caja toracica, abdomen, cadera, cuello, cintura escapular, brazo, y la masa de cada grupo muscular"""
    S = g.sumar
    S(Elip((0, 1.315, 0.046), (0.152, 0.222, 0.104)), 0.0)                                  # caja toracica
    S(Elip((0, 1.130, 0.058), (0.132, 0.200, 0.092)), 0.07)                                 # abdomen
    S(Elip((0, 0.965, 0.058), (0.156, 0.120, 0.104)), 0.07)                                 # cadera (queda bajo el short)
    S(Caps((0, 1.45, 0.028), (0, 1.66, 0.054), 0.057, 0.055), 0.04)                         # cuello
    S(Caps((0.0, 1.446, 0.066), (0.184, 1.450, 0.018), 0.030, 0.028), 0.05)                 # cintura escapular (bajo la clavicula)
    S(Caps(HOMBRO, HOMBRO + 0.38 * EJE_BRAZO, 0.0455, 0.040), 0.03)                         # brazo (sigue al del juego)
    S(Elip(HOMBRO + 0.012 * EJE_BRAZO + [0.006, 0.010, 0.0], (0.060, 0.050, 0.055), rot(az=-42.5)), 0.03)   # deltoides
    S(Caps((0.042, 1.512, -0.016), (0.178, 1.452, -0.002), 0.033, 0.023, esc=(1, 1, 1.25)), 0.05)          # trapecio alto
    S(Elip((0.088, 1.350, 0.106), (0.088, 0.068, 0.040), rot(az=12)), 0.04)                 # pectoral mayor
    S(Caps((0.125, 1.372, 0.100), (0.220, 1.394, 0.044), 0.031, 0.024), 0.035)              #   su cola hacia el brazo (pliegue de la axila)
    S(Curva([(0.196, 1.386, -0.010), (0.142, 1.300, -0.018), (0.118, 1.200, -0.022), (0.090, 1.100, -0.024)], [0.031, 0.040, 0.034, 0.024]), 0.05)   # dorsal ancho
    S(Elip((0.085, 1.400, -0.048), (0.085, 0.090, 0.028), rot(az=-15)), 0.05)               # espalda alta (trapecio medio, romboides, escapula)
    S(Caps((0.034, 1.02, -0.026), (0.036, 1.33, -0.046), 0.030, 0.026), 0.04)               # erectores de la columna
    S(Elip((0.040, 1.160, 0.120), (0.045, 0.150, 0.040)), 0.05)                             # recto abdominal
    S(Elip((0.114, 1.100, 0.060), (0.032, 0.110, 0.072)), 0.06)                             # oblicuo

def pasada2_musculos(g):
    """esqueleto + cada musculo como volumen propio (grupos reales). Lo que se arma aca es el cuerpo SIN piel ni grasa."""
    S = g.sumar; R = g.restar
    def tronco_adelante(P):                                  # el tronco va 1.5 cm adelante del eje de hombros y cuello (postura real)
        ax = np.abs(P[..., 0]); t = np.clip((ax - 0.15) / 0.06, 0, 1); a = 1 - t * t * (3 - 2 * t)
        u = np.clip((P[..., 1] - 1.44) / 0.07, 0, 1); b = 1 - u * u * (3 - 2 * u)
        Q = P.copy(); Q[..., 2] -= 0.011 * a * b; return Q
    g.warp = tronco_adelante
    # --- esqueleto y masas profundas
    S(Elip((0, 1.315, 0.044), (0.148, 0.220, 0.094)), 0.0)                                  # caja toracica
    S(Elip((0, 1.130, 0.058), (0.128, 0.200, 0.080)), 0.07)                                 # abdomen (visceras)
    S(Elip((0, 0.965, 0.052), (0.152, 0.120, 0.092)), 0.07)                                 # pelvis
    S(Caps((0, 1.44, 0.026), (0, 1.66, 0.054), 0.055, 0.052), 0.035)                        # cuello (columna, laringe)
    S(Caps((0, 1.430, 0.028), (0, 1.550, 0.030), 0.108, 0.062, esc=(1.25, 1, 0.92)), 0.03)  # base del cuello (escalenos, elevador)
    S(Caps((0.0, 1.444, 0.058), (0.188, 1.458, 0.016), 0.036, 0.036), 0.04)                 # cintura escapular profunda (subclavio, coracoides, subescapular)
    S(Elip(HOMBRO + [-0.004, 0.0, 0.0], (0.044, 0.044, 0.046)), 0.03)                       # cabeza del humero y manguito
    S(Elip((0.070, 1.390, -0.034), (0.075, 0.095, 0.022), rot(az=-10)), 0.04)               # escapula, romboides (plano profundo de la espalda)
    S(Caps(HOMBRO, HOMBRO + 0.38 * EJE_BRAZO, 0.0400, 0.0355), 0.02)                         # brazo (humero, biceps, triceps: lo sigue el del juego)
    S(Curva([(0.012, 1.462, 0.088), (0.090, 1.476, 0.068), (0.180, 1.486, 0.016)], [0.010, 0.008, 0.010]), 0.012)   # clavicula
    S(Curva([(0.060, 1.452, -0.064), (0.130, 1.474, -0.046), (0.188, 1.486, -0.006)], [0.008, 0.009, 0.012]), 0.015)  # espina de la escapula y acromion
    S(Curva([(0.142, 1.030, 0.050), (0.124, 1.040, 0.105), (0.085, 1.018, 0.135)], [0.012, 0.012, 0.010]), 0.03)    # cresta iliaca
    # --- cuello y hombros
    S(Curva([(0.014, 1.462, 0.088), (0.040, 1.540, 0.052), (0.060, 1.640, 0.010)], [0.011, 0.014, 0.014]), 0.014)   # esternocleidomastoideo
    S(Curva([(0.030, 1.600, -0.020), (0.055, 1.548, -0.022), (0.110, 1.520, -0.012), (0.182, 1.492, 0.000)], [0.026, 0.030, 0.025, 0.018], esc=(1, 1, 1.3)), 0.04)   # trapecio alto
    S(Elip((0.070, 1.440, -0.046), (0.080, 0.038, 0.020), rot(az=-8)), 0.03)                # trapecio medio
    S(Elip((0.030, 1.345, -0.044), (0.038, 0.092, 0.014), rot(az=10)), 0.03)                # trapecio bajo
    for ang, r in ((60, 0.0), (0, 0.003), (-60, 0.0)):                                      # deltoides: cabeza anterior, lateral, posterior
        a = np.radians(ang); arriba = np.array([0.676, 0.737, 0.0]); frente = np.array([0, 0, 1.0])
        c = HOMBRO + 0.016 * EJE_BRAZO + (0.034 + r) * (np.cos(a) * arriba + np.sin(a) * frente)
        S(Elip(c, (0.056, 0.027, 0.031), rot(az=-42.5) @ rot(ax=-ang)), 0.022)
    # --- pecho
    S(Elip((0.080, 1.340, 0.102), (0.074, 0.062, 0.032), rot(az=14)), 0.036)                # pectoral mayor, porcion esternal
    S(Elip((0.092, 1.412, 0.086), (0.078, 0.040, 0.024), rot(az=-6)), 0.032)                # pectoral mayor, porcion clavicular
    S(Curva([(0.110, 1.378, 0.092), (0.165, 1.394, 0.062), (0.220, 1.402, 0.036)], [0.020, 0.018, 0.015]), 0.035)    # tendon del pectoral (pliegue anterior de la axila)
    # --- espalda
    S(Elip((0.120, 1.392, -0.044), (0.050, 0.046, 0.020), rot(az=-20)), 0.028)              # infraespinoso
    S(Curva([(0.112, 1.344, -0.040), (0.154, 1.370, -0.028), (0.198, 1.396, -0.008)], [0.015, 0.015, 0.012]), 0.035)   # redondo mayor
    S(Curva([(0.200, 1.392, -0.004), (0.140, 1.312, -0.016), (0.112, 1.230, -0.016), (0.086, 1.140, -0.014), (0.050, 1.060, -0.012)],
            [0.015, 0.018, 0.018, 0.015, 0.010], esc=(1.7, 1, 0.80)), 0.045)                 # dorsal ancho (lamina ancha)
    S(Curva([(0.032, 1.020, -0.004), (0.034, 1.160, -0.008), (0.036, 1.300, -0.026), (0.030, 1.400, -0.036)], [0.026, 0.025, 0.022, 0.018]), 0.03)   # erectores
    # --- costado y abdomen
    for i in range(4):                                                                      # serrato anterior (digitaciones sobre las costillas)
        y = 1.300 - 0.036 * i
        S(Curva([(0.148, y + 0.014, 0.044), (0.146 - 0.004 * i, y, 0.068), (0.128 - 0.006 * i, y - 0.022, 0.096)], [0.005, 0.0085, 0.007]), 0.016)
    S(Elip((0.108, 1.120, 0.066), (0.030, 0.090, 0.066)), 0.04)                             # oblicuo externo
    S(Elip((0.116, 1.066, 0.050), (0.024, 0.030, 0.050)), 0.04)                             #   su borde sobre la cresta iliaca
    S(Elip((0.038, 1.160, 0.118), (0.042, 0.150, 0.024)), 0.04)                             # vaina del recto
    for y, ry, x, z in ((1.262, 0.027, 0.037, 0.126), (1.207, 0.027, 0.038, 0.130), (1.152, 0.027, 0.038, 0.131), (1.072, 0.052, 0.036, 0.126)):   # recto abdominal
        S(Elip((x, y, z), (0.034, ry, 0.017)), 0.024)
    R(Caps((0, 1.055, 0.164), (0, 1.290, 0.158), 0.006), 0.014)                             # linea alba
    R(Elip((0, 1.100, 0.164), (0.008, 0.007, 0.016)), 0.006)                                # ombligo

def piel(D, lo, paso, grasa=1.0):
    """de los musculos a la piel: la grasa y la piel rellenan los surcos (suavizado) y suman espesor segun la zona.
    grasa = 1 futbolista definido; > 1 mas cubierto."""
    from scipy.ndimage import gaussian_filter
    n = D.shape; X, Y, Z = np.meshgrid(*[lo[k] + paso * np.arange(n[k]) for k in range(3)], indexing="ij", sparse=True)
    def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
    ax = np.abs(X)
    abajo = 1 - ss(1.10, 1.24, Y)                                    # panza baja y cintura: mas grasa
    flanco = ss(0.07, 0.12, ax) * (1 - ss(1.12, 1.22, Y))            # flancos
    lumbar = (1 - ss(-0.01, 0.03, Z)) * (1 - ss(1.10, 1.22, Y))      # zona lumbar
    pecho = ss(0.06, 0.12, Z) * ss(1.28, 1.33, Y) * (1 - ss(1.39, 1.43, Y))
    hueso = ss(1.43, 1.47, Y) * ss(0.0, 0.05, Z)                     # claviculas y esternon alto: piel fina
    t = 0.0030 + grasa * (0.0022 + 0.0032 * abajo + 0.0024 * flanco + 0.0020 * lumbar + 0.0012 * pecho) - 0.0016 * hueso
    w = np.clip(grasa * (0.50 + 0.50 * np.maximum(abajo, np.maximum(flanco, lumbar))), 0, 1)
    A = gaussian_filter(D, 0.0050 / paso); B = gaussian_filter(D, 0.0110 / paso)
    D2 = (A * (1 - w) + B * w - t).astype(np.float32)
    # detalles de la piel que no son musculo: ombligo y tetillas
    def local(c, r):
        i0 = np.maximum(np.floor((np.array(c) - r - lo) / paso).astype(int), 0); i1 = np.minimum(np.ceil((np.array(c) + r - lo) / paso).astype(int) + 1, n)
        sl = tuple(slice(a, b) for a, b in zip(i0, i1)); P = np.stack(np.meshgrid(*[lo[k] + paso * np.arange(i0[k], i1[k]) for k in range(3)], indexing="ij"), -1); return sl, P
    from sdf_lib import smin, smax
    def frente(x, y):                                            # z de la piel al frente en (x, y)
        i = int(round((x - lo[0]) / paso)); j = int(round((y - lo[1]) / paso)); col = D2[i, j]; k = np.nonzero(col < 0)[0].max(); return lo[2] + paso * (k + col[k] / (col[k] - col[k + 1]))
    zo = frente(0.0, 1.100); sl, P = local((0, 1.100, zo), 0.03)
    D2[sl] = smax(D2[sl], -Elip((0, 1.100, zo - 0.002), (0.0075, 0.0060, 0.012))(P).astype(np.float32), 0.006)          # ombligo
    D2[sl] = smax(D2[sl], -Elip((0, 1.106, zo + 0.001), (0.011, 0.012, 0.004))(P).astype(np.float32), 0.008)            #   su borde de arriba hundido
    for sx in (1, -1):
        zt = frente(sx * 0.100, 1.327); sl, P = local((sx * 0.100, 1.327, zt), 0.025)
        D2[sl] = smin(D2[sl], Elip((sx * 0.100, 1.327, zt - 0.0006), (0.0105, 0.0105, 0.0016))(P).astype(np.float32), 0.004)   # areola
        D2[sl] = smin(D2[sl], Elip((sx * 0.100, 1.327, zt + 0.0008), (0.0032, 0.0032, 0.0030))(P).astype(np.float32), 0.002)   # tetilla
    return D2

def construir(pasada=1, paso=0.0025, grasa=1.0):
    """devuelve (campo de todo el cuerpo, origen)"""
    g = Grilla(paso=paso)
    if pasada == 1:
        pasada1(g); D, lo = g.entero()
        from scipy.ndimage import gaussian_filter
        return gaussian_filter(D, 0.004 / paso), lo
    pasada2_musculos(g); D, lo = g.entero()
    return piel(D, lo, paso, grasa), lo
