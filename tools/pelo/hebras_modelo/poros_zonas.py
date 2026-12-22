# PES21 FX (21/12 noche, q6o44g) POROS UNO POR UNO, DISTINTOS EN CADA PARTE DE LA CARA (Agustin: "los poros no son iguales en cada parte de la piel").
# Antes: seis mosaicos de 20 mm repetidos (el mismo poro en toda una zona y corte entre zonas). Ahora: cada poro tiene lugar, tamano, largo, giro y
# hondura propios, que cambian de a poco entre 30 puntos de la cara. La textura queda en la UV comun de las caras (sirve para cualquier jugador).
#  Datos: mejilla ~64 poros visibles por cm2 y 0.16 mm2 de area = 0.45 mm (Flament 2015, 2585 mujeres, PMC4337418); nariz y frente con mas poros
#  marcados que la mejilla (PubMed 29393550). El resto (forma, giro, hondura) es ESTIMADO mirando fotos.
# Uso: poros_zonas.py carpeta_salida   -> poros_pendiente.npy (uint8: pendiente u, pendiente v, hueco) + poros_vista.png (para mirar)
import os, sys, numpy as np, cv2, numba as nb
from PIL import Image
N = int(os.environ.get('PORO_RES', '4096')); SMAX = 1.6                 # pendiente que entra en el uint8
# u, v (mitad izquierda, se espeja), separacion mm, diametro mm, alargado, giro (grados desde la horizontal, hacia afuera y abajo), hondura / diametro
Z = np.array([
 (.50,.20, 1.15,.17,1.1,  0,.15), (.50,.25, 1.05,.20,1.1,  0,.17), (.40,.23, 1.15,.18,1.2,  5,.15), (.33,.24, 1.40,.14,1.2, 15,.12),   # frente: chicos, redondos, muchos
 (.50,.31, 1.05,.24,1.3, 90,.16), (.46,.31, 1.15,.22,1.2, 60,.14), (.38,.30, 1.20,.18,1.3, 10,.12),                                   # entrecejo y arco de la ceja
 (.27,.31, 1.70,.11,1.2, 30,.09), (.24,.36, 1.70,.11,1.2, 50,.09),                                                                     # sien: casi lisa
 (.39,.35, 1.90,.07,1.0,  0,.05), (.38,.385,1.80,.08,1.3, 10,.05), (.33,.38, 1.80,.09,1.4, 20,.07),                                   # parpados y ojera: casi nada
 (.50,.38, 1.00,.24,1.0,  0,.18), (.47,.40, 1.05,.24,1.1, 60,.17), (.50,.44, 0.85,.34,1.0,  0,.24), (.50,.48, 0.78,.42,1.0,  0,.28),   # nariz: puente -> punta, cada vez mas grandes y juntos
 (.455,.46,0.85,.40,1.1, 50,.26), (.425,.485,0.80,.46,1.2, 60,.28),                                                                    # aletas: los mas grandes
 (.40,.45, 1.00,.44,1.5, 55,.22), (.38,.50, 1.10,.42,1.7, 60,.20), (.34,.46, 1.25,.36,1.7, 50,.17), (.29,.46, 1.55,.23,1.6, 45,.12),   # mejilla: ovalados, caidos hacia afuera; se achican hacia la oreja
 (.23,.48, 1.75,.15,1.4, 60,.09), (.32,.56, 1.35,.30,1.6, 70,.14), (.24,.60, 1.50,.22,1.4, 80,.12),
 (.50,.555,1.10,.22,1.3, 90,.14), (.43,.57, 1.15,.25,1.3, 75,.15),                                                                     # bigote
 (.50,.70, 0.95,.33,1.1,  0,.20), (.40,.69, 1.10,.28,1.2, 60,.17), (.30,.70, 1.35,.24,1.2, 80,.14),                                   # menton y barba
 (.13,.45, 2.00,.10,1.0,  0,.06), (.50,.86, 1.90,.20,1.5,  0,.10), (.30,.85, 1.90,.20,1.5, 10,.10), (.50,.97, 2.10,.18,1.6,  0,.09), (.10,.80, 2.10,.18,1.4, 10,.09)], float)   # oreja y cuello
Z = np.vstack([Z, np.c_[1 - Z[:, 0], Z[:, 1:5], 180 - Z[:, 5], Z[:, 6]][Z[:, 0] < .499]])
def campos(u, v):                                                       # mezcla suave de las zonas cercanas
    d2 = ((u[..., None] - Z[:, 0]) / 1.0) ** 2 + ((v[..., None] - Z[:, 1]) * 1.15) ** 2; w = 1 / (d2 + 2e-4) ** 2; w /= w.sum(-1, keepdims=True)
    a = np.deg2rad(Z[:, 5] * 2); ang = 0.5 * np.arctan2((w * np.sin(a)).sum(-1), (w * np.cos(a)).sum(-1))
    return [(w * np.log(Z[:, k])).sum(-1) for k in (2, 3, 4)] + [ang, (w * Z[:, 6]).sum(-1)]
@nb.njit(cache=True)
def dardos(u, v, r, ju, jv, G, cel, mxc):                               # reparto sin encimarse; distancias en mm de piel
    cnt = np.zeros((G, G), np.int32); ids = np.zeros((G, G, mxc), np.int32); ok = np.zeros(len(u), np.bool_)
    for i in range(len(u)):
        gx = int(u[i] * G); gy = int(v[i] * G); bien = True; ru = int(r[i] / ju[i] * G) + 1; rv = int(r[i] / jv[i] * G) + 1
        for y in range(max(gy - rv, 0), min(gy + rv, G - 1) + 1):
            for x in range(max(gx - ru, 0), min(gx + ru, G - 1) + 1):
                for k in range(cnt[y, x]):
                    j = ids[y, x, k]; a = (u[i] - u[j]) * ju[i]; b = (v[i] - v[j]) * jv[i]; q = 0.5 * (r[i] + r[j])
                    if a * a + b * b < q * q: bien = False; break
                if not bien: break
            if not bien: break
        if bien and cnt[gy, gx] < mxc: ids[gy, gx, cnt[gy, gx]] = i; cnt[gy, gx] += 1; ok[i] = True
    return ok
@nb.njit(cache=True)
def estampar(H, u, v, d, e, an, dep, ju, jv, irr, N):                   # cada poro: cuenco ovalado, abierto y de borde blando (cerrado parecia un pinchazo de aguja), con un labio apenas levantado
    for i in range(len(u)):
        R = 0.5 * d[i] * 1.7 * np.sqrt(e[i]) + 0.05; nx = int(R / ju[i] * N) + 2; ny = int(R / jv[i] * N) + 2; cx = u[i] * N; cy = v[i] * N; ca = np.cos(an[i]); sa = np.sin(an[i]); ra = 0.5 * d[i] * np.sqrt(e[i]); rb = 0.5 * d[i] / np.sqrt(e[i])
        for y in range(max(int(cy) - ny, 0), min(int(cy) + ny, N - 1) + 1):
            for x in range(max(int(cx) - nx, 0), min(int(cx) + nx, N - 1) + 1):
                a = (x + .5 - cx) / N * ju[i]; b = (y + .5 - cy) / N * jv[i]; p = (a * ca + b * sa) / ra; q = (-a * sa + b * ca) / rb; t = np.arctan2(q, p)
                r = np.sqrt(p * p + q * q) * (1 + 0.14 * np.sin(2 * t + irr[i]) + 0.09 * np.sin(3 * t + 2.3 * irr[i]))
                if r < 1.7: H[y, x] += dep[i] * (-np.exp(-(r / 0.74) ** 2.0) + 0.08 * np.exp(-((r - 1.30) / 0.24) ** 2))
def main(out):
    from prev4 import Scene
    os.makedirs(out, exist_ok=True); E = os.environ; sc = Scene([E['STR'], E['FILL']], E['FACETEX']); F = sc.F[sc.M == 0]; M = 1024; pos = np.full((M, M, 3), np.nan, np.float32); ras(sc.UV[F].astype(np.float64), sc.V[F].astype(np.float64) * 1000, pos, M)
    hay = np.isfinite(pos[..., 0]); dv, du = np.gradient(pos, axis=(0, 1)); ju = np.linalg.norm(du, axis=-1) * M; jv = np.linalg.norm(dv, axis=-1) * M
    ok = np.isfinite(ju) & np.isfinite(jv) & (ju > 40) & (jv > 40) & (ju < 1500) & (jv < 1500); w = cv2.GaussianBlur(ok.astype(np.float32), (0, 0), 4)
    J = [np.where(w > 0.05, cv2.GaussianBlur(np.where(ok, j, 0).astype(np.float32), (0, 0), 4) / np.maximum(w, 1e-3), 350) for j in (ju, jv)]; J = [cv2.max(j.astype(np.float32), 100) for j in J]
    rg = np.random.default_rng(26); n = int(E.get('PORO_DARDOS', '900000')); u, v = rg.random(n), rg.random(n); iu, iv = (u * M).astype(int), (v * M).astype(int); k = hay[iv, iu]; u, v, iu, iv = u[k], v[k], iu[k], iv[k]
    ls, ld, le, an, hd = campos(u, v); par = cv2.GaussianBlur(rg.standard_normal((M, M)).astype(np.float32), (0, 0), 14); par /= par.std(); pm = par[iv, iu]   # parches: zonas de 1 cm con poros algo mas grandes o mas cerrados
    # dos familias: los poros que se ven (1 de cada 4 dardos, primero) y los chiquitos que llenan el medio
    nn = len(u); vis = np.arange(nn) < nn // 4; d = np.clip(np.exp(ld + 0.36 * rg.standard_normal(nn) - 0.05 + 0.13 * pm), 0.05, 0.72); d = np.where(vis, d, np.clip(0.42 * d, 0.05, 0.16)); r = np.exp(ls) * np.where(vis, 0.86, 0.50)
    Ju, Jv = J[0][iv, iu].astype(float), J[1][iv, iu].astype(float)
    s = dardos(u, v, r, Ju, Jv, 512, 0, 40); u, v, d, r, le, an, hd, Ju, Jv = [a[s] for a in (u, v, d, r, le, an, hd, Ju, Jv)]; n = len(u)
    e = np.clip(np.exp(le + 0.16 * rg.standard_normal(n)), 1, 2.6); an = an + 0.30 * rg.standard_normal(n); dep = d * hd * np.exp(0.30 * rg.standard_normal(n)); H = np.zeros((N, N), np.float32); estampar(H, u, v, d, e, an, dep, Ju, Jv, rg.random(n) * 6.28, N)
    fu, fv = [cv2.resize(j, (N, N), interpolation=cv2.INTER_LINEAR) for j in J]; H = cv2.GaussianBlur(H, (0, 0), 0.6); gv, gu = np.gradient(H); gu = gu * N / fu; gv = gv * N / fv; hue = np.clip(-H / 0.10, 0, 1)
    A = np.stack([np.clip(gu / SMAX, -1, 1) * .5 + .5, np.clip(gv / SMAX, -1, 1) * .5 + .5, hue], -1); np.save(os.path.join(out, 'poros_pendiente.npy'), (A * 255 + .5).astype(np.uint8))
    vista = np.clip(150 + (gu * -0.7 + gv * -0.7) * 170, 0, 255).astype(np.uint8); Image.fromarray(vista).resize((2048, 2048), Image.LANCZOS).save(os.path.join(out, 'poros_vista.png'))
    print('poros', n)
    for nm, (a, b) in dict(frente=(.5, .24), punta_nariz=(.5, .47), aleta=(.43, .48), mejilla=(.36, .48), mejilla_afuera=(.26, .47), sien=(.26, .33), parpado=(.39, .36), menton=(.5, .70), cuello=(.5, .88)).items():
        q = (np.abs(u - a) < .025) & (np.abs(v - b) < .02); ar = .05 * Ju[q].mean() * .04 * Jv[q].mean() / 100; print('%-15s %4.0f por cm2 (> 0.25 mm: %3.0f)  diametro medio %.2f mm, los grandes %.2f, alargado %.1f' % (nm, q.sum() / ar, (q & (d > .25)).sum() / ar, d[q].mean(), np.percentile(d[q], 90), e[q].mean()))
@nb.njit(cache=True)
def ras(uv, P, pos, N):
    for k in range(len(uv)):
        a, b, c = uv[k, 0] * N, uv[k, 1] * N, uv[k, 2] * N; x0 = max(int(min(a[0], b[0], c[0])), 0); x1 = min(int(max(a[0], b[0], c[0])) + 1, N - 1); y0 = max(int(min(a[1], b[1], c[1])), 0); y1 = min(int(max(a[1], b[1], c[1])) + 1, N - 1)
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-9: continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px = x + .5 - a[0]; py = y + .5 - a[1]; w1 = (px * (c[1] - a[1]) - py * (c[0] - a[0])) / d; w2 = ((b[0] - a[0]) * py - (b[1] - a[1]) * px) / d
                if w1 >= -1e-4 and w2 >= -1e-4 and w1 + w2 <= 1.0001:
                    for j in range(3): pos[y, x, j] = P[k, 0, j] * (1 - w1 - w2) + P[k, 1, j] * w1 + P[k, 2, j] * w2
if __name__ == '__main__': main(sys.argv[1])
