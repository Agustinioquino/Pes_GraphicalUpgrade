# RENDER META DE MESSI (24/12 tc7k1c): lineas de la cara y del cuello, pecas y manchas de sol, puestas a mano mirando fotos reales del 2026 (la textura del juego no las trae).
# python3 arrugas.py <datos con messi.npz> -> arrugas.png (altura: 0.5 = nada, 0 a 1 = 2 mm) y pecas.png (color que multiplica)
# con "enojo" o "sonrisa" al final escribe solo arrugas_enojo.png o arrugas_sonrisa.png al lado de este archivo: lo que se suma cuando hace el gesto
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree

D = sys.argv[1]
T = 2048
Z = np.load(os.path.join(D, "messi.npz"))
V, U, N = Z["piel_V"], Z["piel_U"], Z["piel_N"]
s = (N[:, 2] > -0.35) & (V[:, 1] > 1.40) & ~((np.abs(V[:, 0]) < 0.033) & (np.abs(V[:, 1] - 1.632) < 0.016) & (V[:, 2] < 0.135))      # sin el interior de la boca
y, x = np.mgrid[0:T, 0:T]
P = LinearNDInterpolator(U[s], V[s])(np.stack([(x + 0.5) / T, 1 - (y + 0.5) / T], -1)).astype(np.float32)
vale = np.isfinite(P[..., 0])
P = np.nan_to_num(P)
g = np.random.default_rng(4)
H = np.zeros((T, T), np.float32)          # metros


def linea(pts, hondo, ancho, corta=0.0, labio=0.35, sem=0):
    """surco a lo largo de una curva (x, y de frente): fondo angosto, dos bordes apenas levantados y puntas que se pierden"""
    r = np.random.default_rng(sem)
    p = np.array(pts, float)
    t = np.linspace(0, len(p) - 1, 400)
    c = np.stack([np.interp(t, np.arange(len(p)), p[:, k]) for k in (0, 1)], -1)
    c = nd.gaussian_filter1d(c, 28, axis=0, mode="nearest")
    u = np.linspace(0, 1, 400)
    c[:, 1] += (0.00016 if sys.argv[-1] == "sonrisa" else 0.00035) * nd.gaussian_filter1d(r.normal(size=400), 14) * 5
    fu = np.clip(u / 0.22, 0, 1) * np.clip((1 - u) / 0.22, 0, 1) * (1 - corta * np.clip(nd.gaussian_filter1d(r.normal(size=400), 16) * 6, 0, 1))
    m = vale & (P[..., 2] > 0.0) & (np.abs(P[..., 0] - c[:, 0].mean()) < np.ptp(c[:, 0]) / 2 + 0.02) & (np.abs(P[..., 1] - c[:, 1].mean()) < np.ptp(c[:, 1]) / 2 + 0.02)
    d, i = cKDTree(c).query(P[m][:, :2])
    H[m] += (-hondo * np.exp(-((d / ancho) ** 2)) + hondo * labio * np.exp(-(((d - 2.1 * ancho) / (1.2 * ancho)) ** 2))) * fu[i]


if sys.argv[-1] == "sonrisa":            # musculos: cigomatico y orbicular. Mirado en sus fotos riendo (Miami 2023 a 2025): patas de gallo largas, pliegues que bajan por el pomulo y bolsa debajo del ojo
    for L, q in ((-1, 1.08), (1, 0.95)):
        # prueba 3 (Agustin 25/12 03:25: "las arrugas estan mal planteadas y se ven pobres"). Eran 6 surcos anchos y casi paralelos que bajaban por el pomulo. En su foto de cerca son
        # muchas lineas finas (medio milimetro) que salen en abanico de la esquina de afuera del ojo, cada una con otro largo, y recien debajo se suman dos o tres arcos largos
        ra = np.random.default_rng(700 + L)
        # prueba 4 (Agustin 25/12 04:33: "demasiadas arrugas"): del abanico de 10 quedan 4 pliegues principales, los mismos que ya tiene en reposo y que la sonrisa profundiza, y 2 muy flojos
        for k, (an, fz) in enumerate(((27, 0.55), (9, 1.0), (-10, 1.0), (-29, 0.85), (-47, 0.45), (-63, 0.25))):
            a0 = np.radians(an + ra.normal(0, 2.5))
            la = ra.uniform(0.009, 0.019) * (1.0 if -45 < an < 30 else 0.75)
            r0 = ra.uniform(0.0015, 0.0045)
            cu = np.radians(ra.uniform(4, 13)) * (1 if an < 5 else -1)                      # las de arriba curvan hacia arriba y las de abajo hacia abajo
            pts = [(L * (0.0425 + (r0 + la * w_) * np.cos(a0 - cu * w_ * 2)), 1.7030 + (r0 + la * w_) * np.sin(a0 - cu * w_ * 2)) for w_ in (0, 0.33, 0.66, 1.0)]
            linea(pts, ra.uniform(0.30, 0.42) * 1e-3 * q * fz, ra.uniform(0.00050, 0.00066), 0.35, 0.12, sem=300 + k + 19 * L)
        for k, (p_, h) in enumerate((([(0.0375, 1.6985), (0.0465, 1.6955), (0.0550, 1.6890), (0.0605, 1.6800)], 0.36), ([(0.0330, 1.6957), (0.0425, 1.6920), (0.0515, 1.6842), (0.0572, 1.6735)], 0.16),
                                     ([(0.0290, 1.6925), (0.0385, 1.6885), (0.0475, 1.6800), (0.0525, 1.6690)], 0.0))):
            linea([(L * u_, v_) for u_, v_ in p_], h * 1e-3 * q * g.uniform(0.7, 1.1), 0.00065 + 0.00008 * k, 0.45, 0.14, sem=340 + k + 9 * L)
        for k, (dy, h) in enumerate(((0.0, 0.16),)):                                                                                 # rayitas debajo del parpado de abajo
            linea([(L * 0.0170, 1.6968 + dy), (L * 0.0245, 1.6925 + dy), (L * 0.0340, 1.6912 + dy), (L * 0.0430, 1.6940 + dy)], h * 1e-3 * q, 0.00050, 0.35, 0.12, sem=350 + k + L)
        linea([(L * 0.0200, 1.6905), (L * 0.030, 1.6845), (L * 0.041, 1.6835), (L * 0.052, 1.6870)], 0.11e-3 * q, 0.0014, 0.4, 0.10, sem=322 + L)                      # bolsa blanda
        linea([(L * 0.0175, 1.6695), (L * 0.0265, 1.6600), (L * 0.0335, 1.6470), (L * 0.0365, 1.6340)], 0.60e-3 * q, 0.0015, 0.05, 0.20, sem=328 + L)                    # de la nariz a la boca: mas hondo y angosto
        linea([(L * 0.0385, 1.6480), (L * 0.0420, 1.6400), (L * 0.0425, 1.6310)], 0.30e-3 * q, 0.0009, 0.2, 0.15, sem=330 + L)                                          # segundo pliegue, al costado de la comisura
    for k, (yy, h) in enumerate(((1.7405, 0.05), (1.7480, 0.04))):
        linea([(-0.040, yy - 0.004), (-0.020, yy + 0.0002), (0.0, yy - 0.002), (0.020, yy + 0.0002), (0.040, yy - 0.004)], h * 1e-3, 0.0009, 0.6, sem=340 + k)
    Image.fromarray((np.clip(H / 4e-3 + 0.5, 0, 1) * 65535).astype(np.uint16)).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_sonrisa.png"))
    sys.exit()
if sys.argv[-1] == "enojo":
    for L, q in ((-1, 0.9), (1, 1.1)):
        linea([(L * 0.0065, 1.7080), (L * 0.0082, 1.7160), (L * 0.0085, 1.7240), (L * 0.0058, 1.7330)], 0.50e-3 * q, 0.0017, 0.0, 0.5, sem=120 + L)          # entrecejo, dos surcos hondos
        linea([(L * 0.0145, 1.7170), (L * 0.0165, 1.7245), (L * 0.0150, 1.7315)], 0.24e-3 * q, 0.0013, 0.2, 0.5, sem=124 + L)
        for k in range(4):                                                                                     # costado de la nariz
            linea([(L * (0.0045 + 0.0004 * k), 1.6985 - 0.0042 * k), (L * 0.0095, 1.6965 - 0.0046 * k), (L * 0.0145, 1.6915 - 0.0048 * k)], (0.34 - 0.05 * k) * 1e-3 * q, 0.0008, 0.3, 0.5, sem=130 + k + 9 * L)
        linea([(L * 0.0165, 1.6975), (L * 0.024, 1.6905), (L * 0.034, 1.6880), (L * 0.045, 1.6925)], 0.42e-3 * q, 0.0011, 0.2, 0.5, sem=150 + L)              # bolsa del ojo
        linea([(L * 0.0180, 1.6930), (L * 0.026, 1.6850), (L * 0.037, 1.6825)], 0.32e-3 * q, 0.0011, 0.2, 0.5, sem=152 + L)
        for k, (g_, h) in enumerate(((38, 0.24), (20, 0.34), (2, 0.38), (-16, 0.32), (-34, 0.24), (-50, 0.16))):                                              # patas de gallo
            t_ = np.radians(g_ + 3 * L)
            linea([(L * 0.0465, 1.7010 + 0.0040 * np.sin(t_)), (L * (0.0465 + 0.011 * np.cos(t_)), 1.7010 + 0.013 * np.sin(t_)), (L * (0.0465 + 0.021 * np.cos(t_)), 1.7000 + 0.023 * np.sin(t_))], h * 1e-3 * q, 0.0007, 0.3, 0.5, sem=160 + k + 7 * L)
        linea([(L * 0.0170, 1.6705), (L * 0.0255, 1.6600), (L * 0.0320, 1.6450), (L * 0.0345, 1.6270)], 1.00e-3 * q, 0.0017, 0.0, 0.6, sem=180 + L)              # de la nariz a la boca
        linea([(L * 0.0230, 1.6680), (L * 0.0330, 1.6560), (L * 0.0390, 1.6400), (L * 0.0400, 1.6240)], 0.45e-3 * q, 0.0014, 0.2, 0.5, sem=184 + L)              # segundo pliegue, en la mejilla
        linea([(L * 0.0300, 1.6240), (L * 0.0290, 1.6140), (L * 0.0265, 1.6050)], 0.50e-3 * q, 0.0014, 0.2, 0.5, sem=188 + L)                                      # de la comisura al menton
        for k in range(4):                                                                                     # tendones del cuello (platisma), parados
            xa = 0.010 + 0.011 * k
            linea([(L * xa * 0.9, 1.578), (L * xa * 1.05, 1.548), (L * xa * 1.25, 1.515)], -0.55e-3 * q, 0.0024, 0.2, 0.4, sem=200 + k + 5 * L)
    for k, (yy, h) in enumerate(((1.7065, 0.55), (1.7100, 0.45), (1.7030, 0.35))):                              # raiz de la nariz, atravesadas
        linea([(-0.0085, yy + 0.0008), (0.0, yy - 0.0008), (0.0085, yy + 0.0008)], h * 1e-3, 0.0008, 0.1, 0.5, sem=210 + k)
    for k, (yy, h) in enumerate(((1.7335, 0.22), (1.7405, 0.26), (1.7480, 0.24), (1.7560, 0.16))):
        linea([(-0.040, yy - 0.004), (-0.020, yy + 0.0002), (0.0, yy - 0.0032), (0.020, yy + 0.0002), (0.040, yy - 0.004)], h * 1e-3, 0.0009, 0.5, sem=k)
    m = vale & (P[..., 2] > 0.10) & (np.abs(P[..., 0]) < 0.022) & (np.abs(P[..., 1] - 1.6060) < 0.012)          # menton con hoyitos
    b = np.exp(-(((P[..., 0] / 0.013) ** 2 + ((P[..., 1] - 1.6060) / 0.0075) ** 2)))
    c = np.stack([g.uniform(-0.018, 0.018, 70), g.uniform(1.596, 1.617, 70)], 1)
    d = cKDTree(c).query(P[m][:, :2])[0]
    H[m] -= (0.45e-3 * np.exp(-((d / 0.0013) ** 2)) * b[m]).astype(np.float32)
    Image.fromarray((np.clip(H / 4e-3 + 0.5, 0, 1) * 65535).astype(np.uint16)).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_enojo.png"))      # 0 a 1 = 4 mm
    sys.exit()
for k, (yy, h) in enumerate(((1.7335, 0.10), (1.7405, 0.17), (1.7480, 0.19), (1.7560, 0.12))):          # frente
    linea([(-0.040, yy - 0.004), (-0.022, yy + 0.0012), (0.0, yy - 0.0012), (0.022, yy + 0.0012), (0.040, yy - 0.004)], h * 1e-3, 0.0008, 0.8, sem=k)
for L in (-1, 1):
    linea([(L * 0.0088, 1.7140), (L * 0.0098, 1.7215), (L * 0.0085, 1.7290)], 0.28e-3, 0.0011, sem=20 + L)                           # entrecejo
    for k, (a, h) in enumerate(((30, 0.13), (12, 0.20), (-7, 0.22), (-25, 0.17), (-42, 0.12))):                                      # patas de gallo
        a, z = np.radians(a + 4 * L), 0.017 - 0.002 * abs(k - 2)
        linea([(L * (0.0475 + 0.0 * k), 1.7015 + 0.0035 * np.sin(a)), (L * (0.0475 + z * 0.5 * np.cos(a)), 1.7015 + (0.0035 + z * 0.55) * np.sin(a)), (L * (0.0475 + z * np.cos(a)), 1.7010 + (0.0035 + z) * np.sin(a) - 0.0008)], h * 1e-3, 0.0006, 0.4, sem=30 + k + 7 * L)
    linea([(L * 0.0165, 1.6975), (L * 0.024, 1.6915), (L * 0.034, 1.6890), (L * 0.044, 1.6925)], 0.22e-3, 0.0010, 0.3, sem=50 + L)      # ojeras
    # prueba 4 (su primer plano de ojos: "y la forma de los parpados"): pliegue del parpado de arriba, 3 mm sobre las pestanas, que baja hacia las dos esquinas y sigue un poco
    # mas alla de la de afuera; sin el, el parpado era una loma lisa de muneco. Y una segunda linea fina debajo del parpado de abajo
    linea([(L * 0.0170, 1.7050), (L * 0.0225, 1.7084), (L * 0.0295, 1.7096), (L * 0.0370, 1.7088), (L * 0.0435, 1.7060), (L * 0.0490, 1.7026)], 0.40e-3, 0.0007, 0.0, 0.12, sem=80 + L)
    linea([(L * 0.0190, 1.6990), (L * 0.0260, 1.6962), (L * 0.0340, 1.6958), (L * 0.0420, 1.6985)], 0.14e-3, 0.0006, 0.3, sem=85 + L)
    linea([(L * 0.0185, 1.6915), (L * 0.027, 1.6850), (L * 0.037, 1.6835)], 0.14e-3, 0.0011, 0.3, sem=55 + L)
    linea([(L * 0.0175, 1.6690), (L * 0.0255, 1.6580), (L * 0.0305, 1.6450), (L * 0.0320, 1.6340)], 0.50e-3, 0.0024, 0.1, 0.5, sem=60 + L)   # de la nariz a la boca
    linea([(L * 0.0185, 1.6680), (L * 0.0262, 1.6575), (L * 0.0308, 1.6450)], 0.18e-3, 0.0007, 0.5, sem=65 + L)
for k, (yy, h) in enumerate(((1.5720, 0.10), (1.5530, 0.13), (1.5310, 0.11), (1.5130, 0.07))):          # cuello
    linea([(-0.050, yy + 0.010), (-0.026, yy + 0.002), (0.0, yy - 0.002), (0.026, yy + 0.002), (0.050, yy + 0.010)], h * 1e-3, 0.0013, 0.7, 0.0, sem=70 + k)          # sin borde levantado: al sol se veian como rayas blancas
Image.fromarray((np.clip(H / 2e-3 + 0.5, 0, 1) * 65535).astype(np.uint16)).save(os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrugas_base.png"))

# pecas y manchas de sol: de 0.4 a 2 mm, mas en pomulos, nariz, frente y cuello; flojas y de forma irregular
C = np.ones((T, T, 3), np.float32)
cara = np.flatnonzero(s & (N[:, 2] > 0.0))
w = np.ones(len(cara)) + 2.0 * (np.abs(V[cara, 1] - 1.685) < 0.015) + 1.0 * (V[cara, 1] > 1.73) + 1.2 * (V[cara, 1] < 1.57)
n = 620
q = V[g.choice(cara, n, p=w / w.sum())] + g.normal(0, 0.0012, (n, 3))
r = np.exp(g.normal(np.log(0.00042), 0.42, n)).clip(0.0002, 0.0016)
f = g.uniform(0.06, 0.26, n) * np.clip(0.0007 / r, 0.45, 1)
ii = np.flatnonzero(vale)
k = cKDTree(P.reshape(-1, 3)[ii])
ru = nd.gaussian_filter(g.normal(size=(T, T)).astype(np.float32), 3)
ru /= ru.std()
K = np.zeros(T * T, np.float32)
for c, a, b in zip(q, r, f):
    j = ii[k.query_ball_point(c, a * 2.6)]
    if len(j):
        d = np.linalg.norm(P.reshape(-1, 3)[j] - c, axis=1) / a * (1 + 0.16 * ru.ravel()[j])
        K[j] = np.maximum(K[j], b * np.exp(-(d**4) * 0.5))
C *= 1 - K.reshape(T, T)[..., None] * np.array([0.62, 1.0, 1.25], np.float32)          # marrones: sacan mas azul que rojo
Image.fromarray((C.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(D, "pecas.png"))
print("LISTO; surco mas hondo %.2f mm, pixeles con peca %.1f %%" % (H.min() * -1e3, (K > 0.03).mean() * 100))
