# (21/12 q6o44g) cara_pose.py: la deformacion de cara_anim26.py (huesos skf_* de un .gani de cara de Konami + pesos del juego) puesta
# como modulo para el video del gani (fisica26_video.py, CARAANIM=1). Mismo calculo que cara_anim26: reposo de los huesos del fmdl, cadena
# del .ask, parpados con el giro invertido, piel con los pesos de face_high.fmdl, barba / cejas / pestanas / nuca (fill) con los pesos W
# que build3 escribe (los del juego), lo que no tiene pesos sigue a la piel mas cercana. Varios clips a la vez: cada uno entra con su
# peso desde la cara neutra (giro: slerp desde reposo y se multiplican; lugar: se suma).
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
_PR = (os.environ.get('PESR') or os.path.join(os.path.dirname(HERE), 'datos')).replace('\\', '/')
sys.path.insert(0, HERE); sys.path.insert(0, _PR + '/repo/tools/fox')
import fmdl, gani_cara as GC, gani_cuerpo as G
from scipy.spatial import cKDTree
D = _PR + '/face_gani/'
ASK = GC.leer_ask(open(D + 'face_anim_skel.ask', 'rb').read())['huesos']; FASK = [b['nombre'] for b in ASK]; FPAR = [b['padre'] for b in ASK]
FRIG = GC.leer_frig(open(D + 'face_skel.frig', 'rb').read())
R_FACE = np.array([[0, 0, -1], [1, 0, 0], [0, -1, 0]], float)
def qmat(q):
    x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
def qmul(a, b):
    x1, y1, z1, w1 = a; x2, y2, z2, w2 = b
    return np.array([w1*x2 + x1*w2 + y1*z2 - z1*y2, w1*y2 - x1*z2 + y1*w2 + z1*x2, w1*z2 + x1*y2 - y1*x2 + z1*w2, w1*w2 - x1*x2 - y1*y2 - z1*z2])
class Clip:
    def __init__(s, path):
        g = open(path, 'rb').read(); Gn = GC.leer_gani(g); s.n = max(1, Gn['cuadros']); cm = GC.mapa_canales(FRIG['unidades'], Gn['canales']); s.TR = {}
        for c in Gn['canales']:
            if c['indice'] not in cm: continue
            _, bi = cm[c['indice']]
            if bi < 0: continue
            data = g[c['off']:c['off'] + c['size']]; e = s.TR.setdefault(FASK[bi], [[], []])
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
HF = fmdl.Fmdl(_PR + '/tmp/mr/orig/hair_high.fmdl'); FF = fmdl.Fmdl(_PR + '/tmp/mr/orig/face_high.fmdl')
WB = {b['name']: np.array(b['world'][:3], float) for b in HF.bones}; WB.update({b['name']: np.array(b['world'][:3], float) for b in FF.bones})
HEAD = WB['sk_head']; REL = {}
for i, n in enumerate(FASK):
    if i == 0: continue
    pn = FASK[FPAR[i]]; a = WB.get(n); pa = WB.get(pn, HEAD) if FPAR[i] > 0 else HEAD
    REL[n] = (a - pa) if a is not None else R_FACE @ np.array(ASK[i]['pos'])
def pose(capas):
    """capas: [(Clip, cuadro, peso)] -> {hueso: (giro, lugar)} que lleva el reposo a la pose"""
    Qw = {FASK[0]: R_FACE}; Pw = {FASK[0]: HEAD}; Pb = {FASK[0]: HEAD}; out = {}
    for i, n in enumerate(FASK):
        if i == 0 or n not in REL: continue
        pn = FASK[FPAR[i]]; ql = np.array([0, 0, 0, 1.0]); pl = np.zeros(3)
        for cl, fr, wgt, *wl in capas:
            if 'eyelid' in n and wl: wgt = wgt * wl[0]                   # (21/12) peso propio de los parpados en esa capa
            if wgt <= 0: continue
            R_, P_ = cl.TR.get(n, ([], []))
            q = interp(R_, fr, True) if R_ else np.array([0, 0, 0, 1.0]); p = interp(P_, fr, False) if P_ else np.zeros(3)
            if 'eyelid' in n and os.environ.get('PARPADO_COMUN') != '1': q = q * np.array([-1, -1, -1, 1.0])   # (como cara_anim26)
            if wgt < 1.0: q = np.array(G.qslerp((0, 0, 0, 1.0), tuple(q), wgt)); p = p * wgt
            ql = qmul(ql, q); pl = pl + p
        Pw[n] = Pw[pn] + Qw[pn] @ (R_FACE.T @ REL[n] + pl); Qw[n] = Qw[pn] @ qmat(ql); Pb[n] = Pb[pn] + REL[n]
        Rd = Qw[n] @ R_FACE.T; out[n] = (Rd, Pw[n] - Rd @ Pb[n])
    return out
class Deform:
    """pesos de una escena prev4 hecha con Scene(npzs): piel de face_high primero, despues las partes de npzs (con W)"""
    def __init__(s, V0, npzs):
        s.V0 = V0.copy(); NV = len(V0); names = sorted(set(WB) | set(REL)); s.BI = {n: i for i, n in enumerate(names)}
        Wall = np.zeros((NV, len(names)), np.float32); known = np.zeros(NV, bool); fm = fmdl.meshes(FF); o = 0
        for k_ in (1, 2, 3):
            m = fm[k_]; n_ = len(m['pos'])
            for j in range(m['w'].shape[1]):
                bn = [FF.bones[i]['name'] for i in m['idx'][:, j]]
                for v_, (b_, w_) in enumerate(zip(bn, m['w'][:, j])):
                    if w_ > 0: Wall[o + v_, s.BI[b_]] += w_
            known[o:o + n_] = True; o += n_
        s.nv_face = o; lens = [len(np.load(p)['V']) for p in npzs]; o2 = NV - sum(lens)
        for p, n_ in zip(npzs, lens):
            W = np.load(p)['W']
            for j in range(W.shape[1]): Wall[o2:o2 + n_, s.BI[HF.bones[j]['name']]] += W[:, j]
            known[o2:o2 + n_] = True; o2 += n_
        s.W = Wall / np.maximum(Wall.sum(1, keepdims=True), 1e-6); s.rest = ~known
        _, s.NN = cKDTree(V0[:o]).query(V0[s.rest], workers=-1)
    def __call__(s, capas):
        P = pose(capas); X = np.zeros_like(s.V0); wsum = np.zeros(len(s.V0))
        for n, (R_, t_) in P.items():
            w = s.W[:, s.BI[n]]; k = w > 1e-4
            if k.any(): X[k] += w[k, None] * (s.V0[k] @ R_.T + t_); wsum[k] += w[k]
        X += (1 - wsum)[:, None] * s.V0
        X[s.rest] = s.V0[s.rest] + (X[:s.nv_face][s.NN] - s.V0[:s.nv_face][s.NN])
        return X
# ---- el gesto del festejo (pedido 21/12): sonrisa suave que entra desde neutra en GESTO_RAMPA s hasta GESTO_PESO y queda, + parpadeo
SMILE = os.environ.get('GESTO', D + 'smil_soft.gani'); BLINK = D + 'add_eyeblink_single.gani'
def capas_en(t, cS, cB):
    t0 = float(os.environ.get('GESTO_T0', '0.3')); rp = float(os.environ.get('GESTO_RAMPA', '0.5')); wmax = float(os.environ.get('GESTO_PESO', '0.8'))
    u = np.clip((t - t0) / rp, 0, 1); w = wmax * u * u * (3 - 2 * u)
    capas = [(cS, min(max(t - t0, 0) * 30.0, cS.n), w, float(os.environ.get('GESTO_PARPADOS', '0.35')))]   # smil_soft entrecierra los ojos: parpados al 35 %
    tb = 1.6
    while tb + cB.n / 30.0 < t: tb += 3.0 + 1.0 * ((int(tb * 7) % 5) / 4.0)      # parpadeo cada 3-4 s
    if tb <= t <= tb + cB.n / 30.0: capas.append((cB, (t - tb) * 30.0, 1.0))
    return capas
