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
# (06/12 21:47 Agustin: "y con el sss una preview") SSS=1: luz de atras (contraluz) en las dos filas; la fila con SSS agrega la luz que
# se corre dentro de la piel (terminador rojizo: difusa por canal, el rojo con la normal mas lisa) y la que ATRAVIESA la mano segun
# el grosor real a lo largo de la vista (profundidad de la cara de atras - la de adelante; rojo 7 mm, verde 2.2, azul 1.3)
src = src.replace("    col = alb * ((amb + 1.1 * dif) * aok)[:, None] + spec[:, None]", """    col = alb * ((amb + 1.1 * dif) * aok)[:, None] + spec[:, None]
    if SSS[0] is not None:
        Lb = np.array([0.45, 0.30, 0.84]); Lb = Rv.T @ (Lb / np.linalg.norm(Lb)); BI = 2.6
        back = np.clip(Nn @ Lb, 0, 1)
        col = col + alb * (BI * back)[:, None]
        if SSS[0]:
            idb, c0, c1 = rasterize(size, size, sp[Fc] * np.array([1, 1, -1.0]), '/tmp/_prevmicb')
            okb = idb[ii] >= 0; fb = Fc[np.maximum(idb[ii], 0)]; wb = np.stack([c0[ii], c1[ii], 1 - c0[ii] - c1[ii]], 1)
            zb = (sp[fb][:, :, 2] * wb).sum(1); zf = it(sp[:, 2:3])[:, 0]; th = np.where(okb, np.abs(zb - zf) * 1000.0, 30.0)
            wr = np.array([0.50, 0.22, 0.10]); gn = n
            Nr = 0.35 * Nn + 0.65 * gn; Nr /= np.linalg.norm(Nr, axis=1, keepdims=True); Ng = 0.7 * Nn + 0.3 * gn; Ng /= np.linalg.norm(Ng, axis=1, keepdims=True)
            nd3 = np.stack([Nr @ Lw, Ng @ Lw, Nn @ Lw], 1); dif3 = np.clip((nd3 + wr) / (1 + wr), 0, 1) ** (1 + wr)
            aok_ = np.asarray(aok) * np.ones(len(alb))
            T = np.exp(-th[:, None] / np.array([5.5, 2.0, 1.2])) * BI * 0.55 * (np.clip((n @ V) * 4.0, 0, 1) * okb)[:, None]
            SSS_TH[0] = th
            col = alb * (amb[:, None] + 1.1 * dif3) * aok_[:, None] + spec[:, None] + alb * (BI * back)[:, None] + np.sqrt(alb) * T * np.array([1.0, 0.55, 0.45])
""")
assert 'SSS[0] is not None' in src
SSS = [None]; SSS_TH = [None]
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
KARR = float(os.environ.get('KARR', '1.0')); ATT = float(os.environ.get('REPOSO', '0.5')) / 1.6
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
        if c[0] != 'e': w = np.asarray(w, np.float32) * (1 + ATT) - ATT   # en reposo los pliegues de flexion quedan a (1 - REPOSO) de lo que trae el escaneo (16:17 Agustin: 'el relajado deberia tener estas arrugas menos notorias')
        C += (ARM[ci] * w).transpose(1, 2, 0) if np.ndim(w) == 0 else (ARM[ci] * w[None]).transpose(1, 2, 0)
    return C * KARR
if os.environ.get('TRANS'):
    FULL = {'index': (80, 95, 65), 'middle': (85, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (25, 55)}
    POSES = [('%s (%d %%)' % (n_, int(a_ * 100)), {k: tuple(x * a_ for x in v) for k, v in FULL.items()}, 'palma') for n_, a_ in (('reposo', 0.0), ('empieza a cerrar', 0.3), ('medio', 0.6), ('apretado', 1.0))]
if os.environ.get('REALES'):   # (06/12 21:43 Agustin: "poses mas reales de las manos y su deformacion") cada dedo con su angulo, separacion y pulgar en oposicion
    POSES = [('colgando al correr', {'index': (14, 24, 12), 'middle': (22, 32, 16), 'ring': (29, 37, 19), 'pinky': (36, 40, 22), 'thumb': (10, 16), 'abd': {'index': 3, 'pinky': 5}, 'op': 12}, 'dorso'),
             ('sosteniendo la pelota', {'index': (26, 30, 18), 'middle': (30, 33, 19), 'ring': (30, 33, 19), 'pinky': (30, 30, 18), 'thumb': (4, 14), 'abd': {'index': 13, 'ring': 9, 'pinky': 20, 'thumb': 22}, 'op': 18}, 'palma'),
             ('pidiendo la pelota (abierta)', {'index': (-6, 4, 2), 'middle': (-9, 3, 2), 'ring': (-7, 5, 3), 'pinky': (-4, 8, 4), 'thumb': (6, 12), 'abd': {'index': 15, 'ring': 11, 'pinky': 24, 'thumb': 16}, 'op': 12}, 'palma'),
             ('pulgar arriba', {'index': (82, 96, 64), 'middle': (86, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (-4, -6), 'abd': {'thumb': 10}, 'op': 8}, 'costado'),
             ('senalando', {'index': (4, 6, 2), 'middle': (72, 88, 52), 'ring': (78, 92, 54), 'pinky': (82, 92, 52), 'thumb': (24, 46), 'op': 42, 'thumb_to': 'middle'}, 'costado'),
             ('apoyada (empujando)', {'index': (-28, 6, -8), 'middle': (-30, 6, -8), 'ring': (-27, 7, -8), 'pinky': (-22, 9, -6), 'thumb': (2, 8), 'abd': {'index': 10, 'ring': 7, 'pinky': 16, 'thumb': 16}, 'op': 6}, 'dorso'),
             ('pinza (acomodando la media)', {'index': (48, 52, 30), 'middle': (34, 40, 22), 'ring': (36, 42, 22), 'pinky': (40, 42, 24), 'thumb': (16, 30), 'abd': {'pinky': 6}, 'op': 52, 'thumb_to': 'index_tip'}, 'costado'),
             ('puno de festejo', {'index': (84, 98, 66), 'middle': (88, 100, 66), 'ring': (90, 102, 62), 'pinky': (94, 102, 60), 'thumb': (30, 60), 'op': 46, 'thumb_to': 'fist'}, 'nudillos')]
if os.environ.get('SOLO'): POSES = [POSES[int(i)] for i in os.environ['SOLO'].split(',')]
ZOOM = float(os.environ.get('ZOOM', '1'))
# ---------------------------------------------------------------- deformacion y musculos (DEF=1)
DEF = os.environ.get('DEF') == '1'
nW = int(wid.max()) + 1; Ew = np.unique(np.sort(wid[E], 1), axis=0); Ew = Ew[Ew[:, 0] != Ew[:, 1]]; degw = np.bincount(Ew.ravel(), minlength=nW).astype(float)
def wavg(A): return np.stack([np.bincount(wid, A[:, i], minlength=nW) for i in range(A.shape[1])], 1) / np.bincount(wid, minlength=nW)[:, None]
def lap(Pw, it=12, lam=0.6):
    for _ in range(it):
        acc = np.zeros_like(Pw); np.add.at(acc, Ew[:, 0], Pw[Ew[:, 1]]); np.add.at(acc, Ew[:, 1], Pw[Ew[:, 0]]); Pw = Pw + lam * (acc / np.maximum(degw, 1)[:, None] - Pw)
    return Pw
P0w = wavg(hs.P); D0 = P0w - lap(P0w)                      # detalle de reposo (lo que el suavizado quita)
def vert_rot(Mn):
    """rotacion mezclada por vertice (pesos) -> matriz ortonormal por SVD"""
    M = {hs.nm[k]: v for k, v in Mn.items() if k in hs.nm}; Rv = np.zeros((len(hs.P), 3, 3))
    for b in range(hs.W.shape[1]):
        w = hs.W[:, b]
        if not (w > 0).any(): continue
        Rv += w[:, None, None] * M.get(b, (np.eye(3), 0))[0][None]
    U, _, Vt = np.linalg.svd(Rv); return U @ Vt
def normals(Pv):
    f = hs.faces; fn = np.cross(Pv[f[:, 1]] - Pv[f[:, 0]], Pv[f[:, 2]] - Pv[f[:, 0]]); nw = np.zeros((nW, 3))
    for k in range(3): np.add.at(nw, wid[f[:, k]], fn)
    n = nw[wid]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
Jt = H['J']; wr = H['wrist']; nP0 = hs.N @ palm
def blob(c, sig): return np.exp(-0.5 * (np.linalg.norm(hs.P - c, axis=1) / sig) ** 2)
tj = Jt['thumb']['joints']; mcp = {f: Jt[f]['joints'][0] for f in ('index', 'middle', 'ring', 'pinky')}
palmar = np.clip((nP0 + 0.2) / 0.6, 0, 1); dorsal = np.clip((-nP0 + 0.1) / 0.6, 0, 1)
MUS = dict(tenar=blob(0.5 * (tj[0] + tj[1]) + 0.006 * palm, 0.013) * palmar,
           hipotenar=blob(wr + 0.5 * (mcp['pinky'] - wr) + 0.004 * palm, 0.013) * palmar,
           interoseo=blob(0.5 * (tj[1] + mcp['index']) - 0.004 * palm, 0.010) * dorsal)
# tendones extensores: del centro de la muneca a cada nudillo, del lado del dorso (linea fina)
def seg_d(a, b):
    ab = b - a; t = np.clip(((hs.P - a) @ ab) / (ab @ ab), 0.12, 0.92); return np.linalg.norm(hs.P - (a + np.outer(t, ab)), axis=1)
MUS['tendones'] = np.max([np.exp(-0.5 * (seg_d(wr - 0.004 * palm, mcp[f] - 0.006 * palm) / 0.0028) ** 2) for f in mcp], 0) * dorsal
def deform(Pp, Np, Mn, ang):
    if ang is None: ang = {'index': (18, 22, 12), 'middle': (20, 24, 12), 'ring': (22, 26, 12), 'pinky': (24, 26, 12), 'thumb': (8, 12)}
    # 1. volumen: la malla suavizada + el detalle de reposo girado con el hueso (delta mush): los nudillos no se hunden ni se afinan
    Pw = wavg(Pp); Rv = vert_rot(Mn); Rw = np.zeros((nW, 3, 3)); np.add.at(Rw, wid, Rv); U, _, Vt = np.linalg.svd(Rw); Rw = U @ Vt
    Pd = lap(Pw) + np.einsum('nij,nj->ni', Rw, D0)
    Pn = Pd[wid]; Nn = normals(Pn); sg_ = np.sign((Nn * Np).sum()); Nn = Nn * sg_
    # 2. musculos: abultan segun la pose
    fist = float(np.clip(np.mean([ang[f][0] for f in ('index', 'middle', 'ring', 'pinky')]) / 80.0, 0, 1)); thf = float(np.clip(ang['thumb'][0] / 25.0, 0, 1))
    ext = float(np.clip(-np.mean([ang[f][0] for f in ('index', 'middle', 'ring', 'pinky')]) / 22.0, 0, 1))
    amt = 0.0030 * MUS['tenar'] * max(thf, 0.6 * fist) + 0.0022 * MUS['hipotenar'] * fist + 0.0022 * MUS['interoseo'] * thf + 0.0011 * MUS['tendones'] * (ext + 0.25 * (1 - fist)) - 0.0005 * MUS['tendones'] * fist
    g_ = np.bincount(wid, amt, minlength=nW) / np.bincount(wid, minlength=nW)
    Pn = Pn + Nn * g_[wid][:, None]; return Pn, normals(Pn) * sg_
def thumb_solve(ang):
    """(06/12 21:47 Agustin: 'el pulgar se ve raro') el pulgar se busca: la yema tiene que llegar a un punto de la pose (sobre la falange
    media del indice y del medio en el puno, la yema del indice en la pinza), 1 cm por fuera de la piel; se prueban oposicion /
    separacion / flexion de sus 2 articulaciones y se queda la que llega con menos giro."""
    to = ang.get('thumb_to')
    if not to: return ang
    J = H['J']; M0 = pose_mats(H, 1.0, dict(ang, thumb=(0, 0), op=0, abd=dict(ang.get('abd', {}), thumb=0)))
    def at(f, k, p): R, t = M0.get(J[f]['ids'][k], (np.eye(3), np.zeros(3))); return R @ p + t
    def midph(f): js = J[f]['joints']; return at(f, 2, 0.5 * (js[1] + js[2]))
    pc = 0.5 * (H['wrist'] + J['middle']['joints'][0]) + 0.02 * palm
    if to == 'fist': tg = 0.6 * midph('index') + 0.4 * midph('middle'); off = 0.011
    elif to == 'middle': tg = midph('middle'); off = 0.011
    else: tg = at('index', 3, J['index']['tip']); off = 0.007
    if to == 'index_tip': tg = tg + off * (J['thumb']['joints'][0] - tg) / np.linalg.norm(J['thumb']['joints'][0] - tg)
    else: tg = tg + off * (tg - pc) / np.linalg.norm(tg - pc)
    tid = J['thumb']['ids'][-1]; tip = J['thumb']['tip']; best = None
    for op in range(0, 91, 10):
        for ab in range(-20, 21, 10):
            for a0 in range(0, 51, 10):
                for a1 in range(0, 71, 10):
                    R, t = pose_mats(H, 1.0, dict(ang, thumb=(a0, a1), op=op, abd=dict(ang.get('abd', {}), thumb=ab)))[tid]
                    e = np.linalg.norm(R @ tip + t - tg) * 1000 + 0.02 * (op + 2 * abs(ab) + a0 + 0.5 * a1)
                    if best is None or e < best[0]: best = (e, op, ab, a0, a1)
    print('pulgar ->', to, 'error+costo %.1f  op %d abd %d mcp %d ip %d' % best)
    return dict(ang, thumb=(best[3], best[4]), op=best[1], abd=dict(ang.get('abd', {}), thumb=best[2]))
rel = relaxed(HP, '/mnt/project-files/manos/datos_shader/pes_hand_l.dds', 0.55)
dom = hs.W.argmax(1)
cols = []
for title, ang, view in POSES:
    view = os.environ.get('VISTA', view)
    if ang is not None and os.environ.get('THUMB'):
        t_ = [float(x) for x in os.environ['THUMB'].split(',')]; ang = dict(ang, thumb=(t_[0], t_[1]), op=t_[2], abd=dict(ang.get('abd', {}), thumb=t_[3]))
    if ang is not None and os.environ.get('OPK'): ang = dict(ang, op=ang.get('op', 0) * float(os.environ['OPK']) + float(os.environ.get('OPA', '0')))
    if ang is not None and not os.environ.get('THUMB'): ang = thumb_solve(ang)
    Mn = rel if ang is None else {names[k]: v for k, v in pose_mats(H, 1.0, ang).items()}
    Pp, Np, Tp = hs.posed(Mn); s = strain(Pp)
    CA = arr_map(ang)
    Plbs, Nlbs = Pp, Np
    if DEF:
        Pp, Np = deform(Pp, Np, Mn, ang); Tp = np.concatenate([Tp[:, :3] - Np * (Tp[:, :3] * Np).sum(1, keepdims=True), Tp[:, 3:4]], 1)
    # volumen: la malla se mueve con la altura suavizada (los rollos de piel abultan de verdad; lo fino queda en el normal)
    hs_ = gaussian_filter(CA[..., 0], 5.0); hv = sample(hs_[..., None], hs.UV[:, 0], hs.UV[:, 1])[:, 0]
    gv = np.bincount(wid, hv) / np.bincount(wid); Pvol = Pp + Np * gv[wid][:, None] * 1.6
    # peso cerca del borde entre huesos: hay borde si algun vecino tiene otro hueso dominante
    edge = np.zeros(len(hs.P)); d_ = dom[E[:, 0]] != dom[E[:, 1]]; np.add.at(edge, E[d_, 0], 1); np.add.at(edge, E[d_, 1], 1); edge = (edge > 0).astype(float)
    part = (Plbs, Nlbs, Tp, hs.UV, hs.faces, hs.P, hs.N, hs.T); partv = (Pvol, Np, Tp, hs.UV, hs.faces, hs.P, hs.N, hs.T)
    if view == 'dorso': R = look(palm - 0.2 * up)
    elif view == 'nudillos': R = look(palm * 0.7 - up * 0.7 + lat * 0.2)
    elif view == 'palma': R = look(-palm - 0.3 * up)
    else: R = look(lat * 0.9 + palm * 0.3 - 0.2 * up)
    q = Pp @ R.T; c = 0.5 * (q.min(0) + q.max(0)); sc = 0.92 * SZ / max(np.ptp(q[:, 0]), np.ptp(q[:, 1])) * ZOOM
    L = (-0.6, 0.45, -0.6)
    imgs = []
    for mode in ((1, 3) if os.environ.get('SSS') else (0, 1, 2)):
        SSS[0] = None if not os.environ.get('SSS') else (mode == 3)
        mode = 1 if mode == 3 else mode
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
if os.environ.get('SSS'): labs_ = ['a contraluz, SIN luz dentro de la piel (deformacion y arrugas nuevas)', 'a contraluz, CON SSS: terminador rojizo + luz que atraviesa segun el grosor']
labs = ['como hoy en el juego', 'con arrugas de flexion: volumen + relieve + color en el fondo del pliegue', 'solo la forma (arcilla): lo que aparece al doblar']
if os.environ.get('SSS'): labs = labs_
im = Image.new('RGB', (SZ * len(cols), len(labs) * (SZ + 22) + 26), (20, 20, 24)); dr = ImageDraw.Draw(im)
for j, (t, imgs, _) in enumerate(cols):
    dr.text((j * SZ + 6, 6), t, fill=(255, 255, 255))
    for i, a in enumerate(imgs):
        im.paste(a, (j * SZ, 26 + i * (SZ + 22) + 20))
for i, l in enumerate(labs): dr.text((6, 26 + i * (SZ + 22) + 4), l + ('  (tono %s)' % TONO), fill=(255, 230, 160))
im.save(OUTP); print('ok', OUTP)
