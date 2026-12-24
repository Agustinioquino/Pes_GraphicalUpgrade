# (24/12 q6o44g, Agustin 07:16: "deberias tratar de mejorar tambien las hebras, sus texturas, la cantidad") HEBRAS NUEVAS donde el corte de Messi tiene pelo corto y el
# modelo casi no lo tenia: sienes, sobre la oreja, patillas y borde de la nuca. Ahi el pelo estaba PINTADO en la textura de la cara (tapaba el hueco); al sacar la pintura se nota.
# Cada hebra nueva copia la forma, el color y el grosor de una hebra corta vecina de verdad (clase nuca / patilla), girada a su raiz, con el largo que toca: corto en el borde de
# abajo y de adelante, mas largo donde se une con el pelo de arriba. Las hebras que ya estaban no se tocan (el archivo de movimiento .mov sigue valiendo).
#   sumar_hebras_lados.py hebras41b.npz base.npz(posiciones por texel, hornear_mapa_fino.py) mapas.npz(casco viejo) salida.npz vivo.npz(texturas de antes)
import sys, numpy as np, cv2
from scipy.spatial import cKDTree
z = dict(np.load(sys.argv[1])); b = np.load(sys.argv[2]); P, msk = b['pos'].astype(np.float64), b['msk']; m = np.load(sys.argv[3]); n = P.shape[0]; g = np.random.default_rng(42)
G = lambda a, s: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s); sm = lambda x, a, c: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (c - a), 0, 1)); nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
du, dv = np.gradient(P, axis=1), np.gradient(P, axis=0); nr = np.cross(du, dv); A = np.clip(np.linalg.norm(nr, axis=-1), 1e-10, 1e-6); nr = nz(nr); nr *= np.sign((nr * (P - [0, 1.71, .04])).sum(-1, keepdims=True)); nr = nz(np.stack([G(nr[..., i], 5) for i in range(3)], -1))
# el corte viejo pintado en la textura de antes (oscuro contra la piel), que es donde Messi tiene pelo corto de verdad
lum = G(cv2.resize(np.load(sys.argv[5])['B'][..., :3], (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) @ np.array([.2126, .7152, .0722], np.float32), 1.5); yy, xx = np.mgrid[:n, :n] / n
casco = ((lum < 84) & (yy < .72) & ((abs(xx - .5) > .19) | (yy < .20)) & msk).astype(np.uint8); casco[:, :][~msk & (yy < .2)] = 1; el = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)); casco = cv2.morphologyEx(cv2.morphologyEx(casco, cv2.MORPH_CLOSE, el(17)), cv2.MORPH_OPEN, el(9))
q_, lb_, st_, _ = cv2.connectedComponentsWithStats(casco); casco = np.isin(lb_, [k for k in range(1, q_) if st_[k, 4] > 4000]).astype(np.float32); X, Y, W = P[..., 0], P[..., 1], P[..., 2]
# raices que ya hay (sin pelusa): por cm2
R = np.concatenate([z['p_X'][:, 0], z['r_X'][(z['r_k'] == 1) | (z['r_k'] == 9) | (z['r_k'] == 0), 0]]); iy, ix = np.nonzero(msk); d, i = cKDTree(P[msk]).query(R, workers=-1); q = np.zeros((n, n), np.float32); np.add.at(q, (iy[i[d < .006]], ix[i[d < .006]]), 1); hay = G(q, 5) / np.maximum(G(np.where(msk, A, 0), 5), 1e-12) / 1e4
# donde va: el borde viejo del corte, a los costados y atras; hacia adelante y abajo se va perdiendo (degrade)
dentro = cv2.distanceTransform((casco > .5).astype(np.uint8), cv2.DIST_L2, 5) * np.sqrt(G(A, 6)) * 1e3; afuera = cv2.distanceTransform((casco <= .5).astype(np.uint8), cv2.DIST_L2, 5) * np.sqrt(G(A, 6)) * 1e3; borde = np.where(casco > .5, dentro, -afuera)   # mm
borde = G(borde, 4) + 1.6 * G(g.standard_normal((n, n)), 9) / .032 * .35; lado = sm(abs(X), .040, .052) * msk * (Y < 1.785) * (1 - sm(W, .122, .132))
meta = 250 * sm(borde, -2.5, 6.0) * lado
# patilla: baja por delante de la oreja hasta la barba, cada vez mas corta
pat = np.exp(-((W - .0945) / .0085) ** 2) * sm(Y, 1.668, 1.690) * (1 - sm(Y, 1.722, 1.738)) * (abs(X) > .055) * msk; meta = np.maximum(meta, 190 * pat)
oreja = np.zeros((n, n), np.float32); 
for cx in (.142, .858): oreja = np.maximum(oreja, (np.hypot((xx - cx) / .046, (yy - .467) / .106) < 1).astype(np.float32))
meta *= 1 - G(oreja, 2); falta = np.clip(meta - hay, 0, None) * np.where(msk, A, 0) * 1e4; N = int(falta.sum()); print('hebras nuevas %d; por cm2 antes / meta en las zonas: %.0f / %.0f' % (N, hay[meta > 60].mean(), meta[meta > 60].mean()))
j = g.choice(n * n, N, p=(falta / falta.sum()).ravel()); jy, jx = np.unravel_index(j, (n, n)); of = g.uniform(-.5, .5, (N, 2)); raiz = P[jy, jx] + du[jy, jx] * of[:, :1] + dv[jy, jx] * of[:, 1:]; nor = nr[jy, jx]
# madres: hebras cortas de la clase nuca / patilla, vivas, cercanas y del mismo lado
k1 = np.flatnonzero((z['r_k'] == 1) & (z['r_HW'].max(1) > 8e-6)); T = cKDTree(z['r_X'][k1, 0]); dd, v = T.query(raiz, k=40, workers=-1); e = k1[v[np.arange(N), g.integers(0, 40, N)]]; print('distancia a la madre mm', np.percentile(dd[:, -1] * 1e3, [50, 95]).round(1))
nm = z['r_nn'][e].astype(int); Xm = z['r_X'][e].astype(np.float64); d_, im = cKDTree(P[msk]).query(Xm[:, 0], workers=-1); nmad = nr[msk][im]
# giro minimo que lleva la normal de la madre a la de la raiz nueva
c = np.cross(nmad, nor); w = (nmad * nor).sum(1); K = np.zeros((N, 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -c[:, 2], c[:, 1], c[:, 2], -c[:, 0], -c[:, 1], c[:, 0]; Ro = np.eye(3) + K + (K @ K) / (1 + w)[:, None, None]
rel = np.einsum('nij,nkj->nki', Ro, Xm - Xm[:, :1]); la = np.array([np.linalg.norm(np.diff(rel[a, :nm[a]], axis=0), axis=1).sum() for a in range(N)])
# direccion: hacia abajo y atras en los costados, pegada a la piel; la madre pone la curva propia
ar = np.array([0, -1.0, -.45]); ar = nz(ar - nor * (nor @ ar)[:, None]); pu = rel[np.arange(N), nm - 1]; pt = nz(pu - nor * (pu * nor).sum(1, keepdims=True)); an = np.arctan2((np.cross(pt, ar) * nor).sum(1), (pt * ar).sum(1)) * .75 + g.normal(0, .16, N)
ca, sa = np.cos(an)[:, None, None], np.sin(an)[:, None, None]; u = nor[:, None]; rel = rel * ca + np.cross(np.broadcast_to(u, rel.shape), rel) * sa + u * (rel * u).sum(-1, keepdims=True) * (1 - ca)
al = (rel * u).sum(-1, keepdims=True); rel = rel - u * al * .45                                       # mas acostadas: pelo corto peinado con la mano
bo = borde[jy, jx]; largo = (3.0 + 6.5 * sm(bo, 0, 12)) * (1 - .45 * np.clip(pat[jy, jx], 0, 1)) * np.exp(g.normal(0, .16, N)); rel *= (largo * 1e-3 / np.maximum(la, 1e-5))[:, None, None]; Xn = raiz[:, None] - nor[:, None] * 4e-4 + rel
# nada entra en la piel: cada nodo queda al menos 0.15 mm afuera de su punto mas cercano (menos la raiz)
f = Xn.reshape(-1, 3); T2 = cKDTree(P[msk]); _, i2 = T2.query(f, workers=-1); hs = ((f - P[msk][i2]) * nr[msk][i2]).sum(1).reshape(N, -1); mi = np.linspace(0, 1, Xn.shape[1])[None] * 0 + np.minimum(np.arange(Xn.shape[1]), 2) * 1.5e-4; ex = np.where(np.arange(Xn.shape[1]) > 0, np.maximum(mi - hs, 0), 0); Xn += nr[msk][i2].reshape(N, -1, 3) * ex[..., None]
HW = z['r_HW'][e] * np.exp(g.normal(0, .10, N))[:, None] * (.80 + .20 * sm(bo, 0, 8))[:, None]
new = dict(r_X=Xn, r_HW=HW, r_nn=z['r_nn'][e], r_SA=z['r_SA'][e] * np.exp(g.normal(0, .12, N))[:, None], r_incl=z['r_incl'][e], r_br=z['r_br'][e], r_jit=g.random(N), r_N=nor, r_k=np.ones(N, z['r_k'].dtype), r_puente=np.zeros(N, bool), r_h=z['r_h'][e])
for k, a in new.items(): z[k] = np.concatenate([z[k], a.astype(z[k].dtype)])
np.savez(sys.argv[4], **z); print('largo mm', np.percentile(largo, [5, 50, 95]).round(1), 'relleno %d -> %d' % (len(z['r_X']) - N, len(z['r_X'])))
