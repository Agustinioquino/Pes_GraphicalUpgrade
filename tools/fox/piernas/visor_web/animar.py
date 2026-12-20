# (19/12 noche, Agustin: "podrias mostrarme como se veria cargando un gani de correr, y con opciones para reproducir en camara lenta
# en el visor") clips de partido del juego (common/anime/FoxAnim/Body/body_anime_fileN.mtar de dt13_all.cpk: walk_1_1, run_N_N ...)
# -> matrices de piel por cuadro para cada hueso de las mallas del visor (piernas, medias, short, torso, brazos).
#
# Como se pasa el clip a las mallas (retarget):
#   - el clip trae giros LOCALES de los 20 huesos de body_anim_skel.ask (reposo = identidad, piernas rectas, brazos en T) y el lugar
#     de la raiz / cadera (gani_cuerpo.Base / fk, mismo lector que los .gani del Motor).
#   - las mallas estan en su pose de armado (body.skl: piernas abiertas ~7 grados, brazos a 45 grados). Por hueso: C = giro minimo
#     que lleva el hueso de la malla (articulacion -> hija) al del esqueleto del clip; giro en el mundo W = Q_clip * C.
#   - las articulaciones se encadenan con los largos de la MALLA (no se estira nada): J_hijo = J_padre + W_padre (B_hijo - B_padre).
#   - huesos auxiliares de Konami (dsk_knee, dsk_elbow, dsk_deltoid ...) = mitad de giro entre los dos huesos que unen.
#   - en el sitio (cinta): se saca el avance horizontal de la raiz, queda el sube y baja.
# Uso: animar.py <carpeta con clips .gani> <salida anim.json> nombre=archivo[:fuerza de la tension] ...   (HUESOS=json de armar_datos.py)
import sys, os, json, math, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import gani_cuerpo as GB

BIND = {   # articulaciones de la pose de armado de las mallas (body.skl, lado izquierdo = +x)
    'root': (0, 1.0961, 0), 'hips': (0, 1.0961, 0), 'pelvis': (0, 0.992, -0.0184),
    'thighA': (0.090, 0.960, 0.053), 'kneeA': (0.141, 0.543, 0.088), 'footA': (0.194, 0.107, 0.041),
    'spine': (0, 1.0961, 0), 'chest': (0, 1.263, 0.0138), 'neck': (0, 1.532, 0.033), 'head': (0, 1.640, 0.054), 'headc': (0, 1.73, 0.08),
    'clavL': (0.1051, 1.467, 0.033), 'uarmL': (0.195, 1.467, 0.033), 'farmL': (0.399, 1.262, 0.014), 'handL': (0.603, 1.064, 0.070),
}
for k in list(BIND):
    if k.endswith('A'): BIND[k[:-1] + 'B'] = (-BIND[k][0],) + tuple(BIND[k][1:])
    if k.endswith('L'): BIND[k[:-1] + 'R'] = (-BIND[k][0],) + tuple(BIND[k][1:])
HIJO = {'thighA': 'kneeA', 'kneeA': 'footA', 'thighB': 'kneeB', 'kneeB': 'footB', 'clavL': 'uarmL', 'uarmL': 'farmL', 'farmL': 'handL',
        'clavR': 'uarmR', 'uarmR': 'farmR', 'farmR': 'handR'}

def q2m(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
def rot_min(a, b):
    a = np.asarray(a, float) / np.linalg.norm(a); b = np.asarray(b, float) / np.linalg.norm(b)
    v = np.cross(a, b); c = float(a @ b); s = np.linalg.norm(v)
    if s < 1e-9: return np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c) / (s * s))
def slerp_m(A, B, t):
    from scipy.spatial.transform import Rotation as R, Slerp
    return Slerp([0, 1], R.from_matrix([A, B]))([t]).as_matrix()[0]

def mapa(nombre):
    """hueso de malla -> (hueso, None, 0) o mitad de giro (padre, hijo, t) con pivote en la articulacion del hijo"""
    n = nombre; s = 'A' if n.endswith('_l') else 'B'; S = 'L' if n.endswith('_l') else 'R'
    if n == 'dsk_hip': return ('pelvis', None, 0)
    if n in ('sk_thigh_l', 'sk_thigh_r') or n.startswith('dsk_thigh'): return ('thigh' + s, None, 0)
    if n in ('sk_leg_l', 'sk_leg_r') or n.startswith('dsk_leg'): return ('knee' + s, None, 0)
    if n.startswith('sk_foot') or n.startswith('dsk_foot'): return ('foot' + s, None, 0)
    if n.startswith('dsk_knee'): return ('thigh' + s, 'knee' + s, 0.5)
    if n.startswith('dsk_hip_'): return ('pelvis', 'thigh' + s, 0.2)    # (19/12 22:24) faldon de la camiseta y cadera: con 0.5 el muslo arrastraba el faldon y se abria sobre el short
    # (19/12 20:27, Agustin: "hacer que el short siga las piernas como pasa en el juego") los huesos del ruedo del short (dsk_hem_*)
    # iban fijos a la pelvis: el short quedaba quieto y el muslo lo atravesaba. Ahora giran con el muslo alrededor de la cadera:
    # adelante casi todo (el muslo lo empuja al subir), atras menos (cuelga). Es una aproximacion: en el juego los mueve su
    # sistema de huesos guiados y la tela.
    if n.startswith('dsk_pants'): return ('pelvis', 'thigh' + s, 0.50)
    if n.startswith('dsk_hem_f'): return ('pelvis', 'thigh' + s, 1.0)
    if n.startswith('dsk_hem_ba'): return ('pelvis', 'thigh' + s, 0.70)
    if n.startswith('dsk_hem'): return ('pelvis', 'thigh' + s, 0.92)   # (19/12 21:53 Agustin: "el short no acompaña": mas siguimiento)
    if n in ('sk_belly', 'dsk_back', 'dsk_belly_scale') or n.startswith('dsk_belly'): return ('spine', None, 0)
    if n in ('dsk_scm', 'dsk_neckback'): return ('chest', 'neck', 0.5)
    if n == 'sk_chest' or n.split('_')[1] in ('sternum', 'pectoralis', 'scapula', 'trapezius', 'collar'): return ('chest', None, 0)
    if n == 'sk_neck': return ('neck', None, 0)
    if n.startswith('dsk_clavicle'): return ('clav' + S, None, 0)
    if n.startswith('dsk_sleeve_0'): return ('clav' + S, 'uarm' + S, 0.85)    # borde de la manga: casi todo con el brazo
    if n.split('_')[1] in ('deltoid', 'underarm', 'sleeve') or n.startswith('dsk_upperarm_skin'): return ('clav' + S, 'uarm' + S, 0.5)
    if n.startswith('sk_upperarm') or n.startswith('dsk_upperarm'): return ('uarm' + S, None, 0)
    if n.startswith('dsk_elbow'): return ('uarm' + S, 'farm' + S, 0.5)
    if n.startswith('sk_forearm') or n.startswith('dsk_forearm'): return ('farm' + S, None, 0)
    if n.startswith('dsk_wrist'): return ('farm' + S, 'hand' + S, 0.5)
    if n.startswith('sk_hand'): return ('hand' + S, None, 0)
    if n not in _avisados: print('hueso sin mapa (va al torso):', n); _avisados.add(n)
    return ('spine', None, 0)
_avisados = set()

# reposo del clip (giros identidad) para las correcciones C
A0 = GB.fk({}, (0, 0, 0), (0, 0, 0)); APOS = {b: np.array(A0[b][0]) for b in GB.ORDER}
CORR = {b: (rot_min(np.subtract(BIND[HIJO[b]], BIND[b]), APOS[HIJO[b]] - APOS[b]) if b in HIJO else np.eye(3)) for b in GB.ORDER}
CORR['footA'] = CORR['kneeA']; CORR['footB'] = CORR['kneeB']   # el pie sigue a la canilla (sin hijo para medir)

def pose(rot, rootp, hipsp):
    F = GB.fk(rot, rootp, hipsp); W = {}; J = {}
    for b in GB.ORDER:
        p = GB.S[b][0]
        W[b] = q2m(F[b][1]) @ CORR[b]
        J[b] = np.array(F[b][0]) if p is None or b == 'hips' else J[p] + W[p] @ (np.array(BIND[b]) - np.array(BIND[p]))
    return W, J

# (19/12 21:2x) el short con las reglas del juego: restricciones_short.py (leido del exe por el hilo de decompilacion) arma los huesos
# del ruedo (dsk_hem_*) y del short (dsk_pants_*) con las restricciones de PES (HemConstraint, HemFx, HemIx, HemBax, HemODelay, Pants)
# a partir del muslo y la rodilla de cada cuadro. Modo 'delta': en reposo el short queda exacto y se suma lo que cambia la formula.
# SHORT_RS=0 vuelve a la aproximacion vieja (mitad de giro del muslo).
RS = None
if os.environ.get('SHORT_RS', '1') == '1':
    try:
        import restricciones_short as _RS
        _L = {'dsk_hem': (0.0900, 0.95998, 0.05290), 'dsk_hem_o': (0.19905, 0.86796, 0.06150), 'dsk_hem_f': (0.09335, 0.86539, 0.18625),
              'dsk_hem_i': (-0.00160, 0.79321, 0.06736), 'dsk_hem_ba': (0.10713, 0.85167, -0.05846), 'dsk_pants': (0.07570, 1.02853, 0.16227)}
        _L['dsk_hem_o_fake'] = _L['dsk_hem_o']; _L['dsk_hem_i_fake'] = _L['dsk_hem_i']      # lugares del short de Konami (pants_001 / pants_in_sub)
        _lug = {f'{n}_{s_}': (x * sg, y, z) for s_, sg in (('l', 1), ('r', -1)) for n, (x, y, z) in _L.items()}
        # (19/12 21:5x, Agustin: "el short no acompaña las animaciones ... que acompañe como lo hace en el juego") la formula del exe
        # separa el giro del muslo en "apuntar" (entero) y "torcer sobre el eje X del hueso" (a la mitad). Con ejes de reposo identidad
        # el X era el costado del modelo y levantar el muslo contaba como torsion = el ruedo seguia la mitad (30 / 60 / 90 grados de
        # muslo -> 15 / 33 / 54 del ruedo). Con el X a lo largo del hueso (muslo -> rodilla, rodilla -> pie; lo que pide la constante
        # de 15.5 cm sobre X de dsk_hem_i y el "rodilla_z + 75") el ruedo sigue 30 / 64 / 99. SHORT_EJES=0 = ejes identidad.
        def _eje(a, b):
            ex = _RS.unit(tuple(b[i] - a[i] for i in range(3))); ey = _RS.unit(tuple(_RS.Z[i] - _RS.dot(_RS.Z, ex) * ex[i] for i in range(3)))
            ez = _RS.cross(ex, ey); return _RS.mat2q([[ex[0], ey[0], ez[0]], [ex[1], ey[1], ez[1]], [ex[2], ey[2], ez[2]]])
        EJ = {}
        if os.environ.get('SHORT_EJES', '1') == '1':
            for s_, k_ in (('l', 'A'), ('r', 'B')):
                EJ[f'sk_thigh_{s_}'] = _eje(BIND['thigh' + k_], BIND['knee' + k_]); EJ[f'sk_leg_{s_}'] = _eje(BIND['knee' + k_], BIND['foot' + k_])
        RS = _RS.Short(_RS.reposo_visor(BIND, _lug), ejes_juego=EJ); RS_MOD = _RS
    except Exception as e:
        print('restricciones_short no disponible, short aproximado:', e)

# (20/12 00:3x) la remera y los auxiliares de la pierna con las reglas del juego: restricciones_remera.py (hilo de decompilacion,
# 3y8oie 9f01c60a: BackConstraint, Deltoid, Sleeve, Trapezius, Collar, Clavicle, Rib, Underarm, Pect, Scapula, Belly*, Hip, Knee,
# Kneeback, Leg, ThighMain, Thigh). Lugares y ejes de reposo de cada dsk_* = body.skl (las mallas los traen en 0; el skl trae la
# matriz de armado de cada hueso: X a lo largo, Y adelante, igual que pide la formula). Reemplaza la mitad de giro de mapa() y mi
# aproximacion de dsk_knee. REMERA_RS=0 = lo viejo.
RR = None; RR_SET = set()
SKL = os.environ.get('BODY_SKL', '/home/user/w/piernas/fpk/body.skl')
def leer_skl(path):
    import struct
    d = open(path, 'rb').read(); hdr, n, rec = struct.unpack_from('<3I', d, 0); out = {}
    for i in range(n):
        o = hdr + i * rec; no, par = struct.unpack_from('<Ii', d, o); f = struct.unpack_from('<12f', d, o + 8)
        nm = d[no:d.index(b'\0', no)].decode()
        out[nm] = ([[f[0], f[1], f[2]], [f[4], f[5], f[6]], [f[8], f[9], f[10]]], (f[3], f[7], f[11]))
    return out
if os.environ.get('REMERA_RS', '1') == '1':
    try:
        import restricciones_remera as _RR
        _sk = leer_skl(SKL)
        _lugR = {h: _sk[h][1] for h in _RR.ORDEN if h in _sk}
        _c0 = _RR.reposo_visor(BIND)
        _r0 = _RR.Remera(_c0, _lugR)
        _M0 = _r0._rig(_r0.cuadro0)
        _qs = {h: _RR.mat2q(_sk[h][0]) for h in _RR.ORDEN if h in _sk}
        _EJR = {}
        for h in _RR.ORDEN:
            if h not in _qs: continue
            pad = _RR.PADRE[h]
            bq = _M0[pad].q if pad in _M0 else _qs.get(pad, _r0.R[pad].q)
            _EJR[h] = _RR.qn(_RR.qm(_RR.qi(bq), _qs[h]))
        RR = _RR.Remera(_c0, _lugR, ejes_juego=_EJR); RR_MOD = _RR; RR_SET = set(_RR.HUESOS_SALIDA)
    except Exception as e:
        import traceback; traceback.print_exc(); print('restricciones_remera no disponible, remera aproximada:', e)

def matrices(huesos, W, J):
    out = []
    Mr = RR.matrices(RR.pose(RR_MOD.desde_visor(W, J))) if RR is not None and any(h in RR_SET for h in huesos) else {}
    for h in huesos:
        if h in Mr: out.append(np.asarray(Mr[h], float).reshape(3, 4)); continue
        if h.startswith('csk_'): out.append(np.hstack([np.eye(3), np.zeros((3, 1))])); continue
        a, c, t = mapa(h)
        if c is None: R_ = W[a]; piv = a
        else: R_ = slerp_m(W[a], W[c], t); piv = c
        tr = J[piv] - R_ @ np.array(BIND[piv])
        out.append(np.hstack([R_, tr[:, None]]))
    return tela(huesos, np.array(out), W, J)   # (n, 3, 4)

# (20/12 01:2x) pierna del short del kit (pants_0NN): va pesada a huesos de TELA csk_NN_k (pants_cloth.skl: 14 columnas alrededor de la
# pierna x 4 filas; en el juego los mueve la simulacion de tela). Aproximacion del visor = tela quieta: cada csk sigue a los huesos del
# ruedo de su lado (dsk_hem_f / o / ba / i) segun la distancia en reposo (1 / d^2). Con el short del exe, igual sobre esas matrices.
CSK = {}
try:
    _sk2 = leer_skl(os.environ.get('PANTS_SKL', '/home/user/w/pants35/Asset/model/character/uniform/cloth/#Win/pants_cloth.skl'))
    _BD = os.environ.get('BODY_SKL', '/home/user/w/piernas/fpk/body.skl'); _skb = leer_skl(_BD)
    for _h, (_r, _t) in _sk2.items():
        if not _h.startswith('csk_'): continue
        _s = 'l' if _t[0] > 0 else 'r'; _hs = ['dsk_hem_%s_%s' % (n_, _s) for n_ in ('f', 'o', 'ba', 'i')]
        _w = np.array([1.0 / (np.sum((np.array(_t) - np.array(_skb[h_][1])) ** 2) + 1e-4) for h_ in _hs]); CSK[_h] = (_hs, _w / _w.sum())
except Exception as e:
    print('sin huesos de tela del short:', e)
# la tela del juego choca con el muslo (no lo deja pasar): en el visor cada csk va TELA_MUSLO con el muslo y el resto con el ruedo
TELA_MUSLO = float(os.environ.get('TELA_MUSLO', '0.6'))
def tela(huesos, M, W=None, J=None):
    ix = {h: i for i, h in enumerate(huesos)}
    for h, (hs, w) in CSK.items():
        if h in ix and all(h_ in ix for h_ in hs):
            m_ = sum(w_ * M[ix[h_]] for h_, w_ in zip(hs, w))
            if W is not None and TELA_MUSLO > 0:
                b = 'thighA' if h in CSK_L else 'thighB'; mt = np.hstack([W[b], (J[b] - W[b] @ np.array(BIND[b]))[:, None]])
                m_ = (1 - TELA_MUSLO) * m_ + TELA_MUSLO * mt
            M[ix[h]] = m_
    return M
CSK_L = {h for h, (hs, w) in CSK.items() if hs[0].endswith('_l')}
SHORT_IDX = lambda huesos: [i for i, h in enumerate(huesos) if h.startswith('dsk_hem') or h.startswith('dsk_pants') or h.startswith('csk_')]
def short_rs(huesos, W, J):
    """(19/12 21:5x) los huesos del short con las reglas del exe, aparte: el visor elige (Agustin vio que el short con las reglas del
    juego deja pasar mas el muslo; por defecto queda la aproximacion vieja y esto es una opcion)"""
    c = RS_MOD.desde_visor(W, J)
    for h, e in EJ.items(): c[h] = (RS_MOD.qm(c[h][0], e), c[h][1])      # giro del cuadro en los ejes del hueso
    Ms = RS.matrices(RS.pose(c))
    return tela(huesos, np.array([np.asarray(Ms[h], float).reshape(3, 4) if h in Ms else np.hstack([np.eye(3), np.zeros((3, 1))]) for h in huesos]), W, J)

def clip(path, huesos, fuerza=1.0):
    B = GB.Base(open(path, 'rb').read()); n = B.n
    geo = []
    r0 = np.array(B.root[0])
    M = []; MS = []; pies = []
    for f in range(n + 1):
        rp = np.array(B.root[f]); rp = np.array([r0[0], rp[1], r0[2]])      # cinta: sin avance horizontal
        W, J = pose(B.rot[f], rp, B.hips[f]); M.append(matrices(huesos, W, J))
        if RS is not None: MS.append(short_rs([huesos[i] for i in SHORT_IDX(huesos)], W, J))
        pies.append([J['footA'][1], J['footB'][1], J['kneeA'][1], J['kneeB'][1]])
        for s_ in 'AB':
            th, kn, ft = J['thigh' + s_], J['knee' + s_], J['foot' + s_]
            a_, b_ = kn - th, ft - kn; flex = np.degrees(np.arccos(np.clip(a_ @ b_ / (np.linalg.norm(a_) * np.linalg.norm(b_)), -1, 1)))
            geo.append([ft[1], ft[2] - J['pelvis'][2], flex])
    M = np.array(M); pies = np.array(pies); geo = np.array(geo).reshape(n + 1, 2, 3)
    # activacion de cada grupo por pierna segun el paso (para la tension automatica del visor; no sale del juego):
    #   apoyo = tobillo cerca del piso. cuadriceps: sostiene en el apoyo y estira la rodilla al final del vuelo; isquios: frenan la
    #   pierna adelantada antes de pisar, empujan al principio del apoyo y doblan la rodilla en el vuelo; gemelo: empuje del despegue
    sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    ymin = geo[:, :, 0].min(); act = np.zeros((n + 1, 6))
    for k in (0, 1):
        y, dz, fl = geo[:, k, 0], geo[:, k, 1], geo[:, k, 2]
        apoyo = 1 - sm(0.015, 0.075, y - ymin); atras = sm(0.0, 0.22, -dz); adel = sm(0.05, 0.30, dz)
        q = 0.12 + 0.88 * apoyo * (1 - 0.35 * atras) + 0.30 * adel * (1 - apoyo) * (1 - sm(40, 90, fl))
        h = 0.12 + 0.55 * adel * (1 - apoyo) + 0.50 * apoyo * (1 - atras) + 0.35 * sm(70, 125, fl)
        c = 0.10 + 0.25 * apoyo + 0.75 * apoyo * sm(-0.06, 0.16, -dz)
        act[:, 3 * k:3 * k + 3] = np.clip(np.stack([q, h, c], 1), 0, 1)
    from scipy.ndimage import gaussian_filter1d
    act[:-1] = gaussian_filter1d(act[:-1], 0.8, axis=0, mode='wrap'); act[-1] = act[0]
    clip.act = act * fuerza
    # el piso: el tobillo mas bajo del clip queda a la altura del reposo (0.107)
    dy = 0.107 - pies[:, :2].min(); M[:, :, 1, 3] += dy
    clip.MS = None
    if MS: MS = np.array(MS); MS[:, :, 1, 3] += dy; clip.MS = MS
    return M, n, pies + dy

if __name__ == '__main__':
    carpeta, salida = sys.argv[1], sys.argv[2]
    huesos = json.load(open(os.environ.get('HUESOS', '/tmp/uv/huesos_visor.json')))
    res = {'huesos': huesos, 'clips': {}}
    for arg in sys.argv[3:]:
        nombre, arch = arg.split('='); arch, fz = (arch.split(':') + ['1'])[:2]
        M, n, pies = clip(os.path.join(carpeta, arch), huesos, float(fz))
        res['clips'][nombre] = {'fps': 30, 'cuadros': n, 'M': np.round(M.reshape(-1), 5).tolist(), 'act': np.round(clip.act, 3).tolist()}
        if clip.MS is not None: res['clips'][nombre]['MS'] = np.round(clip.MS.reshape(-1), 5).tolist(); res['short_idx'] = SHORT_IDX(huesos)
        print('  vuelta del clip: diferencia ultimo - primero %.4f' % np.abs(M[-1] - M[0]).max(), ' act max', np.round(clip.act.max(0), 2))
        print(nombre, arch, 'cuadros', n, 'tobillo min %.3f max %.3f' % (pies[:, :2].min(), pies[:, :2].max()))
    json.dump(res, open(salida, 'w'), separators=(',', ':'))
