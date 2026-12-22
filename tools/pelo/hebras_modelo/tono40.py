# (22/12, contra fotos reales de Messi al sol) TONO v40: la textura de la cara es rosa lila (Lab a 15 b 9); la piel al sol mide a 13-15 b 18-20.
# Uso: tono40.py entrada.png salida.png      Lleva el tono hacia el de la foto y le devuelve la variacion que tiene una piel de verdad:
#   1. TONO_B / TONO_A: mas amarillo (melanina y caroteno), un poco menos rosa
#   2. MOTAS: manchas suaves de 5 y 15 mm (sangre: a; melanina: L y b), que no siguen ninguna reja
#   3. PECAS: lunares y manchitas de sol de 0.6-2 mm, sobre todo en pomulos, nariz y frente
# No toca pelo pintado, ojos ni boca (mascara por claridad y croma).
import sys, os, numpy as np, cv2
E = lambda k, d: float(os.environ.get(k, d)); B = cv2.imread(sys.argv[1], cv2.IMREAD_UNCHANGED); H = B.shape[0]; e = H / 2048; G = lambda x, s: cv2.GaussianBlur(x, (0, 0), s * e)
Lab = cv2.cvtColor(B[..., :3].astype(np.float32) / 255, cv2.COLOR_BGR2LAB); L, a, b = [Lab[..., i].copy() for i in range(3)]; yy, xx = np.mgrid[0:H, 0:H].astype(np.float32) / H
boca = np.clip(2.2 * (1 - np.sqrt(((xx - .503) / .088) ** 2 + ((yy - .622) / .040) ** 2)), 0, 1); piel = np.clip((G(L, 5) - 36) / 9, 0, 1) * (1 - boca)
r = np.random.default_rng(40)
def ruido(s): n = max(int(H / (s * e) * 1.0), 8); q = cv2.resize(r.standard_normal((n, n)).astype(np.float32), (H, H), interpolation=cv2.INTER_CUBIC); q = G(q, s * 0.35); return q / q.std()
mel = 0.7 * ruido(46) + 0.5 * ruido(17); san = 0.6 * ruido(60) + 0.6 * ruido(22); m = E('MOTAS', '1.6'); centro = 0.55 + 0.45 * np.exp(-(((xx - .5) / .28) ** 2 + ((yy - .42) / .20) ** 2))
L += piel * centro * m * (-1.1 * mel - 0.5 * san); a += piel * centro * m * 1.5 * san; b += piel * centro * m * 0.5 * mel
a += piel * E('TONO_A', '0.5'); b += piel * E('TONO_B', '6.0'); L += piel * E('TONO_L', '0')
nac = np.clip(1.5 * np.exp(-(((xx - .515) / .10) ** 2 + ((yy - .150) / .035) ** 2)), 0, 1) * np.clip((L - 18) / 10, 0, 1) * (1 - piel); a += nac * (15 - a); b += nac * (15 - b)      # nacimiento del pelo: el cuero que se ve entre los pelos venia gris
kp = E('PARPC', '1'); wp = np.clip(1.35 * (np.exp(-(((xx - .385) / .085) ** 2 + ((yy - .375) / .050) ** 2)) + np.exp(-(((xx - .615) / .085) ** 2 + ((yy - .375) / .050) ** 2))), 0, 1) * np.clip((G(L, 5) - 30) / 9, 0, 1) * kp      # parpados y ojera: la textura los trae lila y apagados; en la foto son piel, apenas mas rojiza
b += wp * 0.85 * np.clip(16.5 - b, 0, None); a += wp * 0.6 * (17.5 - a); L += wp * 0.45 * np.clip(G(L, 40) + 3 - L, 0, 7)
w = np.exp(-(((xx - .5) / .20) ** 2 + ((yy - .40) / .13) ** 2)); P = np.zeros((H, H), np.float32); n = int(260 * E('PECAS', '1')); k = 0; TP = 2.2      # TP: tope de tamano (Agustin 22/12 03:07 local marco la nariz: habia salido un lunar grande inventado, en las fotos no esta)
while k < n:
    u, v = r.uniform(.25, .75), r.uniform(.225, .60)
    if r.random() > w[int(v * H), int(u * H)] or boca[int(v * H), int(u * H)] > 0: continue
    k += 1; cv2.ellipse(P, (int(u * H * 16), int(v * H * 16)), (int(min(r.gamma(2.2, .9), TP) * e * 16 + 10), int(min(r.gamma(2.2, .8), TP) * e * 16 + 10)), r.uniform(0, 180), 0, 360, min(float(r.beta(1.6, 4.5)), 0.34), -1, cv2.LINE_AA, 4)
P = G(P, 1.3) * piel; L -= 13 * P; b += 5 * P; a += 2.5 * P
o = (cv2.cvtColor(np.dstack([L, a, b]).astype(np.float32), cv2.COLOR_LAB2BGR) * 255).round().clip(0, 255).astype(np.uint8); cv2.imwrite(sys.argv[2], np.dstack([o, B[..., 3:]]) if B.shape[-1] == 4 else o)
z = piel > .9; print('piel: antes', Lab[z].mean(0).round(1), 'ahora', [round(float(q[z].mean()), 1) for q in (L, a, b)])
