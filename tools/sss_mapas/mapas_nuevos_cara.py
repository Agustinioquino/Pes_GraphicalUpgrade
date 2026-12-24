# (24/12 q6o44g, Agustin: "hay que sumar mas mapas") Cuatro mapas PROPIOS de una cara, que hasta ahora eran unicos para todos los jugadores (hechos con otras caras o con
# ovalos pintados). Mismos canales que los comunes, asi que los shaders no cambian; la DLL (skinown.cpp) los pone en lugar de los comunes solo en esa cara:
#   <id>_sss.dds    (t22) R piel fina (translucidez), G curvatura, B sangre / rojez, A piel sin pelo encima      <- grosor horneado + rojo del color de esta cara
#   <id>_zonas.dds  (t25) R donde transpira, G labios, B cuello, A piel                                          <- huesos de la malla + labios de su textura
#   <id>_poros.dds  (t28) R densidad, G tamano, B zona T, A arruguitas del parpado       <id>_poros2.dds (t42) R frente, G sobre las cejas, B cuello, A 1 - labios
# Uso: python3 mapas_nuevos_cara.py mapas.npz mapa_propio.dds face_high.fmdl carpeta_salida <id> base.npz (posiciones por texel, de hornear_mapa_fino.py)
import sys, os, zlib, numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "fox"), os.path.join(H, "..", "ojos")]
import brillo_aspereza_cara as bz, hornear_grosor_curvatura as hg, hornear_mapa_fino as hf
n = 1024; G = lambda a, s: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s)
sm = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)).astype(np.float32)
z = np.load(sys.argv[1]); M = hf.leer(sys.argv[2]); Z = bz.zonas(sys.argv[3], n); out, fid = sys.argv[4:6]; os.makedirs(out, exist_ok=True)
ch = lambda a: cv2.resize(a.astype(np.float32), (n, n), interpolation=cv2.INTER_AREA)
B = ch(z['B'][..., :3].astype(np.float32) / 255); nuevo, viejo = ch(z['nuevo'].astype(np.float32)), ch(z['viejo'].astype(np.float32)); yy, xx = np.mgrid[:n, :n].astype(np.float32) / n
lab = cv2.cvtColor(B, cv2.COLOR_RGB2LAB); a, b, L = lab[..., 1], lab[..., 2], lab[..., 0]
malla = (M[..., 3] > .5).astype(np.float32); piel = malla * np.clip(1 - 1.1 * nuevo, 0, 1)
# zonas por POSICION en la cabeza (metros), medidas desde puntos de esta cara: punta de la nariz, cejas, boca y menton. Bordes suaves, sin ovalos en la UV
P = np.load(sys.argv[6])['pos']; X, Y, W = P[..., 0], P[..., 1], P[..., 2]; prof = P[:, n // 2]; hay = malla[:, n // 2] > 0; v = np.arange(n)
cz = lambda k, u: np.stack([X, Y, W], -1)[Z[k] > u].mean(0); yc, yb = cz('ceja', .5)[1], cz('labio', .7)[1]
i = max((q for q in v[hay] if yb < prof[q, 1] < yc), key=lambda q: prof[q, 2]); punta = prof[i]; j = max((q for q in v[hay] if yb - .045 < prof[q, 1] < yb - .018), key=lambda q: prof[q, 2]); ment0 = prof[j]
k0 = min(v[hay], key=lambda q: abs(prof[q, 1] - (yc - .012)) + 10 * (prof[q, 2] < punta[2] - .06)); raiz0 = prof[k0]; print('punta', punta.round(3), 'raiz', raiz0.round(3), 'ceja y %.3f boca y %.3f' % (yc, yb), 'menton', ment0.round(3))
bola = lambda c, r0, r1, ex=(1, 1, 1): 1 - sm(np.sqrt((((P - np.asarray(c)) / np.asarray(ex)) ** 2).sum(-1)), r0, r1)
def tramo(p, q, r0, r1):
    d = q - p; s = np.clip(((P - p) @ d) / (d @ d), 0, 1); return 1 - sm(np.linalg.norm(P - (p + s[..., None] * d), axis=-1), r0, r1)
# labios: en la textura son lo morado (menos amarillo que la piel) dentro de la zona de los huesos de la boca
labio = G(cv2.morphologyEx(((b < 9) & (Z['labio'] > .35) & (yy > .50) & (yy < .67)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8)), 1.6)
oreja = np.maximum.reduce([sm(-np.hypot((xx - cx) / .048, (yy - .467) / .112), -1.0, -.85) for cx in (.142, .858)])
mm = (M[..., 0] ** 2) * 30; mm = mm * (1 - oreja) + np.minimum(mm, 2 + .18 * mm) * oreja      # la misma correccion de cartilago que pes_skinthk_ps
medio = np.array([0, (yb + punta[1]) / 2 - .002, punta[2] - .010]); lado = lambda s: np.array([s * .036, punta[1] + .004, punta[2] - .040])
adel = malla * sm(W, punta[2] - .085, punta[2] - .055); fr = sm(Y, yc + .004, yc + .018) * adel * (1 - sm(np.abs(X), .046, .070)) * (1 - sm(Y, yc + .062, yc + .080)); na = np.maximum(tramo(raiz0, punta, .008, .024), bola(punta + [0, -.003, -.012], .015, .029))
me = np.maximum(bola(lado(1), .008, .038), bola(lado(-1), .008, .038)); bigote = bola(medio, .005, .019, (1.7, .9, 1.4)) * (1 - labio); ment = bola(ment0, .010, .024, (1.3, 1, 1)) * (1 - labio)
sien = np.maximum(bola((.058, yc + .020, punta[2] - .062), .008, .026), bola((-.058, yc + .020, punta[2] - .062), .008, .026)); cu = sm(yy, .70, .92)
fina = np.exp(-np.maximum(mm - 2, 0) / 5.0); parp = sm(Z['parpado'], .10, .40)
fina = np.maximum.reduce([fina, .85 * labio, .60 * parp, .26 * me, .44 * na, .24 * fr, .08 * piel])   # pisos = nivel medio del mapa comun (los shaders estan calibrados con el)
fina = np.maximum(fina, .20 * np.maximum(bola((.040, punta[1] + .002, punta[2] - .042), .006, .046), bola((-.040, punta[1] + .002, punta[2] - .042), .006, .046))); fina = G(fina, 1.5) * malla
limpia = np.clip(1 - 1.5 * viejo - nuevo - labio, 0, 1) * malla; rojo = G(a * limpia, 7) / np.maximum(G(limpia, 7), 1e-3); lejos = G(a * limpia, 60) / np.maximum(G(limpia, 60), 1e-3); w = sm(G(limpia, 30), .30, .95); rojo = G(rojo * w + lejos * (1 - w), 9)
p10, p99 = np.percentile(rojo[limpia > .8], [10, 99]); rojo = G(np.clip((rojo - p10) / (p99 - p10), 0, 1), 12); ancha = lambda s: bola((s * .040, punta[1] + .002, punta[2] - .042), .006, .046)   # el color solo aporta lo suave (el resto era ruido de la barba vieja); la forma la dan mejilla y nariz
sangre = .34 + .14 * rojo + .14 * fr + .20 * np.maximum(ancha(1), ancha(-1)) + .20 * bola(punta + [0, -.003, -.010], .008, .034); sangre = np.maximum(sangre, .80 * oreja * np.clip(fina * 1.6, .7, 1)); sangre = np.maximum(sangre * (1 - labio), labio) * malla
curva = np.clip(np.abs(M[..., 1] * 2 - 1) * 1.3, 0, 1); sss = np.stack([fina, curva, G(sangre, 2), piel], -1)
# transpiracion: frente, sienes, nariz, labio de arriba, menton, cuello; zonas por hueso y no ovalos
sudor = np.maximum.reduce([.25 + 0 * fr, fr, .75 * sien, .92 * na, .75 * bigote, .55 * ment, .5 * me, .25 + .35 * cu]); zonas = np.stack([sudor * piel, .75 * labio, cu, np.clip(1 - 1.1 * nuevo, 0, 1)], -1)
# poros: grandes en nariz y mejilla de adentro, medianos en frente y menton, finos en parpado y cuello; un poco de variacion lenta para que no sea parejo
r = np.random.default_rng(5).standard_normal((n, n)).astype(np.float32); var = G(r, 22); var = var / var.std(); cerca = me * (1 - sm(np.abs(X), .026, .044))
dens = np.clip(np.maximum.reduce([.50 + 0 * fr, .92 * fr, na, .95 * cerca, .70 * me, .80 * bigote, .85 * ment]) * (1 + .10 * var), 0, 1) * (1 - parp) * (1 - labio) + .05 * parp
tam = np.maximum.reduce([.95 * na, .55 * cerca, .22 * me, .45 * ment, .25 * bola(raiz0 + [0, .012, 0], .006, .016)]) * (1 - parp); T = np.maximum.reduce([.88 * fr, na, .45 * ment, .30 * sien])
gallo = G(cv2.dilate((parp > .5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 41))), 9); poros = np.stack([dens, tam, T, np.maximum(parp, .7 * gallo)], -1)
sobre = G(sm(Z['ceja'], .2, .6), 7) * (1 - parp); cuello = G(sm(Z['cuello'], .35, .75) * (yy > .50), 10) * (1 - ment); poros2 = np.stack([fr * (1 - .25 * sobre), sobre, cuello, 1 - labio], -1)
# fuera de la malla se repite el valor del borde: si queda en negro, de lejos (mips) aparece una linea en el final del cuello y en la costura de la nuca
from scipy.ndimage import distance_transform_edt
ce = cv2.erode(malla, np.ones((7, 7), np.uint8)) > .5; ig = distance_transform_edt(~ce, return_distances=False, return_indices=True)
sss, zonas, poros, poros2 = (np.where(ce[..., None], q, q[ig[0], ig[1]]) for q in (sss, zonas, poros, poros2))
for nom, im, res in (('sss', sss, 1024), ('zonas', zonas, 1024), ('poros', poros, 512), ('poros2', poros2, 512)):
    im = np.clip(im, 0, 1).astype(np.float32); im = im if res == n else cv2.resize(im, (res, res), interpolation=cv2.INTER_AREA); p = os.path.join(out, '%s_%s.dds' % (fid, nom)); hg.write_dds(p, im)
    print(nom, res, '%08X' % zlib.crc32(open(p, 'rb').read()), (im.reshape(-1, 4).mean(0) * 255).round(1)); v = (np.hstack([im[..., i] for i in range(4)]) * 255).astype(np.uint8); cv2.imwrite(os.path.join(out, 'ver_%s.png' % nom), cv2.resize(v, (2048, 512), interpolation=cv2.INTER_AREA))
