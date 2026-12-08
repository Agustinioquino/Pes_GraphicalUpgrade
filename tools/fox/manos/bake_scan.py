# Hornea el escaneo de Artec (Hand.ply, CC BY 3.0 "by Artec 3D") a los texeles de nuestra mano (UV de Konami, 2048):
#  1) nuestra mano en la pose del escaneo (fit_hand.py) + ajuste no rigido suave a lo largo de la normal (forma de baja frecuencia)
#  2) por texel: normal del escaneo respecto de su propia normal suavizada (sigma ~2.5 mm: arrugas de los nudillos, pliegues de la
#     palma, venas finas), llevada al marco tangente del juego (x = N.T, y = N.B, B = cross(N, T) * w)
#  3) cavidad de los pliegues (altura entre dos suavizados) para la oclusion
#  4) por vertice: cuanto habria que mover la malla a lo largo de la normal para tener la forma del escaneo (mm de la malla)
# uso: python3 bake_scan.py <hand.fmdl> <escaneo.npz> <fit.npz> <salida.npz> [S=2048]
import sys
ARGS = list(sys.argv)
sys.argv = ARGS[:3] + ['/tmp/_nofit.npz']
exec(open('/home/user/w/scan/fit_hand.py').read().split('# ---------------------------------------------------------------- inicio')[0])
sys.path.insert(0, '/home/user/w/sg/tools/fox/torso')
from uvbake import rasterize
import scipy.sparse as sp
HANDP, OUTP = ARGS[1], ARGS[4]; S = int(ARGS[5]) if len(ARGS) > 5 else 2048
fz = np.load(ARGS[3]); x = fz['x']; mir = bool(fz['mirror']); g = float(np.exp(x[IX['lg']]))
SVc = SV.copy(); SNc = SN.copy()
if mir: SVc[:, 0] *= -1; SNc[:, 0] *= -1

def adj(n, F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = np.concatenate([E, E[:, ::-1]])
    A = sp.coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(n, n)).tocsr(); A.data[:] = 1.0
    A = A + sp.identity(n, format='csr'); d = np.asarray(A.sum(1)).ravel()
    return sp.diags(1.0 / d) @ A

# ---------------------------------------------------------------- escaneo: normal suavizada y cavidad
As = adj(len(SVc), SF)
Nb = SNc.copy()
for _ in range(150): Nb = As @ Nb
Nb /= np.maximum(np.linalg.norm(Nb, axis=1, keepdims=True), 1e-9)
P1 = SVc.copy()
for _ in range(4): P1 = As @ P1
P2 = P1.copy()
for _ in range(146): P2 = As @ P2
hr = ((P1 - P2) * Nb).sum(1); hb = hr.copy()
for _ in range(150): hb = As @ hb
hs = hr - hb                                           # mm, negativo = hundido
print('escaneo: relieve fino desvio %.3f mm, p1 %.2f p99 %.2f' % (hs.std(), np.percentile(hs, 1), np.percentile(hs, 99)))

# ---------------------------------------------------------------- nuestra mano en la pose del escaneo
X, Nx = pose(x)
T0 = m['tan'].astype(float); _, Tx = pose(x, N=T0[:, :3] / np.maximum(np.linalg.norm(T0[:, :3], axis=1, keepdims=True), 1e-9))
Fc = np.asarray(m['faces']).reshape(-1, 3); Fc = Fc[(Fc[:, 0] != Fc[:, 1]) & (Fc[:, 1] != Fc[:, 2]) & (Fc[:, 0] != Fc[:, 2])]
q = np.round(P0, 2); _, wi = np.unique(q, axis=0, return_inverse=True); wi = wi.ravel(); nW = wi.max() + 1
Ao = adj(nW, wi[Fc])
def weld_mean(v):
    acc = np.zeros((nW,) + v.shape[1:]); cnt = np.zeros(nW); np.add.at(acc, wi, v); np.add.at(cnt, wi, 1)
    return acc / cnt.reshape((-1,) + (1,) * (v.ndim - 1))
def vnormals(Xv):
    n = np.cross(Xv[Fc[:, 1]] - Xv[Fc[:, 0]], Xv[Fc[:, 2]] - Xv[Fc[:, 0]]); N = np.zeros((nW, 3))
    for k in range(3): np.add.at(N, wi[Fc[:, k]], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12); N = N[wi]
    if (N * Nx).sum(1).mean() < 0: N = -N
    return N
tree = cKDTree(SVc); Xr = X.copy(); conf = np.ones(len(X))
for it, K in enumerate((6, 4, 3, 2, 2)):
    Nr = vnormals(Xr); dd, qi = tree.query(Xr)
    dn = ((SVc[qi] - Xr) * Nr).sum(1)
    ok = (dd < 5.0) & ((Nr * SNc[qi]).sum(1) > 0.3)
    val = weld_mean(np.where(ok, dn, 0.0)); wt = weld_mean(ok.astype(float))
    for _ in range(K): val = Ao @ val; wt = Ao @ wt
    ds = np.where(wt > 0.2, val / np.maximum(wt, 1e-6), 0.0)[wi]; conf = wt[wi]
    Xr += Nr * ds[:, None]
    print('  ajuste no rigido %d: |d| mediana %.2f mm, validos %.0f %%' % (it, np.median(np.abs(dn[ok])), 100 * ok.mean()))
Nr = vnormals(Xr)
D = ((Xr - X) * Nx).sum(1) / g                        # mm de la malla (reposo), a lo largo de la normal
dd, qi = tree.query(Xr); print('malla ajustada al escaneo: mediana %.2f mm, p90 %.2f mm; D p5 %.2f p95 %.2f mm' % (np.median(dd), np.percentile(dd, 90), np.percentile(D, 5), np.percentile(D, 95)))

# ---------------------------------------------------------------- por texel
UV = m['uv'][:, :2].astype(float)
tris = np.stack([UV[:, 0] * S, UV[:, 1] * S, np.zeros(len(UV))], 1)[Fc]
idv, b0, b1 = rasterize(S, S, tris, '/tmp/_bakescan')
ys, xs = np.nonzero(idv >= 0); f = Fc[idv[ys, xs]]
w = np.stack([b0[ys, xs], b1[ys, xs], 1 - b0[ys, xs] - b1[ys, xs]], 1)
def it(A_): return A_[f[:, 0]] * w[:, 0:1] + A_[f[:, 1]] * w[:, 1:2] + A_[f[:, 2]] * w[:, 2:3]
Pt = it(Xr); Tt = it(Tx); Ct = it(conf[:, None])[:, 0]
sg = np.where(T0[f[:, 0], 3] < 0, -1.0, 1.0)
dk, ik = tree.query(Pt, k=4); wk = 1.0 / (dk ** 2 + 0.02); wk /= wk.sum(1, keepdims=True)
Nd = (SNc[ik] * wk[..., None]).sum(1); Nd /= np.maximum(np.linalg.norm(Nd, axis=1, keepdims=True), 1e-9)
Ns = (Nb[ik] * wk[..., None]).sum(1); Ns /= np.maximum(np.linalg.norm(Ns, axis=1, keepdims=True), 1e-9)
ht = (hs[ik] * wk).sum(1)
ts = Tt - Ns * (Tt * Ns).sum(1, keepdims=True); ts /= np.maximum(np.linalg.norm(ts, axis=1, keepdims=True), 1e-9)
bs = np.cross(Ns, ts) * sg[:, None]
nxy = np.stack([(Nd * ts).sum(1), (Nd * bs).sum(1), (Nd * Ns).sum(1)], 1)
# lejos del corte del escaneo (la muneca; viene tapado con una tapa plana): ahi las normales no sirven
cS_ = SVc.mean(0); _, _, Vt_ = np.linalg.svd(SVc[::20] - cS_, full_matrices=False); s0_ = (SVc - cS_) @ Vt_[0]; s1_ = (SVc - cS_) @ Vt_[1]
wide = [np.ptp(s1_[sg_ * s0_ > np.max(sg_ * s0_) - 10.0]) for sg_ in (1, -1)]; sgw = 1 if wide[0] > wide[1] else -1
db = np.max(sgw * s0_) - sgw * s0_[ik[:, 0]]            # mm desde la tapa de la muneca a lo largo de la mano
valid = (dk[:, 0] < 1.5) & (Ct > 0.5) & (nxy[:, 2] > 0.3) & (db > 9.0)
print('texeles %d, validos %.0f %%, pendiente media %.3f (p99 %.2f)' % (len(ys), 100 * valid.mean(), np.hypot(nxy[valid, 0], nxy[valid, 1]).mean(),
                                                                   np.percentile(np.hypot(nxy[valid, 0], nxy[valid, 1]), 99)))
np.savez_compressed(OUTP, S=S, ys=ys.astype(np.int16), xs=xs.astype(np.int16), n=nxy.astype(np.float32), h=ht.astype(np.float32),
                    valid=valid, D=D.astype(np.float32), conf=conf.astype(np.float32), g=g, mirror=mir)
print('ok', OUTP)
