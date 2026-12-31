# (24/12 q6o44g) Saca de las texturas de la cara de Messi (color, relieve, brillo / aspereza) el pelo, la barba, las cejas y las patillas VIEJOS que venian
# dibujados mechon por mechon. Hoy ese pelo es de verdad (hebras41): lo pintado debajo ya no coincide y se ve como sombra o mancha vieja.
#   1. mascara del pelo viejo: donde el color de fabrica tenia pelo y el de hoy ya no (barba, cejas) + lo oscuro que queda pintado (cuero cabelludo, patillas);
#   2. mascara del pelo NUEVO: hebras reales proyectadas en la UV (cobertura_hebras.py). Solo ahi queda el tono oscuro del cuero cabelludo;
#   3. lo que se saca se rellena con piel de la misma cara: tono y brillo desde los bordes limpios, y poros copiados en pedazos de su propia mejilla,
#      cosidos sin costura, IGUAL en relieve, brillo y aspereza, para que un poro sea poro en los tres mapas.
# Los labios, ojos, fosas nasales y orejas no se tocan. El relieve conserva los pliegues (solo se saca lo mas fino que ~2.5 mm) y sus mips de 64 px (huella).
# Uso: python3 sacar_pelo_pintado.py vivo.npz (S, N, B) color_de_fabrica.png cob.npz area.npy face_high.fmdl salida.npz
import sys, os, numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "fox"), os.path.join(H, "..", "ojos")]
from PIL import Image
import brillo_aspereza_cara as bz
n = 2048; G = lambda a, s: cv2.GaussianBlur(a.astype(np.float32), (0, 0), s)
sm = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)).astype(np.float32)
LUM = np.array([0.3, 0.59, 0.11], np.float32)


def rellenar(X, w):
    """Lleva el valor de las zonas limpias (w = 1) a las otras: promedio desde el borde, de cerca a lejos (4, 16, 64, 200 px)."""
    X = X if X.ndim == 3 else X[..., None]; r = np.zeros_like(X); falta = np.ones(w.shape, np.float32)
    for s in (4, 16, 64, 200):
        k = max(1, int(s // 8)); p = lambda a: cv2.resize(a, (n // k, n // k), interpolation=cv2.INTER_AREA) if k > 1 else a
        up = lambda a: cv2.resize(a, (n, n), interpolation=cv2.INTER_LINEAR) if k > 1 else a
        d = up(G(p(w), s / k)); v = np.stack([up(G(p(X[..., c] * w), s / k)) for c in range(X.shape[2])], -1) / np.maximum(d, 1e-4)[..., None]
        a = falta * (sm(d, 0.15, 0.45) if s < 200 else 1); r += v * a[..., None]; falta = falta - a
    return r


def poros(canales, caja, semilla=7):
    """Poros de la misma cara: ventanas de un pedazo limpio, giradas 0 / 180 grados y sumadas con pesos suaves de potencia constante. Los mismos lugares en
    todos los canales. El giro invierte la pendiente del relieve, asi que ahi se cambia el signo."""
    y0, y1, x0, x1 = caja; L = 96; paso = L // 2; g = np.random.default_rng(semilla); v = np.sin((np.arange(L) + .5) / L * np.pi); v = np.outer(v, v).astype(np.float32)
    P = [(lambda p: p - p.mean())(c[y0:y1, x0:x1] - G(c, 10)[y0:y1, x0:x1]) for c in canales]; out = [np.zeros((n + L, n + L), np.float32) for _ in canales]
    for y in range(0, n, paso):
        for x in range(0, n, paso):
            a, b, s = g.integers(0, y1 - y0 - L), g.integers(0, x1 - x0 - L), g.random() < .5
            for i, p in enumerate(P):
                q = p[a:a + L, b:b + L]; q = q[::-1, ::-1] * (-1 if i < 2 else 1) if s else q; out[i][y:y + L, x:x + L] += q * v
    return [o[paso // 2:paso // 2 + n, paso // 2:paso // 2 + n] for o in out]


if __name__ == "__main__":
    z = np.load(sys.argv[1]); S, N, B = (z[k].astype(np.float32) for k in 'SNB'); A = np.asarray(Image.open(sys.argv[2]).convert('RGBA').resize((n, n), Image.LANCZOS)).astype(np.float32)
    c = np.load(sys.argv[3]); ar = np.load(sys.argv[4]); Z = bz.zonas(sys.argv[5], n); up = lambda a: cv2.resize(a.astype(np.float32), (n, n), interpolation=cv2.INTER_LINEAR)
    lb, la = G(B[..., :3] @ LUM, 1.5), G(A[..., :3] @ LUM, 1.5); piel = G(np.where(lb > 70, lb, 0), 40) / np.maximum(G((lb > 70), 40), 1e-3)
    yy, xx = np.mgrid[:n, :n].astype(np.float32)
    # zonas que no se tocan: labios, ojos (sin la ceja), fosas y orejas
    rug = G(S[..., 1], 2); labio = G(cv2.morphologyEx(((rug < 165) & (Z['labio'] > 0.35) & (yy < 0.665 * n)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8)), 5)
    fijo = np.maximum(sm(labio, 0.08, 0.5), sm(Z['parpado'], 0.10, 0.35))
    for cx in (0.142, 0.858): fijo = np.maximum(fijo, sm(-np.sqrt(((xx / n - cx) / 0.036) ** 2 + ((yy / n - 0.467) / 0.105) ** 2), -1.10, -0.92))
    fosa = G((lb < 0.62 * piel) & (Z['nariz'] > 0.2), 3); fijo = np.maximum(fijo, sm(fosa, 0.1, 0.5))
    raiz = lambda k, s: up(G(c[k], s) / np.maximum(G(ar, s), 1e-12)) / 1e4                    # pelos por cm2
    centro = (yy < 0.46 * n) & (abs(xx / n - .5) < .235)                                      # frente, cejas y ojos: ahi solo cuentan las cejas
    ceja = G(cv2.dilate((raiz('r2_raiz', 3) > 8).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61))) * centro, 9)
    # pelo viejo: lo que estaba en el color de fabrica y ya se saco + donde hoy hay barba de verdad + mechones sueltos que quedan en la aspereza
    borrado = sm(G(sm(lb - la, 8, 22), 9), 0.12, 0.40) * (1 - centro) * (1 - sm(yy / n, 0.83, 0.87)); barba = sm(raiz('r0_raiz', 5), 3, 15) * (1 - centro)
    d = G(S[..., 1], 1.5) - G(S[..., 1], 7); e = np.sqrt(G(d * d, 14)); mech = sm(e / np.median(e[int(.3 * n):int(.5 * n), int(.35 * n):int(.65 * n)]), 1.6, 2.4) * (yy < 0.75 * n) * (1 - centro) * (1 - sm(Z['nariz'], .2, .5))
    zona = cv2.morphologyEx((np.maximum(np.maximum(borrado, barba), mech) > .4).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (71, 71)))
    zona = cv2.morphologyEx(zona, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    casco = sm(68 - lb, 0, 10) * (yy < 0.72 * n) * (abs(xx / n - .5) > .2 - .5 * (yy < .22 * n)) * (1 - fijo); casco = sm(G(casco, 3), .1, .6)      # todavia pintado: cuero cabelludo, patillas, nuca
    # pelo nuevo: cobertura (superficie de hebra / superficie de piel, hasta 12 mm de la piel) -> cuanto tapa
    cub = up(G(c['p0_cub'], 6) / np.maximum(G(ar, 6), 1e-12)); tapa = 1 - np.exp(-0.9 * cub); el = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    cn = np.pad((casco > .5).astype(np.uint8), 200, mode='edge'); lleno = cv2.erode(cn, el(141))[200:-200, 200:-200] | cv2.morphologyEx(np.pad((tapa > .45).astype(np.uint8), 200, mode='edge'), cv2.MORPH_CLOSE, el(121))[200:-200, 200:-200]
    hondo = sm(G(cv2.erode(np.pad(lleno, 200, mode='edge'), el(61))[200:-200, 200:-200], 16), 0.1, 0.9) * casco; nuevo = np.maximum(tapa, np.maximum(hondo, sm(G(lleno, 26), .30, 1.0) * .92))
    arriba = 1 - sm(yy / n, .10, .15); hondo = np.maximum(hondo, arriba); nuevo = np.maximum(nuevo, arriba)
    patilla = cv2.dilate(((lb < 0.90 * G(cv2.dilate(lb, np.ones((41, 41), np.uint8)), 12) * (1 + .03 * (yy > .3 * n))) & (cv2.dilate((casco > .3).astype(np.uint8), el(241)) > 0) & (yy < .45 * n)).astype(np.uint8), el(61))
    banda = G(np.maximum(cv2.dilate((casco > .3).astype(np.uint8), el(121)), patilla * (yy > .17 * n)), 14) * (1 - fijo); limpio0 = 1 - np.clip(2 * banda, 0, 1); viejo = np.clip(np.maximum(np.maximum(G(zona, 9), ceja), banda), 0, 1) * (1 - fijo)
    limpio = np.clip(1 - 2 * viejo - 2 * fijo - 2 * casco, 0, 1); limpio[lb < 45] = 0
    caja = (int(.44 * n), int(.52 * n), int(.60 * n), int(.68 * n)); print('pedazo limpio: viejo %.3f' % viejo[caja[0]:caja[1], caja[2]:caja[3]].mean())
    px, py, pr, pg, pb = poros([N[..., 0], N[..., 1], S[..., 0], S[..., 1], B[..., 1]], caja)
    # brillo y aspereza
    T = rellenar(S[..., :2], limpio); esc = rellenar(np.sqrt(G((S[..., 0] - G(S[..., 0], 10)) ** 2, 20)), limpio)[..., 0]; esc = np.clip(esc / np.sqrt((pr ** 2).mean()), .4, 1.2); pr, pg = pr * esc, pg * esc; cuero = np.array([S[..., 0][hondo > .9].mean(), S[..., 1][hondo > .9].mean()]); b = np.clip(cv2.resize(G(c['r0_raiz'], 5) / np.maximum(G(ar, 5), 1e-12), (n, n)) / 1e4 / 60, 0, 1)
    P = np.stack([T[..., 0] * (1 - 0.18 * b) + pr, T[..., 1] * (1 + 0.04 * b) + pg], -1)      # bajo la barba la piel es algo mas mate
    P = P * (1 - nuevo[..., None]) + cuero * nuevo[..., None]; S2 = S.copy(); v = np.maximum(viejo, sm(casco, 0, .2) * (1 - fijo))[..., None]; S2[..., :2] = S[..., :2] * (1 - v) + P * v
    # relieve: queda la forma (mas ancha que ~2.5 mm) y entran poros
    bn = np.maximum(viejo, sm(b, .05, .3) * (1 - fijo)) * (1 - sm(casco, .3, .8) * 0.0); N2 = N.copy()
    for k, p in ((0, px), (1, py)): N2[..., k] = N[..., k] * (1 - bn) + (G(N[..., k], 12) + p * (1 - 0.6 * nuevo)) * bn
    # color: piel donde ya no hay pelo encima, el tono oscuro solo donde lo hay
    K = rellenar(B[..., :3], limpio0 * np.clip(1 - 3 * fijo, 0, 1) * (lb > np.maximum(75, .9 * G(cv2.dilate(lb, np.ones((41, 41), np.uint8)), 12)))) + pb[..., None]
    # cuero cabelludo: el pintado era azul casi negro y se veia entre los pelos castanos (sienes y nuca). Ahora es un castano calido, con el dibujo de antes muy suave
    cal = np.array([66, 47, 39], np.float32) * np.clip(lb / np.maximum(G(lb, 40), 1), .8, 1.25)[..., None]
    # pelo al ras: donde el corte viejo tapaba y las hebras nuevas son ralas (patillas, sobre la oreja, nuca) queda piel con la sombra de los foliculos
    ras = np.clip(G(np.maximum(casco, .75 * G(patilla, 14)), 16) * (1 - nuevo) * (1 - fijo), 0, 1); g = np.random.default_rng(11); A2 = up(ar) / 4
    pun = (g.random((n, n)) < A2 * 2.4e6 * ras).astype(np.float32); pun = np.clip(cv2.GaussianBlur(pun, (0, 0), .85) * 2.2, 0, 1)
    u = .34 * ras[..., None]; K = (K * (1 - u) + np.array([100, 76, 67], np.float32) * u) * (1 - .24 * pun[..., None])
    q = np.clip(1.15 * nuevo, 0, 1)[..., None]; des = K * (1 - q) + cal * q
    vc = np.maximum(banda, nuevo * (yy < .72 * n)) * (1 - fijo); vc = np.maximum(vc, sm(68 - lb, 0, 10) * (yy < .72 * n) * (1 - fijo) * (nuevo > .3)); vc = np.maximum(vc, hondo); B2 = B.copy(); B2[..., :3] = B[..., :3] * (1 - vc[..., None]) + des * vc[..., None]
    q8 = lambda a: np.clip(a + 0.5, 0, 255).astype(np.uint8); np.savez(sys.argv[6], S=q8(S2), N=q8(N2), B=q8(B2), viejo=viejo.astype(np.float16), nuevo=nuevo.astype(np.float16), casco=casco.astype(np.float16), fijo=fijo.astype(np.float16), limpio=limpio.astype(np.float16), bn=bn.astype(np.float16), vc=vc.astype(np.float16))
