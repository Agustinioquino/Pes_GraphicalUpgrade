# PES21 FX (21/12 q6o44g) CEJAS CON BORDE SUAVE Y PESTANAS DE ABAJO MAS FINAS (vista previa). fill_v25c: la ceja tiene la misma cantidad de pelos
# hasta el borde (se ve como un bloque pintado) y las pestanas de abajo, vistas de punta, parecen puntitos.
#  cejas: cuanto mas cerca del borde (menos vecinos en 2.2 mm), mas pelos se sacan y mas finos quedan los que siguen, con azar por pelo;
#  pestanas de abajo: se deja ~75 % (repartidas) con PEST_ANCHO del ancho (mas finas que un pixel se cortan en puntitos: 0.95). No cambia el orden de los vertices: los pelos sacados quedan con ancho 0.
# Uso: cejas36.py fill_entrada.npz fill_salida.npz
import sys, os, numpy as np
from scipy.spatial import cKDTree
E = lambda k, d: float(os.environ.get(k, d))
a = dict(np.load(sys.argv[1])); V = a['V'].astype(np.float64); sid = a['sid']; kind = a['kind']; rg = np.random.default_rng(36); EY = 1.7045
fin = np.zeros(len(V), np.float32) + 1.0
def ancho(vs, k):                                         # vs = vertices de UNA hebra en pares (izq, der): acerca cada par a su centro
    c = 0.5 * (V[vs[0::2]] + V[vs[1::2]]); V[vs[0::2]] = c + (V[vs[0::2]] - c) * k; V[vs[1::2]] = c + (V[vs[1::2]] - c) * k
def hebras(m):
    i = np.nonzero(m)[0]; o = i[np.argsort(sid[i], kind='stable')]; c = np.nonzero(np.diff(sid[o]))[0] + 1; return np.split(o, c)
cj = hebras(kind == 2); ps = hebras(kind == 3); par = all(len(h) % 2 == 0 for h in cj + ps); print('hebras de ceja', len(cj), 'pestana', len(ps), 'pares', par, 'largo tipico', len(cj[0]), len(ps[0]))
w = [np.linalg.norm(V[h[0]] - V[h[1]]) * 1e3 for h in cj[:200]]; print('ancho raiz ceja mm', np.median(w), 'salto 0-2 mm', np.median([np.linalg.norm(V[h[0]] - V[h[2]]) * 1e3 for h in cj[:200]]))
R = np.array([V[h[:2]].mean(0) for h in cj]); nv = np.array([len(x) for x in cKDTree(R).query_ball_point(R, 0.0022)], float); ref = np.percentile(nv, 75); q = np.clip((nv / ref - 0.25) / 0.65, 0, 1); u = rg.random(len(cj))
fuera = u > 0.25 + 0.75 * q ** E('CEJA_BORDE', '1.0')
for h, f, qq, uu in zip(cj, fuera, q, rg.random(len(cj))): ancho(h, 0.0 if f else 0.62 + 0.38 * qq * (0.7 + 0.3 * uu))
RP = np.array([V[h[:2]].mean(0) for h in ps]); TP = np.array([V[h[-2:]].mean(0) for h in ps]); ab = TP[:, 1] < RP[:, 1]; med = np.array([np.median(RP[:, 1])]); print('pestanas hacia abajo', ab.sum(), 'y raiz', np.percentile(RP[:, 1], [5, 50, 95]).round(4))
low = ab & (RP[:, 1] < np.median(RP[~ab, 1]))
for j, h in enumerate(ps):
    if low[j]:                                            # mas cortas y afinadas hacia la punta: enteras se leian como rayas negras dibujadas
        c = 0.5 * (V[h[0::2]] + V[h[1::2]]); m = 0.5 * (V[h[1::2]] - V[h[0::2]]); n = len(c); t = np.arange(n) / max(n - 1, 1); q = t * E('PEST_LARGO', '0.72') * (n - 1)
        c2 = np.stack([np.interp(q, np.arange(n), c[:, i]) for i in range(3)], -1); m = m * (1 - 0.65 * t)[:, None]; V[h[0::2]] = c2 - m; V[h[1::2]] = c2 + m
        ancho(h, 0.0 if rg.random() > E('PEST_ABAJO', '0.75') else E('PEST_ANCHO', '0.95'))
print('cejas sacadas %.0f %%  pestanas de abajo %d' % (100 * fuera.mean(), low.sum())); a['V'] = V.astype(a['V'].dtype); np.savez_compressed(sys.argv[2], **a)
