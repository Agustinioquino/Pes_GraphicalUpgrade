# PES21FX (04/12) - el torso del modelo unico contra las camisetas, con el agrandado del shader (pes_skintone PesTorsoRegrow).
# Agustin 04/12 06:44: "el torso sigue viendose a traves de la remera". El shader le devuelve 5-14 mm (PesTorsoShrinkMM) a un torso
# que pensaba achicado (z327 con camiseta, x349 sin); cuerpo_u esta a tamano real. Medido en reposo (shirt_out): con z327 1
# hombro / axila 7.8 % afuera, escote 10 %, pecho 2.7 % (hasta 7 mm); con z327 0 y x349 0 (y el hundido del cuello z352 9): 0 %.
# Uso: python3 holgura_regreso.py <cuerpo_u_N.fmdl> <camiseta.fmdl> [...]   (copia en numpy de las funciones del .hlsli)
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', '..'), os.path.join(HERE, '..', 'modelado')]
from fmdl import Fmdl, meshes
from scipy.spatial import cKDTree
def SS(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def S1(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
cA = np.array([0.2631, 1.3704, 0.0195]); nA = np.array([0.7611, -0.6432, -0.0839])
def armpart(v, a0, a1):
    p = v.copy(); p[:, 0] = abs(p[:, 0]); qa = p - cA; sA = qa @ nA; rA = np.linalg.norm(qa - sA[:, None] * nA, axis=1)
    return SS(a0, a1, sA) * (1 - SS(0.11, 0.13, rA))
cN = np.array([0, 1.5223, 0.0552]); nN = np.array([0, 0.8564, 0.5163]); e2 = np.array([0, 0.5163, -0.8564])
def chestback(v, n):
    p = v.copy(); p[:, 0] = abs(p[:, 0]); n = n / np.linalg.norm(n, axis=1, keepdims=True)
    fb = SS(0.35, 0.75, abs(n[:, 2])); arm = armpart(v, -0.09, -0.035)
    qn = p - cN; sN = qn @ nN; wn = qn - sN[:, None] * nN; lw = np.maximum(np.linalg.norm(wn, axis=1), 1e-5); ct = (wn @ e2) / lw
    hN = 0.00037 - 0.00183 * ct - 0.01279 * (2 * ct * ct - 1)
    neck = SS(-0.06, -0.025, sN - hN) * (1 - SS(0.10, 0.12, p[:, 0]))
    return fb * (1 - arm) * (1 - neck) * SS(1.02, 1.12, p[:, 1]) * (1 - SS(1.561, 1.569, p[:, 1]))
def shrinkmm(v, n, z349=1.8):
    p = v.copy(); p[:, 0] = abs(p[:, 0]); n = n / np.linalg.norm(n, axis=1, keepdims=True)
    front = S1((n[:, 2] + 0.3) / 0.6); base = 5 + 4 * front
    da = p - np.array([0.2329, 1.3372, 0.0181]); wx = np.exp(-0.5 * (da * da).sum(1) / 0.025 ** 2)
    belly = S1((p[:, 1] - 1.18) / 0.10)
    w = np.stack([p[:, 0], p[:, 2] - 0.035], 1); rho = np.maximum(np.linalg.norm(w, axis=1), 1e-5); c1 = w[:, 1] / rho
    c2 = 2 * c1 * c1 - 1; c3 = (4 * c1 * c1 - 3) * c1; c4 = 2 * c2 * c2 - 1
    rr = 0.07043 - 0.00015 * c1 - 0.01002 * c2 + 0.00154 * c3 + 0.00102 * c4
    yy = 1.53524 - 0.01994 * c1 - 0.01021 * c2 + 0.00642 * c3 - 0.00158 * c4
    dn = np.hypot(np.maximum(rho - rr, 0), np.minimum(p[:, 1] - yy, 0))
    n0 = z349 * 0.01; n1 = n0 + 0.09
    t = (base + (14 - base) * wx) * belly * S1((dn - n0) / (n1 - n0))
    sA = (p - cA) @ nA; own = 2 * (1 - S1((sA - 0.15) / 0.07)); t = np.where(sA > 0, t + (own - t) * S1(sA / 0.025), t)
    t[(p[:, 1] < 1.18) | (p[:, 1] > 1.75)] = 0
    return t
def armrestore(v, y320=3, y351=1, z351=16):
    keep = armpart(v, 0.08, 0.14) if y320 == 3 else 0
    q = v.copy(); q[:, 0] = abs(q[:, 0]); sA = (q - cA) @ nA; s1 = min(max(z351, 4), 30) * 0.01
    def sm(a, b, x): return SS(a, b, x)
    return np.maximum(keep, y351 * sm(s1 - 0.06, s1, sA) * sm(0.17, 0.22, q[:, 0]))
def regrow(v, n, z327=1):
    up = chestback(v, n) * SS(1.24, 1.32, v[:, 1])
    kS = armrestore(v); kS = np.maximum(kS, z327 * (1 - up))
    return shrinkmm(v, n) * kS - 3 * up
def holgura(K, N, camisetas):
    N = N / np.linalg.norm(N, axis=1, keepdims=True); res = {}
    import torso_modelado as TM  # noqa
    for f in camisetas:
        h = np.full(len(K), np.nan)
        for m in meshes(Fmdl(f)):
            if m['pos'] is None: continue
            P = m['pos'].astype(float); F = m['faces'].reshape(-1, 3)
            for _ in range(2): P, F, _ = TM.subdividir(P, F)
            d, i = cKDTree(P).query(K); a = ((P[i] - K) * N).sum(1); ok = (d < 0.03)
            h = np.where(ok & (np.isnan(h) | (a < h)), a, h)
        res[f.split('/')[-1]] = h
    return res
def neck(v):
    p = v.copy(); p[:, 0] = abs(p[:, 0]); w = np.stack([p[:, 0], p[:, 2] - 0.035], 1); rho = np.maximum(np.linalg.norm(w, axis=1), 1e-5); c1 = w[:, 1] / rho
    c2 = 2 * c1 * c1 - 1; c3 = (4 * c1 * c1 - 3) * c1; c4 = 2 * c2 * c2 - 1
    rr = 0.07043 - 0.00015 * c1 - 0.01002 * c2 + 0.00154 * c3 + 0.00102 * c4; yy = 1.53524 - 0.01994 * c1 - 0.01021 * c2 + 0.00642 * c3 - 0.00158 * c4
    hb = yy - p[:, 1]; nk = SS(-0.004, -0.001, hb) * (1 - SS(rr + 0.04, rr + 0.07, rho))
    return 9 * (1 - SS(0.06, 0.12, hb)) * nk
if __name__ == '__main__':
    M = meshes(Fmdl(sys.argv[1])); cam = sys.argv[2:]
    K = np.concatenate([M[k]['pos'] for k in (1, 2, 3, 4)]).astype(float); N = np.concatenate([M[k]['nrm'][:, :3] for k in (1, 2, 3, 4)]).astype(float)
    up = chestback(K, N) * SS(1.24, 1.32, K[:, 1])
    g_viejo = regrow(K, N, 1)
    g_nuevo = shrinkmm(K, N) * armrestore(K) - 3 * up          # z327 = 0, x349 = 0, con camiseta
    g_sin = shrinkmm(K, N) * armrestore(K)                       # sin camiseta
    torso = np.concatenate([np.full(M[k]['nvert'], k < 4) for k in (1, 2, 3, 4)])
    print('torso: regreso con camiseta antes %.1f..%.1f mm, ahora %.1f..%.1f | sin camiseta antes (x349 1) %.1f..%.1f, ahora %.1f..%.1f' % (
      g_viejo[torso].min(), g_viejo[torso].max(), g_nuevo[torso].min(), g_nuevo[torso].max(), shrinkmm(K,N)[torso].min(), shrinkmm(K,N)[torso].max(), g_sin[torso].min(), g_sin[torso].max()))
    print('brazo: ahora %.1f..%.1f mm' % (g_nuevo[~torso].min(), g_nuevo[~torso].max()))
    H = holgura(K, N, cam)
    p = K.copy(); p[:, 0] = abs(p[:, 0]); arm = ~torso
    zonas = {'hombro/axila': (np.hypot(*(p[:, [0, 2]] - [0.20, 0.0]).T) < 0.07) & (p[:, 1] > 1.25) & torso, 'escote (y>1.45)': (p[:, 1] > 1.45) & (p[:, 0] < 0.13),
             'pecho/espalda': (p[:, 1] > 1.18) & (p[:, 1] < 1.45) & (p[:, 0] < 0.13), 'abajo (<1.18)': (p[:, 1] < 1.18) & torso, 'brazo': arm}
    for nom, h in H.items():
        hm = h * 1000; ok = ~np.isnan(hm); print(nom)
        for z, m in zonas.items():
            m = m & ok
            if not m.any(): continue
            f = lambda g: '%5.1f%% (max %4.1f mm)' % ((hm[m] - g[m] < 0).mean() * 100, max(0, -(hm[m] - g[m]).min()))
            print('  %-16s %5d v | antes %s | ahora %s | holgura media ahora %.1f mm' % (z, m.sum(), f(g_viejo), f(g_nuevo), (hm[m] - g_nuevo[m]).mean()))
    gk = g_nuevo - neck(K)
    for nom, h in H.items():
        hm = h * 1000; m = zonas['escote (y>1.45)'] & ~np.isnan(hm)
        print(nom, 'escote con el hundido del cuello (z352 9): afuera %.1f%%' % ((m & (hm - gk < 0)).sum() / m.sum() * 100))
