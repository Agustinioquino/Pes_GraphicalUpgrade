# (02/01/2027 vcc50i) BRAZO Y HOMBRO DEL CUERPO PROPIO (cuerpo_u) CONTRA LAS MANGAS Y REMERAS: cuanta piel tapada queda por fuera de la tela
# en la pose de reposo, con el modelo tal cual y con lo que el shader le suma (pes_variants PesVariantMorph): la base esculpida (x289) y el
# fisico (z262 / tabla de jugadores), con los mismos pes_var_*.dds que lee el juego.
# No entra (necesita el juego andando): pliegues de la simulacion de tela, huesos en movimiento, bulto del musculo, redondeo de la teselacion.
# Uso: python3 -I medir_mangas.py <cuerpo_u_1.fmdl> <carpeta textures> <carpeta de prendas> [prenda ...]
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [AQUI, os.path.dirname(AQUI), os.path.join(AQUI, '..', 'piernas')]
from fmdl import Fmdl, meshes
from geom import closest_on_tris
from auditar_datos import rd, usados
norm = lambda X: X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-12)
TOR = {1: 'pes_var_torso_1', 2: 'pes_var_torso_2', 4: 'pes_var_arm_u'}

def piel(fm, dt):
    MS = meshes(Fmdl(fm)); P, N, D = [], [], {t: [] for t in ('base', 1.0, -1.0)}; parte = []
    for k, fn in TOR.items():
        M = MS[k]; L = rd(os.path.join(dt, fn + '.dds')); w = L.shape[1]; u = np.where(usados(M))[0]; p = M['pos'][u].astype(float)
        i = np.minimum(u, w - 1); best = np.full(len(u), 1e9); bk = np.zeros(len(u), int)
        for q in range(min(L.shape[0] // 10, 8)):
            d = np.linalg.norm(L[10 * q, i, :3] - p, axis=1); d[u >= w] = 1e9; m = d < best; best[m] = d[m]; bk[m] = q
        ok = best <= 1e-3
        for t, r in (('base', 7), (1.0, 4), (-1.0, 1)):
            x = L[10 * bk + r, i, :3].astype(float); x[~ok] = 0; D[t].append(x)
        P.append(p); N.append(norm(M['nrm'][u, :3].astype(float))); parte += [('hombro' if k != 4 else 'brazo')] * len(u)
    return np.vstack(P), np.vstack(N), {t: np.vstack(x) for t, x in D.items()}, np.array(parte)

def prenda(p):
    V, F, N, n = [], [], [], 0
    for M in meshes(Fmdl(p)):
        if M['pos'] is None or M['faces'] is None or M['nrm'] is None: continue
        f = M['faces'].reshape(-1, 3); f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
        V.append(M['pos'].astype(float)); N.append(M['nrm'][:, :3].astype(float)); F.append(f + n); n += len(M['pos'])
    return np.vstack(V), np.vstack(F), np.vstack(N)

def main(fm, dt, dp, noms):
    P, N, D, parte = piel(fm, dt); ct = np.abs(P[:, 0])
    casos = [('modelo tal cual', P), ('base esculpida', P + D['base'])] + [('base + fisico %.1f' % (1 + t / 2), P + D['base'] * (1 - abs(t)) + D[1.0 if t > 0 else -1.0] * abs(t)) for t in (0.2, 1.0, -1.0)]
    for nom in noms:
        V, F, NV = prenda(os.path.join(dp, nom + '.fmdl')); nf = norm(NV[F].sum(1))
        cen = V[F].mean(1); from scipy.spatial import cKDTree
        d, j = cKDTree(P).query(cen); F2 = F[(nf * N[j]).sum(1) > 0.2]; nf2 = nf[(nf * N[j]).sum(1) > 0.2]   # solo la capa que mira hacia afuera
        t, b, d0 = closest_on_tris(P, V, F2); tap = (b.min(1) > 1e-3) & (d0 < 0.03); q = (V[F2[t]] * b[:, :, None]).sum(1); n = nf2[t]
        print('%s: %d puntos de piel tapados' % (nom, tap.sum()))
        for pa in ('hombro', 'brazo'):
            m = tap & (parte == pa)
            if m.sum() < 20: continue
            s = []
            for nc, X in casos:
                x = ((q - X) * n).sum(1)[m] * 1000; s.append('%s %.1f %% (peor %.1f mm)' % (nc, 100 * (x < 0).mean(), min(x.min(), 0)))
            x = ((q - P) * n).sum(1)[m] * 1000
            print('   %s (%d): aire p5 %.1f p50 %.1f mm | por fuera de la tela: %s' % (pa, m.sum(), np.percentile(x, 5), np.median(x), '; '.join(s)))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
