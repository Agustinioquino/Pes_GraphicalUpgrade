# Acomoda nuestra mano (pasada 2, reposo de Konami) a la pose del escaneo de Artec (Hand.ply, CC BY 3.0 "by Artec 3D"):
# similitud global (escaneo en mm) + flexion de cada articulacion + separacion en el nudillo (+ giro del pulgar) + largo de cada dedo
# (solo para encontrar las correspondencias: las formas se pasan despues sobre nuestra malla con sus largos). ICP punto a plano.
# uso: python3 fit_hand.py <hand_l.fmdl> <escaneo.npz> <salida.npz>
import sys; sys.path.insert(0, '/home/user/w/scripts')
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import least_squares
from handframe import frame, FING, joint
from pose_mano import rodrigues

HAND, SCAN, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
H = frame(HAND); P0 = H['P'].astype(float) * 1000.0; W = H['W']; m = H['m']
N0 = m['nrm'][:, :3].astype(float); N0 /= np.linalg.norm(N0, axis=1, keepdims=True)
# la normal del archivo: hacia afuera (comprobar con el centro)
if ((P0 - P0.mean(0)) * N0).sum(1).mean() < 0: N0 = -N0
J = H['J']; palm = H['palm']; up = H['up']; lat = H['lat']; wrist = H['wrist'] * 1000.0
JS = {f: [j * 1000.0 for j in J[f]['joints']] + [J[f]['tip'] * 1000.0] for f in FING}

d = np.load(SCAN); SV = d['V'].astype(float); SF = d['F']
def vnorm(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
SN = vnorm(SV, SF)
if ((SV - SV.mean(0)) * SN).sum(1).mean() < 0: SN = -SN

# ---------------------------------------------------------------- pose
NJ = {f: len(J[f]['ids']) - 1 for f in FING}           # articulaciones que giran por dedo (pulgar 2, resto 3)
names = []
for f in FING:
    names += ['%s_flex%d' % (f, k) for k in range(NJ[f])] + ['%s_abd' % f, '%s_len' % f] + (['thumb_twist'] if f == 'thumb' else [])
names += ['cmc_x', 'cmc_y', 'cmc_z', 'rx', 'ry', 'rz', 'tx', 'ty', 'tz', 'lg']
IX = {n: i for i, n in enumerate(names)}
def fingerw(f): return sum(W[:, b] for b in J[f]['ids'][1:])
FW = {f: fingerw(f) for f in FING}

def pose(x, P=P0, N=N0, idx=None):
    if idx is not None: P = P[idx]; N = N[idx]; Wl = W[idx]; fw = {f: FW[f][idx] for f in FING}
    else: Wl = W; fw = FW
    # largo de los dedos (antes de la pose, desde el nudillo a lo largo del dedo)
    P = P.copy(); js_all = {}
    for f in FING:
        js = JS[f]; s = np.exp(x[IX['%s_len' % f]]); d0 = js[1] - js[0]; d0 /= np.linalg.norm(d0)
        a = (P - js[0]) @ d0
        P += ((s - 1) * np.clip(a, 0, None) * fw[f])[:, None] * d0
        js_all[f] = [js[0]] + [js[0] + s * (j - js[0]) for j in js[1:]]
    M = {}
    for f in FING:
        ids = J[f]['ids']; js = js_all[f]; Rc = np.eye(3); tc = np.zeros(3)
        if f == 'thumb':   # el metacarpiano del pulgar gira libre sobre su base (el escaneo tiene el pulgar abierto, la malla lo trae pegado)
            rv = x[IX['cmc_x']:IX['cmc_z'] + 1]; a_ = np.linalg.norm(rv)
            if a_ > 1e-9:
                Rc = rodrigues(rv, a_); tc = CMC - Rc @ CMC
            M[ids[0]] = (Rc.copy(), tc.copy())
        for k, jid in enumerate(ids[1:]):
            jp = js[k]; nx = js[k + 1]; dd = nx - jp; dd /= np.linalg.norm(dd)
            ax = np.cross(dd, palm + 0.6 * lat) if f == 'thumb' else np.cross(dd, palm); ax /= np.linalg.norm(ax)
            jw = Rc @ jp + tc
            Rk = rodrigues(Rc @ ax, x[IX['%s_flex%d' % (f, k)]])
            if k == 0:
                Rk = rodrigues(Rc @ palm, x[IX['%s_abd' % f]]) @ Rk
                if f == 'thumb': Rk = rodrigues(Rc @ dd, x[IX['thumb_twist']]) @ Rk
            Rc = Rk @ Rc; tc = Rk @ (tc - jw) + jw
            M[jid] = (Rc.copy(), tc.copy())
    out = np.zeros_like(P); on = np.zeros_like(N); tot = np.zeros(len(P))
    for b in range(Wl.shape[1]):
        w = Wl[:, b]; sel = w > 0
        if not sel.any(): continue
        R, t = M.get(b, (np.eye(3), np.zeros(3)))
        out[sel] += w[sel, None] * (P[sel] @ R.T + t); on[sel] += w[sel, None] * (N[sel] @ R.T); tot[sel] += w[sel]
    out /= tot[:, None]; on /= np.maximum(np.linalg.norm(on, axis=1, keepdims=True), 1e-9)
    # similitud global hacia el escaneo
    Rg = rodrigues(x[IX['rx']:IX['rz'] + 1], np.linalg.norm(x[IX['rx']:IX['rz'] + 1])) if np.linalg.norm(x[IX['rx']:IX['rz'] + 1]) > 1e-12 else np.eye(3)
    g = np.exp(x[IX['lg']])
    return (out - C0) @ (g * Rg).T + x[IX['tx']:IX['tz'] + 1], on @ Rg.T

C0 = P0.mean(0)
CMC = joint(P0, W, H['nm']['sk_hand' + H['sfx']], J['thumb']['ids'][0])
if CMC is None: CMC = JS['thumb'][0] - 0.9 * (JS['thumb'][1] - JS['thumb'][0])
print('base del pulgar', np.round(CMC, 1))
# limites (radianes): flexion -30..100 grados (pulgar -40..70), separacion +-25, giro del pulgar +-35, largo +-25 %
LO = np.full(len(names), -np.inf); HI = np.full(len(names), np.inf)
for n, i in IX.items():
    if 'flex' in n: LO[i], HI[i] = (np.radians(-40), np.radians(70)) if n.startswith('thumb') else (np.radians(-30), np.radians(100))
    elif n.endswith('_abd'): LO[i], HI[i] = (np.radians(-30), np.radians(30)) if n.startswith('thumb') else (np.radians(-25), np.radians(25))
    elif n == 'thumb_twist': LO[i], HI[i] = np.radians(-35), np.radians(35)
    elif n.endswith('_len'): LO[i], HI[i] = -0.25, 0.25
    elif n.startswith('cmc_'): LO[i], HI[i] = -1.4, 1.4
# vertices para el ajuste: sin la franja de la muneca (el escaneo esta cortado en otro lugar)
hw = (P0 - wrist) @ up
sel_all = np.nonzero(hw > 22.0)[0]
rng = np.random.default_rng(0); SEL = rng.choice(sel_all, min(2600, len(sel_all)), replace=False)
th_all = np.nonzero(FW['thumb'] > 0.5)[0]; SEL = np.unique(np.concatenate([SEL, rng.choice(th_all, min(500, len(th_all)), replace=False)]))

def run(SVc, SNc, x0, iters, free, lam=0.5, verbose=False):
    tree = cKDTree(SVc); x = x0.copy()
    for it in range(iters):
        X, Nx = pose(x, idx=SEL)
        dd, qi = tree.query(X); q = SVc[qi]; nq = SNc[qi]
        med = np.median(dd); ok = (dd < max(3.0 * med, 4.0)) & ((Nx * nq).sum(1) > 0.2)
        if ok.sum() < 200: ok = dd < np.percentile(dd, 60)
        idx_ok = np.nonzero(ok)[0]
        def res(z):
            xx = x.copy(); xx[free] = z
            Xz, _ = pose(xx, idx=SEL[idx_ok])
            r = ((Xz - q[idx_ok]) * nq[idx_ok]).sum(1)
            rp = 0.25 * (Xz - q[idx_ok]).ravel()
            reg = lam * np.array([xx[i] for i in free if names[i] not in ('rx', 'ry', 'rz', 'tx', 'ty', 'tz', 'lg', 'cmc_x', 'cmc_y', 'cmc_z')])
            return np.concatenate([r, rp, reg])
        lo = np.array([LO[i] for i in free]); hi = np.array([HI[i] for i in free])
        sol = least_squares(res, np.clip(x[free], lo + 1e-9, hi - 1e-9), method='trf', max_nfev=25, x_scale=1.0, bounds=(lo, hi))
        x[free] = sol.x
        if verbose: print('  it %d: mediana %.2f mm, buenos %d' % (it, np.median(dd[ok]), ok.sum()))
    X, _ = pose(x, idx=SEL); dd, _ = tree.query(X)
    return x, float(np.median(dd))

# ---------------------------------------------------------------- inicio por marcas: muneca (borde abierto del escaneo), dedos, pulgar
def scan_frame(V, F):
    c = V.mean(0); _, _, Vt = np.linalg.svd(V - c, full_matrices=False)
    # la muneca: el extremo del eje largo con el corte ancho (en la punta de los dedos solo queda la yema del medio)
    s0 = (V - c) @ Vt[0]; s1_ = (V - c) @ Vt[1]
    ends = []
    for sg in (1, -1):
        e_ = sg * s0 > sg * (s0.max() if sg > 0 else s0.min()) * 1.0 - 10.0 if False else (sg * s0) > (np.max(sg * s0) - 10.0)
        ends.append((np.ptp(s1_[e_]), V[e_].mean(0), sg))
    ends.sort(key=lambda t: -t[0]); wrs = ends[0][1]
    upv = Vt[0] if (c - wrs) @ Vt[0] > 0 else -Vt[0]
    print('  muneca: ancho %.0f mm (puntas %.0f mm)' % (ends[0][0], ends[1][0]))
    a1 = Vt[1]; s1 = (V - c) @ a1
    # pulgar: el lado con la punta mas lejos en lo ancho, en la mitad de abajo de la mano
    low = ((V - wrs) @ upv) < 0.55 * np.ptp((V - wrs) @ upv)
    side = 1.0 if s1[low].max() > -s1[low].min() else -1.0
    latv = a1 * side
    # la palma sale de la quiralidad (misma mano que la nuestra: up x lat = palma); el pulgar de una mano plana no alcanza para decidir
    pal = np.cross(upv, latv) * np.sign(np.linalg.det(np.stack([up, lat, palm], 1))); pal /= np.linalg.norm(pal); th = None
    return wrs, upv, latv, pal, th
best = None
MIRS = (False, True) if len(sys.argv) < 5 else (sys.argv[4] == '1',)
for mir in MIRS:
    SVc = SV.copy(); SNc = SN.copy()
    if mir: SVc[:, 0] *= -1; SNc[:, 0] *= -1
    wrs, upv, latv, pal, th = scan_frame(SVc, SF)
    Fo = np.stack([up, lat, palm], 1); Fs = np.stack([upv, latv, pal], 1)
    R0 = Fs @ Fo.T
    if np.linalg.det(R0) < 0: print('espejo', mir, ': no coincide la mano (izquierda / derecha)'); continue
    x0 = np.zeros(len(names))
    ang = np.arccos(np.clip((np.trace(R0) - 1) / 2, -1, 1))
    if ang > 1e-6:
        w_ = np.array([R0[2, 1] - R0[1, 2], R0[0, 2] - R0[2, 0], R0[1, 0] - R0[0, 1]]) / (2 * np.sin(ang)); x0[IX['rx']:IX['rz'] + 1] = w_ * ang
    # escala: largo muneca -> punta del medio
    Lo = (JS['middle'][-1] - wrist) @ up; Ls = np.max((SVc - wrs) @ upv)
    x0[IX['lg']] = np.log(Ls / Lo)
    x0[IX['tx']:IX['tz'] + 1] = wrs - (np.exp(x0[IX['lg']]) * R0 @ (wrist - C0))
    free = [IX[n] for n in ('rx', 'ry', 'rz', 'tx', 'ty', 'tz', 'lg')]
    allfree = list(range(len(names)))
    x1, e = run(SVc, SNc, x0, 8, free)
    # pulgar: giro inicial de su base para que apunte a la punta del pulgar del escaneo (si no, el ajuste lo dobla hacia adentro)
    cS = SVc.mean(0); hS = (SVc - wrs) @ upv; lowS = hS < 0.6 * hS.max()
    tipS = SVc[lowS][np.argmax((SVc[lowS] - cS) @ latv)]
    g_ = np.exp(x1[IX['lg']]); rv_ = x1[IX['rx']:IX['rz'] + 1]; Rg_ = rodrigues(rv_, np.linalg.norm(rv_))
    G_ = lambda p: (p - C0) @ (g_ * Rg_).T + x1[IX['tx']:IX['tz'] + 1]
    a_ = JS['thumb'][-1] - CMC; b_ = Rg_.T @ (tipS - G_(CMC)); a_ /= np.linalg.norm(a_); b_ /= np.linalg.norm(b_)
    axc = np.cross(a_, b_); sn = np.linalg.norm(axc)
    if sn > 1e-6: x1[IX['cmc_x']:IX['cmc_z'] + 1] = axc / sn * np.arctan2(sn, a_ @ b_)
    print('  pulgar: giro inicial de la base %.0f grados' % np.degrees(np.arctan2(sn, a_ @ b_)))
    x1, e = run(SVc, SNc, x1, 6, [i for i in allfree if not names[i].endswith('_len')], lam=0.3)
    x1, e = run(SVc, SNc, x1, 6, allfree, lam=0.2)
    # error con las normales de acuerdo (la mano plana al reves tambien calza en distancia: dorso contra palma)
    Xa, Na = pose(x1, idx=SEL); dd_, qi_ = cKDTree(SVc).query(Xa); agree = float(((Na * SNc[qi_]).sum(1) > 0.5).mean())
    lim = sum(1 for i in allfree if np.isfinite(LO[i]) and (x1[i] - LO[i] < 1e-3 or HI[i] - x1[i] < 1e-3))
    print('espejo %d: mediana %.2f mm, escala %.3f, normales de acuerdo %.0f %%, parametros en el limite %d' % (mir, e, np.exp(x1[IX['lg']]), 100 * agree, lim))
    score = e + 0.5 * lim
    if best is None or score < best[1]: best = (x1, score, mir, e)
x, _, mir, e = best
print('elegido: espejo', mir, 'mediana %.2f mm' % e)
SVc = SV.copy(); SNc = SN.copy()
if mir: SVc[:, 0] *= -1; SNc[:, 0] *= -1
allfree = list(range(len(names)))
x, e = run(SVc, SNc, x, 4, allfree, lam=0.1, verbose=True)
print('final: mediana %.2f mm' % e)
for n in names: print('  %-14s %8.3f %s' % (n, x[IX[n]], '(%.1f grados)' % np.degrees(x[IX[n]]) if ('flex' in n or 'abd' in n or 'twist' in n) else ''))
np.savez(OUT, x=x, names=np.array(names), mirror=mir, C0=C0)
