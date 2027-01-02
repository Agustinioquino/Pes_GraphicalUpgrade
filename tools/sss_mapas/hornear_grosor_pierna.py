# (19/12 21:18, Agustin: "podes crear un mapa de grosor para el sss para cada color de piel" + "para toda la pierna")
# GROSOR DE LA PIERNA ENTERA para el SSS, en la UV nueva de la pierna (thigh_*: 2 islas sin espejo, densidad pareja). Mismo metodo que
# brazos / cara (hornear_grosor_curvatura.py): rayos hacia adentro en cono, grosor = cuanta carne hay antes de salir del otro lado.
# Extra de la pierna: PROFUNDIDAD AL HUESO. En la canilla la tibia esta a ~5 mm de la piel, en la rodilla la rotula y los costados del
# femur, en el tobillo los maleolos: ahi la luz casi no se mete (piel dura, sin brillo rojo). Los huesos son capsulas ajustadas a la
# malla: por cada altura, la cara del hueso queda a la profundidad de piel real medida en anatomia (tibia 5 mm, rotula 6 mm...).
# Color de piel: el grosor es el mismo en los 6 tonos; lo que cambia es la melanina de la epidermis, que se come la luz que entra y
# sale (mas en verde / azul): por cada tono sale el color de la luz que atraviesa (RGB) por grosor.
# Salidas (carpeta): pes_thick_thigh.dds (formato de pes_body_thick_arm: R raiz(grosor/50 mm), G curvatura, B cavidad, A 0.663),
#   pes_bone_thigh.dds (R profundidad al hueso / 40 mm), pes_trm_thigh_tono1..6.dds (RGB luz que atraviesa por tono, A grosor),
#   vistas PNG para mirar (grosor en colores con lineas cada 5 mm, hueso, y los 6 tonos), grosor_visor.webp (R grosor, G hueso, B cavidad).
# Uso: python3 hornear_grosor_pierna.py salida_dir thigh_short.fmdl     (PES_RES=1024 PES_NRAY=48 por defecto)
import sys, os, numpy as np
os.environ.setdefault('PES_RES', '1024'); os.environ.setdefault('PES_NRAY', '48')
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fox"))
import fmdl
import hornear_grosor_curvatura as H
H.TMAX = 0.120; H.LREF = 0.025          # la pierna es gruesa: rango hasta 12 cm (canilla, Aquiles, tobillo, rodilla y bordes se ven)

# melanina de la epidermis por tono del juego (1 claro .. 6 oscuro) y absorcion por canal (entra y sale = doble)
MEL = [0.03, 0.06, 0.11, 0.19, 0.31, 0.46]
EPI = np.array([1.2, 2.6, 4.4])          # absorcion relativa de la melanina en R, G, B
SIG = np.array([0.055, 0.15, 0.23])      # extincion relativa de la carne (sangre: el rojo llega mas lejos)

def leg_mesh(path):
    m = fmdl.meshes(fmdl.Fmdl(path))[0]
    return (m['pos'].astype(np.float64), m['nrm'][:, :3].astype(np.float64), np.asarray(m['uv'])[:, :2].astype(np.float64), np.asarray(m['faces']).reshape(-1, 3))

def seg_dist(p, a, b, r):
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1); return np.linalg.norm(p - (a + t[:, None] * ab), axis=1) - r

def huesos(P):
    """capsulas de hueso por pierna ajustadas a la malla. Devuelve funcion p -> profundidad al hueso (m) por lado."""
    out = []
    for sx in (1.0, -1.0):
        L = P[P[:, 0] * sx > 0.02]
        rod = np.array([0.141 * sx, 0.543, 0.088]); tob = np.array([0.194 * sx, 0.107, 0.041]); cad = np.array([0.090 * sx, 0.960, 0.053])
        caps = []
        # tibia: por altura, el punto de piel mas adelante (un poco hacia adentro) menos 5 mm de piel menos el radio del hueso
        ys = np.linspace(0.14, 0.47, 12); C = []
        for y in ys:
            s = L[np.abs(L[:, 1] - y) < 0.01]
            if len(s) < 8: continue
            med = -sx * 0.35                                   # direccion adelante-adentro
            d = np.array([med, 0, 1.0]); d /= np.linalg.norm(d)
            f = s[np.argmax(s @ d)]; r = 0.011 + 0.014 * max(0, (y - 0.40) / 0.07) + 0.006 * max(0, (0.18 - y) / 0.04)
            C.append(f - d * (0.005 + r)); C[-1] = np.append(C[-1], r)
        C = np.array(C)
        for i in range(len(C) - 1): caps.append((C[i, :3], C[i + 1, :3], min(C[i, 3], C[i + 1, 3])))
        # rotula: 6 mm bajo la piel de adelante, a la altura 0.555
        s = L[np.abs(L[:, 1] - 0.555) < 0.012]; f = s[np.argmax(s[:, 2])]; pr = f - np.array([0, 0, 0.006 + 0.012])
        caps.append((pr + [0, 0.012, 0], pr - [0, 0.012, 0], 0.012))
        # condilos del femur (costados de la rodilla) y cabeza del perone
        for ladox, prof in ((+1, 0.010), (-1, 0.012)):
            s = L[np.abs(L[:, 1] - 0.56) < 0.012]; dirx = np.array([ladox * sx, 0, 0.2]); dirx /= np.linalg.norm(dirx)
            f = s[np.argmax(s @ dirx)]; caps.append((f - dirx * (prof + 0.02) + [0, 0.015, 0], f - dirx * (prof + 0.02) - [0, 0.015, 0], 0.02))
        s = L[np.abs(L[:, 1] - 0.476) < 0.01]; dirx = np.array([sx, 0, -0.6]); dirx /= np.linalg.norm(dirx)
        f = s[np.argmax(s @ dirx)]; caps.append((f - dirx * 0.017, f - dirx * 0.017 - [0, 0.012, 0], 0.009))
        # femur (hondo) y maleolos
        caps.append((cad, rod + [0, 0.03, 0], 0.015))
        for ladox, prof in ((+1, 0.004), (-1, 0.005)):
            s = L[np.abs(L[:, 1] - 0.125) < 0.008]
            if len(s) == 0: continue
            dirx = np.array([ladox * sx, 0, 0]); f = s[np.argmax(s @ dirx)]; caps.append((f - dirx * (prof + 0.008), f - dirx * (prof + 0.008) + [0, 0.01, 0], 0.008))
        out.append(caps)
    def prof(p):
        d = np.full(len(p), 1.0)
        for k, sx in enumerate((1.0, -1.0)):
            m = p[:, 0] * sx > 0
            for a, b, r in out[k]: d[m] = np.minimum(d[m], seg_dist(p[m], a, b, r))
        return np.maximum(d, 0)
    return prof

if __name__ == "__main__":
    out, path = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    P, N, U, F = leg_mesh(path)
    print('pierna', len(P), 'v', len(F), 'tri, uv', U.min(0).round(3), U.max(0).round(3))
    H.skin_mesh = lambda _: (P, N, U, F)
    T, C = H.bake('pierna')
    m = ~np.isnan(T); T = np.where(m, T, 0); C = np.where(m, C, 0)
    # profundidad al hueso: posicion 3D de cada texel (se re-rasteriza la posicion)
    RES = H.RES; pos = np.zeros((RES, RES, 3), np.float32); uv = U * RES
    for t in F:
        a, b, c = uv[t]; x0, x1 = max(int(min(a[0], b[0], c[0])), 0), min(int(np.ceil(max(a[0], b[0], c[0]))), RES - 1)
        y0, y1 = max(int(min(a[1], b[1], c[1])), 0), min(int(np.ceil(max(a[1], b[1], c[1]))), RES - 1)
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12: continue
        l0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d; l1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d; l2 = 1 - l0 - l1
        ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if ins.any(): pos[(ys[ins] - 0.5).astype(int), (xs[ins] - 0.5).astype(int)] = np.stack([l0[ins], l1[ins], l2[ins]], 1) @ P[t]
    prof = huesos(P); B = np.zeros((RES, RES), np.float32); B[m] = prof(pos[m].astype(np.float64))
    T = H.blur(T, m, 1.5); C = H.blur(C, m, 2.5); B = H.blur(B, m, 1.5)
    cav = np.clip(-C / 60.0, 0, 1)
    T, m2 = H.dilate(T, m, 6); C, _ = H.dilate(C, m, 6); cav, _ = H.dilate(cav, m, 6); B, _ = H.dilate(B, m, 6)
    R = np.sqrt(np.clip(T / H.TMAX, 0, 1)); G = np.clip(0.5 + 0.5 * C / H.CURV_MAX, 0, 1); Bn = np.clip(B / 0.040, 0, 1)
    H.write_dds(os.path.join(out, 'pes_thick_thigh.dds'), np.stack([R, G, cav, m2.astype(np.float32) * 0.663], -1))
    H.write_dds(os.path.join(out, 'pes_bone_thigh.dds'), np.stack([Bn, Bn, Bn, m2.astype(np.float32)], -1))
    from PIL import Image
    mm = T * 1000; t = np.clip(mm / 120, 0, 1)
    heat = np.stack([np.clip(1.5 - np.abs(4 * t - 3), 0, 1), np.clip(1.5 - np.abs(4 * t - 2), 0, 1), np.clip(1.5 - np.abs(4 * t - 1), 0, 1)], -1)
    heat[(np.abs(mm / 10 - np.round(mm / 10)) < 0.03) & (mm < 118)] = 1; heat[~m2] = 0
    Image.fromarray((heat * 255).astype(np.uint8)).save(os.path.join(out, 'pierna_grosor_mm_colores.png'))
    Image.fromarray((np.stack([Bn] * 3, -1) * m2[..., None] * 255).astype(np.uint8)).save(os.path.join(out, 'pierna_hueso_profundidad.png'))
    # por tono: luz que atraviesa = carne (segun grosor) x epidermis (melanina, entra y sale); cerca del hueso la carne no difunde
    hues = np.clip(B / 0.012, 0, 1)[..., None]
    tonos = []
    for k, mel in enumerate(MEL):
        thin = np.clip((118.0 - mm) / 70.0, 0, 1)[..., None]                       # 1 = lo mas fino de la pierna (~5 cm), 0 = muslo
        tr = thin ** (SIG / SIG[0]) * np.exp(-2 * mel * EPI) * (0.35 + 0.65 * hues)       # el rojo atraviesa mas que el verde y el azul
        rgb = np.clip(tr / np.exp(-2 * MEL[0] * EPI).max(), 0, 1) * m2[..., None]
        H.write_dds(os.path.join(out, 'pes_trm_thigh_tono%d.dds' % (k + 1)), np.concatenate([rgb, R[..., None]], -1))
        Image.fromarray((np.clip(rgb ** (1 / 2.2), 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, 'pierna_luz_que_atraviesa_tono%d.png' % (k + 1)))
        tonos.append(rgb)
    Image.fromarray((np.stack([R, Bn, cav], -1) * 255).astype(np.uint8)).save(os.path.join(out, 'grosor_visor.png'))
    print('grosor mm: p5 %.1f p50 %.1f p95 %.1f | hueso mm: p5 %.1f p50 %.1f' % tuple(np.percentile(mm[m], [5, 50, 95]).tolist() + np.percentile(B[m] * 1000, [5, 50]).tolist()))
    print('listo', out)
