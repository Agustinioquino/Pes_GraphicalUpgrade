# (19/12, Agustin: "a los musculos tensos le hace falta mas detalle ... tension con venas normales")
# VENAS DE LA PIERNA EN RELIEVE, en la UV de la pierna nueva (misma idea que textures\pes_veins_arm.dds de los brazos):
#   R, G = pendiente del relieve en la convencion de thigh_nrm (+x con +u, verde = -v), B = mascara de la vena, A = 128.
# El PS de la piel la suma al normal segun la tension del musculo (aa7d: r2.xy += lbVein * (lv.xy * 2 - 1)).
# Recorridos (anatomia de superficie, pierna de deportista): safena mayor por adentro (tobillo -> pantorrilla -> detras de la
# rodilla -> muslo), safena menor por atras de la pantorrilla, ramas de la pantorrilla, venas de la canilla (tibial anterior),
# costado de afuera, y las del cuadriceps bajo (sobre el vasto interno y el recto). Sin vello ni manchas: solo relieve.
# Uso (cwd = carpeta de trabajo con pierna_B_*.npz):  python3 venas_pierna.py <salida.dds> [vista.png]
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter, distance_transform_edt, map_coordinates
from exportar import leg_parts
N = 2048
ARM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'package', 'PES21FX', 'textures', 'pes_veins_arm.dds')
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# (lado desde atras: 'm' adentro, 'l' afuera, grados desde atras; y) ... ancho mm (medio), alto mm
VENAS = [
    # safena mayor
    ([('m', 122, 0.135), ('m', 108, 0.20), ('m', 96, 0.30), ('m', 84, 0.40), ('m', 76, 0.48), ('m', 68, 0.555), ('m', 80, 0.62), ('m', 96, 0.70), ('m', 112, 0.80)], 1.25, 0.85),
    # safena menor
    ([('l', 42, 0.135), ('l', 24, 0.20), ('l', 8, 0.28), ('m', 3, 0.38), ('m', 0, 0.46), ('l', 2, 0.52)], 1.1, 0.65),
    # ramas de la pantorrilla
    ([('m', 88, 0.37), ('m', 66, 0.405), ('m', 50, 0.44), ('m', 38, 0.485)], 0.9, 0.55),
    ([('m', 99, 0.27), ('m', 76, 0.295), ('m', 50, 0.315), ('m', 22, 0.325), ('l', 4, 0.30)], 0.85, 0.5),
    ([('l', 6, 0.36), ('l', 28, 0.39), ('l', 46, 0.44), ('l', 52, 0.49)], 0.85, 0.5),
    # canilla y costado de afuera
    ([('l', 152, 0.16), ('l', 144, 0.24), ('l', 138, 0.32), ('l', 128, 0.41), ('l', 122, 0.49)], 1.0, 0.6),
    ([('l', 141, 0.29), ('l', 158, 0.335), ('m', 176, 0.375), ('m', 160, 0.42), ('m', 138, 0.455)], 0.8, 0.45),
    ([('l', 82, 0.20), ('l', 72, 0.29), ('l', 78, 0.38), ('l', 90, 0.46)], 0.9, 0.5),
    # rodilla y cuadriceps bajo
    ([('m', 82, 0.615), ('m', 112, 0.635), ('m', 140, 0.61), ('m', 156, 0.655), ('m', 172, 0.71), ('l', 168, 0.77)], 0.95, 0.55),
    ([('m', 150, 0.635), ('m', 132, 0.675), ('m', 118, 0.725)], 0.75, 0.4),
    ([('l', 124, 0.60), ('l', 112, 0.67), ('l', 122, 0.735), ('l', 136, 0.79)], 0.85, 0.45),
    ([('l', 150, 0.50), ('l', 140, 0.545), ('l', 126, 0.585)], 0.7, 0.4),
    # (19/12 20:28, Agustin: "las venas siento que estan en pocos lados para ser realista") muslo, rodilla, tobillo y mas pantorrilla
    ([('l', 160, 0.60), ('l', 170, 0.66), ('m', 178, 0.72), ('m', 168, 0.79)], 0.9, 0.5),
    ([('l', 100, 0.56), ('l', 96, 0.63), ('l', 104, 0.70), ('l', 98, 0.78)], 0.8, 0.4),
    ([('m', 60, 0.60), ('m', 50, 0.67), ('m', 58, 0.74)], 0.75, 0.35),
    ([('l', 30, 0.58), ('l', 40, 0.65), ('l', 34, 0.73)], 0.7, 0.3),
    ([('m', 128, 0.52), ('m', 140, 0.545), ('m', 150, 0.575), ('m', 140, 0.60)], 0.7, 0.4),
    ([('m', 140, 0.13), ('m', 128, 0.165), ('m', 136, 0.20), ('m', 150, 0.235)], 0.9, 0.55),
    ([('l', 120, 0.13), ('l', 110, 0.17), ('l', 100, 0.215), ('l', 96, 0.26)], 0.85, 0.5),
    ([('m', 150, 0.135), ('l', 176, 0.15), ('l', 156, 0.165), ('l', 136, 0.16)], 0.8, 0.45),
    ([('m', 150, 0.24), ('m', 140, 0.30), ('m', 146, 0.37), ('m', 136, 0.43)], 0.85, 0.5),
    ([('l', 64, 0.30), ('l', 56, 0.36), ('l', 66, 0.42), ('l', 60, 0.48)], 0.8, 0.45),
    ([('m', 30, 0.30), ('m', 26, 0.37), ('m', 32, 0.43), ('m', 24, 0.49)], 0.85, 0.5),
    # (21/12 10:31, Agustin: "las que ya tenemos no estan tan mal pero si unas venas mejores por surcos") VENAS POR LOS SURCOS entre
    # musculos, trazadas sobre la pierna nueva (minimo del relieve del modelo interno entre dos vientres vecinos, tejido.forma)
    ([('m', 80, 0.300), ('m', 81, 0.330), ('m', 80, 0.360), ('m', 79, 0.390), ('m', 77, 0.420), ('m', 76, 0.440)], 0.85, 0.5),      # gemelo interno / soleo
    ([('l', 70, 0.300), ('l', 73, 0.340), ('l', 74, 0.380), ('l', 71, 0.420), ('l', 63, 0.460)], 0.85, 0.5),                        # gemelo externo / peroneos
    ([('l', 125, 0.220), ('l', 121, 0.270), ('l', 120, 0.320), ('l', 121, 0.370), ('l', 120, 0.420), ('l', 118, 0.440)], 0.85, 0.5),   # peroneos / tibial
    ([('m', 103, 0.580), ('m', 101, 0.610), ('m', 102, 0.640), ('m', 103, 0.670), ('m', 105, 0.700)], 0.85, 0.5),                   # vasto interno / sartorio
    ([('l', 78, 0.600), ('l', 76, 0.630), ('l', 76, 0.660), ('l', 76, 0.690), ('l', 76, 0.720)], 0.85, 0.5),                        # vasto externo / biceps
    ([('m', 156, 0.620), ('m', 153, 0.650), ('m', 150, 0.680), ('m', 147, 0.710), ('m', 146, 0.740)], 0.85, 0.5),                   # recto / vasto interno
    ([('m', 67, 0.180), ('m', 75, 0.210), ('m', 81, 0.240), ('m', 83, 0.270), ('m', 83, 0.300)], 0.85, 0.5),                        # abajo, adentro (borde del soleo)
    ([('l', 30, 0.160), ('l', 39, 0.190), ('l', 53, 0.220), ('l', 62, 0.250), ('l', 67, 0.280), ('l', 69, 0.300)], 0.85, 0.5),      # abajo, afuera
]
# (19/12 20:28, Agustin: "faltan marcar tendones, y demas partes de la anatomia") TENDONES y SURCOS entre musculos que aparecen con
# la tension, en el mismo mapa (solo relieve: no entran en la mascara azul de la vena). (recorrido, ancho mm = sigma, alto mm; alto
# negativo = surco). Lomo ancho y suave, sin serpenteo ni ramas.
TENDONES = [
    ([('m', 0, 0.125), ('m', 0, 0.20), ('m', 1, 0.285)], 5.5, 1.3),                                    # Aquiles
    ([('l', 48, 0.495), ('l', 42, 0.545), ('l', 34, 0.60), ('l', 28, 0.665)], 5.0, 1.2),              # biceps femoral (corva, afuera)
    ([('m', 44, 0.495), ('m', 40, 0.545), ('m', 30, 0.60), ('m', 24, 0.665)], 4.5, 1.1),              # semitendinoso (corva, adentro)
    ([('m', 178, 0.47), ('m', 180, 0.50), ('m', 180, 0.53)], 7.0, 0.8),                               # tendon rotuliano
    ([('m', 180, 0.585), ('m', 180, 0.615), ('m', 179, 0.645)], 8.0, 0.6),                            # tendon del cuadriceps
    ([('m', 160, 0.125), ('m', 166, 0.16), ('m', 174, 0.21), ('l', 178, 0.28)], 3.5, 0.9),            # tibial anterior
    ([('l', 150, 0.125), ('l', 154, 0.17), ('l', 158, 0.225)], 3.0, 0.5),                             # extensor de los dedos
    ([('l', 52, 0.125), ('l', 60, 0.17), ('l', 72, 0.23), ('l', 84, 0.30)], 3.5, 0.7),                # peroneos
    ([('l', 88, 0.56), ('l', 90, 0.64), ('l', 92, 0.74)], 9.0, 0.5),                                  # cintilla iliotibial
    ([('l', 68, 0.57), ('l', 70, 0.65), ('l', 72, 0.74)], 6.0, -0.6),                                 # surco detras de la cintilla
    ([('m', 168, 0.25), ('m', 166, 0.35), ('m', 165, 0.44)], 4.0, 0.4),                               # filo de la tibia
    ([('l', 170, 0.26), ('l', 168, 0.35), ('l', 166, 0.44)], 4.0, -0.35),                             # surco tibia / tibial anterior
    ([('m', 2, 0.36), ('m', 1, 0.42), ('m', 0, 0.49)], 4.0, -0.7),                                    # entre las dos cabezas del gemelo
    ([('m', 62, 0.35), ('m', 38, 0.325), ('m', 14, 0.335), ('m', 2, 0.36)], 4.0, -0.5),               # borde de abajo del gemelo interno
    ([('l', 60, 0.37), ('l', 36, 0.35), ('l', 14, 0.352), ('l', 2, 0.36)], 4.0, -0.5),                # borde de abajo del gemelo externo
    ([('m', 150, 0.60), ('m', 138, 0.585), ('m', 124, 0.60), ('m', 116, 0.64)], 5.0, -0.5),           # gota del vasto interno
    ([('l', 150, 0.62), ('l', 146, 0.70), ('l', 148, 0.78)], 5.0, -0.45),                             # recto / vasto externo
    ([('m', 158, 0.63), ('m', 160, 0.70), ('m', 162, 0.78)], 5.0, -0.4),                              # recto / vasto interno
]
def ramas(rng, c_deg_y, w, h, nivel=1):
    """(19/12 noche, Agustin: "a las venas de tension le falta detalle") ramas que salen de una vena: cada 4-9 cm una rama de
    3-9 cm a 25-60 grados, que serpentea y se afina; las ramas mas largas sueltan ramitas finas (nivel 2). Espacio (grados, y):
    en la pierna 1 grado ~ 1 mm, asi que la direccion se mide en (grados, mm)."""
    out = []
    L = len(c_deg_y)
    if L < 8: return out
    seg = np.hypot(np.diff(c_deg_y[:, 0]), np.diff(c_deg_y[:, 1]) * 1000)
    acum = np.concatenate([[0], np.cumsum(seg)]); total = acum[-1]
    paso = (40, 90) if nivel == 1 else (25, 60)
    s_ = rng.uniform(*paso) * 0.6
    while s_ < total - 15:
        i = int(np.searchsorted(acum, s_)); i = min(max(i, 1), L - 2)
        tg = c_deg_y[i + 1] - c_deg_y[i - 1]; tg = np.array([tg[0], tg[1] * 1000]); tg /= np.linalg.norm(tg) + 1e-9
        ang = np.deg2rad(rng.uniform(25, 60)) * rng.choice([-1, 1])
        d = np.array([tg[0] * np.cos(ang) - tg[1] * np.sin(ang), tg[0] * np.sin(ang) + tg[1] * np.cos(ang)])
        largo = rng.uniform(30, 90) if nivel == 1 else rng.uniform(12, 35)
        n = max(int(largo / 1.5), 4); p = np.array([c_deg_y[i, 0], c_deg_y[i, 1] * 1000]); pts = [p.copy()]
        giro = rng.normal(0, 0.05)
        for k in range(n):
            giro = 0.80 * giro + rng.normal(0, 0.035)   # (0.85 / 0.06 hacia rulos)
            d = np.array([d[0] * np.cos(giro) - d[1] * np.sin(giro), d[0] * np.sin(giro) + d[1] * np.cos(giro)])
            p = p + 1.5 * d; pts.append(p.copy())
        pts = np.array(pts); pts[:, 1] /= 1000
        pts = pts[(pts[:, 1] > 0.13) & (pts[:, 1] < 0.80)]
        if len(pts) >= 4:
            t = np.linspace(0, 1, len(pts))
            wf = w * (0.62 if nivel == 1 else 0.42) * (1 - 0.45 * t)
            hf = h * (0.50 if nivel == 1 else 0.30) * (1 - 0.6 * t) * ss(0, 0.06, t)
            out.append((pts, wf, hf))
            if nivel == 1 and largo > 45: out += ramas(rng, pts, w * 0.62, h * 0.5, 2)
        s_ += rng.uniform(*paso)
    return out
def catmull(P, n):
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = Q[i:i + 4]; t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack(out + [P[-1:]])
def main(out, vista=None):
    parts, sc = leg_parts('B')
    rng = np.random.default_rng(7)
    H = np.zeros((N, N), np.float32); HT = np.zeros((N, N), np.float32); MK = np.zeros((N, N), bool)
    yy, xx = np.mgrid[0:N, 0:N]
    for side, (P, uv, D) in zip('lr', parts):
        nr, W = P.shape[:2]; th = D['th']; ys = D['y']; sg = 1 if side == 'l' else -1
        gi, gj = np.mgrid[0:nr, 0:W]
        pts = uv.reshape(-1, 2) * N - 0.5
        ip = LinearNDInterpolator(pts, np.stack([gi.ravel(), gj.ravel()], 1).astype(float))
        x0, x1 = int(max(pts[:, 0].min() - 2, 0)), int(min(pts[:, 0].max() + 3, N)); y0, y1 = int(max(pts[:, 1].min() - 2, 0)), int(min(pts[:, 1].max() + 3, N))
        ij = ip(np.stack([xx[y0:y1, x0:x1].ravel(), yy[y0:y1, x0:x1].ravel()], 1))
        ok = np.isfinite(ij[:, 0])
        pos = np.stack([map_coordinates(P[..., k], [ij[ok, 0], ij[ok, 1]], order=1) for k in range(3)], 1)
        # puntos de las venas sobre la superficie
        def surf(a, y):
            fi = np.interp(y, ys, np.arange(nr)); fj = ((a - th[0]) % (2 * np.pi)) / (2 * np.pi / (W - 1))
            return np.stack([map_coordinates(P[..., k], [fi, fj], order=1) for k in range(3)], 1)
        VP = []; VW = []; VH = []
        def agregar(p3, w_, h_):
            # (19/12 noche) ARREGLO: los puntos iban cada ~1.5 mm y la vena mide ~1 mm = cuentas de collar. Un punto cada 0.25 mm.
            s3 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p3, axis=0), axis=1))])
            if s3[-1] < 1e-4: return
            q = np.arange(0, s3[-1], 0.00025)
            VP.append(np.stack([np.interp(q, s3, p3[:, k]) for k in range(3)], 1)); VW.append(np.interp(q, s3, w_)); VH.append(np.interp(q, s3, h_))
        for ctrl, w, h in VENAS:
            c = np.array([[(180 + sg * d) if s == 'm' else (180 - sg * d), y] for s, d, y in ctrl], float)
            # (19/12 noche) ARREGLO: una vena que pasa por adelante (de 176 de un lado a 168 del otro) daba la vuelta entera a la
            # pierna por atras (356 -> 12 grados interpolado por 180) = lineas de puntos alrededor de la pierna. Angulo continuo.
            c[:, 0] = np.rad2deg(np.unwrap(np.deg2rad(c[:, 0])))
            c = catmull(c, 60); t = np.linspace(0, 1, len(c))
            f1, f2, f3 = rng.uniform(0, 6.28, 3)
            c[:, 0] += 3.2 * np.sin(9 * t * len(ctrl) / 4 + f1) + 1.6 * np.sin(23 * t * len(ctrl) / 4 + f2)      # serpenteo
            c[:, 1] += 0.004 * np.sin(13 * t * len(ctrl) / 4 + f3)
            hh = h * ss(0, 0.10, t) * (1 - ss(0.88, 1.0, t)) * (0.8 + 0.2 * np.sin(17 * t + f2))
            hh = hh * (1 - 0.6 * ss(0.70, 0.80, c[:, 1]))                # bajo el short casi nada
            agregar(surf(np.deg2rad(c[:, 0]), c[:, 1]), np.full(len(c), w), hh)
            for pr, wr, hr in ramas(rng, c, w, h):
                hr = hr * (1 - 0.6 * ss(0.70, 0.80, pr[:, 1]))
                agregar(surf(np.deg2rad(pr[:, 0]), pr[:, 1]), wr, hr)
        VP = np.vstack(VP); VW = np.concatenate(VW) * 1e-3; VH = np.concatenate(VH) * 1e-3
        ht = np.zeros(len(pos), np.float32)
        if os.environ.get('TENDONES', '1') == '1':
            vsv = (VP, VW, VH); VP = []; VW = []; VH = []
            for ctrl, w, h in TENDONES:
                c = np.array([[(180 + sg * d) if s == 'm' else (180 - sg * d), y] for s, d, y in ctrl], float)
                c[:, 0] = np.rad2deg(np.unwrap(np.deg2rad(c[:, 0]))); c = catmull(c, 60); t = np.linspace(0, 1, len(c))
                hh = h * ss(0, 0.22, t) * (1 - ss(0.72, 1.0, t)) * (1 - 0.6 * ss(0.70, 0.80, c[:, 1]))
                if ctrl[0][2] < 0.13: hh = h * (1 - ss(0.72, 1.0, t)) * np.ones_like(t)      # los del tobillo siguen hacia el pie
                agregar(surf(np.deg2rad(c[:, 0]), c[:, 1]), np.full(len(c), w), hh)
            TW = np.concatenate(VW) * 1e-3; TH = np.concatenate(VH) * 1e-3; TP = np.vstack(VP); VP, VW, VH = vsv
            dT, kT = cKDTree(TP).query(pos, distance_upper_bound=0.022)
            hitT = np.isfinite(dT); ht[hitT] = TH[kT[hitT]] * np.exp(-(dT[hitT] / TW[kT[hitT]]) ** 2)
        d, k = cKDTree(VP).query(pos, distance_upper_bound=0.006)
        hit = np.isfinite(d); hv = np.zeros(len(pos), np.float32)
        # perfil de tubo (19/12 noche): tapa redondeada y borde definido (no campana), y un surco muy leve al costado
        x_ = d[hit] / VW[k[hit]]
        hv[hit] = VH[k[hit]] * (np.sqrt(np.clip(1 - (x_ / 1.25) ** 2, 0, 1)) ** 1.5 - 0.10 * np.exp(-((x_ - 1.6) / 0.5) ** 2))
        sub = np.zeros(ok.shape, np.float32); sub[ok] = hv
        subT = np.zeros(ok.shape, np.float32); subT[ok] = ht
        blk = H[y0:y1, x0:x1]; m2 = ok.reshape(blk.shape)
        blk[m2] = sub.reshape(blk.shape)[m2]; MK[y0:y1, x0:x1] |= m2
        HT[y0:y1, x0:x1][m2] = subT.reshape(blk.shape)[m2]
        print(side, 'texeles', int(ok.sum()), 'con vena', int((hv > 2e-5).sum()), 'alto max %.2f mm' % (hv.max() * 1e3))
    iy, ix = distance_transform_edt(~MK, return_distances=False, return_indices=True); Hf = H[iy, ix]
    Hf = gaussian_filter(Hf, 0.55); HTf = gaussian_filter(HT[iy, ix], 1.5)
    tex_m = 1.0 / (sc * N) if sc > 1 else 1.0 / (1.164 * N)          # metros por texel
    dv, du = np.gradient(Hf + HTf); du /= tex_m; dv /= tex_m
    A = np.zeros((N, N, 4), np.float32)
    A[..., 0] = np.clip(0.5 - 0.5 * du, 0, 1); A[..., 1] = np.clip(0.5 + 0.5 * dv, 0, 1)
    A[..., 2] = np.clip(Hf / 0.0007, 0, 1); A[..., 3] = 128 / 255.0
    print('pendiente max %.2f, m por texel %.5f' % (max(np.abs(du).max(), np.abs(dv).max()), tex_m))
    hd = open(ARM, 'rb').read()[:148]
    mp = [A]
    while min(mp[-1].shape[:2]) > 1:
        c = mp[-1]; mp.append(0.25 * (c[0::2, 0::2] + c[1::2, 0::2] + c[0::2, 1::2] + c[1::2, 1::2]))
    open(out, 'wb').write(hd + b''.join(np.clip(np.round(x * 255), 0, 255).astype(np.uint8).tobytes() for x in mp))
    np.save(os.path.splitext(out)[0] + '_alto.npy', Hf.astype(np.float16))
    if vista:
        from PIL import Image
        Image.fromarray((np.clip(A[..., :3], 0, 1) * 255).astype(np.uint8)).save(vista)
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
