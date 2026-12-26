# (24/12 q6o44g, Agustin: "la mejilla y nariz ... se podrian mejorar o rehacer?") Rehace el detalle FINO de la piel en mejilla y nariz (y donde antes se copiaba de la
# mejilla: barba, sienes). Lo que habia: relieve en bloques de compresion con puntos sueltos y rayas de barba, brillo que era ruido punto por punto (chispea) y color liso.
# Lo nuevo sale de UNA sola altura, y por eso los tres mapas coinciden: cada poro es hueco en el relieve, mate en el brillo y apenas mas oscuro en el color.
#   poros sembrados a distancia minima, en milimetros reales de esta cara: nariz juntos y redondos; mejilla de adentro medianos y estirados hacia abajo y afuera; mejilla de
#   afuera, barba y sienes mas separados y suaves. Entre poros, la red de lineas finas de la piel, y ondulacion lenta. La forma y las arrugas anchas quedan las de antes.
# Uso: rehacer_poros_cara.py mapas.npz face_high.fmdl base.npz(posiciones) salida.npz
import sys, os, numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "fox"), os.path.join(H, "..", "ojos")]
from scipy.spatial import cKDTree
import brillo_aspereza_cara as bz
n = 2048; G = lambda a, s: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s)
sm = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)).astype(np.float32)
up = lambda a: cv2.resize(a.astype(np.float32), (n, n), interpolation=cv2.INTER_LINEAR)


def sembrar(rng, paso, ok, mm):
    """Puntos a distancia minima 'paso' (mm, por texel): se tiran muchos y se queda el primero de cada vecindad."""
    y, x = np.nonzero(ok); k = rng.choice(len(y), min(len(y), 420000), replace=False); y, x = y[k], x[k]; r = paso[y, x] / mm[y, x]; T = cKDTree(np.stack([x, y], -1)); vivo = np.ones(len(y), bool)
    for i, v in enumerate(T.query_ball_point(np.stack([x, y], -1), r, workers=-1)):
        if vivo[i]:
            v = np.asarray(v); vivo[v[v > i]] = False
    return x[vivo] + rng.uniform(-.5, .5, vivo.sum()), y[vivo] + rng.uniform(-.5, .5, vivo.sum())


if __name__ == "__main__":
    z = dict(np.load(sys.argv[1])); S, N, B = (z[k].astype(np.float32) for k in 'SNB'); fijo, viejo, nuevo = (z[k].astype(np.float32) for k in ('fijo', 'viejo', 'nuevo')); Z = bz.zonas(sys.argv[2], n)
    b = np.load(sys.argv[3]); P = b['pos'].astype(np.float32); msk = up(b['msk']) > .99
    mm = up(np.sqrt(np.clip(np.linalg.norm(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)), axis=-1), 1e-12, None)) * 1e3 / 2); mm = np.clip(G(mm, 6), .08, .5); yy, xx = np.mgrid[:n, :n].astype(np.float32); X, Y, W = (up(P[..., i]) for i in range(3))
    med = lambda k, u: np.array([up(P[..., i])[Z[k] > u].mean() for i in range(3)]); yb, yc = med('labio', .7)[1], med('ceja', .5)[1]; cen = msk & (abs(X) < .004) & (Y > yb + .012) & (Y < yc); q = np.argmax(np.where(cen, W, -9)); punta = np.array([0, Y.flat[q], W.flat[q]]); print('punta', punta.round(3))
    # zonas en metros reales de la cabeza
    nariz = sm(-abs(X) - .30 * np.clip(Y - punta[1], 0, 1), -.027, -.017) * sm(W, punta[2] - .046, punta[2] - .034) * sm(Y, punta[1] - .016, punta[1] - .010) * (1 - sm(Y, yc - .016, yc - .004))
    mej = sm(abs(X), .013, .021) * (1 - sm(Y, punta[1] + .022, punta[1] + .031)) * sm(Y, yb - .012, yb + .004) * (1 - sm(abs(X), .058, .070)) * sm(W, punta[2] - .105, punta[2] - .085); dentro = np.clip(1 - sm(abs(X), .026, .050), 0, 1) * mej
    barba = np.maximum(viejo, z['bn'].astype(np.float32)) * (1 - fijo); donde = np.clip(np.maximum.reduce([G(nariz, 5), G(mej, 9), barba]), 0, 1) * (1 - fijo) * msk; donde *= 1 - sm(Z['parpado'], .02, .12)
    # relieve ancho que se conserva: mas de ~0.7 mm; las rayas de barba de la mejilla (alargadas y finas) quedan debajo de ese ancho
    rng = np.random.default_rng(7511); lento = G(rng.standard_normal((n, n)), 28); lento /= lento.std()
    t = np.clip(nariz, 0, 1); d = np.clip(dentro, 0, 1); paso = (1.45 * (1 - d) + 1.05 * d) * (1 - t) + .72 * t; grumo = G(rng.standard_normal((n, n)), 7); grumo /= grumo.std(); paso *= np.clip(1 + .14 * lento + .20 * grumo, .6, 1.8)      # juntos en grumos, no parejos
    x, y = sembrar(rng, paso, donde > .03, mm); xi, yi = np.clip(x, 0, n - 1).astype(int), np.clip(y, 0, n - 1).astype(int); m = len(x); print('poros', m)
    radio = (.15 * (1 - d) + .20 * d) * (1 - t) + .185 * t; hondo = (.42 * (1 - d) + .80 * d) * (1 - t) + .95 * t                     # mm; hondura relativa
    ra = radio[yi, xi] * np.exp(rng.normal(-.06, .34, m)); ho = hondo[yi, xi] * np.clip(rng.lognormal(-.50, .72, m), .06, 1.9); est = 1 + (.75 * d + .35 * (1 - d))[yi, xi] * (1 - t[yi, xi]) * rng.uniform(.4, 1.5, m) + .35 * rng.random(m)
    ang = np.arctan2(np.ones(m), np.sign(x / n - .5) * .55) + rng.normal(0, .22, m) + t[yi, xi] * rng.uniform(-1.5, 1.5, m); h = np.zeros((n, n), np.float32); R = 6; o = np.arange(-R, R + 1); oy, ox = np.meshgrid(o, o, indexing='ij')
    bx, by = np.round(x).astype(int), np.round(y).astype(int); dx, dy = ox[None] + (bx - x)[:, None, None], oy[None] + (by - y)[:, None, None]; c, s = np.cos(ang)[:, None, None], np.sin(ang)[:, None, None]
    rp = np.maximum(ra / mm[yi, xi], .85)[:, None, None]; e = ((dx * c + dy * s) / (rp * est[:, None, None])) ** 2 + ((-dx * s + dy * c) / rp) ** 2; gota = ho[:, None, None] * np.exp(-.75 * e ** .85)
    iy, ix = np.clip(by[:, None, None] + oy, 0, n - 1), np.clip(bx[:, None, None] + ox, 0, n - 1); np.maximum.at(h, (iy, ix), gota.astype(np.float32)); poro = np.clip(h, 0, 1.2)
    # red de lineas finas: borde entre celdas chicas, estiradas igual que los poros; mas marcada en la mejilla que en la nariz
    x2, y2 = sembrar(rng, .62 * np.ones_like(paso) * (1 + .1 * lento), donde > .03, mm); T = cKDTree(np.stack([x2, y2], -1)); ky, kx = np.nonzero(donde > .01); wx, wy = G(rng.standard_normal((n, n)), 5) * 26, G(rng.standard_normal((n, n)), 5) * 26
    dd = T.query(np.stack([kx + wx[ky, kx], ky + wy[ky, kx]], -1), k=2, workers=-1)[0]; linea = np.zeros((n, n), np.float32); linea[ky, kx] = np.exp(-((dd[:, 1] - dd[:, 0]) / 1.1) ** 2); linea = G(linea, .7) * np.clip(.65 + .30 * lento + .35 * grumo, .05, 1.5)
    fino = G(rng.standard_normal((n, n)), 1.1) - G(rng.standard_normal((n, n)), 2.4) * 0; fino /= fino.std(); medio = G(rng.standard_normal((n, n)), 2.6); medio /= medio.std()
    onda = G(rng.standard_normal((n, n)), 5); onda /= onda.std(); alt = -.085 * poro - (.046 * (1 - t) + .022 * t) * linea * (1 - np.clip(poro, 0, 1)) + .014 * onda * (.5 + .5 * d) + .0045 * fino + .013 * medio * (1 - .4 * t); alt = G(alt, .55) * (1.6 - .3 * t)                      # mm
    gx, gy = np.gradient(alt, axis=1) / mm, np.gradient(alt, axis=0) / mm; K = 127.5; rec = lambda a: 1.0 * a / np.sqrt(1 + gx ** 2 + gy ** 2); px, py = -rec(gx) * K, rec(gy) * K       # R > 127 = a la derecha, G > 127 = arriba
    # del relieve de antes se conserva lo que es piel de verdad (arruguitas y poros grandes), sin puntos sueltos (mediana) ni bloques, y menos donde hay rayas de barba:
    # las rayas son lineas largas y claras en la aspereza (filtro de lineas de 21 px en 12 direcciones)
    g1 = G(np.clip(S[..., 1], 0, 255), 1.0); g1 = (g1 - G(g1, 5)); dir_ = []
    for a_ in np.arange(12) * np.pi / 12:
        k_ = np.zeros((25, 25), np.float32); q_ = np.linspace(-10, 10, 81); np.add.at(k_, (np.round(12 + q_ * np.sin(a_)).astype(int), np.round(12 + q_ * np.cos(a_)).astype(int)), 1); dir_.append(cv2.filter2D(g1, -1, k_ / k_.sum()))
    ln = np.max(dir_, 0); raya = sm(G(cv2.dilate(sm(ln / np.sqrt(G(ln * ln, 60)[msk & (donde > .5)].mean()), 2.0, 3.2), np.ones((9, 9), np.uint8)), 4), .10, .45) * (1 - t)
    queda = 1.1 * (1 - barba) * (1 - raya); med5 = lambda a: cv2.medianBlur(np.clip(a, 0, 255).astype(np.uint8), 3).astype(np.float32); viejos = []
    for k in (0, 1): f_ = G(med5(N[..., k]), .55) - G(N[..., k], 4.2); viejos.append(np.clip(f_, -55, 55) * queda)
    N2, S2, B2 = N.copy(), S.copy(), B.copy(); w = donde
    for k, p in ((0, px), (1, py)): N2[..., k] = N[..., k] * (1 - w) + (G(N[..., k], 4.2) + viejos[k] + p * (1 - .6 * nuevo)) * w
    N2[..., 2] = N[..., 2] * (1 - w) + (16 + 150 * np.clip(poro - .25, 0, 1) * (1 - nuevo)) * w
    # brillo / aspereza: el nivel ancho queda; el ruido suelto se va en toda la piel (tambien frente y cuello) y el dibujo fino es el de los poros y las lineas
    lim = np.clip(1 - 1.0 * fijo, 0, 1) * msk; pl = cv2.medianBlur(np.clip(S[..., 0], 0, 255).astype(np.uint8), 5).astype(np.float32); pg = cv2.medianBlur(np.clip(S[..., 1], 0, 255).astype(np.uint8), 5).astype(np.float32)
    a0, a1 = G(S[..., 0], 7), G(S[..., 1], 7); f0 = a0 * (1 - .36 * poro - .16 * linea + .035 * onda + .035 * medio + .02 * fino); f1 = a1 + (255 - a1) * (.30 * poro + .09 * linea) - 3 * onda - 2.5 * medio; r = lim * (1 - w) * .65
    S2[..., 0] = S[..., 0] * (1 - w - r) + f0 * w + G(pl, .8) * r; S2[..., 1] = S[..., 1] * (1 - w - r) + f1 * w + G(pg, .8) * r
    # color: poro apenas mas oscuro y rojizo; manchitas suaves de sangre a dos escalas, y capilares muy tenues en las aletas y la mejilla de adentro
    m1 = G(rng.standard_normal((n, n)), 9); m1 /= m1.std(); m2 = G(rng.standard_normal((n, n)), 3); m2 /= m2.std(); u = (w * (1 - nuevo) * (1 - .5 * barba))[..., None]; sang = (.55 * m1 + .45 * m2) * (.5 + .5 * np.maximum(d, t))
    f = 1 - np.stack([.035, .048, .048], -1) * poro[..., None] + np.stack([.006, -.020, -.017], -1) * sang[..., None] + .008 * m2[..., None]; B2[..., :3] = B[..., :3] * (1 - u + f * u)
    q8 = lambda a: np.clip(a + .5, 0, 255).astype(np.uint8); z.update(S=q8(S2), N=q8(N2), B=q8(B2), donde=w.astype(np.float16), raya=raya.astype(np.float16), poro=poro.astype(np.float16)); np.savez(sys.argv[4], **z)
    for k, s in dict(mejilla=np.s_[1000:1120, 640:780], nariz=np.s_[840:1000, 960:1090]).items(): print(k, 'relieve', N[s][..., :2].std().round(1), N2[s][..., :2].std().round(1), 'brillo', S[s][..., 0].mean().round(), S2[s][..., 0].mean().round(), 'aspereza', S[s][..., 1].mean().round(), S2[s][..., 1].mean().round())
