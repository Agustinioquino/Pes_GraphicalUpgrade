# RENDER META DE MESSI (24/12 tc7k1c), pedido de Agustin 19:36: "la textura del iris no me convence"; 19:38: "quiero que te inspires al igual que la cara de messi en efootball no trates de
# copiarlos trata de mejorarlos". El iris de antes era un disco plano con rayas borrosas y la pupila de 4 mm, que es de noche. Este se arma por cuenta (no es una foto) con las partes del iris de verdad:
#   zona de adentro con pliegues finos, cresta en zigzag (collarete) a media distancia, surcos anchos que salen de la cresta, fibras onduladas, pliegues en arco, manchitas y borde que se apaga.
# Uso: python iris.py [lado]   escribe iris_color.png (sRGB) y iris_alto.png (16 bits, 0.5 = plano, +-0.25 mm) al lado de este archivo. La imagen abarca 1.04 veces el radio del iris.
import os
import sys

import numpy as np

NT, NR = 4096, 768                                       # vueltas x radio
PUPILA = 0.245                                           # 2.9 mm de pupila en un iris de 11.8: con sol fuerte se cierra a 2 a 3 mm (Watson y Yellott 2012)
rng = np.random.default_rng(10)


def s_(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ruido(st, sr, n=None):
    """ruido suave de NT x NR que cierra la vuelta: st y sr = tamaño en puntos a lo ancho y a lo largo"""
    a = rng.standard_normal((NT, NR * 2))
    ft, fr = np.fft.fftfreq(NT), np.fft.rfftfreq(NR * 2)
    G = np.exp(-2 * np.pi**2 * ((ft[:, None] * st) ** 2 + (fr[None] * sr) ** 2))
    a = np.fft.irfft2(np.fft.rfft2(a) * G, a.shape)[:, :NR]
    return (a / a.std()).astype(np.float32)


def vuelta(st):
    """ruido de una sola vuelta (depende solo del angulo)"""
    a = np.fft.irfft(np.fft.rfft(rng.standard_normal(NT)) * np.exp(-2 * np.pi**2 * (np.fft.rfftfreq(NT) * st) ** 2), NT)
    return a / a.std()


def tomar(a, i, j):
    """a[i, j] con decimales, dando la vuelta en i"""
    i0, j0 = np.floor(i).astype(int), np.clip(np.floor(j).astype(int), 0, a.shape[1] - 2)
    u, v = (i - i0).astype(np.float32), np.clip(j - j0, 0, 1).astype(np.float32)
    p, q = i0 % NT, (i0 + 1) % NT
    return (a[p, j0] * (1 - u) + a[q, j0] * u) * (1 - v) + (a[p, j0 + 1] * (1 - u) + a[q, j0 + 1] * u) * v


def picos(n, desparejo):
    """n angulos repartidos sin ser parejos, en puntos"""
    a = (np.arange(n) + desparejo * rng.uniform(-0.5, 0.5, n)) * NT / n
    return np.sort(a % NT)


def dist(t, c):
    return (t - c + NT / 2) % NT - NT / 2


def hacer():
    T, R = np.meshgrid(np.arange(NT, dtype=np.float32), (np.arange(NR, dtype=np.float32) + 0.5) / NR * 1.04, indexing="ij")
    px = R * 2 * np.pi / NT                                                                  # ancho de un punto, en radios de iris
    # cresta en zigzag: dientes desparejos, con la punta hacia la pupila donde nace cada surco
    cen = picos(23, 0.75)
    t = np.arange(NT)
    cerca = np.min([np.abs(dist(t, c)) for c in cen], 0) / (NT / 23)
    cresta = 0.462 + 0.066 * np.minimum(cerca * 2, 1) ** 0.6 * (0.75 + 0.35 * np.tanh(vuelta(120))) + 0.013 * vuelta(260) + 0.0065 * vuelta(26)
    cresta = np.convolve(np.r_[cresta[-12:], cresta, cresta[:12]], np.hanning(25) / np.hanning(25).sum(), "valid")
    C = cresta[:, None]
    # todo se dobla un poco: las fibras no son rayos rectos
    dob = ruido(150, 110) * 9 + ruido(34, 30) * 3.0
    ond = ruido(8, 11) * 2.9                                                                   # ondita fina de cada fibra
    i = T + dob + ond
    j = R / 1.04 * NR
    f1, f2, f3 = ruido(4.4, 48), ruido(2.1, 26), ruido(13, 90)
    fib = 0.46 * tomar(f1, i, j) + 0.50 * tomar(f2, i, j) + 0.30 * tomar(f3, i, j)
    fib = np.tanh(fib * 0.9)
    nudo = np.tanh(ruido(5, 7) * 0.8)                                                        # textura de terciopelo del iris marron
    # surcos de afuera
    H = np.zeros_like(R)
    surco = np.zeros_like(R)
    W = T + dob * 1.5
    for c in cen:
        an, lar, fu = rng.uniform(0.012, 0.030), rng.uniform(0.74, 1.02), rng.uniform(0.35, 1.0)
        d = dist(W, c) * px
        k = np.exp(-((d / (an * (0.55 + 1.1 * (R - C).clip(0, 1) / 0.4))) ** 2)) * s_((R - C + 0.02) / 0.05) * (1 - s_((R - lar + 0.13) / 0.16)) * fu
        surco = np.maximum(surco, k)
    # zona de adentro: pliegues de contraccion, uno cada 4 o 5 grados
    pl = np.zeros(NT, np.float32)
    pc = picos(104, 1.6)
    for c in pc:
        pl = np.maximum(pl, rng.uniform(0.25, 1.0) * np.exp(-((dist(t, c) / (NT / 104 * rng.uniform(0.18, 0.42))) ** 2)))
    pli = tomar(np.repeat(pl[:, None], NR, 1), T + dob * 1.5 + ond, j) * (0.72 + 0.28 * np.tanh(ruido(60, 40)))
    den = s_((C - R) / 0.030)                                                                  # 1 = zona de adentro
    lab = np.exp(-(((R - C - 0.004) / 0.013) ** 2)) + 0.45 * np.exp(-(((R - C - 0.030) / 0.030) ** 2))
    gru = 0.65 + 0.35 * np.tanh(vuelta(60))[:, None]
    # huecos (criptas): pocos y chicos, pegados a la cresta
    cri = np.zeros_like(R)
    for _ in range(9):
        c, r0, a, l = rng.uniform(0, NT), rng.uniform(0.025, 0.10), rng.uniform(0.010, 0.022), rng.uniform(0.018, 0.045)
        q = np.hypot(dist(W, c) * px / a, (R - C - r0) / l) + 0.25 * nudo
        cri = np.maximum(cri, 1 - s_((q - 0.55) / 0.6))
    # arcos de cuando la pupila se abre y se cierra
    arc = np.zeros_like(R)
    for r0 in (0.665, 0.755, 0.845):
        c = r0 + 0.012 * vuelta(300)[:, None] + 0.004 * vuelta(50)[:, None]
        arc = np.maximum(arc, np.exp(-(((R - c) / 0.016) ** 2)) * s_(0.30 + 0.6 * vuelta(150))[:, None] * (0.75 + 0.25 * fib))
    man = np.zeros_like(R)                                                                     # manchitas de melanina
    for _ in range(7):
        c, r0, a = rng.uniform(0, NT), rng.uniform(0.60, 0.88), rng.uniform(0.012, 0.034)
        q = np.hypot(dist(W, c) * px, (R - r0) * 0.8) / a + 0.55 * nudo + 0.25 * fib
        man = np.maximum(man, 1 - s_((q - 0.4) / 0.9))
    fuera = 1 - den
    # relieve en milimetros
    H = fuera * (0.030 * fib + 0.012 * nudo - 0.105 * surco - 0.030 * arc - 0.110 * cri) + den * (-0.085 + 0.050 * pli + 0.020 * fib)
    H += 0.080 * lab * gru + 0.030 * np.sin(np.clip((R - C) / 0.42, 0, 1) * np.pi) * fuera
    borde = np.exp(-(((R - PUPILA - 0.012) / 0.012) ** 2))                                     # rebordecito oscuro de la pupila
    H += 0.030 * borde
    # color (lineal): marron de Messi, mas claro y ambar en el medio, oscuro en la cresta por adentro y gris violaceo en el borde
    luz = 0.5 + 0.30 * fib * fuera + 0.12 * nudo + 0.13 * np.tanh(ruido(190, 130)) - 0.46 * surco - 0.15 * arc - 0.40 * cri - 0.24 * man
    luz += den * (-0.24 + 0.30 * pli + 0.14 * fib) + 0.30 * lab * gru - 0.22 * den * s_(1 - np.abs(R - C + 0.022) / 0.022)
    luz = np.clip(luz, 0, 1)[..., None]
    osc, med, cla = np.array([0.020, 0.0085, 0.0042]), np.array([0.132, 0.050, 0.0150]), np.array([0.330, 0.155, 0.0480])
    col = np.where(luz < 0.5, osc + (med - osc) * (luz * 2) ** 1.25, med + (cla - med) * (luz * 2 - 1).clip(0, 1))
    am = (np.exp(-(((R - 0.70) / 0.16) ** 2)) * (0.6 + 0.4 * np.tanh(ruido(260, 150))))[..., None]
    col = col * (1 + am * np.array([0.22, 0.32, 0.30]))
    ap = s_((R - 0.86 + 0.012 * ruido(60, 40)) / 0.13)[..., None]                              # el borde se apaga, no termina en una linea
    col = col * (1 - ap) + ap * (0.30 * col + np.array([0.016, 0.012, 0.012]))
    col *= (1 - 0.65 * borde)[..., None]
    neg = (1 - s_((R - PUPILA - 0.0016 * vuelta(14)[:, None] + 0.004) / 0.012))[..., None]
    col = col * (1 - neg) + 0.0004 * neg
    H = np.where(R < PUPILA - 0.01, 0, H)
    H *= 1 - s_((R - 0.90) / 0.10)
    return col.astype(np.float32), H.astype(np.float32)


def a_cuadro(a, n):
    y, x = np.mgrid[:n, :n].astype(np.float32)
    x, y = (x + 0.5) / n * 2 - 1, 1 - (y + 0.5) / n * 2
    return tomar(a, (np.arctan2(y, x) / (2 * np.pi) % 1) * NT, np.minimum(np.hypot(x, y), 1.0) * NR - 0.5)


if __name__ == "__main__":
    from PIL import Image

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1024
    col, H = hacer()
    d = os.path.dirname(os.path.abspath(__file__))
    c = np.stack([a_cuadro(col[..., k], n * 2).reshape(n, 2, n, 2).mean((1, 3)) for k in range(3)], -1).clip(0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    Image.fromarray((c * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, "iris_color.png"))
    h = a_cuadro(H, n * 2).reshape(n, 2, n, 2).mean((1, 3))
    Image.fromarray(((h / 0.5 + 0.5).clip(0, 1) * 65535).astype(np.uint16)).save(os.path.join(d, "iris_alto.png"))
    print("iris: color y relieve de %d, alto de %.3f a %.3f mm" % (n, h.min(), h.max()))
