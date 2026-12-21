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
o_news = NV - sum(lens); o2 = o_news
for p, n_ in zip((os.environ.get('STR', '/tmp/mr/strands_v24.npz'), os.environ.get('FILL', '/tmp/mr/fill_v25c.npz')), lens):
    W = np.load(p)['W']
    for j in range(W.shape[1]): Wall[o2:o2 + n_, BI[HF.bones[j]['name']]] += W[:, j]
    known[o2:o2 + n_] = True; o2 += n_
Wall /= np.maximum(Wall.sum(1, keepdims=True), 1e-6)
SKT = cKDTree(V0[:nv_face]); rest = ~known; _, NN = SKT.query(V0[rest], workers=-1)      # tarjetas alfa viejas / ojos: siguen la piel mas cercana
EYEV = np.zeros(NV, bool)
print('pesos: piel %d, hebras %d, sin pesos (siguen la piel) %d' % (nv_face, sum(lens), rest.sum()), flush=True)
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
if os.environ.get('VISTA') == 'frente': VW = dict(yaw=8, pitch=-3, sunAz=-35, sunEl=42, fpx=2700, cy=1.70, cz=0.08)
for i in range(N_out):
    if i % TOT != PART or os.path.exists('%s/c_%03d.png' % (OUT, i)): continue
    fr, wg = tl(i / FPS); t0 = time.time()
    sc.V = deform(fr, wg); prev4.prep(sc); sc._hao = (None,)
    kw = dict(VW); kw['fpx'] = kw['fpx'] * PW / 760
    Image.fromarray(prev4.render(sc, W=PW, H=PW, **kw)).save('%s/c_%03d.png' % (OUT, i))
    d = np.linalg.norm(sc.V - V0, axis=1); print('cuadro %d/%d (clip %.0f/%d) mueve max %.1f mm %.0fs' % (i, N_out, fr, NFR, d.max() * 1000, time.time() - t0), flush=True)
