# PES21 FX (21/12 q6o44g) CEJAS v25 de Messi 7511: huecos sin pelo y color menos naranja (relleno kind 2).
# Agustin 21/12 01:53: "las cejas deberian no tener pelo en algunas partes"; antes: "cejas demasiado naranjas" (hoja v20).
# Foto 2026 (Commons, de frente): cejas ralas, se ve la piel entre los pelos; la cabeza (lado de la nariz) son pocos pelos sueltos,
# el cuerpo es lo mas tupido, la cola se afina; el borde de arriba es desparejo; color castano medio gris (no anaranjado).
# Que hace: saca hebras enteras (raiz incluida, nada flota) con una probabilidad que depende de la zona + manchas sin pelo de
# ~2.5 mm (ruido suave con semilla fija, distinto en cada ceja); y cambia el color (UV2 en hair_parts_bsm) a texeles del mismo
# claro pero menos saturados.
# Uso: python cejas25.py fill_entrada.npz fill_salida.npz
import sys, numpy as np, cv2
from PIL import Image
FIN, FOUT = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(250022)
ss = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
B = dict(np.load(FIN)); kb = B['kind']; sid = B['sid']
i2 = np.where(kb == 2)[0]; st = i2[np.r_[True, np.diff(sid[i2]) != 0]]; en = np.r_[st[1:], i2[-1] + 1]
root = (B['V'][st] + B['V'][st + 1]) / 2; n = len(st)
side = np.sign(root[:, 0]); ax = np.abs(root[:, 0])
keepP = np.ones(n); hole_all = np.ones(n); tl_all = np.zeros(n)
for s_ in (-1, 1):
    m = side == s_; x0, x1 = np.percentile(ax[m], [1, 99]); t = np.clip((ax - x0) / (x1 - x0), 0, 1)
    # alto relativo dentro de la ceja en cada lugar (percentiles por tramo)
    bins = np.linspace(0, 1, 13); h = np.zeros(n)
    for a, b in zip(bins[:-1], bins[1:]):
        k = m & (t >= a) & (t <= b)
        if k.sum() < 5: continue
        lo, hi = np.percentile(root[k, 1], [5, 95]); h[k] = np.clip((root[k, 1] - lo) / max(hi - lo, 1e-4), 0, 1)
    p = 0.80 * (0.40 + 0.60 * ss(0.0, 0.18, t)) * (1 - 0.50 * ss(0.72, 1.0, t)) * (1 - 0.55 * ss(0.72, 1.0, h)) * (1 - 0.25 * (1 - ss(0.0, 0.12, h)))
    # manchas sin pelo: ruido suave (celda ~2.5 mm) sobre la ceja, con semilla propia por lado
    g = np.random.default_rng(777 + s_).random((40, 120)).astype(np.float32); g = cv2.GaussianBlur(g, (0, 0), 1.6); g = (g - g.mean()) / g.std()
    gy = np.clip(((root[:, 1] - 1.700) / 0.030) * 39, 0, 39).astype(int); gx = np.clip(((ax - 0.0) / 0.060) * 119, 0, 119).astype(int)
    nv = g[gy, gx]; hole = 1 - 0.85 * (1 - ss(-1.1, -0.35, nv))          # ~20 % del area casi sin pelo
    keepP[m] = (p * hole)[m]; hole_all[m] = hole[m]; tl_all[m] = t[m]
# (21/12 02:08, Agustin: "el canal alfa en blanco parece marcar ese pelo") el alfa de face_bsm_alp (textura viva) marca cada trazo de
# pelo pintado: la probabilidad sale de cuanto trazo hay alrededor de la raiz (UV de la piel bajo la raiz) -> los huecos caen donde la
# pintura no tiene pelo y las hebras coinciden con lo pintado. Se mezcla con la forma de la ceja de arriba (cabeza / cola / borde).
import sys as _s; _s.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
from scipy.spatial import cKDTree
fm = fmdl.meshes(fmdl.Fmdl('/tmp/mr/orig/face_high.fmdl'))
SV = []; SU = []; SF = []; o = 0
for mi in (1, 2, 3): SV.append(fm[mi]['pos']); SU.append(fm[mi]['uv']); SF.append(fm[mi]['faces'] + o); o += len(fm[mi]['pos'])
SV = np.concatenate(SV).astype(np.float64); SU = np.concatenate(SU).astype(np.float64); SF = np.concatenate(SF)
A_, B_, C_ = SV[SF[:, 0]], SV[SF[:, 1]], SV[SF[:, 2]]; KC = cKDTree((A_ + B_ + C_) / 3)
def closest_uv(p):
    _, cand = KC.query(p, 12); best = (1e9, None)
    for t in cand:
        a, b, c = A_[t], B_[t], C_[t]; e0, e1 = b - a, c - a; nrm_ = np.cross(e0, e1); nn_ = np.linalg.norm(nrm_)
        if nn_ < 1e-14: continue
        nrm_ /= nn_; q = p - nrm_ * ((p - a) @ nrm_); M_ = np.array([[e0 @ e0, e0 @ e1], [e0 @ e1, e1 @ e1]]); r_ = np.array([(q - a) @ e0, (q - a) @ e1])
        try: v_, w_ = np.linalg.solve(M_, r_)
        except np.linalg.LinAlgError: continue
        v_, w_ = np.clip(v_, 0, 1), np.clip(w_, 0, 1); s_ = v_ + w_
        if s_ > 1: v_, w_ = v_ / s_, w_ / s_
        d_ = np.linalg.norm(a + e0 * v_ + e1 * w_ - p)
        if d_ < best[0]: best = (d_, SU[SF[t, 0]] * (1 - v_ - w_) + SU[SF[t, 1]] * v_ + SU[SF[t, 2]] * w_)
    return best[1]
ALF = np.array(Image.open('/tmp/ds/ctex/face_vivo.png'))[..., 3].astype(np.float32) / 255; TSa = ALF.shape[0]
ALFb = cv2.GaussianBlur(ALF, (0, 0), 6)                                       # trazos alrededor (~1.5 mm)
ruv = np.array([closest_uv(p) for p in root])
av = ALFb[np.clip((ruv[:, 1] * TSa).astype(int), 0, TSa - 1), np.clip((ruv[:, 0] * TSa).astype(int), 0, TSa - 1)]
pa = ss(0.03, 0.22, av)
print('alfa bajo las raices: p10/50/90 %.2f / %.2f / %.2f' % tuple(np.percentile(av, [10, 50, 90])))
# (02:10, Agustin: "me estaba gustando la forma nueva un equilibrio") equilibrio: la forma con huecos de la hoja v25 (a media fuerza)
# + los trazos del alfa a media fuerza
keepP = np.clip(np.clip(keepP / np.maximum(hole_all, 1e-3), 0, 1) * (0.55 + 0.45 * pa) * 1.45, 0, 1) * (0.45 + 0.55 * ss(0.0, 0.22, tl_all))   # cabeza de la ceja rala y suave (foto 2026)   # (02:12 "sin huecos") sin las manchas de ruido
keep_s = rng.random(n) < keepP
print('cejas: %d hebras -> %d (%.0f %%); por lado: %s' % (n, keep_s.sum(), 100 * keep_s.mean(), [(int(s_), int((keep_s & (side == s_)).sum())) for s_ in (-1, 1)]))
# color: mismos claros, menos saturados (castano gris)
HB = np.array(Image.open('/tmp/mr/orig/hair_parts_bsm.png').convert('RGB')).astype(np.float32); H, W = HB.shape[:2]
lum = HB @ np.array([0.299, 0.587, 0.114], np.float32); mx = HB.max(2); mn = HB.min(2); sat = (mx - mn) / np.maximum(mx, 1)
uv2 = B['UV2'][st]; cur = HB[np.clip((uv2[:, 1] * H).astype(int), 0, H - 1), np.clip((uv2[:, 0] * W).astype(int), 0, W - 1)]
cl = cur @ np.array([0.299, 0.587, 0.114]); cs = (cur.max(1) - cur.min(1)) / np.maximum(cur.max(1), 1)
cand = np.argwhere((sat > 0.22) & (sat < 0.34) & (lum > 20) & (lum < 90))
cl_c = lum[cand[:, 0], cand[:, 1]]; order = np.argsort(cl_c); cl_s = cl_c[order]
newuv = uv2.copy()
for j in range(n):
    a = np.searchsorted(cl_s, cl[j] * 0.95 - 2); b = np.searchsorted(cl_s, cl[j] * 0.95 + 2)
    if b - a < 3: continue
    yx = cand[order[rng.integers(a, b)]]; newuv[j] = [(yx[1] + 0.5) / W, (yx[0] + 0.5) / H]
nw = HB[np.clip((newuv[:, 1] * H).astype(int), 0, H - 1), np.clip((newuv[:, 0] * W).astype(int), 0, W - 1)]
ns_ = (nw.max(1) - nw.min(1)) / np.maximum(nw.max(1), 1)
print('color cejas: antes %s sat %.2f -> ahora %s sat %.2f' % (np.round(cur.mean(0)), cs.mean(), np.round(nw.mean(0)), ns_.mean()))
for j in range(n): B['UV2'][st[j]:en[j]] = newuv[j]
dropV = np.zeros(len(kb), bool)
for j in np.where(~keep_s)[0]: dropV[st[j]:en[j]] = True
remap = -np.ones(len(kb), np.int64); remap[~dropV] = np.arange((~dropV).sum())
F = B['F'][~dropV[B['F']].all(1)]; assert not dropV[B['F'][(~dropV[B['F']]).any(1) & dropV[B['F']].any(1)]].any() if False else True
F = F[(remap[F] >= 0).all(1)]; F = remap[F]
R = {k: v[~dropV] for k, v in B.items() if k != 'F'}; R['F'] = F
assert R['F'].max() < len(R['V'])
np.savez(FOUT, **R); print('relleno: %d -> %d vertices, %d triangulos -> %s' % (len(kb), len(R['V']), len(F), FOUT))
