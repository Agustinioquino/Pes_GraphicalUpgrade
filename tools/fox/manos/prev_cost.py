# Vista del microdetalle de brazo y mano (06/12 azl302): la misma cuenta que aa7d1833 + pes_limb_micro.hlsli (triplanar sobre la
# posicion de reposo, mosaico de 20 mm, mascara del atlas, RNM sobre el normal del atlas, Toksvig y cavidad en el brillo, una lisa).
# Fila de arriba sin microdetalle, fila de abajo con. Luz rasante para que se vea el relieve.
# uso: python3 prev_micro.py <salida.png> <tono> [S]
import sys; sys.path.insert(0, '/home/user/w/scripts')
from prev_textura import *
OUT, TONE = sys.argv[1], sys.argv[2]; S = int(sys.argv[3]) if len(sys.argv) > 3 else 560
import os; TEX = os.environ.get('TEX', '/home/user/w/tex/out2k_sin/'); MIC = os.environ.get('MIC', '/home/user/w/micro/')
BSM = np.load(TEX + 'arm_%s_bsm_2k.npy' % TONE).astype(np.float64) / 255.0
NRM_TB = np.load(TEX + 'arm_nrm_2k_tb.npy').astype(np.float64) / 255.0
NRM_NEW = np.load(TEX + 'arm_nrm_2k.npy').astype(np.float64) / 255.0
NRM = NRM_NEW
SRM = np.load(TEX + 'arm_srm_2k.npy').astype(np.float64) / 255.0

def dds_mips(p, n=1024):
    raw = open(p, 'rb').read(); off = 128; out = []
    while n >= 1:
        a = np.frombuffer(raw, np.uint8, n * n * 4, off).reshape(n, n, 4).astype(np.float64) / 255.0; out.append(a); off += n * n * 4; n //= 2
    return out
MD = dds_mips(MIC + 'pes_limb_micro_d.dds'); MV = dds_mips(MIC + 'pes_limb_micro_v.dds'); MM_ = dds_mips(MIC + 'pes_limb_micro_m.dds')

def wrap_bil(t, u, v):
    Hh, Ww = t.shape[:2]; x = (u % 1.0) * Ww - 0.5; y = (v % 1.0) * Hh - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    def g(yy, xx): return t[yy % Hh, xx % Ww]
    return (g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy
def tri_lin(mips, u, v, lvl):
    lvl = float(np.clip(lvl, 0, len(mips) - 1)); a = int(np.floor(lvl)); b = min(a + 1, len(mips) - 1); f = lvl - a
    return wrap_bil(mips[a], u, v) * (1 - f) + wrap_bil(mips[b], u, v) * f
def tri_tap(mips, q, wgt, lvl, ofs):
    qs = q + ofs
    mX = tri_lin(mips, qs[:, 2], qs[:, 1] + 0.31, lvl); mY = tri_lin(mips, qs[:, 0] + 0.57, qs[:, 2] + 0.13, lvl); mZ = tri_lin(mips, qs[:, 0], qs[:, 1], lvl)
    tX, tY, tZ = mX[:, :3] * 2 - 1, mY[:, :3] * 2 - 1, mZ[:, :3] * 2 - 1
    acc = np.stack([wgt[:, 1] * tY[:, 0] + wgt[:, 2] * tZ[:, 0], wgt[:, 0] * tX[:, 1] + wgt[:, 2] * tZ[:, 1], wgt[:, 0] * tX[:, 0] + wgt[:, 1] * tY[:, 1]], 1)
    cav = wgt[:, 0] * mX[:, 3] + wgt[:, 1] * mY[:, 3] + wgt[:, 2] * mZ[:, 3]
    return acc, cav
def tri_var(mips, q, wgt, lvl):
    l = 0
    for k, (a, b) in enumerate(((2, 1), (0, 2), (0, 1))):
        off = ((0, 0.31), (0.57, 0.13), (0, 0))[k]
        m = tri_lin(mips, q[:, a] + off[0], q[:, b] + off[1], lvl)[:, :3] * 2 - 1
        l = l + wgt[:, k] * np.linalg.norm(m, axis=1)
    return np.clip((1 - l) * 8, 0, 1)
def rnm(n1, n2):
    t = n1 + np.array([0, 0, 1.0]); u = n2 * np.array([-1, -1, 1.0])
    r = t * ((t * u).sum(1) / np.maximum(t[:, 2], 1e-4))[:, None] - u
    return r / np.linalg.norm(r, axis=1, keepdims=True)

def draw_micro(part, R, size, center, scale, micro, light, nrm):
    P, N, T, UV, Fc, P0, N0, T0 = part
    def screen(X): s = X @ R.T - center; return np.stack([s[:, 0] * scale + size / 2, size / 2 - s[:, 1] * scale, -s[:, 2]], 1)
    sp = screen(P); idv, b0, b1 = rasterize(size, size, sp[Fc], '/tmp/_prevmic')
    mk = idv >= 0; ii = np.nonzero(mk); f = Fc[idv[ii]]
    w = np.stack([b0[ii], b1[ii], 1 - b0[ii] - b1[ii]], 1)
    def it(A): return A[f[:, 0]] * w[:, 0:1] + A[f[:, 1]] * w[:, 1:2] + A[f[:, 2]] * w[:, 2:3]
    n = it(N); n /= np.linalg.norm(n, axis=1, keepdims=True)
    t = it(T); t3 = t[:, :3] - n * (t[:, :3] * n).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9)
    B = np.cross(n, t3) * np.where(t[:, 3:4] < 0, -1.0, 1.0)
    uv = it(UV)
    nt = sample(nrm, uv[:, 0], uv[:, 1]); nx = nt[:, 0] * 2 - 1; ny = nt[:, 1] * 2 - 1
    nb = np.stack([nx, ny, np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))], 1)
    alb = srgb2lin(sample(BSM, uv[:, 0], uv[:, 1])[:, :3])
    srm = sample(SRM, uv[:, 0], uv[:, 1])
    brillo = srm[:, 0]; rough = np.minimum(0.56, srm[:, 1])
    mmPx = 1000.0 / scale
    near = np.clip((2.0 - mmPx) / 1.2, 0, 1); close = np.clip((0.4 - mmPx) / 0.25, 0, 1)
    var = np.zeros(len(uv)); cav = np.zeros(len(uv)); nail = np.zeros(len(uv))
    if micro:
        msk = sample(MM_[0], uv[:, 0], uv[:, 1]); wD, wV, nail = msk[:, 0], msk[:, 1], msk[:, 2]
        bcav = 1 - 0.85 * (1 - msk[:, 3]); alb = alb * (1 + (np.array([0.84, 0.79, 0.78]) - 1) * (1 - bcav)[:, None]); brillo = brillo * (0.3 + 0.7 * bcav)
        p0 = it(P0); n0 = it(N0); n0 /= np.linalg.norm(n0, axis=1, keepdims=True)
        t0 = it(T0); tr = t0[:, :3] - n0 * (t0[:, :3] * n0).sum(1, keepdims=True); tr /= np.maximum(np.linalg.norm(tr, axis=1, keepdims=True), 1e-9)
        br = np.cross(n0, tr) * np.where(t0[:, 3:4] < 0, -1.0, 1.0)
        wg = np.abs(n0) ** 4; wg /= wg.sum(1, keepdims=True); wg = np.maximum(wg - 0.03, 0); wg /= wg.sum(1, keepdims=True)
        q = p0 / 0.020
        lvl = np.log2(max(mmPx / (20.0 / 1024), 1e-6))
        aD, cD = tri_tap(MD, q, wg, lvl, 0.0); aV, cV = tri_tap(MV, q, wg, lvl, 0.41); wV = wV * 0.6
        acc = aD * wD[:, None] + aV * wV[:, None]; cv = cD * wD + cV * wV
        var = (tri_var(MD, q, wg, lvl + 2.585) * wD + tri_var(MV, q + 0.41, wg, lvl + 2.585) * wV) if near > 0.001 else var
        dN = acc - n0 * (acc * n0).sum(1, keepdims=True)
        dT = np.stack([(dN * tr).sum(1), (dN * br).sum(1)], 1) * near
        nd = np.concatenate([dT, np.ones((len(dT), 1))], 1); nd /= np.linalg.norm(nd, axis=1, keepdims=True)
        nb = rnm(nb, nd); cav = cv * near
        rough = rough + (np.minimum(rough, 0.30) - rough) * nail; brillo = brillo + (np.maximum(brillo, 0.75) - brillo) * nail
        a = rough ** 2; a = np.sqrt(np.clip(a * a + 0.10 * var, 0, 1)); rough = np.sqrt(a)
        rough = np.clip(rough + 0.08 * cav * close, 0, 1); brillo = brillo * (1 - cav * (0.15 + 0.30 * close))
    Nn = nb[:, 0:1] * t3 + nb[:, 1:2] * B + nb[:, 2:3] * n; Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    Rv = np.asarray(R); L = np.array(light, float); L /= np.linalg.norm(L); Lw = Rv.T @ L; V = Rv.T @ np.array([0, 0, -1.0])
    ndl = np.clip(Nn @ Lw, 0, 1)
    dif = np.clip((Nn @ Lw + 0.25) / 1.25, 0, 1) ** 1.4   # un poco de dispersion (piel)
    Hh = Lw + V; Hh /= np.linalg.norm(Hh)
    al = np.maximum(rough ** 2, 0.02); ex = 2.0 / al ** 2 - 2.0
    spec = brillo * 0.05 * (ex + 8) / 8 * np.clip(Nn @ Hh, 0, 1) ** ex * ndl
    amb = 0.16 + 0.06 * (Nn @ np.array([0, 1.0, 0]))
    col = alb * (amb + 1.1 * dif)[:, None] + spec[:, None]
    img = np.zeros((size, size, 3)); img[:] = srgb2lin(np.array([38, 40, 46]) / 255.0); img[ii] = col
    return Image.fromarray((lin2srgb(img) * 255).astype(np.uint8))

H = frame(os.environ.get('HAND', '/home/user/w/out7/hand_l.fmdl')); palm, up, lat = H['palm'], H['up'], H['lat']
hs = Mesh(os.environ.get('HAND', '/home/user/w/out7/hand_l.fmdl'), 0)
rel = relaxed(os.environ.get('HAND', '/home/user/w/out7/hand_l.fmdl'), '/mnt/project-files/manos/datos_shader/pes_hand_l.dds', 0.55)
Ph, Nh, Th = hs.posed(rel); hand = (Ph, Nh, Th, hs.UV, hs.faces, hs.P, hs.N, hs.T)
am = Mesh('/home/user/w/out6b/arm.fmdl', 0)
arm = (am.P, am.N, am.T, am.UV, am.faces, am.P, am.N, am.T)
def fit(P, sel, R, frac):
    q = P[sel] @ R.T; c = 0.5 * (q.min(0) + q.max(0)); return c, frac * S / max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
# vistas: (titulo, parte, R, centro, escala, luz)
V = []
R = look(palm - 0.25 * up); sel = np.arange(len(Ph)); c, sc = fit(Ph, sel, R, 0.95)
V.append(('mano entera (dorso)', hand, R, c, sc, (-0.75, 0.35, -0.4)))
knk = (Ph - H['joints']['middle'][0] if 'joints' in H else Ph) if False else None
# dorso de cerca: 6 cm alrededor del centro del dorso
q = Ph @ R.T; ctr = np.median(q[(np.abs(Nh @ palm) > 0.6)], 0); c2 = np.array([ctr[0], ctr[1], ctr[2]])
V.append(('dorso de cerca (6 cm)', hand, R, c2, S / 0.06, (-0.8, 0.3, -0.35)))
R2 = look(-palm - 0.15 * up); q2 = Ph @ R2.T; c3 = np.median(q2[(Nh @ palm) < -0.6], 0)
V.append(('palma de cerca (6 cm)', hand, R2, c3, S / 0.06, (-0.8, 0.35, -0.35)))
V = [V[0]]
c5, sc5 = fit(Ph, np.arange(len(Ph)), R2, 0.95); V.append(('mano entera (palma)', hand, R2, c5, sc5, (-0.75, 0.35, -0.4)))
fing = sum(hs.W[:, hs.nm[n]] for n in hs.nm if ('_pip_' in n or '_dip_' in n) and 'thumb' not in n) > 0.5
qf = Ph[fing] @ R.T; cf = 0.5 * (qf.min(0) + qf.max(0)); V.append(('dedos de cerca (dorso)', hand, R, cf, 0.95 * S / max(np.ptp(qf[:, 0]), np.ptp(qf[:, 1])), (-0.8, 0.3, -0.35)))
V.append(('palma de cerca (6 cm)', hand, R2, c3, S / 0.06, (-0.8, 0.35, -0.35)))
R3 = look(lat * 0.9 + palm * 0.45 - 0.1 * up); c6, sc6 = fit(Ph, np.arange(len(Ph)), R3, 0.95)
V = [V[0], ('de costado', hand, R3, c6, sc6, (-0.6, 0.5, -0.5)), V[2], V[3]]
if os.environ.get('VISTA') == 'unas':
    V = []; DN = np.load(os.environ.get('UNAS2K', '/tmp/unas1/unas_2k.npz'))['din']
    dv = DN[np.clip((hs.UV[:, 1] % 1 * 2048).astype(int), 0, 2047), np.clip((hs.UV[:, 0] % 1 * 2048).astype(int), 0, 2047)]
    for fn in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        bn = [n for n in hs.nm if fn in n][-1]; sel = np.nonzero((hs.W[:, hs.nm[bn]] > 0.6) & (dv < 0.001))[0]
        d = -Nh[sel].mean(0); d /= np.linalg.norm(d)
        tipd = Ph[sel].mean(0) - Ph[hs.W[:, hs.nm[[n for n in hs.nm if fn in n][-2]]] > 0.6].mean(0); tipd /= np.linalg.norm(tipd)
        Rn = look(d + float(os.environ.get('INCL', '0')) * tipd); q = Ph[sel] @ Rn.T; cn = 0.5 * (q.min(0) + q.max(0))
        V.append((fn, hand, Rn, cn, S / float(os.environ.get('ANCHO', '0.030')), (-0.6, 0.45, -0.55)))
ROWS = [(os.environ.get('LAB', 'AHORA'), NRM_NEW, True)]
im = Image.new('RGB', (S * len(V), len(ROWS) * S + 30), (20, 20, 24)); dr = ImageDraw.Draw(im)
for j, (lab, part, Rr, cc, sc, lt) in enumerate(V):
    for i, (rl, nr, mic) in enumerate(ROWS):
        a = draw_micro(part, Rr, S, cc, sc, mic, lt, nr); im.paste(a, (j * S, 30 + i * S))
    dr.text((j * S + 8, 8), lab, fill=(255, 255, 255))
for i, (rl, nr, mic) in enumerate(ROWS): dr.text((8, 36 + i * S), rl, fill=(255, 230, 160))
im.save(OUT); print('ok', OUT)
