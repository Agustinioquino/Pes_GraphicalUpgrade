# PES21 FX (21/12 q6o44g) PIEL v35: POROS Y ARRUGAS EN EL RELIEVE, NO EN EL COLOR (vista previa). Agustin 21/12 16:53: "hay algo en la piel,
# en los pliegues, en las arrugas y los poros que no me termina de gustar". Causa: la textura de la cara trae cada poro de la nariz como un punto
# oscuro y rojizo y cada arruga como una raya naranja, y la vista previa ya les suma el relieve = se ven como granitos y rasguños.
#  1. color: los puntos oscuros chicos (< ~1 mm) y las rayas finas (< ~2 mm) se rellenan con la piel de alrededor; el tono fino queda a la mitad;
#  2. relieve: lo que se saco pasa a ser PROFUNDIDAD y se suma al normal (poro y surco hundidos);
#  3. brillo: dentro del poro / surco brilla menos (canal R de la SRM) y es un poco mas aspero (G).
# Uso: piel35.py face_bsm.png face_nrm.png face_srm.png salida_dir
import sys, os, numpy as np, cv2
b_, n_, s_, out = sys.argv[1:5]; os.makedirs(out, exist_ok=True)
E = lambda k, d: float(os.environ.get(k, d))
B = cv2.imread(b_, cv2.IMREAD_UNCHANGED); A = B[..., 3:] ; H = B.shape[0]; e = H / 2048.0
Lab = cv2.cvtColor(B[..., :3].astype(np.float32) / 255, cv2.COLOR_BGR2LAB); L = Lab[..., 0]
G = lambda x, s: cv2.GaussianBlur(x, (0, 0), s * e)
k = int(round(13 * e)) | 1
base = G(cv2.medianBlur((L * 2.55).clip(0, 255).astype(np.uint8), k).astype(np.float32) / 2.55, 1.5)
piel = np.clip((G(L, 14) - 34) / 8, 0, 1)                         # piel (el pelo / cejas / boca pintados son oscuros)
tono = np.clip((G(L, 14) - 30) / 8, 0, 1)                         # el tono (no el relieve) se limpia tambien en el entrecejo
var = G(np.abs(L - base), 8); tono *= 1 - np.clip((var - 7.0) / 4.0, 0, 1); piel *= 1 - np.clip((var - 4.0) / 3.0, 0, 1)      # bordes de ojo, pelo suelto pintado: no tocar
sur = np.clip(base - L - 0.4, 0, None) * piel                     # poro / surco: mas oscuro que su alrededor
L2 = L + E('PORO_COLOR', '0.85') * sur
ab = Lab[..., 1:]; abf = np.stack([cv2.medianBlur(((ab[..., i] + 128)).astype(np.uint8), k).astype(np.float32) - 128 for i in (0, 1)], -1); abf = np.stack([G(abf[..., i], 3) for i in (0, 1)], -1)
abb = np.stack([G(ab[..., i], 30) for i in (0, 1)], -1)
# tono fino a la mitad; manchas medianas (6-30 px) al 65 %
ab2 = abf + (ab - abf) * E('TONO_FINO', '0.20'); ab2 = abb + (ab2 - abb) * (1 - (1 - E('TONO_MEDIO', '0.42')) * tono[..., None])
ab2 = ab + (ab2 - ab) * tono[..., None]
# (21/12 noche) surco del entrecejo: marcado de mas (raya oscura y rojiza en el color + el mismo surco en el normal): el color se acerca a la piel de alrededor
yy, xx = np.mgrid[0:H, 0:H].astype(np.float32) / H; ent = np.clip(1.6 - 1.6 * np.sqrt(((xx - .5) / .055) ** 2 + ((yy - .300) / .055) ** 2), 0, 1) * E('ENTRECEJO', '0.9')
Lw = G(L2, 22); L2 = L2 + ent * np.clip(Lw - L2, 0, None); ab2 = ab2 + ent[..., None] * (np.stack([G(ab2[..., i], 26) for i in (0, 1)], -1) - ab2)
# (21/12 noche) TONO POR ZONA: la piel no es de un solo color. Punta de la nariz y mejillas con mas sangre (rojo), frente mas amarilla (hueso cerca),
# labios mas rojos y humedos. (u, v, radio u, radio v, dL, da, db) en Lab; valores estimados a ojo, TONO_ZONA los escala. No toca pelo ni bordes (piel).
kz = E('TONO_ZONA', '1'); elip = lambda u, v, ru, rv: np.exp(-(((xx - u) / ru) ** 2 + ((yy - v) / rv) ** 2))
for u, v, ru, rv, dL, da, db in ((.50, .485, .045, .035, 0, 4.0, 1.0), (.37, .47, .075, .06, 0, 3.0, .8), (.63, .47, .075, .06, 0, 3.0, .8), (.50, .235, .17, .06, .5, -1.0, 1.0), (.50, .72, .22, .09, -.8, -1.5, -.5)):
    w = elip(u, v, ru, rv) * piel * kz; L2 = L2 + w * dL; ab2 = ab2 + w[..., None] * np.float32([da, db])
labio = np.clip(1.5 * (1 - np.sqrt(((xx - .503) / .080) ** 2 + ((yy - .620) / .031) ** 2)), 0, 1) * kz; km = E('LABIO_MEZCLA', '0.5'); ab2 = ab2 + km * labio[..., None] * np.float32([5, 1.5]); L2 = L2 + km * 1.5 * labio      # LABIO_MEZCLA (21/12 23:56 local, Agustin): color y sombra de los labios a medio camino entre la textura original (0) y la retocada (1); el brillo humedo no cambia
# labio que se ve con la boca cerrada: el de abajo (v 0.640-0.656) venia lila palido (pintado asi en la textura) y el de arriba apagado. Mas rojo, mas oscuro y con lineas verticales finas
bajo = np.clip(1.8 * (1 - np.sqrt(((xx - .5015) / .062) ** 2 + ((yy - .6465 + 1.2 * (xx - .5015) ** 2) / .0135) ** 2)), 0, 1) * kz; alto = np.clip(1.6 * (1 - np.sqrt(((xx - .5015) / .072) ** 2 + ((yy - .597) / .011) ** 2)), 0, 1) * kz
_rg = np.random.default_rng(8); _r = cv2.GaussianBlur(cv2.resize(_rg.standard_normal((int(H // 64), H)).astype(np.float32), (H, H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.3 * e); _r = _r / _r.std(); raya = np.clip(bajo + alto, 0, 1) * _r
L2 = L2 + km * (-6.5 * bajo - 2.0 * alto + 0.8 * raya); ab2 = ab2 + km * (bajo[..., None] * np.float32([7.0, 5.0]) + alto[..., None] * np.float32([5.0, 2.0])); labio = np.maximum(labio, np.maximum(bajo, 0.8 * alto))
# manchitas anaranjadas de la mejilla y bajo el ojo: tono y claridad se alisan ahi (los poros van en el relieve)
bo = np.clip(np.maximum(elip(.365, .425, .075, .055), elip(.635, .425, .075, .055)) * 1.5, 0, 1) * piel * 0.75; q9 = lambda x: cv2.medianBlur(((x + 128)).clip(0, 255).astype(np.uint8), int(round(27 * e)) | 1).astype(np.float32) - 128
L2 = L2 + bo * (G(q9(L2), 4) - L2); ab2 = ab2 + bo[..., None] * (np.stack([G(q9(ab2[..., i]), 6) for i in (0, 1)], -1) - ab2)
o = cv2.cvtColor(np.dstack([L2, ab2]).astype(np.float32), cv2.COLOR_LAB2BGR); o = np.dstack([(o * 255).round().clip(0, 255).astype(np.uint8), A]) if A.shape[-1] else (o * 255).round().clip(0, 255).astype(np.uint8)
cv2.imwrite(out + '/face_bsm_v35.png', o)
N = cv2.imread(n_, cv2.IMREAD_UNCHANGED); Hn = N.shape[0]; en = Hn / 2048.0
d = cv2.resize(np.clip(sur / 9.0, 0, 1), (Hn, Hn), interpolation=cv2.INTER_CUBIC).clip(0, 1); d = cv2.GaussianBlur(d, (0, 0), 0.7 * en)
gx = cv2.Sobel(d, cv2.CV_32F, 1, 0, ksize=3) / 8 / 1.0 * en; gy = cv2.Sobel(d, cv2.CV_32F, 0, 1, ksize=3) / 8 * en
K = E('PORO_RELIEVE', '1.5')                                     # altura = -d: normal x = -dh/du = +gx, y guardada = +dh/dv = -gy
n = N[..., :3][..., ::-1].astype(np.float32) / 127.5 - 1; ew = 1 - 0.65 * cv2.resize(ent, (Hn, Hn), interpolation=cv2.INTER_LINEAR); gr_ = cv2.resize(cv2.Sobel(raya.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3) / 8 * e, (Hn, Hn)); nx = n[..., 0] * ew + K * gx + 0.30 * gr_; ny = n[..., 1] * ew - K * gy
# (21/12, informe) el normal del juego trae ESCULPIDOS los pelos de las cejas y del nacimiento del pelo: con sol bajo se veian como gotas brillantes sobre
# la ceja (ahora las cejas son hebras de verdad). Ahi queda solo la forma suave + CEJA_RELIEVE del detalle.
yn, xn = np.mgrid[0:Hn, 0:Hn].astype(np.float32) / Hn; xa = np.abs(xn - .5); arco = .305 - .55 * np.clip(xa - .10, -.06, .05) ** 1 * .35
mc = np.clip(1.7 * (1 - np.sqrt(((xa - .105) / .105) ** 2 + ((yn - arco) / .052) ** 2)), 0, 1); mc = np.maximum(mc, np.clip((.200 - yn) / .02, 0, 1) * np.clip((.36 - xa) / .03, 0, 1)); mc = mc * (1 - E('CEJA_RELIEVE', '0.18'))
nx = nx + mc * (cv2.GaussianBlur(nx, (0, 0), 11 * en) - nx); ny = ny + mc * (cv2.GaussianBlur(ny, (0, 0), 11 * en) - ny)
m = np.maximum(np.sqrt(nx * nx + ny * ny), 1e-6); f = np.minimum(1, 0.75 / m); nx *= f; ny *= f; nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
R = np.dstack([nx, ny, nz]); R = ((R + 1) * 127.5).round().clip(0, 255).astype(np.uint8)[..., ::-1]
cv2.imwrite(out + '/face_nrm_v35.png', np.dstack([R, N[..., 3:]]) if N.shape[-1] == 4 else R)
S = cv2.imread(s_, cv2.IMREAD_UNCHANGED); d2 = cv2.resize(d, (S.shape[1], S.shape[0]), interpolation=cv2.INTER_AREA)
S = S.astype(np.float32); S[..., 2] *= 1 - 0.55 * d2; S[..., 1] = S[..., 1] + (255 - S[..., 1]) * 0.25 * d2; lb = cv2.resize(labio, (S.shape[1], S.shape[0])); S[..., 1] *= 1 - 0.50 * lb; S[..., 2] += (150 - S[..., 2]) * 0.7 * lb; cv2.imwrite(out + '/face_srm_v35.png', S.round().clip(0, 255).astype(np.uint8))
print('poros/surcos: %.1f %% de la piel, prof media %.2f, max %.1f L' % (100 * (sur > 1).mean() / max((piel > .5).mean(), 1e-6), sur[sur > 1].mean(), sur.max()), 'normal', N.shape, 'srm', S.shape)
