# PES21 FX (21/12 q6o44g) BARBA, CEJAS, PESTANAS Y PELUSA SIGUIENDO UNA ANIMACION FACIAL REAL DEL JUEGO (vista previa, no es el juego).
# Agustin 21/12 02:29: "mostrame como deberian seguir estos pelos con una animacion facial real del juego".
# - Gesto: un .gani de cara de Konami (Face/Animations, p. ej. pain_brwtrb_shut_eyhc_hard: dolor, cejas fruncidas, ojos apretados),
#   leido con gani_cara.py + face_anim_skel.ask + face_skel.frig (lo mismo que usa tools/vista_juego.py).
# - Huesos de la cara (skf_*): reposo = lugar del hueso en el fmdl y giro de la cara (R_FACE); pose = cadena del .ask con el giro / lugar
#   del clip. Piel: face_high.fmdl con SUS pesos (4 por vertice). Hebras (barba, cejas, pestanas, pelusa, nuca, pelo): con los pesos W que
#   build3 escribe en el hair_high.fmdl (los mismos que usa el juego), asi se ve EXACTAMENTE como las seguiria el juego. Las tarjetas alfa
#   viejas de la cara siguen el corrimiento de la piel mas cercana.
# Uso: STR=... FILL=... FACETEX=... PORES=1 python cara_anim26.py salida_dir PW gesto.gani [fps=12] [parte] [total]
import sys, os, time, numpy as np
os.environ.setdefault('SINCAP', '1')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox')
import prev4, fmdl, gani_cara as GC, gani_cuerpo as G
from scipy.spatial import cKDTree
from PIL import Image
OUT, PW, GANI = sys.argv[1], int(sys.argv[2]), sys.argv[3]; FPS = float(sys.argv[4]) if len(sys.argv) > 4 else 12.0
PART = int(sys.argv[5]) if len(sys.argv) > 5 else 0; TOT = int(sys.argv[6]) if len(sys.argv) > 6 else 1
os.makedirs(OUT, exist_ok=True); D = '/mnt/project-files/face/gani/'
ASK = GC.leer_ask(open(D + 'face_anim_skel.ask', 'rb').read())['huesos']; FASK = [b['nombre'] for b in ASK]; FPAR = [b['padre'] for b in ASK]
FRIG = GC.leer_frig(open(D + 'face_skel.frig', 'rb').read())
R_FACE = np.array([[0, 0, -1], [1, 0, 0], [0, -1, 0]], float)
def qmat(q):
    x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
# ---- clip (como vista_juego.Clip)
g = open(GANI, 'rb').read(); Gn = GC.leer_gani(g); NFR = max(1, Gn['cuadros']); cm = GC.mapa_canales(FRIG['unidades'], Gn['canales']); TR = {}
for c in Gn['canales']:
    if c['indice'] not in cm: continue
    _, bi = cm[c['indice']]
    if bi < 0: continue
    data = g[c['off']:c['off'] + c['size']]; e = TR.setdefault(FASK[bi], [[], []])
    if c['bits'] == 16: e[1] = [(f, np.array(v) / 100.0) for f, v in GC.claves_pos(data)]
    else:
        prev = None
        for f, v, sg in GC.claves_rot(data, c['bits']):
            q = np.array(GC.quat(v, sg))
            if prev is not None and np.dot(prev, q) < 0: q = -q
            prev = q; e[0].append((f, q))
def interp(K, fr, rot):
    if fr <= K[0][0] or len(K) == 1: return K[0][1]
    for (f0, a), (f1, b) in zip(K, K[1:]):
        if fr <= f1:
            t = (fr - f0) / float(max(1, f1 - f0)); return np.array(G.qslerp(tuple(a), tuple(b), t)) if rot else a + (b - a) * t
    return K[-1][1]
# ---- reposo de los huesos (fmdl del pelo: tiene todos los skf_ con su lugar en el mundo)
HF = fmdl.Fmdl('/tmp/mr/orig/hair_high.fmdl'); FF = fmdl.Fmdl('/tmp/mr/orig/face_high.fmdl')
WB = {b['name']: np.array(b['world'][:3], float) for b in HF.bones}; WB.update({b['name']: np.array(b['world'][:3], float) for b in FF.bones})
HEAD = WB['sk_head']
REL = {}
for i, n in enumerate(FASK):
    if i == 0: continue
    pn = FASK[FPAR[i]]; a = WB.get(n); pa = WB.get(pn, HEAD) if FPAR[i] > 0 else HEAD
    REL[n] = (a - pa) if a is not None else R_FACE @ np.array(ASK[i]['pos'])
def pose(fr, wgt=1.0):
    """{hueso: matriz 3x4 (giro, lugar) que lleva el reposo a la pose}"""
    Qw = {FASK[0]: R_FACE}; Pw = {FASK[0]: HEAD}; Pb = {FASK[0]: HEAD}; out = {}
    for i, n in enumerate(FASK):
        if i == 0 or n not in REL: continue
        pn = FASK[FPAR[i]]; R_, P_ = TR.get(n, ([], []))
        ql = interp(R_, fr, True) if R_ else np.array([0, 0, 0, 1.0]); pl = interp(P_, fr, False) if P_ else np.zeros(3)
        # (21/12) parpados: el giro del clip se aplica al reves que el resto de los huesos. Comprobado con add_eyeblink_single.gani
        # (parpadeo): arriba +25 grados en z y abajo -5; con la cuenta comun el parpado de arriba SUBIA 4 mm (el ojo se abria al
        # parpadear). Invertido, los dos parpados se juntan. La mandibula con la cuenta comun si abre hacia abajo (no se toca).
        if 'eyelid' in n and os.environ.get('PARPADO_COMUN') != '1': ql = ql * np.array([-1, -1, -1, 1.0])
        if wgt < 1.0: ql = np.array(G.qslerp((0, 0, 0, 1.0), tuple(ql), wgt)); pl = pl * wgt          # entra / sale del gesto desde la cara neutra (base_normal = reposo)
        Pw[n] = Pw[pn] + Qw[pn] @ (R_FACE.T @ REL[n] + pl); Qw[n] = Qw[pn] @ qmat(ql); Pb[n] = Pb[pn] + REL[n]
        Rd = Qw[n] @ R_FACE.T; out[n] = (Rd, Pw[n] - Rd @ Pb[n])
    return out
# ---- escena con los pesos de cada parte
sc = prev4.Scene([os.environ.get('STR', '/tmp/mr/strands_v24.npz'), os.environ.get('FILL', '/tmp/mr/fill_v25c.npz')], os.environ.get('FACETEX', '/tmp/mr/out/tex/face_bsm_alp.png'))
own = np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32) / 255
kp = np.ones(len(sc.F), bool); kp[np.nonzero(sc.M == 1)[0][:783]] = False
sc.F, sc.K, sc.M, sc.Pv, sc.PEL, sc.KND = sc.F[kp], sc.K[kp], sc.M[kp], sc.Pv[kp], sc.PEL[kp], sc.KND[kp]
sc.occ = np.ascontiguousarray(own[..., 2]); sc.occk = 0.55; sc.own = np.ascontiguousarray(own)
sc.jit = np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F)) // 24 * 24 % len(sc.F)]; sc.ojos = 1; sc.hmod = 5
# (21/12, Agustin: "por que no se ve el interior de la boca?") BOCA POR DENTRO: oral.fmdl de Messi (face.fpk) con sus pesos (mandibula,
# comisuras, mejillas). Su textura (common oral_bsm) no esta en las carpetas: color aproximado por lugar (dientes adelante, encias y
# lengua rojas, fondo oscuro). Va al final de la escena (M = 3).
NOR = 0
if os.environ.get('BOCA', '1') == '1' and os.path.exists('/tmp/ds/fpk7511/oral.fmdl'):
    OF = fmdl.Fmdl('/tmp/ds/fpk7511/oral.fmdl'); om = fmdl.meshes(OF)[0]
    op = om['pos'].astype(np.float64); onr = om['nrm'][:, :3].astype(np.float64); NOR = len(op); n0 = len(sc.V)
    of = np.asarray(om['faces']).reshape(-1, 3) + n0
    zf = op[:, 2].max(); yl = 1.632
    teeth = ((op[:, 2] > zf - 0.010) & (np.abs(op[:, 1] - yl) < 0.012)).astype(np.float32)
    dep = np.clip((zf - op[:, 2]) / 0.05, 0, 1)
    col = np.where(teeth[:, None] > 0.5, np.array([0.50, 0.46, 0.39]), np.array([0.42, 0.10, 0.10]) * (1 - 0.75 * dep[:, None]))
    sc.ORC = np.zeros((n0 + NOR, 3), np.float32); sc.ORC[n0:] = col
    sc.V = np.concatenate([sc.V, op]); sc.N = np.concatenate([sc.N, onr]); sc.UV = np.concatenate([sc.UV, np.full((NOR, 2), 0.5)]); sc.UV2 = np.concatenate([sc.UV2, np.full((NOR, 2), 0.5)])
    nf = len(of); sc.F = np.concatenate([sc.F, of]); sc.K = np.concatenate([sc.K, np.zeros(nf, sc.K.dtype)]); sc.M = np.concatenate([sc.M, np.full(nf, 3, sc.M.dtype)])
    sc.Pv = np.concatenate([sc.Pv, np.tile(np.array([[0, 1.0, 0]], sc.Pv.dtype), (nf, 1))]); sc.PEL = np.concatenate([sc.PEL, np.zeros(nf, sc.PEL.dtype)]); sc.KND = np.concatenate([sc.KND, np.full(nf, -1, sc.KND.dtype)])
    sc.jit = np.concatenate([sc.jit, np.zeros(nf, sc.jit.dtype)])
    print('boca por dentro: %d vertices, %d caras, dientes %d' % (NOR, nf, int(teeth.sum())), flush=True)
V0 = sc.V.copy(); NV = len(V0)
names_all = sorted(set(WB) | set(REL)); BI = {n: i for i, n in enumerate(names_all)}; Wall = np.zeros((NV, len(names_all)), np.float32); known = np.zeros(NV, bool)
fm = fmdl.meshes(FF); o = 0
for k_ in (1, 2, 3):                                   # piel: face_high con sus pesos (grupo de huesos de cada malla)
    m = fm[k_]; ids = FF.groups[m['group']]; n_ = len(m['pos'])
    for j in range(m['w'].shape[1]):
        bn = [FF.bones[i]['name'] for i in m['idx'][:, j]]          # (el lector ya da el indice global del hueso)
        for v_, (b_, w_) in enumerate(zip(bn, m['w'][:, j])):
            if w_ > 0: Wall[o + v_, BI[b_]] += w_
    known[o:o + n_] = True; o += n_
nv_face = o
lens = [len(np.load(p)['V']) for p in (os.environ.get('STR', '/tmp/mr/strands_v24.npz'), os.environ.get('FILL', '/tmp/mr/fill_v25c.npz'))]
o_news = NV - NOR - sum(lens); o2 = o_news
for p, n_ in zip((os.environ.get('STR', '/tmp/mr/strands_v24.npz'), os.environ.get('FILL', '/tmp/mr/fill_v25c.npz')), lens):
    W = np.load(p)['W']
    for j in range(W.shape[1]): Wall[o2:o2 + n_, BI[HF.bones[j]['name']]] += W[:, j]
    known[o2:o2 + n_] = True; o2 += n_
if NOR:
    for j in range(om['w'].shape[1]):
        for v_, (bi_, w_) in enumerate(zip(om['idx'][:, j], om['w'][:, j])):
            if w_ > 0: Wall[NV - NOR + v_, BI[OF.bones[bi_]['name']]] += w_
    known[NV - NOR:] = True
Wall /= np.maximum(Wall.sum(1, keepdims=True), 1e-6)
SKT = cKDTree(V0[:nv_face]); rest = ~known; _, NN = SKT.query(V0[rest], workers=-1)      # tarjetas alfa viejas / ojos: siguen la piel mas cercana
EYEV = np.zeros(NV, bool)
print('pesos: piel %d, hebras %d, sin pesos (siguen la piel) %d' % (nv_face, sum(lens), rest.sum()), flush=True)
# (21/12, Agustin: "le faltan las arrugas y el sss cambiando por el movimiento") ARRUGAS Y SANGRE POR TENSION DE LA PIEL: en cada cuadro
# se mide cuanto se comprime o se estira la piel (gradiente de la deformacion en el plano UV de cada triangulo, estiramientos
# principales l1 <= l2). Comprimida (l1 < 1): arrugas perpendiculares a la compresion + la sangre se junta (mas roja, sombra en el
# pliegue). Estirada (l2 > 1): la piel se aclara (la sangre sale, "blanqueo"). Es lo que hacen los motores con mapas de tension.
_fs = (sc.F < nv_face).all(1) & (sc.K != 1); FS = sc.F[_fs]
def _jac(Vx):
    e1 = Vx[FS[:, 1]] - Vx[FS[:, 0]]; e2 = Vx[FS[:, 2]] - Vx[FS[:, 0]]; return e1, e2
_u1 = sc.UV[FS[:, 1]] - sc.UV[FS[:, 0]]; _u2 = sc.UV[FS[:, 2]] - sc.UV[FS[:, 0]]
_Uinv = np.linalg.inv(np.stack([np.stack([_u1[:, 0], _u2[:, 0]], 1), np.stack([_u1[:, 1], _u2[:, 1]], 1)], 1) + np.eye(2) * 1e-9)
def _tang(Vx):                                          # dP/du, dP/dv (3x2) por triangulo
    e1, e2 = _jac(Vx); E = np.stack([e1, e2], 2); return E @ _Uinv
_T0 = _tang(V0); _G0 = np.transpose(_T0, (0, 2, 1)) @ _T0
def strain(Vx):
    T = _tang(Vx); G = np.transpose(T, (0, 2, 1)) @ T          # metrica deformada vs reposo -> C = G0^-1 G
    C = np.linalg.solve(_G0 + np.eye(2) * 1e-12, G); w, v = np.linalg.eig(C); w = np.real(w); v = np.real(v)
    o = np.argsort(w, 1); l1 = np.sqrt(np.maximum(np.take_along_axis(w, o[:, :1], 1)[:, 0], 1e-6)); l2 = np.sqrt(np.maximum(np.take_along_axis(w, o[:, 1:], 1)[:, 0], 1e-6))
    d = np.take_along_axis(v, o[:, None, :1], 2)[:, :, 0]; d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    d = d * np.where(d[:, :1] < 0, -1, 1)                       # direccion de la compresion en UV (signo fijo para promediar)
    acc = np.zeros((NV, 5)); cnt = np.zeros(NV)
    val = np.c_[np.clip(1 - l1, 0, 1), np.clip(l2 - 1, 0, 1), d, np.ones(len(FS))]
    for k in range(3): np.add.at(acc, FS[:, k], val); np.add.at(cnt, FS[:, k], 1)
    acc /= np.maximum(cnt, 1)[:, None]; return acc[:, :4].astype(np.float32)
# (21/12, Agustin: "en el shader ya tenemos arrugas dinamicas y de expresiones") PESOS DE ARRUGAS POR ZONA como los que el motor le manda
# al shader de la cara (g_tMat 3 / 4 -> pes_face_tess / pes_wrdepth): aca salen del movimiento de los huesos del gesto (ejes de la cara:
# x arriba, y atras, z derecha). zonas a: frente, entrecejo, ojos, surco; b: menton, marioneta, cuello, mejilla.
def _tr(n, fr, wgt):
    R_, P_ = TR.get(n, ([], [])); pl = interp(P_, fr, False) * wgt if P_ else np.zeros(3)
    ql = interp(R_, fr, True) if R_ else np.array([0, 0, 0, 1.0]); ang = 2 * np.degrees(np.arccos(min(1.0, abs(ql[3])))) * wgt
    return pl * 1000, ang
def zone_weights(fr, wgt=1.0):
    P = {n: _tr(n, fr, wgt) for n in ('skf_brow_o_l', 'skf_brow_o_r', 'skf_brow_i_l', 'skf_brow_i_r', 'skf_glabella', 'skf_orbicularisoculi_b_l',
         'skf_orbicularisoculi_b_r', 'skf_cheek_l', 'skf_cheek_r', 'skf_cheek_s_l', 'skf_cheek_s_r', 'skf_nasolabialfold_t_l', 'skf_nasolabialfold_t_r',
         'skf_lip_s_l', 'skf_lip_s_r', 'skf_lip_b_c', 'skf_jaw', 'skf_eyelid_t_l', 'skf_eyelid_t_r')}
    m2 = lambda a, b: 0.5 * (a + b); c = lambda v: float(np.clip(v, 0, 1))
    up_b = m2(P['skf_brow_o_l'][0][0] + P['skf_brow_i_l'][0][0], P['skf_brow_o_r'][0][0] + P['skf_brow_i_r'][0][0]) * 0.5
    inw = m2(P['skf_brow_i_l'][0][2], -P['skf_brow_i_r'][0][2])                                 # hacia el centro (izq en -z)
    dn_i = -m2(P['skf_brow_i_l'][0][0], P['skf_brow_i_r'][0][0])
    frente = c(up_b / 6.0); entre = c(max(dn_i, 0) / 7.0 + max(inw, 0) / 6.0 + max(-P['skf_glabella'][0][0], 0) / 10.0)
    ojos = c(m2(P['skf_orbicularisoculi_b_l'][0][0], P['skf_orbicularisoculi_b_r'][0][0]) / 5.0 + 0.3 * m2(P['skf_eyelid_t_l'][1], P['skf_eyelid_t_r'][1]) / 25.0)
    chk = m2(P['skf_cheek_l'][0][0], P['skf_cheek_r'][0][0]); surco = c(chk / 12.0 + m2(P['skf_nasolabialfold_t_l'][0][0], P['skf_nasolabialfold_t_r'][0][0]) / 10.0)
    lips = m2(P['skf_lip_s_l'][0], P['skf_lip_s_r'][0]); menton = c(P['skf_lip_b_c'][0][0] / 5.0)
    marion = c(-lips[0] / 6.0); cuello = c(P['skf_jaw'][1] / 18.0 * c(lips[1] / 8.0 + 0.3))
    mejilla = c(m2(P['skf_cheek_s_l'][0][0], P['skf_cheek_s_r'][0][0]) / 12.0)
    return np.array([frente, entre, ojos, surco]), np.array([menton, marion, cuello, mejilla])
def deform(fr, wgt=1.0):
    P = pose(fr, wgt); X = np.zeros_like(V0); wsum = np.zeros(NV)
    for n, (R_, t_) in P.items():
        w = Wall[:, BI[n]]; s = w > 1e-4
        if s.any(): X[s] += w[s, None] * (V0[s] @ R_.T + t_); wsum[s] += w[s]
    X += (1 - wsum)[:, None] * V0                       # sk_head / cuello: quietos
    X[rest] = V0[rest] + (X[:nv_face][NN] - V0[:nv_face][NN])
    return X
if os.environ.get('TEST'):
    for fr in (0, NFR*0.25, NFR*0.5, NFR*0.75):
        X = deform(fr); d = np.linalg.norm(X - V0, axis=1)*1000
        print('cuadro %.0f: piel max %.1f mm p99 %.1f | hebras max %.1f p99 %.1f | pestanas/cejas (fill) p99 %.1f' % (fr, d[:nv_face].max(), np.percentile(d[:nv_face],99), d[o_news:].max(), np.percentile(d[o_news:],99), np.percentile(d[o_news+lens[0]:],99)))
    sys.exit(0)
PRE, RAMP = 0.5, 0.45                                  # neutra 0.5 s, entra 0.45 s, gesto entero, sale 0.45 s, neutra 0.4 s
DUR = PRE + RAMP + NFR / 30.0 + RAMP + 0.4
def tl(t):
    if t < PRE: return 0.0, 0.0
    if t < PRE + RAMP: u = (t - PRE) / RAMP; return 0.0, u * u * (3 - 2 * u)
    tc = t - PRE - RAMP
    if tc < NFR / 30.0: return tc * 30.0, 1.0
    u = min((tc - NFR / 30.0) / RAMP, 1.0); return float(NFR), 1 - u * u * (3 - 2 * u)
N_out = int(np.ceil(DUR * FPS)); VW = dict(yaw=-28, pitch=-3, sunAz=-50, sunEl=40, fpx=2600, cy=1.70, cz=0.08)
if os.environ.get('VISTA') == 'lejos': VW = dict(yaw=-22, pitch=-3, sunAz=-50, sunEl=40, fpx=1500, cy=1.68, cz=0.08)
if os.environ.get('VISTA') == 'frente': VW = dict(yaw=8, pitch=-3, sunAz=-35, sunEl=42, fpx=2700, cy=1.70, cz=0.08)
# (21/12, Agustin: "las cejas tambien deben tener cierto movimiento, poco, y la barba") INERCIA DE CEJAS Y BARBA: cada vertice de esos
# pelos sigue a donde lo lleva la piel con un resorte (5 Hz, amortiguado 0.35): al moverse la cara la punta se atrasa un poco y rebota
# apenas. La raiz no se mueve de la piel: el efecto crece con la altura sobre la piel (0 en la raiz, entero a 5 mm).
SPR = os.environ.get('INERCIA', '1') == '1'
if SPR:
    vk = np.full(NV, -1, np.int16); fk = sc.KND.astype(np.int16)
    for k_ in range(3): vk[sc.F[:, k_]] = np.maximum(vk[sc.F[:, k_]], np.where(sc.K == 1, fk, -1))
    SV = np.nonzero(((vk == 0) | (vk == 2)) & (np.arange(NV) >= o_news))[0]
    _, _ni = SKT.query(V0[SV], workers=-1); HSP = np.clip(np.linalg.norm(V0[SV] - V0[:nv_face][_ni], axis=1) / 0.005, 0, 1)[:, None]
    print('inercia: %d vertices de cejas y barba' % len(SV), flush=True)
    sx = None; sv = None; W_ = 2 * np.pi * float(os.environ.get('INF', '5')); ZT = 0.35; last_i = -1
def spring_to(i):
    """avanza el resorte hasta el cuadro de salida i (todas las cuadros en orden, aunque este proceso dibuje solo algunos)"""
    global sx, sv, last_i
    while last_i < i:
        last_i += 1; f_, w_ = tl(last_i / FPS); T = deform(f_, w_)[SV]
        if sx is None: sx = T.copy(); sv = np.zeros_like(T); continue
        dt = 1.0 / FPS / 8
        for _ in range(8): a = -W_ * W_ * (sx - T) - 2 * ZT * W_ * sv; sv += a * dt; sx += sv * dt
for i in range(N_out):
    if i % TOT != PART or os.path.exists('%s/c_%03d.png' % (OUT, i)): continue
    fr, wg = tl(i / FPS); t0 = time.time()
    if SPR: spring_to(i)
    sc.V = deform(fr, wg)
    if SPR: sc.V[SV] = sc.V[SV] + HSP * (sx - sc.V[SV])
    sc.V = sc.V; sc.wrk = strain(sc.V) if os.environ.get('ARRUGAS', '1') == '1' else None; prev4.prep(sc); sc._hao = (None,)
    sc.wrW = zone_weights(fr, wg) if os.environ.get('ARRUGAS', '1') == '1' else None
    kw = dict(VW); kw['fpx'] = kw['fpx'] * PW / 760; kw['ss'] = int(os.environ.get('SS', '3'))
    Image.fromarray(prev4.render(sc, W=PW, H=PW, **kw)).save('%s/c_%03d.png' % (OUT, i))
    d = np.linalg.norm(sc.V - V0, axis=1); print('cuadro %d/%d (clip %.0f/%d) mueve max %.1f mm %.0fs arrugas a %s b %s' % (i, N_out, fr, NFR, d.max() * 1000, time.time() - t0, np.round(sc.wrW[0], 2) if sc.wrW is not None else '-', np.round(sc.wrW[1], 2) if sc.wrW is not None else '-'), flush=True)
