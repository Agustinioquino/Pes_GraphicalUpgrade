# (16/12) PIERNAS, CALZAS Y CALENTADORES PARA MESSI (7511): su short custom es mas bajo (borde y 0.568, Konami 0.60-0.70) y mas angosto.
# Toma las piezas nuevas (out_B) y, solo donde la pieza quedaria afuera del short de Messi o a menos del margen, la mete por el eje de la
# pierna nueva (rayo desde el centro de la pierna B a esa altura). Debajo del borde del short no se toca nada (medias iguales a las comunes);
# una franja de 2.5 cm bajo el borde acompana la boca del short. Mismos vertices, UV, pesos y cantidad de indices (la DLL los reconoce igual).
import sys, os, glob, numpy as np, trimesh
from exportar import SP, Fmdl, fill_streams
from geom import vnormals, tangents, weld_index
from ajustar_ropa import frame
from medias import ss
ROPA_MESSI = sys.argv[1]; OUT = sys.argv[2]
cloth = []
for p in sorted(glob.glob(os.path.join(ROPA_MESSI, '*.fmdl'))):
    F = Fmdl(p); cnt = F.b0[3][0]
    for k in range(cnt):
        M = SP.read_mesh(F, k)
        if len(M['faces']) < 20: continue
        P = [SP.decode(vf, SP.get_attr(M, vf)) for vf in M['vfs'] if vf['usage'] == 0][0][:, :3]
        cloth.append((os.path.basename(p), trimesh.Trimesh(P.astype(float), M['faces'], process=False)))
print('prendas de Messi:', sorted(set(n for n, _ in cloth)))
HEM = min(m.vertices[:, 1].min() for n, m in cloth if n.startswith('pants_0'))
# margen a la tela del short por pieza (la pierna con tension C + bultos crece hasta ~8-11 mm donde hay musculo)
MARG = {'thigh': 0.009, 'tights': 0.004, 'spats': 0.004}
def rcloth(c, d):
    """radio de la tela mas cercana (todas las prendas de Messi) por el rayo c + t d; nan si no hay"""
    best = np.full(len(c), np.nan)
    for n, m in cloth:
        loc, ir, _ = m.ray.intersects_location(c, d, multiple_hits=True)
        if not len(ir): continue
        t = ((loc - c[ir]) * d[ir]).sum(1); ok = t > 0.01
        for i, tt in zip(ir[ok], t[ok]):
            if not (best[i] <= tt): best[i] = tt
    return best
def fit_mesh(P, kind):
    Pn = P.copy(); need_all = np.zeros(len(P))
    for side, sg in (('l', 1), ('r', -1)):
        sel = np.where((P[:, 0] * sg > 0) & (P[:, 1] > HEM - 0.03))[0]
        if not len(sel): continue
        y = P[sel, 1]; ye = np.maximum(y, HEM + 0.004)              # bajo el borde: se mira la boca del short
        c, f, s, i, t = frame(side, ye)
        q = P[sel] - np.column_stack([c[:, 0], y, c[:, 2]]); q[:, 1] = 0
        r = np.linalg.norm(q, axis=1); d = q / (r[:, None] + 1e-12)
        ce = np.column_stack([c[:, 0], ye, c[:, 2]])
        rc = rcloth(ce, d)
        m = np.where(y >= HEM + 0.015, MARG[kind], MARG[kind] * 0.5 + MARG[kind] * 0.5 * ss(HEM, HEM + 0.015, y))
        lim = rc - m
        w = ss(HEM - 0.025, HEM + 0.002, y)                           # franja bajo el borde: entra de a poco
        need = np.where(np.isfinite(lim), np.maximum(0, r - lim), 0) * w
        rn = r - need
        Pn[sel] = np.column_stack([c[:, 0], y, c[:, 2]]) + d * rn[:, None] + (P[sel] - np.column_stack([c[:, 0], y, c[:, 2]]) - q)
        need_all[sel] = need
    return Pn, need_all
def do(path):
    name = os.path.basename(path)[:-5]; kind = name.split('_')[0]
    F0 = Fmdl(path); nm = F0.b0[3][0]; new = {}; rep = []
    for k in range(nm):
        M = SP.read_mesh(F0, k); attrs = {vf['usage']: SP.decode(vf, SP.get_attr(M, vf)) for vf in M['vfs']}
        P = attrs[0][:, :3].astype(float); Fc = M['faces']
        Pn, need = fit_mesh(P, kind)
        if need.max() < 1e-5: rep.append('malla %d sin cambios' % k); continue
        weld = weld_index(Pn); N = vnormals(Pn, Fc, weld)
        N0 = attrs[2][:, :3]
        if (N * N0).sum(1).mean() < 0: N = -N
        mv = need > 1e-5
        N = np.where(mv[:, None], N, N0)                             # solo se recalcula donde se movio
        if 14 in attrs:
            uvk = 8 if kind != 'socks' else 9
            T, tw = tangents(Pn, Fc, attrs[uvk][:, :2].astype(float), N)
            T0 = attrs[14]; T = np.where(mv[:, None], T, T0[:, :3]); attrs[14] = np.concatenate([T, T0[:, 3:4]], 1)
        attrs[0] = np.concatenate([Pn, attrs[0][:, 3:]], 1) if attrs[0].shape[1] > 3 else Pn
        attrs[2] = np.concatenate([N, attrs[2][:, 3:]], 1)
        new[k] = (len(Pn), Fc, fill_streams(M, len(Pn), attrs))
        rep.append('malla %d: %d vertices movidos, max %.1f mm, p95 %.1f mm' % (k, mv.sum(), need.max() * 1000, np.percentile(need[mv], 95) * 1000))
    b = SP.rebuild(F0, new) if new else open(path, 'rb').read()
    open(os.path.join(OUT, name + '.fmdl'), 'wb').write(b); print(name, '|', '; '.join(rep))
print('borde del short de Messi y =', round(HEM, 4))
for n in ['thigh_short', 'thigh_middle', 'thigh_long', 'thigh_short_classic', 'thigh_middle_classic', 'thigh_long_classic', 'spats', 'spats_classic'] + \
         ['tights_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]:
    do(os.path.join('out_B', n + '.fmdl'))
