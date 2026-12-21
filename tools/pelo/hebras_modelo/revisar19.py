# (21/12 00:30 local, q6o44g, Agustin: "revisar que no quede pelo flotando ni capas por debajo sin pelo") REVISION DEL PELO DE HEBRAS:
#  1. RAICES: distancia exacta de la raiz de cada hebra a la piel (malla de la cara / cabeza del juego). Flotando = a mas de 1.5 mm.
#  2. HEBRAS EN EL AIRE: nodos a mas de 6 mm del nodo mas cercano de OTRA hebra (un pelo solo lejos del peinado), y hebras cuya punta
#     queda a mas de 30 mm de la piel.
#  3. CAPAS DE ABAJO SIN PELO: por celdas de 5 mm sobre la cabeza se ordenan las alturas de las hebras (un punto por mm) sobre la piel; un hueco de mas de
#     4 mm entre la piel (o una capa) y la capa siguiente = cascara de pelo con aire debajo.
#  4. CUERO SIN PELO: puntos de la piel dentro del peinado sin ninguna raiz a menos de 3 mm.
# uso: revisar19.py strands.npz [fill.npz] [salida.png]
import sys, numpy as np, trimesh
from scipy.spatial import cKDTree
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); import fmdl
nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
FF = fmdl.Fmdl('/tmp/mr/orig/face_high.fmdl'); fm = fmdl.meshes(FF)
vs, fs, o = [], [], 0
for i in (1, 2, 3): vs.append(fm[i]['pos'].astype(np.float64)); fs.append(fm[i]['faces'] + o); o += len(fm[i]['pos'])
SK = trimesh.Trimesh(np.concatenate(vs), np.concatenate(fs), process=False)
def dskin(P):
    c, d, _ = trimesh.proximity.closest_point(SK, P); return d, c
def nodes(D):
    V, sid = D['V'], D['sid']; cen = (V[0::2] + V[1::2]) / 2; s2 = sid[0::2]
    st = np.flatnonzero(np.r_[True, np.diff(s2) != 0]); en = np.r_[st[1:], len(s2)]; return cen.astype(np.float64), s2, st, en
ok = True
C0 = np.array([0.0, 1.722, 0.065])
def dsig(P):                                                           # distancia con signo: + afuera de la piel
    c, d, tri = trimesh.proximity.closest_point(SK, P); nf = SK.face_normals[tri]
    nf = np.where(((SK.triangles_center[tri] - C0) * nf).sum(1)[:, None] < 0, -nf, nf); return ((P - c) * nf).sum(1), c
A = dict(np.load(sys.argv[1])); cen, s2, st, en = nodes(A); ns = len(st)
print('CABEZA: %d hebras, %d nodos' % (ns, len(cen)))
dr, _ = dsig(cen[st]); fl = dr > 0.0010; hu = dr < -0.0015
print('1. raices: altura sobre la piel p1 %.2f  p50 %.2f  p99 %.2f  max %.2f mm (negativo = hundida); FLOTANDO a mas de 1 mm: %d; hundidas mas de 1.5 mm: %d' % (*np.percentile(dr, [1, 50, 99]) * 1e3, dr.max() * 1e3, fl.sum(), hu.sum()))
ok &= fl.sum() == 0
# hebras remuestreadas cada 1 mm (los nodos solos dejan huecos falsos en una hebra de pocos nodos)
pts, psid = [], []
for a, b in zip(st, en):
    c = cen[a:b]; arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; m = max(int(arc[-1] / 0.001) + 1, 2); t = np.linspace(0, arc[-1], m)
    pts.append(np.stack([np.interp(t, arc, c[:, j]) for j in range(3)], 1)); psid.append(np.full(m, s2[a]))
pts = np.concatenate(pts); psid = np.concatenate(psid); dn, cn = dsig(pts)
KT = cKDTree(pts); dd, ii = KT.query(pts, k=48, workers=-1); dd = np.where(psid[ii] != psid[:, None], dd, 1e9); d_o = dd.min(1)
lone = d_o > 0.006; tipd, _ = dsig(cen[en - 1]); ins = dn < -0.0006
print('2. puntos a mas de 6 mm de otra hebra: %d (en %d hebras); puntas a mas de 25 mm de la piel: %d; altura maxima %.1f mm; puntos metidos mas de 0.6 mm en la piel: %d (en %d hebras, el peor %.1f mm)' % (lone.sum(), len(np.unique(psid[lone])), (tipd > 0.025).sum(), dn.max() * 1e3, ins.sum(), len(np.unique(psid[ins])), -dn.min() * 1e3))
ok &= lone.sum() == 0 and (tipd > 0.025).sum() == 0
r0 = cen[st]; KR = cKDTree(r0)
inhair = np.array([len(x) for x in KR.query_ball_point(cn, 0.006, workers=-1)]) >= 40     # sobre cuero con raices (mas de 35 por cm2: no el borde ni el flequillo sobre la frente)
key = np.floor(cn / 0.005).astype(np.int64); kid = key[:, 0] * 1000003 + key[:, 1] * 1009 + key[:, 2]
order = np.lexsort((dn, kid)); ks = kid[order]; hs = np.maximum(dn[order], 0); ih = inhair[order]
first = np.r_[True, ks[1:] != ks[:-1]]; gap = np.where(first, hs, hs - np.r_[0, hs[:-1]]); fi = np.flatnonzero(first)
cell_gap = np.maximum.reduceat(gap, fi); cell_in = np.add.reduceat(ih.astype(int), fi) > 0.5 * np.diff(np.r_[fi, len(ks)])
bad = (cell_gap > 0.004) & cell_in; over = (cell_gap > 0.004) & ~cell_in
print('3. celdas de 5 mm sobre el cuero con pelo: %d; mayor hueco entre capas p50 %.2f  p99 %.2f  max %.2f mm; con AIRE DEBAJO (hueco de mas de 4 mm): %d; borde del peinado y flequillo que sobresale sobre la frente: %d celdas' % (cell_in.sum(), np.median(cell_gap[cell_in]) * 1e3, np.percentile(cell_gap[cell_in], 99) * 1e3, cell_gap[cell_in].max() * 1e3, bad.sum(), over.sum()))
ok &= bad.sum() == 0
SPs, _ = trimesh.sample.sample_surface_even(SK, 60000, radius=0.0012, seed=5) if hasattr(trimesh.sample, 'sample_surface_even') else (SK.vertices, None)
d3, _ = KR.query(SPs, workers=-1); cnt8 = np.array([len(x) for x in KR.query_ball_point(SPs, 0.008, workers=-1)])
dens = cnt8 / (np.pi * 0.8 ** 2)                                       # raices por cm2
# "dentro del peinado" = con raices alrededor por todos lados (5 de 6 sectores a menos de 8 mm): el borde (linea del pelo, oreja) no cuenta
nb = KR.query_ball_point(SPs, 0.008, workers=-1); sect = np.zeros(len(SPs), int)
for i_, l_ in enumerate(nb):
    if len(l_) < 40: continue
    v_ = r0[l_] - SPs[i_]; up_ = SPs[i_] - C0; up_ /= np.linalg.norm(up_); e1_ = np.cross(up_, [0.3, 0.9, 0.1]); e1_ /= np.linalg.norm(e1_); e2_ = np.cross(up_, e1_)
    sect[i_] = len(np.unique(np.floor((np.arctan2(v_ @ e2_, v_ @ e1_) + np.pi) / (np.pi / 3 + 1e-9)).astype(int)))
inside = sect >= 5; hole = inside & (d3 > 0.003)
print('4. puntos de piel dentro del peinado: %d; raiz mas cercana p50 %.2f  p99 %.2f  max %.2f mm; PELADOS (sin raiz a 3 mm): %d; raices por cm2 p10 %.0f  p50 %.0f' % (inside.sum(), np.median(d3[inside]) * 1e3, np.percentile(d3[inside], 99) * 1e3, d3[inside].max() * 1e3, hole.sum(), *np.percentile(dens[inside], [10, 50])))
ok &= hole.sum() == 0
np.savez('/tmp/ds/revisar19.npz', lone_sid=np.unique(psid[lone]), dr=dr, hole=SPs[hole], fl=fl, ins_sid=np.unique(psid[ins]), aire=cn[order][fi][bad], aire_gap=cell_gap[bad])
if len(sys.argv) > 2 and sys.argv[2].endswith('.npz'):
    B = dict(np.load(sys.argv[2])); cb, sb, tb, eb = nodes(B); kind = B['kind'][0::2][tb]; db, _ = dsig(cb[tb])
    for k, nm in ((0, 'barba'), (1, 'nuca'), (2, 'cejas'), (3, 'pestanas'), (4, 'pelusa'), (5, 'pelusa frente')):
        m = kind == k
        if m.any(): print('RELLENO %-13s %6d pelos: raiz sobre la piel p1 %.2f  p50 %.2f  max %.2f mm; flotando a mas de 1 mm: %d' % (nm, m.sum(), np.percentile(db[m], 1) * 1e3, np.median(db[m]) * 1e3, db[m].max() * 1e3, (db[m] > 0.0010).sum()))
        if k != 3: ok &= (db[m] > 0.0010).sum() == 0                 # las pestanas nacen del borde del parpado (malla aparte)
print('RESULTADO:', 'TODO OK' if ok else 'HAY COSAS PARA ARREGLAR')
