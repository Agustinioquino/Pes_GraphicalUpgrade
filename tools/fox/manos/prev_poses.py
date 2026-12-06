# Poses reales de la mano con lo que cambia al apretar / estirar (06/12 15:33 Agustin: "preview con distintas poses reales, y con sus
# normales por presion o cambios en texturas y peso"). Skinning lineal con los pesos de la malla (como el juego).
# Por vertice se mide el estiramiento de la piel (largo de las aristas en la pose / en reposo): donde se COMPRIME (palma al cerrar,
# dorso al estirar los dedos para atras) los pliegues se marcan mas (normal x hasta 2.2, mas oclusion) y la piel se pone mas roja
# (sangre); donde se ESTIRA (nudillos al cerrar el puno) las arrugas se aplanan (normal x hasta 0.35) y la piel se aclara (blanqueo
# por presion, como en una mano real). Fila 1: pose sin ese efecto (lo que hace hoy el juego); fila 2: con el efecto; fila 3: mapa de
# estiramiento (azul = comprimido, rojo = estirado) sobre los pesos (lineas = bordes entre huesos).
# uso: python3 prev_poses.py <salida.png> <tono> [S]
import sys, os
OUTP, TONO = sys.argv[1], sys.argv[2]; SZ = int(sys.argv[3]) if len(sys.argv) > 3 else 360
src = open('/home/user/w/scripts/prev_cost.py').read().split("H = frame(os.environ")[0]
src = src.replace("OUT, TONE = sys.argv[1], sys.argv[2]", "OUT, TONE = OUTP, TONO").replace("int(sys.argv[3]) if len(sys.argv) > 3 else 560", "SZ")
src = src.replace("    alb = srgb2lin(sample(BSM, uv[:, 0], uv[:, 1])[:, :3])\n", "    alb = srgb2lin(sample(BSM, uv[:, 0], uv[:, 1])[:, :3])\n    alb, nb, bk, aok = HOOK[0](it, alb, nb) if HOOK[0] else (alb, nb, 1.0, 1.0)\n")
src = src.replace("    brillo = srm[:, 0]; rough", "    brillo = srm[:, 0] * bk; rough")
assert 'HOOK[0](it' in src and '* bk;' in src
src = src.replace("    col = alb * (amb + 1.1 * dif)[:, None] + spec[:, None]", "    col = alb * ((amb + 1.1 * dif) * aok)[:, None] + spec[:, None]")
assert '* aok)' in src
HOOK = [None]
exec(compile(src, 'prev_cost', 'exec'))
from pose_mano import pose_mats

HP = '/home/user/w/out7/hand_l.fmdl'
H = frame(HP); palm, up, lat = H['palm'], H['up'], H['lat']
hs = Mesh(HP, 0); names = {i: b['name'] for i, b in enumerate(hs.F.bones)}
Fc = hs.faces; E = np.concatenate([Fc[:, [0, 1]], Fc[:, [1, 2]], Fc[:, [2, 0]]]); E = np.unique(np.sort(E, 1), axis=0)
# vertices soldados (la malla repite posiciones en las costuras del UV): el estiramiento se promedia en la posicion
_, wid = np.unique(np.round(hs.P / 1e-5).astype(np.int64), axis=0, return_inverse=True); wid = wid.ravel()
def strain(Pp):
    l0 = np.linalg.norm(hs.P[E[:, 0]] - hs.P[E[:, 1]], axis=1); l1 = np.linalg.norm(Pp[E[:, 0]] - Pp[E[:, 1]], axis=1)
    lr = np.log(np.maximum(l1, 1e-7) / np.maximum(l0, 1e-7)); acc = np.zeros(len(hs.P)); cnt = np.zeros(len(hs.P))
    for k in (0, 1): np.add.at(acc, E[:, k], lr); np.add.at(cnt, E[:, k], 1)
    s = acc / np.maximum(cnt, 1)
    for _ in range(3):   # suavizado sobre los vecinos (y entre copias de la costura)
        a2 = np.zeros_like(s); np.add.at(a2, E[:, 0], s[E[:, 1]]); np.add.at(a2, E[:, 1], s[E[:, 0]]); s = 0.5 * s + 0.5 * a2 / np.maximum(cnt, 1)
        g = np.bincount(wid, s) / np.bincount(wid); s = g[wid]
    return s
POSES = [('relajada', None, 'dorso'),
         ('puno cerrado', {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}, 'nudillos'),
         ('puno cerrado', {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}, 'palma'),
         ('agarrando la pelota', {'index': (40, 45, 25), 'middle': (42, 48, 25), 'ring': (45, 50, 25), 'pinky': (48, 52, 25), 'thumb': (15, 25)}, 'palma'),
         ('senalando', {'index': (5, 5, 0), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (20, 50)}, 'costado'),
         ('abierta, dedos para atras', {'index': (-25, -5, -10), 'middle': (-25, -5, -10), 'ring': (-22, -5, -10), 'pinky': (-20, -5, -10), 'thumb': (-15, -10)}, 'dorso')]
AR = np.load('/home/user/w/arrugas/arrugas_2k.npz'); ARM = AR['M'].astype(np.float32); ARF = AR['FI'].astype(int); ACOMP = list(AR['comp'])
from scipy.ndimage import gaussian_filter
KARR = float(os.environ.get('KARR', '1.0'))
def arr_map(ang):
    """mapa combinado (S, S, 3: h, hT, hB) para los angulos de la pose; peso de cada articulacion: flexion ang / 80, extension -ang / 22"""
    C = np.zeros((2048, 2048, 3), np.float32)
    if ang is None: ang = {'index': (18, 22, 12), 'middle': (20, 24, 12), 'ring': (22, 26, 12), 'pinky': (24, 26, 12), 'thumb': (8, 12)}
    FN = ['thumb', 'index', 'middle', 'ring', 'pinky']
    for ci, c in enumerate(ACOMP):
        wl = np.zeros(6, np.float32)
        if c[0] in 'fe' and c[1].isdigit():
            j = int(c[1])
            for k, f in enumerate(FN):
                a_ = ang[f][j] if j < len(ang[f]) else 0.0
                wl[k + 1] = np.clip(a_ / 80.0, 0, 1) ** 0.8 if c[0] == 'f' else np.clip(-a_ / 22.0, 0, 1)
            w = wl[ARF + 1]
        elif c == 'palma': w = float(np.clip(np.mean([ang[f][0] for f in FN[1:]]) / 80.0, 0, 1))
        else: w = float(np.clip(ang['thumb'][0] / 25.0, 0, 1)) * 0.8
        C += (ARM[ci] * w).transpose(1, 2, 0) if np.ndim(w) == 0 else (ARM[ci] * w[None]).transpose(1, 2, 0)
    return C * KARR
rel = relaxed(HP, '/mnt/project-files/manos/datos_shader/pes_hand_l.dds', 0.55)
dom = hs.W.argmax(1)
cols = []
for title, ang, view in POSES:
    Mn = rel if ang is None else {names[k]: v for k, v in pose_mats(H, 1.0, ang).items()}
    Pp, Np, Tp = hs.posed(Mn); s = strain(Pp)
    CA = arr_map(ang)
    # volumen: la malla se mueve con la altura suavizada (los rollos de piel abultan de verdad; lo fino queda en el normal)
    hs_ = gaussian_filter(CA[..., 0], 5.0); hv = sample(hs_[..., None], hs.UV[:, 0], hs.UV[:, 1])[:, 0]
    gv = np.bincount(wid, hv) / np.bincount(wid); Pvol = Pp + Np * gv[wid][:, None] * 1.6
    # peso cerca del borde entre huesos: hay borde si algun vecino tiene otro hueso dominante
    edge = np.zeros(len(hs.P)); d_ = dom[E[:, 0]] != dom[E[:, 1]]; np.add.at(edge, E[d_, 0], 1); np.add.at(edge, E[d_, 1], 1); edge = (edge > 0).astype(float)
    part = (Pp, Np, Tp, hs.UV, hs.faces, hs.P, hs.N, hs.T); partv = (Pvol, Np, Tp, hs.UV, hs.faces, hs.P, hs.N, hs.T)
    if view == 'dorso': R = look(palm - 0.2 * up)
    elif view == 'nudillos': R = look(palm * 0.7 - up * 0.7 + lat * 0.2)
    elif view == 'palma': R = look(-palm - 0.3 * up)
    else: R = look(lat * 0.9 + palm * 0.3 - 0.2 * up)
    q = Pp @ R.T; c = 0.5 * (q.min(0) + q.max(0)); sc = 0.92 * SZ / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
    L = (-0.6, 0.45, -0.6)
    imgs = []
    for mode in (0, 1, 2):
        def hook(it, alb, nb, mode=mode):
            sv = it(s[:, None])[:, 0]; ev = it(edge[:, None])[:, 0]
            comp = np.clip(-sv / 0.15, 0, 1) ** 0.8; stre = np.clip(sv / 0.11, 0, 1) ** 0.8
            if mode == 0: return alb, nb, 1.0, 1.0
            uv = it(hs.UV); ca = sample(CA, uv[:, 0], uv[:, 1]); hh = ca[:, 0] / 0.001
            def arrug(alb, nb):
                nb = nb.copy(); sx = nb[:, 0] / np.maximum(nb[:, 2], 0.2) - np.clip(ca[:, 1], -1.6, 1.6); sy = nb[:, 1] / np.maximum(nb[:, 2], 0.2) - np.clip(ca[:, 2], -1.6, 1.6)
                nb = np.stack([sx, sy, np.ones_like(sx)], 1); nb /= np.linalg.norm(nb, axis=1, keepdims=True)
                deep = np.clip(-hh / 0.45, 0, 1); top = np.clip(hh / 0.6, 0, 1)
                alb = alb * (1 + deep[:, None] * (np.array([0.80, 0.60, 0.58]) - 1)) * (1 + top[:, None] * (np.array([1.06, 1.03, 1.01]) - 1))
                return alb, nb, deep
            if mode == 2:
                alb2, nb2, deep = arrug(np.full_like(alb, 0.45), nb * np.array([0.0, 0.0, 1.0]) + np.array([0, 0, 1e-6]))
                return np.full_like(alb, 0.45), nb2, 0.25, 1 - 0.55 * deep
            if False:
                g = np.full_like(alb, 0.42); g = g * (1 - comp[:, None]) + np.array([0.10, 0.25, 0.85]) * comp[:, None]
                g = g * (1 - stre[:, None]) + np.array([0.85, 0.15, 0.10]) * stre[:, None]
                g = g * (1 - 0.55 * ev[:, None]) + np.array([1.0, 1.0, 0.3]) * 0.55 * ev[:, None]
                return g, nb, 0.3, 1.0
            k = 1 + 1.6 * comp - 0.75 * stre
            nb = nb.copy(); nb[:, :2] *= k[:, None]; nb[:, 2] = np.sqrt(np.clip(1 - (nb[:, :2] ** 2).sum(1), 0.05, 1)); nb /= np.linalg.norm(nb, axis=1, keepdims=True)
            alb = alb * (1 + comp[:, None] * (np.array([0.93, 0.70, 0.70]) - 1)) * (1 + stre[:, None] * (np.array([1.20, 1.14, 1.04]) - 1))
            alb, nb, deep = arrug(alb, nb)
            return alb, nb, (1 + 0.25 * stre - 0.2 * comp) * (1 - 0.6 * deep), (1 - 0.18 * comp) * (1 - 0.50 * deep)
        HOOK[0] = hook
        imgs.append(draw_micro(part if mode == 0 else partv, R, SZ, c, sc, mode != 2, L, NRM_NEW))
    cols.append((title + ' (' + view + ')', imgs, s))
    print(title, view, 'comprimido p5 %.0f %%, estirado p95 %.0f %%' % ((np.exp(np.percentile(s, 5)) - 1) * 100, (np.exp(np.percentile(s, 95)) - 1) * 100))
labs = ['como hoy en el juego', 'con arrugas de flexion: volumen + relieve + color en el fondo del pliegue', 'solo la forma (arcilla): lo que aparece al doblar']
im = Image.new('RGB', (SZ * len(cols), 3 * (SZ + 22) + 26), (20, 20, 24)); dr = ImageDraw.Draw(im)
for j, (t, imgs, _) in enumerate(cols):
    dr.text((j * SZ + 6, 6), t, fill=(255, 255, 255))
    for i, a in enumerate(imgs):
        im.paste(a, (j * SZ, 26 + i * (SZ + 22) + 20))
for i, l in enumerate(labs): dr.text((6, 26 + i * (SZ + 22) + 4), l + ('  (tono %s)' % TONO), fill=(255, 230, 160))
im.save(OUTP); print('ok', OUTP)
