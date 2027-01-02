# (20/12, Agustin: "ok arregla eso y empezemos a pasarlo in game"; "el short tiene distintos modelos pants tambien") los shorts de
# Konami (pants_out_sub, pants_in_sub, pants_out_sub_tight, pants_out_inner_sub) ensanchados SOLO donde la pierna nueva los atraviesa
# en las animaciones del juego. Medido con los datos del visor (mismas matrices que el juego: short con las reglas del exe, pierna
# con sus pesos): cada modelo con SUS pesos; por vertice, lo maximo que la piel de abajo lo pasa en los 55 clips (+1.5 mm de tela),
# suavizado sobre la malla, tope 9 mm, empujado por su normal hacia afuera. Misma malla de Konami (UV, pesos, indices, conteos).
# Uso: ajustar_short.py <carpeta del visor (modelo_datos.json, anim*.json)> <salida> [vueltas=3]
import sys, os, json, base64, numpy as np
from scipy.spatial import cKDTree
from collections import Counter
from exportar import SP, Fmdl, FPK, fill_streams
from geom import vnormals, tangents, weld_index
import fmdl as FM
VIS, OUT = sys.argv[1], sys.argv[2]; VUELTAS = int(sys.argv[3]) if len(sys.argv) > 3 else 3
TELA, TOPE = 0.0015, 0.009
# cintura (common_package) y pierna del short de cada kit (pants_001..014 de uniform/cloth en dt35_g4.cpk, ShortsModel del kitserver)
PK = os.environ.get('PANTS_K', '/home/user/w/pants35/Asset/model/character/uniform/cloth/#Win/')
# y la version sin tela (uniform/nocloth de TorsoBody: solo el ruedo, y 0.60-0.73, pesada a dsk_hem; la usa el juego sin simulacion)
NC = os.environ.get('PANTS_NC', '/mnt/user-data/uploads/eFootball PES 2021/Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/uniform/nocloth/#Win/')
MODELOS = [(n, FPK, [0], '') for n in ('pants_out_sub', 'pants_in_sub', 'pants_out_sub_tight', 'pants_out_inner_sub')] + \
          [('pants_%03d' % i, PK, [1, 2], 'cloth') for i in range(1, 15)] + [('pants_%03d' % i, NC, [0], 'nocloth') for i in range(1, 18)]
if os.environ.get('PANTS'): MODELOS = [m for m in MODELOS if m[0] in os.environ['PANTS'].split(',')]
if os.environ.get('GRUPO'): MODELOS = [m for m in MODELOS if m[3] == os.environ['GRUPO']]
D = json.load(open(VIS + 'modelo_datos.json')); blob = base64.b64decode(D['datos']); PT = D['partes']
def arr(p, k, dt, n): e = PT[p]; return np.frombuffer(blob, dt, count=e['nv'] * n, offset=e[k]).reshape(-1, n)
leg = [arr('pierna', 'P', np.float32, 3).astype(float), None, arr('pierna', 'I', np.uint8, 4), arr('pierna', 'W', np.uint8, 4).astype(float) / 255]
A = json.load(open(VIS + 'anim.json')); clips = dict(A['clips'])
for i_ in range(2, A.get('partes', 1) + 1): clips.update(json.load(open(VIS + 'anim%d.json' % i_))['clips'])
H = A['huesos']; nb = len(H); SI = A['short_idx']
CU = []                                                            # matrices por cuadro (short con las reglas del exe)
for nm, c in clips.items():
    M = np.array(c['M'], float).reshape(-1, nb, 3, 4); MS = np.array(c['MS'], float).reshape(len(M), len(SI), 3, 4); M[:, SI] = MS
    CU += [(nm, M[f]) for f in range(len(M))]
def skin(P, I, W, M, N=None):
    Mi = M[I]; v = (np.einsum('vkij,vj->vki', Mi[..., :3], P) + Mi[..., 3]) * W[..., None]
    if N is None: return v.sum(1), None
    return v.sum(1), (np.einsum('vkij,vj->vki', Mi[..., :3], N) * W[..., None]).sum(1)
sel = (leg[0][:, 1] > 0.70) & (leg[0][:, 1] < 0.96)
LP0, LI, LW = leg[0][sel], leg[2][sel], leg[3][sel]
LV = [skin(LP0, LI, LW, M)[0] for _, M in CU]                      # piel por cuadro (la misma para todos los shorts)
BORDE = float(os.environ.get('BORDE_MM', '4')) * 1e-3
def medir(Ps, N0, I, W):
    # solo vertices a mas de BORDE del borde de la tela: en el borde mismo, cuando el ruedo sube, la piel de abajo "sale" sin atravesar
    tr = cKDTree(Ps[INTER]); d0, J = tr.query(LP0); J = INTER[J]
    s0 = ((LP0 - Ps[J]) * N0[J]).sum(1)                            # en reposo la piel va por dentro, del mismo lado, a la altura o arriba
    ok = (d0 < 0.025) & (s0 < 0) & (np.sign(LP0[:, 0]) == np.sign(Ps[J, 0])) & (LP0[:, 1] > Ps[J, 1] - 0.004); J = J[ok]
    need = np.zeros(len(Ps)); peor = {}
    for (nm, M), lv in zip(CU, LV):
        sv, sn = skin(Ps, I, W, M, N0); sn /= np.linalg.norm(sn, axis=1, keepdims=True) + 1e-9
        s = ((lv[ok] - sv[J]) * sn[J]).sum(1); np.maximum.at(need, J, s + TELA)
        if s.max() > peor.get(nm, 0): peor[nm] = s.max()
    return need, sorted(((k, round(v * 1000, 1)) for k, v in peor.items()), key=lambda x: -x[1])[:4]
os.makedirs(OUT, exist_ok=True)
for name, SRC, KS, SUB in MODELOS:
    F0 = Fmdl(SRC + name + '.fmdl'); nom = [F0.bones[b]['name'] for b in range(len(F0.bones))]; MM = FM.meshes(F0); rep = {}; info = []
    for k in KS:
        M0 = SP.read_mesh(F0, k); m = MM[k]
        P = m['pos'].astype(float); Fc = m['faces'].astype(np.int64)
        I = np.vectorize(lambda b: H.index(nom[b]) if b < len(nom) and nom[b] in H else 0)(m['idx']); W = m['w'].astype(float)
        W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
        weld = weld_index(P); N0 = vnormals(P, Fc, weld)
        cen = np.where(P[:, :1] > 0, [[0.11, 0, 0.05]], [[-0.11, 0, 0.05]]); rad = P - cen; rad[:, 1] = 0
        N0 *= np.sign((N0 * rad).sum(1) + 1e-9)[:, None]               # normal hacia afuera de la pierna
        vec = [[] for _ in range(len(P))]
        for t in Fc:
            for a_, b_ in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): vec[a_].append(b_); vec[b_].append(a_)
        Fw = weld[Fc]; E = Counter(tuple(sorted(e)) for t in Fw for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))   # bordes con vertices soldados (costuras de UV no son borde)
        bw = {v for e, c in E.items() if c == 1 for v in e}; bv = [i for i in range(len(P)) if weld[i] in bw]; dB, _ = cKDTree(P[bv]).query(P); INTER = np.where(dB > BORDE)[0]
        if len(INTER) == 0: INTER = np.arange(len(P)); print(name, 'malla', k, ': sin vertices lejos del borde, se mide con todos')
        off = np.zeros(len(P)); antes = []
        for v_ in range(VUELTAS):
            need, peor = medir(P + N0 * off[:, None], N0, I, W)
            if v_ == 0: antes = peor
            if need.max() <= 0: break
            for _ in range(4):
                av = np.array([need[n_].mean() if n_ else 0 for n_ in vec]); need = np.maximum(need, 0.7 * av)
            off = np.minimum(off + need, TOPE)
        Pn = P + N0 * off[:, None]
        _, despues = medir(Pn, N0, I, W)
        N = vnormals(Pn, Fc, weld); N0k = m['nrm'][:, :3].astype(float)
        if (N * N0k).sum(1).mean() < 0: N = -N
        attrs = {}
        for vf in M0['vfs']: attrs[vf['usage']] = SP.decode(vf, SP.get_attr(M0, vf))
        attrs[0] = Pn; attrs[2] = np.concatenate([N, np.zeros((len(Pn), 1))], 1)
        if m.get('tan') is not None and 14 in attrs:
            T, _ = tangents(Pn, Fc, m['uv'].astype(float), N); T0 = m['tan'].astype(float); tw = np.sign(T0[:, 3]); tw[tw == 0] = 1
            attrs[14] = np.concatenate([T, tw[:, None]], 1)
        rep[k] = (len(Pn), Fc, fill_streams(M0, len(Pn), attrs))
        mv = off * 1000
        info.append('malla %d: v %d i %d movidos %d mm p50/max %.1f/%.1f atraviesa antes %s despues %s' % (k, len(Pn), len(Fc) * 3, int((mv > 0.1).sum()),
                    np.median(mv[mv > 0.1]) if (mv > 0.1).any() else 0, mv.max(), antes[:2], despues[:2]))
    os.makedirs(os.path.join(OUT, SUB), exist_ok=True); open(os.path.join(OUT, SUB, name + '.fmdl'), 'wb').write(SP.rebuild(F0, rep))
    print(SUB or 'common', name, ' | '.join(info), flush=True)
