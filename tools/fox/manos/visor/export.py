"""(08/12 azl302) Exporta el visor HTML 3D: torso + brazos (cuerpo_u) + manos (out7) con sus texturas instaladas, 6 tonos,
huesos para posar en el navegador (hombro, codo, poses de mano). uso: python3 export.py <salida.html>"""
import sys, os, io, json, base64
sys.path.insert(0, '/home/user/w/scripts'); sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, '/home/user/repo/tools'); sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
import numpy as np
from PIL import Image
from prev_textura import Mesh, relaxed, elbow, rodrigues
from handframe import frame
from pose_mano import pose_mats, FIST
from texio import load_ftex
OUT = sys.argv[1]; BSM = os.environ.get('BSM', '/tmp/hd7'); SRMN = os.environ.get('SRM', '/tmp/srm_new.npy'); AON = os.environ.get('AO', '/tmp/ao_new2k.npy')
TB = '/mnt/user-data/uploads/Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/common/sourceimages/#windx11/'
PK = '/mnt/project-files/instalar/20261207_manos_calidad_cortes/nuevo/'
ms = [Mesh(os.environ.get('CUERPO', '/home/user/w/cu_new/cuerpo_u_1.fmdl'), i) for i in (1, 2, 3, 4)]; arm4 = ms[3]
hl = Mesh('/home/user/w/out7/hand_l.fmdl', 0); hr = Mesh('/home/user/w/out7/hand_r.fmdl', 0); HF = frame('/home/user/w/out7/hand_l.fmdl')
# (14/12, Agustin: "puedes mostrame la union con un head?") cabeza = cara real 52836 v10 (cuello de la cara, cara, cuero cabelludo);
# las mallas de la cara ya estan en el espacio del cuerpo. Sin pelo (tarjetas con alfa), ojos ni boca: solo para ver la union del cuello
FD = os.environ.get('FACE', '/mnt/project-files/cara_textura/carpeta_52836_v10/52836/')
fm = [Mesh(FD + '#Win/face_fpk/face_high.fmdl', 0), Mesh(FD + '#Win/face_fpk/face_high.fmdl', 2), Mesh(FD + '#Win/face_fpk/hair_high.fmdl', 0)] if FD else []
allm = ms + [hl, hr] + fm
# ---- huesos (union por nombre)
names = []
for m in allm:
    used = np.nonzero(m.W.sum(0) > 0)[0]; inm = {i: n for n, i in m.nm.items()}
    for b in used:
        if inm[b] not in names: names.append(inm[b])
gid = {n: i for i, n in enumerate(names)}
# ---- codo y hombro (lado izquierdo; el derecho se espeja en el navegador)
Me, E, axE = elbow(arm4, 1.0)
fE = {n: (1.0 if (n.startswith('skh_') or n in ('sk_forearm_l', 'sk_hand_l', 'dsk_forearm_t_l', 'dsk_forearm_l', 'dsk_wrist_l')) else (0.5 if n == 'dsk_elbow_l' else 0.0)) for n in names if n.endswith('_l')}
nm = arm4.nm; W = arm4.W; left = arm4.P[:, 0] > 0
U = W[:, nm['sk_upperarm_l']] + W[:, nm['dsk_upperarm_skin_l']] + W[:, nm['dsk_upperarm_skin_t_l']]
S_ = np.array([0.2631, 1.3704, 0.0195])   # hombro (PLR_AS de pes_limb_relief.hlsli)
print('codo', E, axE, 'hombro', S_)
fS = {}
for n in names:
    if not n.endswith('_l'): continue
    if fE.get(n, 0) > 0 or n in ('sk_upperarm_l', 'dsk_upperarm_skin_l', 'dsk_upperarm_skin_t_l', 'dsk_upperarm_l', 'dsk_sleeve_l'): fS[n] = 1.0
    elif n == 'dsk_deltoid_l': fS[n] = 0.5
    elif n == 'dsk_underarm_l': fS[n] = 0.5
    elif n == 'dsk_underarm_ba_l': fS[n] = 0.35
    else: fS[n] = 0.0
print('huesos', len(names), [n for n in names if n.endswith('_l') and fS[n] == 0][:20])
# ---- poses de la mano (izquierda), {nombre: (R, t)}
inm = {i: n for n, i in hl.nm.items()}
H = HF; palm = HF['palm']
src = open('/home/user/w/scripts/prev_poses.py').read(); a = src.index('def thumb_solve'); b = src.index('\nrel = relaxed', a); exec(src[a:b])
def named(M): return {inm[k]: v for k, v in M.items()}
REALES = [('Colgando al correr', {'index': (14, 24, 12), 'middle': (22, 32, 16), 'ring': (29, 37, 19), 'pinky': (36, 40, 22), 'thumb': (10, 16), 'abd': {'index': 3, 'pinky': 5}, 'op': 12}),
          ('Sosteniendo la pelota', {'index': (26, 30, 18), 'middle': (30, 33, 19), 'ring': (30, 33, 19), 'pinky': (30, 30, 18), 'thumb': (4, 14), 'abd': {'index': 13, 'ring': 9, 'pinky': 20, 'thumb': 22}, 'op': 18}),
          ('Abierta (pidiendo la pelota)', {'index': (-6, 4, 2), 'middle': (-9, 3, 2), 'ring': (-7, 5, 3), 'pinky': (-4, 8, 4), 'thumb': (6, 12), 'abd': {'index': 15, 'ring': 11, 'pinky': 24, 'thumb': 16}, 'op': 12}),
          ('Pulgar arriba', {'index': (82, 96, 64), 'middle': (86, 98, 65), 'ring': (88, 100, 62), 'pinky': (92, 100, 60), 'thumb': (-4, -6), 'abd': {'thumb': 10}, 'op': 8}),
          ('Señalando', {'index': (4, 6, 2), 'middle': (72, 88, 52), 'ring': (78, 92, 54), 'pinky': (82, 92, 52), 'thumb': (24, 46), 'op': 42, 'thumb_to': 'middle'}),
          ('Apoyada (empujando)', {'index': (-28, 6, -8), 'middle': (-30, 6, -8), 'ring': (-27, 7, -8), 'pinky': (-22, 9, -6), 'thumb': (2, 8), 'abd': {'index': 10, 'ring': 7, 'pinky': 16, 'thumb': 16}, 'op': 6}),
          ('Pinza', {'index': (48, 52, 30), 'middle': (34, 40, 22), 'ring': (36, 42, 22), 'pinky': (40, 42, 24), 'thumb': (16, 30), 'abd': {'pinky': 6}, 'op': 52, 'thumb_to': 'index_tip'}),
          ('Puño', {'index': (84, 98, 66), 'middle': (88, 100, 66), 'ring': (90, 102, 62), 'pinky': (94, 102, 60), 'thumb': (30, 60), 'op': 46, 'thumb_to': 'fist'})]
poses = [('Relajada', relaxed('/home/user/w/out7/hand_l.fmdl', '/mnt/project-files/manos/datos_shader/pes_hand_l.dds', 0.55)), ('Modelo (reposo)', {})]
for n_, ang in REALES: poses.append((n_, named(pose_mats(HF, 1.0, thumb_solve(ang)))))
def quat(R):
    t = np.trace(R)
    if t > 0: s = np.sqrt(t + 1) * 2; q = np.array([(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, .25 * s])
    else:
        i = int(np.argmax(np.diag(R))); j, k = (i + 1) % 3, (i + 2) % 3; s = np.sqrt(1 + R[i, i] - R[j, j] - R[k, k]) * 2; q = np.zeros(4)
        q[i] = .25 * s; q[j] = (R[i, j] + R[j, i]) / s; q[k] = (R[i, k] + R[k, i]) / s; q[3] = (R[k, j] - R[j, k]) / s
    return q if q[3] >= 0 else -q
PJ = []
for n_, M in poses:
    arr = np.zeros((len(names), 7)); arr[:, 3] = 1
    for bn, (R, t) in M.items():
        if bn in gid: arr[gid[bn], :4] = quat(np.asarray(R)); arr[gid[bn], 4:] = t
    PJ.append({'n': n_, 'd': np.round(arr, 6).ravel().tolist()})
hand_bone = [1 if (n.startswith('skh_') and n.endswith('_l')) else 0 for n in names]
# ---- vertices
def top4(m):
    inm_ = {i: n for n, i in m.nm.items()}; Wm = m.W; o = np.argsort(-Wm, 1)[:, :4]; w = np.take_along_axis(Wm, o, 1); w /= w.sum(1, keepdims=True)
    g = np.vectorize(lambda b: gid.get(inm_[b], 0))(o); return g.astype(np.uint8), np.round(w * 255).astype(np.uint8)
bufs = {k: [] for k in 'P N T UV BI BW'.split()}; idx = []; base = 0; groups = []
for k, m in enumerate(allm):
    bi, bw = top4(m); T4 = m.T if m.T.shape[1] == 4 else np.c_[m.T, np.ones(len(m.T))]
    bufs['P'].append(m.P.astype(np.float32)); bufs['N'].append(np.round(m.N / np.linalg.norm(m.N, axis=1, keepdims=True) * 127).astype(np.int8))
    t3 = T4[:, :3] / np.maximum(np.linalg.norm(T4[:, :3], axis=1, keepdims=True), 1e-9)
    bufs['T'].append(np.c_[np.round(t3 * 127), np.where(T4[:, 3] < 0, -127, 127)].astype(np.int8))
    bufs['UV'].append(m.UV.astype(np.float32)); bufs['BI'].append(bi); bufs['BW'].append(bw)
    idx.append((m.faces + base).astype(np.uint32)); base += len(m.P)
nt = sum(len(x) for x in idx[:3]) * 3; nl = sum(len(x) for x in idx[3:6]) * 3; nf = sum(len(x) for x in idx[6:]) * 3
def b64(a): return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
# (14/12, Agustin: "agrega una vista wireframe quiero ver la union") aristas de cada grupo (torso, brazos + manos, cabeza) despues de los
# triangulos: interiores y de borde (abiertas, 1 triangulo) por separado, para pintar los bordes de otro color
wire = []; lines = []; off = sum(x.size for x in idx)
# CUERPO_ORIG: cuerpo de antes de soldar el cuello -> los triangulos nuevos (usan vertices agregados) van en su propio grupo (3, celeste)
_orig = [Mesh(os.environ['CUERPO_ORIG'], i).P.shape[0] for i in (1, 2)] if os.environ.get('CUERPO_ORIG') else None
_starts = np.cumsum([0] + [len(m.P) for m in allm])
def _grp(g, sl):
    F_ = np.concatenate(idx[sl]) if idx[sl] else np.zeros((0, 3), np.uint32)
    if _orig is None or g not in (0, 3): return F_
    newm = np.zeros(len(F_), bool); o = 0
    for k in range(2):
        f = idx[k]; newm[o:o + len(f)] = (f >= _starts[k] + _orig[k]).any(1); o += len(f)
    return F_[~newm] if g == 0 else F_[newm]
for g, sl in ((0, slice(0, 3)), (1, slice(3, 6)), (2, slice(6, None)), (3, slice(0, 3))):
    F_ = _grp(g, sl)
    if not len(F_): continue
    e = np.sort(np.concatenate([F_[:, [0, 1]], F_[:, [1, 2]], F_[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True)
    for kind, sel in ((0, c > 1), (1, c == 1)):
        L = u[sel].astype(np.uint32).ravel(); wire.append([off, len(L), g, kind]); lines.append(L); off += len(L)
print('alambre', [(w[2], w[3], w[1] // 2) for w in wire])
data = {k: b64(np.concatenate(v)) for k, v in bufs.items()}; data['I'] = b64(np.concatenate([np.concatenate(idx).ravel()] + lines))
# ---- texturas
def jpg(a, size, q=88):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)[..., :3]).resize((size, size), Image.LANCZOS); bio = io.BytesIO(); im.save(bio, 'JPEG', quality=q, subsampling=0)
    return 'data:image/jpeg;base64,' + base64.b64encode(bio.getvalue()).decode()
def png(a, size):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)[..., :3]).resize((size, size), Image.LANCZOS); bio = io.BytesIO(); im.save(bio, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(bio.getvalue()).decode()
def ld(p):
    a = load_ftex(p); a = np.asarray(a, np.float64); return a * 255.0 if a.max() <= 1.001 else a
tex = {}
# (14/12) el torso usa la mitad de arriba del atlas 4096 (v 0..0.473): el visor la manda recortada (el shader multiplica v por 2 en el
# torso) y en alta: relieve y brillo 4096 x 2048 (los poros se ven), color 2048 x 1024. TORSO_DIR = mapas nuevos (mapas_torso.py, npy)
TD = os.environ.get('TORSO_DIR')
def jpgr(a, w, h, q=88):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)[..., :3]).resize((w, h), Image.LANCZOS); bio = io.BytesIO(); im.save(bio, 'JPEG', quality=q, subsampling=0)
    return 'data:image/jpeg;base64,' + base64.b64encode(bio.getvalue()).decode()
def tmap(name):
    a = np.load(TD + '/' + name + '.npy').astype(np.float64) if TD else ld(TB + name + '.ftex')
    return a[:a.shape[0] // 2]
for t in range(1, 7):
    tex['arm%d' % t] = jpg(np.load(BSM + '/arm_%d_bsm_2k.npy' % t).astype(np.float64), 2048, 86); tex['torso%d' % t] = jpgr(tmap('torso_%d_bsm' % t), 2048, 1024, 86); print('tono', t)
tex['armN'] = jpg(np.load(os.environ['NRMV']).astype(np.float64) if os.environ.get('NRMV') else ld(PK + 'sourceimages/arm_nrm.ftex'), 2048, 93); tex['torsoN'] = jpgr(tmap('torsob_nrm'), 4096, 2048, 92)   # NRMV: normal de prueba (npy 2048)
srm = np.load(SRMN).astype(np.float64)
raw = open(PK + 'textures/pes_limb_micro_m.dds', 'rb').read(); hdr = 148 if raw[84:88] == b'DX10' else 128
wM = int.from_bytes(raw[16:20], 'little'); mm = np.frombuffer(raw, np.uint8, count=wM * wM * 4, offset=hdr).reshape(wM, wM, 4).astype(np.float64)
aon = np.load(AON).astype(np.float64); aon = aon * 255.0 if aon.max() <= 1.001 else aon
mmr = np.stack([np.asarray(Image.fromarray(mm[..., 2].astype(np.uint8)).resize((1024, 1024), Image.BILINEAR)).astype(np.float64), np.asarray(Image.fromarray(aon.astype(np.uint8)).resize((1024, 1024), Image.LANCZOS)).astype(np.float64)], -1)   # una, AO
# (08/12) el brazo en el juego (piel real, x293) no usa arm_srm sino las zonas de pes_var_arm_skin_a (BC5_SNORM): se muestran esas
def bc5s(path, n=2048):
    r = np.frombuffer(open(path, 'rb').read(), np.uint8, count=n * n, offset=148).reshape(n // 4, n // 4, 16); out = np.zeros((n, n, 2))
    for c in range(2):
        b = r[..., 8 * c:8 * c + 8]; e0 = b[..., 0].astype(np.int8).astype(np.float64); e1 = b[..., 1].astype(np.int8).astype(np.float64)
        bits = np.zeros(b.shape[:2], np.uint64)
        for i in range(6): bits |= b[..., 2 + i].astype(np.uint64) << np.uint64(8 * i)
        pal = np.zeros(b.shape[:2] + (8,)); pal[..., 0] = e0; pal[..., 1] = e1; gt = e0 > e1
        for i in range(1, 7): pal[..., i + 1] = np.where(gt, ((7 - i) * e0 + i * e1) / 7, ((5 - i) * e0 + i * e1) / 5 if i < 5 else (-127 if i == 5 else 127))
        for py in range(4):
            for px in range(4):
                ix = ((bits >> np.uint64(3 * (py * 4 + px))) & np.uint64(7)).astype(np.int64)
                out[py::4, px::4, c] = np.take_along_axis(pal, ix[..., None], -1)[..., 0] / 127.0
    return np.clip(out, 0, 1)
ska = bc5s('/home/user/repo/package/PES21FX/textures/pes_var_arm_skin_a.dds'); Zh = np.load('/home/user/w/tex/bake4k_o7.npz'); hmk0 = np.zeros((2048, 2048), bool); mh0 = Zh['owner'] != 3; hmk0[Zh['ys'][mh0].astype(int) // 2, Zh['xs'][mh0].astype(int) // 2] = True
from scipy.ndimage import binary_dilation
hmk0 = binary_dilation(hmk0, iterations=10); print('brazo en el juego: brillo %.2f rugosidad %.2f' % (ska[~hmk0][:, 0].mean(), ska[~hmk0][:, 1].mean()))
# (08/12 b) como aa7d: nivel de la piel real (zonas del brazo; mano 0.80 / 0.66) x detalle de arm_srm (R / 0.887, G - 0.698)
dR = np.clip(srm[..., 0] / 255.0 / 0.887, 0.2, 1.15); dG = srm[..., 1] / 255.0 - 0.698
srm[..., 0] = np.clip(np.where(hmk0, 0.80, ska[..., 0]) * dR, 0, 1) * 255; srm[..., 1] = np.clip(np.where(hmk0, 0.66, ska[..., 1]) + dG, 0, 1) * 255
s1 = srm[..., :3]
tex['armS'] = jpg(np.stack([s1[..., 0], s1[..., 1], np.asarray(Image.fromarray(aon.astype(np.uint8))).astype(np.float64)], -1), 2048, 92)     # R brillo, G rugosidad, B oclusion
mk3 = np.asarray(Image.fromarray(mm[..., :3].astype(np.uint8)).resize((1024, 1024), Image.BILINEAR)).astype(np.float64)
tex['armX'] = jpg(mk3, 1024, 90)                                                       # R dorso, G palma, B una (mascara del microdetalle)
for nm_, key_ in (('pes_limb_micro_d.dds', 'micD'), ('pes_limb_micro_v.dds', 'micV')):  # mosaicos de 20 mm del juego: RG normal, B cavidad
    rm = open('/home/user/repo/package/PES21FX/textures/' + nm_, 'rb').read(); am = np.frombuffer(rm, np.uint8, count=1024 * 1024 * 4, offset=128).reshape(1024, 1024, 4).astype(np.float64)
    tex[key_] = jpg(np.stack([am[..., 0], am[..., 1], am[..., 3]], -1), 1024, 92)
# relieve de tension: brazo = musculo marcado (campo de pes_arm_musc) + banda de venas / tendones; mano = arrugas de flexion (w de pes_veins_arm)
mz = np.load('/home/user/w/arrugas/arm_musc_2k.npz'); bd = np.load('/home/user/w/arrugas/arm_tenso_band.npy').astype(np.float64)
tsx = 0.5 * mz['sx'].astype(np.float64) + 1.3 * bd[0]; tsy = 0.5 * mz['sy'].astype(np.float64) + 1.3 * bd[1]
# (08/12 c, Agustin: "las arrugas son de baja calidad y feas" + "el musculo marcado deberia marcar la mano tambien") sin arrugas de
# flexion aparte. Mano tensa = lo que el relieve de la mano YA trae a escala de tendones / nudillos / venas (pendientes del normal
# entre 1.4 y 8 mm), mas marcado, en el dorso; entra de a poco desde la muneca. Va con el mismo control que el musculo del brazo.
from scipy.ndimage import gaussian_filter as _gf
Zb = np.load('/home/user/w/tex/bake4k_o7.npz'); hmk = np.zeros((2048, 2048), bool); mh_ = Zb['owner'] != 3; hy_ = Zb['ys'][mh_].astype(int) // 2; hx_ = Zb['xs'][mh_].astype(int) // 2; hmk[hy_, hx_] = True
nb_ = np.load(os.environ.get('NRM2K', '/tmp/wf/arm_nrm_2k.npy')).astype(np.float64); nx_ = (nb_[..., 0] - 127.5) / 127.5; ny_ = (nb_[..., 1] - 127.5) / 127.5
nz_ = np.sqrt(np.clip(1 - nx_ ** 2 - ny_ ** 2, 0.04, 1)); hf_ = hmk.astype(np.float64)
def _bp(a): return (_gf(a * hf_, 4) / np.maximum(_gf(hf_, 4), 1e-3) - _gf(a * hf_, 24) / np.maximum(_gf(hf_, 24), 1e-3)) * hf_
dor_ = np.asarray(Image.fromarray(mm[..., 0].astype(np.uint8)).resize((2048, 2048), Image.BILINEAR)).astype(np.float64); pal_ = np.asarray(Image.fromarray(mm[..., 1].astype(np.uint8)).resize((2048, 2048), Image.BILINEAR)).astype(np.float64)
nl_ = np.asarray(Image.fromarray(mm[..., 2].astype(np.uint8)).resize((2048, 2048), Image.BILINEAR)).astype(np.float64) / 255
dw_ = (1.0 - nl_) * hf_    # (08/12 d, Agustin: "falta marcar la palma") dorso y palma; solo las unas quedan afuera
Wp_ = np.array([0.5958, 1.0782, 0.0630]); Ap_ = np.array([0.6661, -0.7404, 0.0902]); Ph_ = Zb['P'][mh_].astype(np.float64); sw_ = np.zeros((2048, 2048)); sw_[hy_, hx_] = (np.c_[np.abs(Ph_[:, 0]), Ph_[:, 1:]] - Wp_) @ Ap_
fw_ = np.clip(sw_ / 0.03, 0, 1); KT = float(os.environ.get('KTH', '3.0'))
hsx = KT * _bp(nx_ / nz_) * dw_ * fw_; hsy = KT * _bp(ny_ / nz_) * dw_ * fw_
tsx = np.where(hmk, hsx, tsx); tsy = np.where(hmk, hsy, tsy); print('tension: pendiente max brazo %.2f mano %.2f (p99 %.2f)' % (np.abs(tsx[~hmk]).max(), np.abs(tsx[hmk]).max(), np.percentile(np.abs(hsx[hmk]), 99)))
# (08/12 e, Agustin: "un normal detallado de relieve de tension de cada dedo, partes de la palma y nudillos") alturas por parte
# (tension/tension_mano.py): RGBA 1 = pulgar, indice, medio, anular; RGBA 2 = menique, tenar, hipotenar, hueco. 128 + mm / 1.5 x 127
from scipy.ndimage import distance_transform_edt as _edt
TM = np.load(os.environ.get('TMANO', '/tmp/tension_mano.npz'))['H'].astype(np.float64)
_c = np.zeros((2048, 2048), bool); _c[hy_, hx_] = True; _ix = _edt(~_c, return_distances=False, return_indices=True); TM = TM[:, _ix[0], _ix[1]]
def _png4(A):
    im = Image.fromarray(np.clip(np.round(128 + A / 1.5 * 127), 0, 255).astype(np.uint8), 'RGBA'); bio = io.BytesIO(); im.save(bio, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(bio.getvalue()).decode()
tex['hT1'] = _png4(np.stack([TM[0], TM[1], TM[2], TM[3]], -1)); tex['hT2'] = _png4(np.stack([TM[4], TM[5], TM[6], TM[7]], -1))
tex['hT3'] = _png4(np.stack([TM[8], TM[9], TM[10] * 1.5, np.zeros_like(TM[8])], -1)) if len(TM) > 8 else _png4(np.zeros((2048, 2048, 4)))   # tendones, pulgar, zona tirante (0..1 -> 0..1.5)
print('tension por partes: %d KB' % ((len(tex['hT1']) + len(tex['hT2'])) // 1024))
# cierre de cada dedo por pose (suma de los angulos de sus articulaciones respecto del hueso anterior)
def _ang(Ra, Rb): R = np.asarray(Rb) @ np.asarray(Ra).T; return np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
for pj, (n_, M) in zip(PJ, poses):
    cl = []
    for f, full in (('thumb', 110.0), ('index', 200.0), ('middle', 200.0), ('ring', 200.0), ('pinky', 200.0)):
        ch = ['skh_%s_mata_l' % f, 'skh_%s_mcp_l' % f, 'skh_%s_pip_l' % f] + ([] if f == 'thumb' else ['skh_%s_dip_l' % f])
        Rs = [np.asarray(M[b][0]) if b in M else np.eye(3) for b in ch]
        cl.append(float(np.clip(sum(_ang(Rs[i], Rs[i + 1]) for i in range(len(Rs) - 1)) / full, 0, 1)))
    pj['c'] = [round(v, 3) for v in cl]
    # (08/12 09:1x) esfuerzo de extension por dedo (los tendones del dorso se marcan con los dedos estirados / separados):
    # MCP en hiperextension (angulo < 0) y separacion; pulgar estirado (angulos < 0) o abierto
    ang = dict(REALES).get(n_)
    ex = [0.0] * 5
    if ang:
        ab = ang.get('abd', {})
        ex[0] = float(np.clip(max(0.0, -ang['thumb'][0]) / 5.0 + max(0.0, -ang['thumb'][1]) / 8.0 + ab.get('thumb', 0) / 24.0, 0, 1))
        for i_, f in enumerate(('index', 'middle', 'ring', 'pinky')):
            ex[i_ + 1] = float(np.clip(max(0.0, -ang[f][0]) / 18.0 + ab.get(f, 0) / 30.0, 0, 1))
    pj['e'] = [round(v, 3) for v in ex]
print('cierre por pose:', [(p['n'], p['c'], p['e']) for p in PJ])
tex['armT'] = jpg(np.stack([127.5 + tsx / 1.2 * 127.5, 127.5 + tsy / 1.2 * 127.5, hmk * 255.0], -1), 2048, 93)
# (14/12) brillo del torso como en el juego con piel real: zonas de pes_var_torso_skin_a (BC5 SNORM 2048 x 1024 = v 0..0.5); con los
# mapas nuevos ademas el detalle del srm como en el brazo (R / 0.887, G - 0.698: el cambio de aa7d); con los viejos el juego no lee su srm
def bc5r(path, w, h):
    r = np.frombuffer(open(path, 'rb').read(), np.uint8, count=w * h, offset=148).reshape(h // 4, w // 4, 16); out = np.zeros((h, w, 2))
    for c in range(2):
        b = r[..., 8 * c:8 * c + 8]; e0 = b[..., 0].astype(np.int8).astype(np.float64); e1 = b[..., 1].astype(np.int8).astype(np.float64)
        bits = np.zeros(b.shape[:2], np.uint64)
        for i in range(6): bits |= b[..., 2 + i].astype(np.uint64) << np.uint64(8 * i)
        pal = np.zeros(b.shape[:2] + (8,)); pal[..., 0] = e0; pal[..., 1] = e1; gt = e0 > e1
        for i in range(1, 7): pal[..., i + 1] = np.where(gt, ((7 - i) * e0 + i * e1) / 7, ((5 - i) * e0 + i * e1) / 5 if i < 5 else (-127 if i == 5 else 127))
        for py in range(4):
            for px in range(4):
                ix = ((bits >> np.uint64(3 * (py * 4 + px))) & np.uint64(7)).astype(np.int64)
                out[py::4, px::4, c] = np.take_along_axis(pal, ix[..., None], -1)[..., 0] / 127.0
    return np.clip(out, 0, 1)
tsk = bc5r('/home/user/repo/package/PES21FX/textures/pes_var_torso_skin_a.dds', 2048, 1024)
tsk = np.stack([np.asarray(Image.fromarray((tsk[..., c] * 255).astype(np.uint8)).resize((4096, 2048), Image.BILINEAR)).astype(np.float64) / 255 for c in range(2)], -1)
ts = tmap('torsob_srm') / 255.0
if TD: tR = np.clip(tsk[..., 0] * np.clip(ts[..., 0] / 0.887, 0.2, 1.15), 0, 1); tG = np.clip(tsk[..., 1] + ts[..., 1] - 0.698, 0, 1)
else: tR, tG = tsk[..., 0], tsk[..., 1]
print('torso en el juego: brillo %.2f rugosidad %.2f' % (np.median(tR), np.median(tG)))
tex['torsoS'] = jpgr(np.stack([tR * 255, tG * 255, np.full(tR.shape, 255.0)], -1), 4096, 2048, 92)
if fm:
    FT = FD + 'sourceimages/#windx11/'
    def _dds(f): return np.asarray(Image.open(FT + f).convert('RGBA')).astype(np.float64)
    tex['faceA'] = jpg(_dds('face_bsm_alp.dds'), 2048, 88); tex['faceN'] = jpg(_dds('face_nrm.dds'), 2048, 93)
    _fs = _dds('face_srm.dds'); tex['faceS'] = jpg(np.stack([_fs[..., 0], _fs[..., 1], np.full(_fs.shape[:2], 255.0)], -1), 1024, 90)
    # (14/12) color aproximado como en el juego: el shader de tono (pes_skintone) acerca el torso a la piel de la cara; aca, un factor
    # por canal (lineal) = color medio del cuello de la cara / color medio del torso junto al cuello, por tono
    def _smp(img, uv):
        h_, w_ = img.shape[:2]; x_ = np.clip((uv[:, 0] % 1) * w_, 0, w_ - 1).astype(int); y_ = np.clip((uv[:, 1] % 1) * h_, 0, h_ - 1).astype(int); return img[y_, x_, :3]
    _lin = lambda c: (c / 255.0) ** 2.2
    _fa = _dds('face_bsm_alp.dds'); _fm = fm[0]; _sel = _fm.P[:, 1] < 1.56
    _cf = _lin(_smp(_fa, _fm.UV[_sel])).mean(0)
    _tv = np.concatenate([m.P for m in ms[:2]]); _tu = np.concatenate([m.UV for m in ms[:2]]); _near = np.abs(_tv[:, 0]) < 0.12
    _near &= (_tv[:, 1] > 1.40) & (_tv[:, 1] < 1.56)
    tint = []
    for t in range(1, 7):
        _ct = _lin(_smp(ld(TB + 'torso_%d_bsm.ftex' % t), _tu[_near])).mean(0); tint.append(np.round(_cf / _ct, 3).tolist())
    print('color cuello cara', np.round(_cf, 3), 'factor por tono', tint)
else: tint = [[1, 1, 1]] * 6
print('huesos totales', len(names)); assert len(names) < 256
meta = dict(nv=base, nt=nt, nl=nl, nf=nf, wire=wire, tint=tint, names=names, fE=[fE.get(n, fE.get(n[:-2] + '_l', 0.0)) if n.endswith(('_l', '_r')) else 0.0 for n in names],
            fS=[fS.get(n, fS.get(n[:-2] + '_l', 0.0)) if n.endswith(('_l', '_r')) else 0.0 for n in names],
            side=[1 if n.endswith('_l') else (-1 if n.endswith('_r') else 0) for n in names], mirror=[gid.get(n[:-2] + '_l', -1) if n.endswith('_r') else -1 for n in names],
            hand=[1 if n.startswith('skh_') else 0 for n in names], handRoot=gid['sk_hand_l'], E=E.tolist(), axE=axE.tolist(), S=S_.tolist(), poses=PJ)
html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'visor_tpl.html'), encoding='utf-8').read()
html = html.replace('/*META*/', json.dumps(meta, ensure_ascii=False)).replace('/*DATA*/', json.dumps(data)).replace('/*TEX*/', json.dumps(tex))
open(OUT, 'w', encoding='utf-8').write(html); print('ok', OUT, len(html) // 1024, 'KB', 'verts', base)
