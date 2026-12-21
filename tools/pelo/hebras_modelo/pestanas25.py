# PES21 FX (21/12 q6o44g) PESTANAS v25 de Messi 7511, hebras dentro del modelo (relleno kind 3), reemplazan las de fill.py.
# Agustin 21/12 00:31: "si podes mejorar el color de los ojos y las pestanas tambien" + 01:07 "revisaste las pestanas".
# Lo medido: las de fill.py median 3.7 mm (p90 6.0) y la punta iba hacia ABAJO (copiaban la tira plana del juego, que cae);
# en la foto 2026 y en la anatomia van hacia afuera y se curvan hacia arriba.
# Referencias (las mismas que tools/pestanas/lash_v3.py): Aumond y Bitton 2018 (J Optom, PMC6147748), Sci Rep 2023
# (s41598-023-41739-5): arriba 90-160 en 5-6 filas, abajo 75-80 en 3-4; largo ~1/3 del ancho del ojo, no mas de 12 mm (hombre
# adulto arriba ~8 mm, abajo ~5); tallo ~0.1 mm (abajo mas finas); mas cortas y ralas en el lagrimal; mechones de 3-6 que juntan
# las puntas; abanico hacia la sien en el rabillo.
# Raices = fila de raices de la tira de pestanas del juego (malla 4 de face_high: arriba v 0.5, abajo v 0.6), un poco hundidas en el
# borde del parpado (sin pelos flotando). Huesos = los de la tira en esa raiz (parpadeo y gestos). Color = el de las pestanas de antes.
# Uso: python pestanas25.py fill_entrada.npz fill_salida.npz
import sys, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
from scipy.spatial import cKDTree
FIN, FOUT = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(250021)
nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
ss = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
O = '/tmp/mr/orig/'; FF = fmdl.Fmdl(O + 'face_high.fmdl'); HF = fmdl.Fmdl(O + 'hair_high.fmdl'); fm = fmdl.meshes(FF)
hb = {b['name']: i for i, b in enumerate(HF.bones)}
lm = fm[4]; LP = lm['pos'].astype(np.float64); LU = lm['uv'].astype(np.float64); LWB = np.zeros((len(LP), len(HF.bones)))
for k in range(4):
    ids = np.array([hb.get(FF.bones[j]['name'], -1) for j in lm['idx'][:, k]]); ok = ids >= 0; np.add.at(LWB, (np.where(ok)[0], ids[ok]), lm['w'][ok, k])
# piel (para no meter pelos adentro)
SKV = np.concatenate([fm[i]['pos'] for i in (1, 2, 3)]).astype(np.float64); SKN = nz(np.concatenate([fm[i]['nrm'][:, :3] for i in (1, 2, 3)]).astype(np.float64)); KS = cKDTree(SKV)

B = dict(np.load(FIN)); kb = B['kind']; keep = kb != 3
old3 = np.where(kb == 3)[0]; o3sid = B['sid'][old3]; o3st = old3[np.r_[True, np.diff(o3sid) != 0]]
o3nd = np.diff(np.r_[o3st, old3[-1] + 1]) // 2                                     # nodos de cada pestana vieja (5)
remap = -np.ones(len(kb), np.int64); remap[keep] = np.arange(keep.sum())
F0 = B['F'][keep[B['F']].all(1)]; F0 = remap[F0]
R = {k: v[keep] for k, v in B.items() if k != 'F'}; nv = len(R['V']); ns = int(R['sid'].max()) + 1
print('relleno de entrada: %d vertices, pestanas viejas %d (%d vertices) fuera' % (len(kb), len(o3st), len(old3)))


def rows_of(side_, vr_list):
    sel = np.sign(LP[:, 0]) == side_; cols = np.unique(np.round(LU[sel, 0], 2)); G = []; GW = []
    for vr in vr_list:
        pts = []; ws = []
        for cu in cols:
            k = np.where(sel & (np.abs(LU[:, 0] - cu) < 0.012) & (np.abs(LU[:, 1] - vr) < 0.012))[0]
            if len(k) == 0: k = np.where(sel & (np.abs(LU[:, 1] - vr) < 0.012))[0]; k = k[[np.argmin(np.abs(LU[k, 0] - cu))]]
            pts.append(LP[k].mean(0)); ws.append(LWB[k].mean(0))
        G.append(np.array(pts)); GW.append(np.array(ws))
    return cols, np.array(G), np.array(GW)


# color: las pestanas son casi negras en la raiz (fotos de referencia); texeles mas oscuros de hair_parts_bsm (claro < 16 de 255)
from PIL import Image
HB = np.array(Image.open(O + 'hair_parts_bsm.png').convert('RGB')).astype(np.float32); lumHB = HB @ np.array([0.299, 0.587, 0.114], np.float32)
DARK = np.argwhere(lumHB < 16)[:, ::-1].astype(np.float64); DARK = (DARK + 0.5) / [HB.shape[1], HB.shape[0]]
print('texeles oscuros para el color de las pestanas: %d (antes claro %.0f)' % (len(DARK), np.median(lumHB[np.clip((B['UV2'][o3st, 1] * HB.shape[0]).astype(int), 0, HB.shape[0] - 1), np.clip((B['UV2'][o3st, 0] * HB.shape[1]).astype(int), 0, HB.shape[1] - 1)])))
out = {k: [] for k in 'V N T UV UV2 W F sid kind'.split()}
ND = 7; S = np.linspace(0, 1, ND)
stats = []


def lashes(side_, lower, cnt):
    global nv, ns
    cols, G, GW = rows_of(side_, (0.6, 0.8, 0.984) if lower else (0.5, 0.25, 0.016))
    # u a lo largo del parpado; m = 0 en el rabillo (sien), 1 en el lagrimal (nariz)
    ax = np.abs(G[0][:, 0]); med_end = cols[np.argmin(ax)]; lat_end = cols[np.argmax(ax)]
    # muestreo con densidad: menos en el lagrimal
    uu = np.linspace(cols.min(), cols.max(), 2000); mm = (uu - lat_end) / (med_end - lat_end)
    dens = (0.35 + 0.65 * np.sin(np.pi * np.clip(mm * 0.9 + 0.05, 0, 1)) ** 0.7) * (1 - 0.45 * ss(0.75, 1.0, mm))
    cdf = np.cumsum(dens); cdf /= cdf[-1]
    u = np.interp((np.arange(cnt) + rng.uniform(0.15, 0.85, cnt)) / cnt, cdf, uu)
    m = (u - lat_end) / (med_end - lat_end)
    ip = lambda A: np.stack([np.interp(u, cols, A[:, j]) for j in range(A.shape[1])], 1)
    r0, r1 = ip(G[0]), ip(G[1]); w0 = ip(GW[0])
    tang = nz(ip(np.gradient(G[0], cols, axis=0)))                                 # a lo largo del borde (u creciente)
    D = nz(r1 - r0)                                                                # la tira original: hacia afuera del parpado
    up = np.array([0, 1.0, 0]); temple = np.array([side_, 0, 0.0])
    Fh = nz(D - (D @ up)[:, None] * up)                                            # hacia adelante, horizontal
    th = nz(temple - (Fh @ temple)[:, None] * Fh - (temple @ up) * up)             # hacia la sien, horizontal y perpendicular
    f = (0.5 - m) * 2.0; phi = np.sign(f) * np.abs(f) ** 1.4 * np.where(f > 0, np.radians(22), np.radians(14))
    stray = rng.random(cnt) < 0.08
    # largo: hombre adulto ~8 mm arriba (tope 10.5), ~5 abajo; mas cortas en el lagrimal y un poco en el rabillo
    env = (0.45 + 0.55 * np.sin(np.pi * np.clip(m * 0.85 + 0.10, 0, 1)) ** 0.6) * (1 - 0.30 * ss(0.7, 1.0, m))
    Lmax = 0.0046 if lower else 0.0095
    L = Lmax * env * rng.uniform(0.80, 1.08, cnt) * np.where(stray, 0.75, 1.0)
    # angulos (en el plano adelante / arriba, despues del abanico)
    if lower:
        e0 = np.radians(-38) + rng.normal(0, np.radians(7), cnt); curl = np.radians(-16) + rng.normal(0, np.radians(6), cnt)
    else:
        e0 = np.radians(-10) + rng.normal(0, np.radians(7), cnt); curl = np.radians(50) + rng.normal(0, np.radians(9), cnt)
    e0 = np.where(stray, e0 + rng.normal(0, np.radians(10), cnt), e0); curl = np.where(stray, curl * 0.8, curl)
    phi = phi + rng.normal(0, np.radians(5), cnt) + np.where(stray, rng.normal(0, np.radians(12), cnt), 0)
    Fd = nz(np.cos(phi)[:, None] * Fh + np.sin(phi)[:, None] * th)
    # raices: en el borde del parpado, 3 filas hundidas 0..0.35 mm hacia adentro de la tira
    depth = rng.uniform(0.0, 0.00035, cnt)
    root = r0 - D * depth[:, None] + tang * rng.normal(0, 0.00012, cnt)[:, None]
    P = np.zeros((cnt, ND, 3)); P[:, 0] = root
    for j in range(1, ND):
        tm = (S[j - 1] + S[j]) / 2; th_ = e0 + curl * tm ** 1.5
        d = np.cos(th_)[:, None] * Fd + np.sin(th_)[:, None] * up
        P[:, j] = P[:, j - 1] + d * (L / (ND - 1))[:, None]
    # mechones: las puntas de 3-6 vecinas se juntan (abajo mas, como la original)
    us = np.sort(u); clumpW = (0.0013 if not lower else 0.0011) / max(np.linalg.norm(np.gradient(G[0], cols, axis=0), axis=1).mean(), 1e-6)
    cid = np.floor((u - cols.min()) / clumpW + rng.normal(0, 0.15, cnt)).astype(int)
    cS = np.where(stray, 0.0, rng.uniform(0.30, 0.55, cnt) + (0.20 if lower else 0.0))
    for c in np.unique(cid):
        k = np.where((cid == c) & ~stray)[0]
        if len(k) < 2: continue
        tipc = P[k, -1].mean(0)
        for j in range(2, ND):
            s_ = ss(0.30, 1.0, S[j]); P[k, j] += (tipc - P[k, -1]) * (cS[k] * s_)[:, None]
    # no meterse en la piel: de la mitad del largo en adelante, al menos 0.25 mm afuera
    for it in range(4):
        q = P[:, 2:].reshape(-1, 3); dd, ii = KS.query(q, workers=-1); sg = ((q - SKV[ii]) * SKN[ii]).sum(1)
        bad = (sg < 0.00025) & (dd < 0.004)
        if not bad.any(): break
        q[bad] += SKN[ii[bad]] * (0.00025 - sg[bad])[:, None]; P[:, 2:] = q.reshape(cnt, ND - 2, 3)
    # cinta: de frente (el ancho a lo largo del parpado)
    g = nz(P[:, -1] - P[:, 0]); sd = nz(tang - (tang * g).sum(1, keepdims=True) * g); nr = nz(np.cross(g, sd)); nr *= np.sign(nr[:, 2:3] + 1e-9)
    wB = (rng.uniform(0.000026, 0.000032, cnt) if lower else rng.uniform(0.000058, 0.000068, cnt)) * np.clip(L / (0.0035 if lower else 0.0055), 0.55, 1.0)
    wt = np.maximum(np.clip((1 - S) / 0.4, 0, 1) ** 0.7 * (1 - 0.12 * S), 0.08)
    wid = wB[:, None] * wt[None, :]
    Lf = P - sd[:, None, :] * wid[..., None]; Rt = P + sd[:, None, :] * wid[..., None]
    # UV / color: de las pestanas viejas (UV a lo largo de su calco, 5 nodos -> 7; UV2 = su color)
    pick = rng.integers(0, len(o3st), cnt)
    for k in range(cnt):
        a = o3st[pick[k]]; n0 = o3nd[pick[k]]; uv0 = B['UV'][a:a + 2 * n0].reshape(n0, 2, 2); t0 = np.linspace(0, 1, n0)
        uvn = np.stack([np.stack([np.interp(S, t0, uv0[:, sdx, c]) for c in range(2)], 1) for sdx in range(2)], 1)
        out['UV'].append(uvn.reshape(-1, 2)); out['UV2'].append(np.repeat(DARK[rng.integers(0, len(DARK))][None], 2 * ND, 0))
        i0 = nv + 2 * np.arange(ND - 1)[:, None]; fq = np.concatenate([i0 + [0, 1, 2], i0 + [1, 3, 2]])
        if (np.cross(Rt[k, 0] - Lf[k, 0], Lf[k, 1] - Lf[k, 0]) @ nr[k]) < 0: fq = fq[:, [0, 2, 1]]
        out['F'].append(fq); nv += 2 * ND
    out['V'].append(np.stack([Lf, Rt], 2).reshape(-1, 3)); nrr = np.repeat(nr[:, None, :], ND, 1); sdd = np.repeat(sd[:, None, :], ND, 1)
    out['N'].append(np.stack([nz(nrr - 0.55 * sdd), nz(nrr + 0.55 * sdd)], 2).reshape(-1, 3))
    out['T'].append(np.hstack([np.repeat(sd, 2 * ND, 0), np.ones((cnt * 2 * ND, 1))]))
    out['W'].append(np.repeat(w0, 2 * ND, 0)); out['sid'].append(np.repeat(ns + np.arange(cnt), 2 * ND)); out['kind'].append(np.full(cnt * 2 * ND, 3)); ns += cnt
    Ls = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1)
    tipE = np.degrees(np.arcsin(np.clip(nz(P[:, -1] - P[:, -2]) @ up, -1, 1)))
    stats.append((side_, 'abajo' if lower else 'arriba', cnt, np.percentile(Ls, [10, 50, 90]) * 1000, np.median(tipE), (P[:, -1, 1] - P[:, 0, 1]).mean() * 1000))


for s_ in (-1, 1):
    lashes(s_, False, 160); lashes(s_, True, 42)
for st in stats:
    print('lado %+d %s: %d pestanas, largo p10/50/90 %.1f / %.1f / %.1f mm, punta %.0f grados (+ = arriba), sube %.1f mm' % (st[0], st[1], st[2], *st[3], st[4], st[5]))
N = {k: np.concatenate(v) for k, v in out.items()}
Rf = {k: np.concatenate([R[k], N[k]]) for k in R}
Rf['F'] = np.concatenate([F0, N['F']]); Rf['kind'] = np.concatenate([R['kind'], N['kind']])
# chequeos: indices, raiz pegada a la piel, nada adentro
assert Rf['F'].max() < len(Rf['V']) and len(Rf['V']) == len(Rf['W']) == len(Rf['UV']) == len(Rf['sid'])
V3 = N['V'].reshape(-1, ND, 2, 3).mean(2); dr, _ = KS.query(V3[:, 0], workers=-1)
q = V3[:, 3:].reshape(-1, 3); dd, ii = KS.query(q, workers=-1); sg = ((q - SKV[ii]) * SKN[ii]).sum(1)
print('raiz a la piel mas cercana: p50 %.2f p99 %.2f max %.2f mm | puntos adentro de la piel (mitad en adelante) %d' % (*np.percentile(dr, [50, 99]) * 1000, dr.max() * 1000, int(((sg < 0) & (dd < 0.004)).sum())))
np.savez(FOUT, **Rf)
print('relleno de salida: %d vertices (%+d), %d triangulos -> %s' % (len(Rf['V']), len(Rf['V']) - len(kb), len(Rf['F']), FOUT))
