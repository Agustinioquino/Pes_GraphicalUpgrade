# Brazo: reposo -> pose normal -> apretado, con transicion (06/12 16:18-16:19 Agustin: "otro normal para los brazos donde se marquen
# los musculos como si se estuviera marcando el musculo", "vistas del bicep en reposo, en una pose normal y apretado, con transiciones").
# Tension t 0..1: (a) VOLUMEN en la malla: el biceps se acorta y sube (pico mas arriba y mas alto, abajo se afina hacia el tendon), triceps
# y antebrazo (braquiorradial, flexores, extensores) abultan; (b) NORMAL "musculo marcado" (mapa aparte, 2048): el mismo campo con los
# surcos entre musculos mas hondos y finos de lo que da la malla + (c) venas / tendones reforzados (banda 1.5-9 mm del normal real).
# Referencias de forma: Goldfinger "Human Anatomy for Artists", Proko (biceps, triceps en herradura, braquiorradial).
# uso: python3 prev_biceps_tension.py <salida.png> <tono> [S]
import sys, os
OUTP, TONO = sys.argv[1], sys.argv[2]; SZ = int(sys.argv[3]) if len(sys.argv) > 3 else 440
src = open('/home/user/w/scripts/prev_cost.py').read().split("H = frame(os.environ")[0]
src = src.replace("OUT, TONE = sys.argv[1], sys.argv[2]", "OUT, TONE = OUTP, TONO").replace("int(sys.argv[3]) if len(sys.argv) > 3 else 560", "SZ")
exec(compile(src, 'prev_cost', 'exec'))
sys.path.insert(0, '/home/user/w/tools'); sys.path.insert(0, '/home/user/repo/tools/fox'); sys.path.insert(0, '/home/user/w/sg/tools/fox/torso')
import types; sys.modules.setdefault('make_fpk_sin_short', types.SimpleNamespace(entries=None))
from sculpt_brazo import frame_side, g, ss
from ajustar_hombro import ring
from scipy.ndimage import gaussian_filter
am = Mesh('/home/user/w/out6b/arm.fmdl', 0); T0 = am.faces; inv, Pw, Tw, be, an = ring(am.P, T0)
sel, S_, E, a, Lh, ant, lat = frame_side(am.P, am.W, am.nm, 'l', am.P[an])
Fo = am.W[:, am.nm['dsk_forearm_t_l']] + am.W[:, am.nm['dsk_forearm_l']] + am.W[:, am.nm['sk_forearm_l']]
dd = (am.P - E) @ a; far = sel & (Fo > 0.5) & (dd > np.percentile(dd[sel & (Fo > 0.5)], 96)); Wr = am.P[far].mean(0)
a2 = Wr - E; Lf = np.linalg.norm(a2); a2 /= Lf
def musc(P, t, fino=0.0):
    """campo de tension (m) en P; fino = 1 agrega los surcos finos que solo van al normal"""
    def polar(o, ax, L):
        d = P - o; s = (d @ ax) / L; r = d - np.outer(d @ ax, ax); an_ = ant - (ant @ ax) * ax; an_ /= np.linalg.norm(an_); la_ = np.cross(ax, an_) * np.sign(np.cross(ax, an_) @ lat)
        return s, np.degrees(np.arctan2(r @ la_, r @ an_))
    h = np.zeros(len(P))
    s, th = polar(S_, a, Lh)
    def ang(c, w): return g(((th - c + 180) % 360 - 180) / w)
    up = ss((s - 0.10) / 0.12) * (1 - ss((s - 0.98) / 0.06))
    cb = 0.57 - 0.07 * min(t, 1.0)
    hu = 4.2 * g((s - cb) / (0.17 - 0.03 * min(t, 1.0))) * ang(-6, 26) - 1.6 * g((s - 0.86) / 0.08) * ang(-6, 22) + 1.1 * g((s - 0.94) / 0.05) * ang(-8, 7)
    hu += -1.5 * g((s - 0.60) / 0.20) * (ang(-70, 8) + ang(68, 8))
    hu += 2.2 * g((s - 0.38) / 0.14) * ang(135, 18) + 2.0 * g((s - 0.45) / 0.17) * ang(-150, 22) - 1.3 * g((s - 0.72) / 0.12) * ang(180, 22) - 0.8 * g((s - 0.40) / 0.05) * ang(85, 10)
    if fino: hu += -0.45 * g((s - 0.52) / 0.15) * ang(-6, 3.5) - 0.5 * g((s - 0.42) / 0.16) * ang(172, 4) - 0.6 * g((s - 0.60) / 0.2) * (ang(-70, 3.5) + ang(68, 3.5))
    h += hu * up
    s, th = polar(E, a2, Lf)
    lo = ss((s - 0.02) / 0.08) * (1 - ss((s - 0.97) / 0.05))
    hf = 2.2 * g((s - 0.18) / 0.14) * ang(55, 22) + 2.0 * g((s - 0.25) / 0.16) * ang(-55, 26) - 0.9 * g((s - 0.25) / 0.18) * ang(0, 8) + 1.4 * g((s - 0.25) / 0.15) * ang(140, 25) - 0.7 * g((s - 0.40) / 0.25) * ang(-150, 8)
    hf += 0.5 * g((s - 0.88) / 0.08) * (ang(-8, 4) + ang(12, 4))
    if fino: hf += -0.4 * g((s - 0.3) / 0.2) * (ang(28, 3.5) + ang(-25, 3.5) + ang(100, 3.5))
    h += hf * lo
    return 1e-3 * h * t * float(os.environ.get("KM", "1.7"))
# ---- musculos ACTUALES del juego (pes_limbs.hlsli PesArmBulge, x263 = 1, w166 = 1), para comparar
import struct as _st
_d = open('/home/user/w/var_new/pes_limb_arm_u.dds', 'rb').read(); _A = np.frombuffer(_d[148:], np.float32).reshape(2, -1, 4); WV = _A[1]
def shader_bulge(rest, deg, t):
    def sm(a, b, x): x = np.clip((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)
    def B(c, sa, sp):
        d = rp - np.array(c); al = d @ ax; pp = d - np.outer(al, ax); return np.exp(-al * al / sa**2 - (pp * pp).sum(1) / sp**2)
    rp = rest.copy(); rp[:, 0] = np.abs(rp[:, 0]); ax = np.array([0.7772, -0.6253, 0.0699])
    flex = np.clip((np.radians(deg) - 0.2618) * 0.672, 0, 1); fl = float(sm(0.15, 0.9, flex))
    kBi = min(1, 0.5 * fl + 0.7 * t); kFx = t; kTr = 0.4 * t; kDe = 0.0
    w = WV[:len(rest)] if len(WV) >= len(rest) else np.ones((len(rest), 4))
    wx, wy = np.clip(2 * w[:, 0], 0, 1), np.clip(2 * w[:, 1], 0, 1)
    b = (0.0055 * kBi * B((0.3305, 1.3058, 0.0668), 0.040, 0.032) + 0.0018 * fl) * wx
    b += (0.0030 * fl * B((0.4473, 1.2628, 0.0608), 0.035, 0.025) + 0.0012 * fl) * wy
    b += 0.0030 * kFx * wy * B((0.4194, 1.2052, 0.0586), 0.040, 0.022)
    b += 0.0028 * kTr * B((0.3295, 1.3274, -0.0145), 0.038, 0.024)
    b += 0.0084 * fl * B((0.3982, 1.2654, -0.0085), 0.020, 0.016) - 0.0015 * fl * B((0.3857, 1.2718, 0.0567), 0.014, 0.012)
    fW = sm(0.012, 0.045, -((rp - np.array([0.5958, 1.0782, 0.063])) @ ax))
    return np.minimum(b, 0.0095) * fW, 0.0084 * fl * B((0.3982, 1.2654, -0.0085), 0.020, 0.016) * fW
print('vertices', len(am.P), 'tabla', len(WV))
# ---- normal "musculo marcado" (2048, lado izquierdo y derecho por simetria en x)
Z = np.load('/home/user/w/tex/bake4k_o7.npz'); m3 = Z['owner'] == 3; ys = Z['ys'][m3].astype(np.int64); xs = Z['xs'][m3].astype(np.int64)
P = Z['P'][m3].astype(np.float64); N = Z['N'][m3].astype(np.float64); Tg = Z['T'][m3].astype(np.float64)
key = (ys // 2) * 2048 + xs // 2; uq, first = np.unique(key, return_index=True); P2 = P[first]; N2 = N[first]; T2 = Tg[first]
t3 = T2[:, :3] - N2 * (T2[:, :3] * N2).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9); b3 = np.cross(N2, t3) * np.where(T2[:, 3:4] < 0, -1.0, 1.0)
mir = np.where(P2[:, 0:1] < 0, np.array([[-1.0, 1, 1]]), 1.0)          # el derecho se evalua espejado
def hm(Q): return musc(Q * mir, 1.0, 1.0)
eps = 0.0004
MX = np.zeros((2048, 2048)); MY = np.zeros((2048, 2048)); yy, xx = uq // 2048, uq % 2048
MX[yy, xx] = -(hm(P2 + eps * t3) - hm(P2 - eps * t3)) / (2 * eps); MY[yy, xx] = -(hm(P2 + eps * b3) - hm(P2 - eps * b3)) / (2 * eps)
np.savez_compressed('/home/user/w/arrugas/arm_musc_2k.npz', sx=MX.astype(np.float16), sy=MY.astype(np.float16)); print('pendiente max del mapa de musculo %.2f' % max(np.abs(MX).max(), np.abs(MY).max()))
a_ = NRM_NEW; x = a_[..., 0] * 2 - 1; y = a_[..., 1] * 2 - 1; z = np.sqrt(np.clip(1 - x * x - y * y, 0.04, 1)); sx = x / z; sy = y / z
bd = np.load('/home/user/w/arrugas/arm_tenso_band.npy').astype(np.float64)
def nrm_at(t):
    ox = sx + t * (0.5 * MX + 1.3 * bd[0]); oy = sy + t * (0.5 * MY + 1.3 * bd[1]); n = np.stack([ox, oy, np.ones_like(ox)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    o = a_.copy(); o[..., 0] = n[..., 0] * 0.5 + 0.5; o[..., 1] = n[..., 1] * 0.5 + 0.5; return o

# ---- cuerpo de la cintura para arriba (06/12 16:25 Agustin): cuerpo_u (torso + brazos) + manos, sin cabeza
sys.path.insert(0, '/home/user/repo/tools'); from texio import load_ftex
from pose_mano import pose_mats
CU = '/home/user/w/cu_new/cuerpo_u_%s.fmdl' % TONO
ms = [Mesh(CU, i) for i in (1, 2, 3, 4)]; arm4 = ms[3]
hl = Mesh('/home/user/w/out7/hand_l.fmdl', 0); hr = Mesh('/home/user/w/out7/hand_r.fmdl', 0); HF = frame('/home/user/w/out7/hand_l.fmdl')
tb = load_ftex('/mnt/project-files/torso_camiseta/instalar_20261203_texturas_v2/torso_%s_bsm.ftex' % TONO).astype(np.float64)
tb = np.asarray(Image.fromarray((tb[..., :3] * 255).astype(np.uint8)).resize((2048, 2048), Image.LANCZOS)).astype(np.float64) / 255.0
def atlas(a, b): return np.concatenate([a, b], 1)
BSM_A = atlas(BSM[..., :3], tb)
SRM_A = atlas(SRM[..., :3], np.broadcast_to(np.array([0.55, 0.52, 0.0]), (2048, 2048, 3)))
flat = np.zeros((2048, 2048, NRM_NEW.shape[2])); flat[..., 0] = 0.5; flat[..., 1] = 0.5; flat[..., 2:] = 1.0
mm0 = MM_[0]; mt = np.zeros_like(mm0); mt[..., 3] = 1.0; MM_[0] = atlas(mm0, mt)
BSM = BSM_A; SRM = SRM_A
def uvA(uv, right): o = uv.copy(); o[:, 0] = np.clip(o[:, 0], 0.001, 0.999) * 0.5 + (0.5 if right else 0); return o
Sx = np.diag([-1.0, 1, 1])
def mirM(M): return {k[:-2] + '_r': (Sx @ R @ Sx, Sx @ t) for k, (R, t) in M.items() if k.endswith('_l')}
def comp(Me, Mh):
    o = dict(Me)
    for k, (Rh, th) in Mh.items():
        Re, te = Me.get(k, Me['sk_hand_l']); o[k] = (Re @ Rh, Re @ th + te)
    return o
relx = relaxed('/home/user/w/out7/hand_l.fmdl', '/mnt/project-files/manos/datos_shader/pes_hand_l.dds', 0.55)
P4 = arm4.P.copy(); N4 = arm4.N.copy(); mir4 = np.where(P4[:, 0:1] < 0, np.array([[-1.0, 1, 1]]), 1.0)
STEPS = [(0, 0.0, 'reposo'), (35, 0.25, 'pose normal'), (75, 0.6, 'doblando'), (115, 1.0, 'apretado')]
front = np.array([0, 0, 1.0])
VIEWS = [front, np.array([0.55, 0.1, -0.85])]
rows = [('HOY en el juego (musculos del shader actual)', 1, 0), ('NUEVO: musculos por separado + normal de tension + venas', 2, 0), ('NUEVO, de atras', 2, 1)]
im = Image.new('RGB', (SZ * len(STEPS), len(rows) * (SZ + 22) + 26), (20, 20, 24)); dr = ImageDraw.Draw(im)
for j, (ang_, t, lab) in enumerate(STEPS):
    dr.text((j * SZ + 6, 6), '%s (codo %d grados, tension %d %%)' % (lab, ang_, int(t * 100)), fill=(255, 255, 255))
    Me, E_, ax_ = elbow(arm4, ang_)
    inm = {i: n for n, i in hl.nm.items()}; Mh = {inm[k]: v for k, v in pose_mats(HF, t, FIST).items()} if t > 0.5 else relx
    Ml = comp(Me, Mh)
    HOM = float(os.environ.get('HOMBRO', '30'))
    full = {'sk_upperarm_l', 'dsk_upperarm_skin_l', 'dsk_upperarm_skin_t_l', 'dsk_upperarm_l', 'dsk_sleeve_l'} | set(Ml)
    part_ = {'dsk_deltoid_l': 0.5, 'dsk_underarm_l': 0.5, 'dsk_underarm_ba_l': 0.35}
    for name in full | set(part_):
        Rs = rodrigues(np.array([0, 0, 1.0]), np.radians(-HOM * part_.get(name, 1.0))); ts = S_ - Rs @ S_
        Re, te = Ml.get(name, (np.eye(3), np.zeros(3))); Ml[name] = (Rs @ Re, Rs @ te + ts)
    Mall = dict(Ml); Mall.update(mirM(Ml))
    for i, (rl, new, vi) in enumerate(rows):
        sb, ole = shader_bulge(P4, ang_, t)
        arm4.P = P4 + N4 * ((musc(P4 * mir4, t) + ole) if new == 2 else sb)[:, None]
        Ps, Ns, Ts, UVs, Fs, P0s, N0s, T0s = [], [], [], [], [], [], [], []; base = 0
        for k, m in enumerate(ms + [hl, hr]):
            Pp, Np, Tp = m.posed(Mall)
            Tp4 = np.concatenate([Tp, m.T[:, 3:4]], 1) if Tp.shape[1] == 3 else Tp
            Ps.append(Pp); Ns.append(Np); Ts.append(Tp4); UVs.append(uvA(m.UV, k < 3)); Fs.append(m.faces + base); base += len(Pp)
            P0s.append(m.P.copy()); N0s.append(m.N); T0s.append(m.T)
        arm4.P = P4
        part = tuple(np.concatenate(x) for x in (Ps, Ns, Ts, UVs, Fs, P0s, N0s, T0s))
        vd = VIEWS[vi]; R = look(-vd / np.linalg.norm(vd), up=(0, 1.0, 0))
        c = np.array([0, 1.19, 0.03]) @ R.T; sc = SZ / float(os.environ.get('ANCHO', '1.12'))
        nA = atlas(nrm_at(t) if new == 2 else NRM_NEW, flat)
        im.paste(draw_micro(part, R, SZ, c, sc, True, (-0.7, 0.35, -0.5), nA), (j * SZ, 26 + i * (SZ + 22) + 20))
for i, (rl, new, vi) in enumerate(rows): dr.text((6, 26 + i * (SZ + 22) + 4), rl + '  (tono %s)' % TONO, fill=(255, 230, 160))
im.save(OUTP); print('ok', OUTP)
