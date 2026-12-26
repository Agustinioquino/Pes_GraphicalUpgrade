# (20/12 22:21 local, q6o44g) PELUSA DE LA CARA DE MESSI COMO HEBRAS DE VERDAD (Agustin: "podes acomodar el sss para que sea preciso en el
# rostro de messi y ver la pelusa en contraluz"). La pelusa real (vello) son pelitos de 0.5 a 2.5 mm y 0.02-0.03 mm de grosor, claros y casi
# sin pigmento: de frente no se ven, pero a contraluz cada uno deja pasar y abre la luz y, vistos de canto en el borde de la cara, se juntan
# en un halo suave (frente, mejillas, sienes, orejas, nariz). Como sombreado sobre la piel (fila 554 del 619b) no aparece ese halo: hace
# falta la fibra.
# Se agregan al relleno (fill) del modelo, como la barba: kind 4 (mejillas, sienes, nariz, orejas, cuello: grupo de huesos 0) y kind 5
# (frente y entrecejo: grupo de huesos 1, el de las cejas, que se mueve con la frente). Fuera de la barba, cejas, cuero cabelludo,
# parpados y labios. Direccion como el vello real: mejillas hacia abajo y atras, frente hacia arriba y afuera, nariz hacia abajo y afuera.
# Color de la parte mas clara de la textura del pelo (rubio claro). En el juego van SOLO por la pasada propia (802): build3 les pone
# B = 61..63 y el G-buffer (02f1 / c75f) los descarta, asi con la pasada apagada no quedan puntitos.
# uso: pelusa18.py fill_entrada.npz strands_cabeza.npz fill_salida.npz [cantidad]
import sys, os, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/sss_mapas'); import fmdl
import brillo_aspereza_cara as bz
from scipy.spatial import cKDTree
from PIL import Image
FIN, SIN, FOUT = sys.argv[1:4]; NP = int(sys.argv[4]) if len(sys.argv) > 4 else 40000
RP = float(os.environ.get('PELUSA_R', '0.00062'))      # separacion minima entre raices (m)
rng = np.random.default_rng(1818); nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
O = '/tmp/mr/orig/'; FF = fmdl.Fmdl(O + 'face_high.fmdl'); HF = fmdl.Fmdl(O + 'hair_high.fmdl'); fm = fmdl.meshes(FF)
# ---- piel (como fill15): posicion, normal, uv y pesos de huesos del hair_high
V = []; N = []; UV = []; F = []; WB = []; o = 0; hb = {b['name']: i for i, b in enumerate(HF.bones)}
for mi in (1, 2, 3):
    m = fm[mi]; V.append(m['pos']); N.append(m['nrm'][:, :3]); UV.append(m['uv']); F.append(m['faces'] + o); o += len(m['pos'])
    wb = np.zeros((len(m['pos']), len(HF.bones)))
    for k in range(4):
        ids = np.array([hb.get(FF.bones[j]['name'], -1) for j in m['idx'][:, k]]); ok = ids >= 0; np.add.at(wb, (np.where(ok)[0], ids[ok]), m['w'][ok, k])
    WB.append(wb)
V = np.concatenate(V).astype(np.float64); N = nz(np.concatenate(N).astype(np.float64)); UV = np.concatenate(UV).astype(np.float64); F = np.concatenate(F); WB = np.concatenate(WB)
a_, b_, c_ = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; area = 0.5 * np.linalg.norm(np.cross(b_ - a_, c_ - a_), axis=1)
NC = 900000; tri = rng.choice(len(F), NC, p=area / area.sum()); r1 = np.sqrt(rng.random(NC)); r2 = rng.random(NC); bw = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
p = (V[F[tri]] * bw[..., None]).sum(1); n = nz((N[F[tri]] * bw[..., None]).sum(1)); uv = (UV[F[tri]] * bw[..., None]).sum(1)
wbf = lambda idx: (WB[F[tri[idx]]] * bw[idx][..., None]).sum(1)
SKT = cKDTree(p[::3]); SKN = n[::3]
# ---- zonas de la cara por huesos (como la transpiracion del mod)
Z = bz.zonas(O + 'face_high.fmdl', 1024); zr = Z['piel'].shape[0]
zi = lambda k: Z[k][np.clip((uv[:, 1] * zr).astype(int), 0, zr - 1), np.clip((uv[:, 0] * zr).astype(int), 0, zr - 1)]
frente = np.maximum(zi('frente'), zi('entrecejo')); nariz = zi('nariz'); mej = zi('mejilla'); lab = zi('labio'); par = zi('parpado'); ceja = zi('ceja'); piel = zi('piel'); cue = zi('cuello')
# ---- lo que ya tiene pelo: barba / cejas / pestanas (fill), cuero cabelludo (raices de la cabeza)
B = dict(np.load(FIN)); kb = B['kind']; Bs = B['sid']; bst = np.flatnonzero(np.r_[True, np.diff(Bs) != 0]); cB = (B['V'][0::2] + B['V'][1::2]) / 2
broot = cB[bst // 2]; bkind = kb[bst]
S = dict(np.load(SIN)); ss = S['sid']; sst = np.flatnonzero(np.r_[True, np.diff(ss) != 0]); sroot = ((S['V'][0::2] + S['V'][1::2]) / 2)[sst // 2]
dB = cKDTree(broot[bkind == 0]).query(p, workers=-1)[0]; dC = cKDTree(broot[bkind == 2]).query(p, workers=-1)[0]; dS = cKDTree(sroot).query(p, workers=-1)[0]
x, y, zz = p.T
ok = (piel > 0.5) & (dB > 0.0030) & (dC > 0.0035) & (dS > 0.0040) & (lab < 0.15) & (par < 0.25) & (ceja < 0.35) & (y > 1.50)
ok &= ~((np.abs(x) < 0.03) & (y < 1.68) & (zz > 0.15) & (n[:, 1] < -0.3))          # adentro de las narinas
dens = np.clip(0.30 + 0.70 * mej + 0.70 * frente - 0.15 * nariz + 0.35 * (np.abs(x) > 0.065) - 0.6 * sm(0.3, 0.7, cue), 0.12, 1.0)   # (21/12) frente, mejillas, sienes y orejas (donde se ve el borde); cuello poco
idx = np.flatnonzero(ok & (rng.random(NC) < dens)); idx = rng.permutation(idx)
tr = cKDTree(p[idx]); keep = np.ones(len(idx), bool)
for i, j in sorted(tr.query_pairs(RP)):
    if keep[i] and keep[j]: keep[j] = False
idx = idx[keep][:NP]; m = len(idx); print('pelusa: %d pelitos (de %d lugares posibles)' % (m, ok.sum()))
pp, nn_ = p[idx], n[idx]; fr = frente[idx]; na = nariz[idx]; sx = np.sign(pp[:, 0] + 1e-9)
UP = np.array([0, 1.0, 0]); LF = np.array([1.0, 0, 0]); FW = np.array([0, 0, 1.0])
dch = -0.8 * UP + 0.55 * LF * sx[:, None] - 0.25 * FW                    # mejilla / sien / cuello: abajo y hacia atras
dfr = 0.75 * UP + 0.55 * LF * sx[:, None]                               # frente: arriba y afuera
dna = -0.9 * UP + 0.6 * LF * sx[:, None]                                # nariz: abajo y afuera
wf = sm(0.25, 0.6, fr)[:, None]; wn = sm(0.25, 0.6, na)[:, None] * (1 - wf)
d0 = dch * (1 - wf - wn) + dfr * wf + dna * wn
e0 = nz(d0 - nn_ * (d0 * nn_).sum(1, keepdims=True) + 1e-9)
ang = rng.normal(0, np.radians(18), m); b0 = nz(np.cross(nn_, e0)); e0 = nz(e0 * np.cos(ang)[:, None] + b0 * np.sin(ang)[:, None])
# (21/12) largos del vello real de la cara: mejilla / sien 1.2-2.5 mm, frente 1-2 mm, nariz 0.6-1.2 mm, cuello hasta 3 mm
Ln = (0.0015 + 0.0005 * sm(0.3, 0.8, mej[idx]) - 0.0006 * na - 0.0001 * fr + 0.0006 * sm(0.3, 0.7, cue[idx])) * rng.uniform(0.7, 1.45, m)
lift0 = np.radians(rng.uniform(30, 55, m)); lift1 = np.radians(rng.uniform(10, 28, m))   # nace parado y se acuesta: en el borde de la cara asoma 0.4-0.9 mm
curl = rng.normal(0, np.radians(22), m)                                                 # cada pelito se tuerce distinto (no todos brillan en el mismo angulo)
ND = 3; P3 = np.zeros((m, ND, 3)); P3[:, 0] = pp + nn_ * 0.00002
for j in range(ND - 1):
    lf = (lift0 if j == 0 else lift1)[:, None]; ej = e0 if j == 0 else nz(e0 * np.cos(curl)[:, None] + b0 * np.sin(curl)[:, None])
    P3[:, j + 1] = P3[:, j] + (np.cos(lf) * ej + np.sin(lf) * nn_) * (Ln / (ND - 1))[:, None]
# ---- cinta como fill15 (emit), punta mas fina
tracks = np.load('/tmp/mr/tracks.npy', allow_pickle=True); tuft = [t for t in tracks if t[:, 1].min() > 1150 and len(t) > 50]
# cada cinta vale ~2 pelos reales de 0.025 mm: con ~100 cintas por cm2 en la frente da la cobertura de ~200 pelos por cm2 (la real es ~290, Otberg 2004) con menos vertices
WT = np.array([1.0, 0.75, 0.3]); wid = rng.uniform(0.000020, 0.000027, m)
dd = nz(np.gradient(P3, axis=1)); side = nz(np.cross(nn_[:, None, :], dd)); nr = nz(np.cross(dd, side)); nr *= np.sign((nr * nn_[:, None, :]).sum(-1, keepdims=True) + 1e-9)
w = wid[:, None, None] * WT[None, :, None]; Lf = P3 - side * w; Rt = P3 + side * w
HT = np.asarray(Image.open(O + 'hair_parts_bsm.png').convert('RGB')).astype(np.float32) / 255; lum = HT @ np.array([0.299, 0.587, 0.114])
ly, lx = np.nonzero((lum > np.percentile(lum, 99.3)) & (HT[..., 0] - HT[..., 2] < 0.22)); pick = rng.integers(0, len(ly), m)
cu2 = np.stack([(lx[pick] + 0.5) / HT.shape[1], (ly[pick] + 0.5) / HT.shape[0]], 1)
kind = np.where(fr > 0.4, 5, 4)
out = {k: [] for k in 'V N T UV UV2 W F sid kind'.split()}; nv0 = len(B['V']); ns0 = B['sid'].max() + 1; S2 = 2048.0; HW = 2.2
ti = rng.integers(0, len(tuft), m); Fs = []; UVs = []
for k in range(m):
    tk = tuft[ti[k]]; qq = tk[np.round(np.linspace(len(tk) - 25, len(tk) - 1, ND)).astype(int)]
    dq = nz(np.gradient(qq.astype(np.float64), axis=0)); ac = np.stack([dq[:, 1], -dq[:, 0]], 1); uu = np.stack([qq - ac * HW, qq + ac * HW], 1).reshape(-1, 2)
    UVs.append(np.stack([uu[:, 0] / S2 + 0.5, uu[:, 1] / S2], 1))
    i0 = nv0 + 2 * k * ND + 2 * np.arange(ND - 1)[:, None]; f = np.concatenate([i0 + [0, 1, 2], i0 + [1, 3, 2]])
    if (np.cross(Rt[k, 0] - Lf[k, 0], Lf[k, 1] - Lf[k, 0]) * nr[k, 0]).sum() < 0: f = f[:, [0, 2, 1]]
    Fs.append(f)
R = {}
R['V'] = np.concatenate([B['V'], np.stack([Lf, Rt], 2).reshape(-1, 3)])
R['N'] = np.concatenate([B['N'], np.stack([nz(nr - 0.55 * side), nz(nr + 0.55 * side)], 2).reshape(-1, 3)])
R['T'] = np.concatenate([B['T'], np.hstack([np.repeat(side.reshape(-1, 3), 2, 0), np.ones((m * 2 * ND, 1))])])
R['UV'] = np.concatenate([B['UV'], np.concatenate(UVs)]); R['UV2'] = np.concatenate([B['UV2'], np.repeat(cu2, 2 * ND, 0)])
wq = wbf(idx); R['W'] = np.concatenate([B['W'], np.repeat(wq, 2 * ND, 0)])
R['F'] = np.concatenate([B['F'], np.concatenate(Fs)]); R['sid'] = np.concatenate([B['sid'], np.repeat(ns0 + np.arange(m), 2 * ND)])
R['kind'] = np.concatenate([kb, np.repeat(kind, 2 * ND)])
assert R['F'].max() < len(R['V']) and np.isfinite(R['V']).all()
np.savez(FOUT, **R)
Lr = np.linalg.norm(np.diff(P3, axis=1), axis=-1).sum(1)
print('pelusa: largo p10/50/90 %.2f / %.2f / %.2f mm, grosor %.3f-%.3f mm, frente (kind 5) %d, resto (kind 4) %d; relleno total %d vertices'
      % (*np.percentile(Lr, [10, 50, 90]) * 1000, 2 * wid.min() * 1000, 2 * wid.max() * 1000, (kind == 5).sum(), (kind == 4).sum(), len(R['V'])))
print(FOUT)
