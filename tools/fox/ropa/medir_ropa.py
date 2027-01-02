# (02/01/2027 vcc50i) MEDICION: la prenda sigue a la piel? Hace la cuenta del shader (pes_variants PesVariantMorph + pes_limbs PesLegMorphT /
# PesLegBulge, lo principal: fisico A / C, tension hacia C por grupo y empuje de los 16 musculos) con los MISMOS archivos que lee el
# juego, para la piel y para cada prenda, y mide la separacion prenda - piel en cada caso contra la de reposo.
#   negativo = la piel queda por fuera de la prenda (atraviesa). "cambio" = separacion del caso menos la de reposo: 0 = la sigue perfecto.
# No entra aca (necesita los huesos en movimiento): el rebote de la carne, el corrimiento del vientre y la rodilla que rueda.
# Uso: python3 medir_ropa.py <modelos vivos> <medias con huesos> <datos nuevos> <textures del mod> [salida.txt]
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(AQUI, '..', 'piernas'), os.path.join(AQUI, '..')]
from fmdl import Fmdl, meshes
from datos_musculos16 import rd
from geom import closest_on_tris
import datos_ropa as DR
norm = lambda X: X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-12)

def mover(P, N, Lv, Ll, tv, act, mus, fade=None, dirs=False):
    """posicion del shader: Lv = t127 (10 filas), Ll = t126 (7 filas); tv fisico -1..1, act tension de los grupos 0..1, mus musculos 0..1"""
    n = len(P); W = Ll[1, :n].astype(np.float64)
    wm = np.clip(2 * W[:, [2, 0, 1]], 0, 1); w4 = np.clip(2 * W[:, 3], 0, 1); sw = wm.sum(1) + w4
    own = (wm.sum(1) * act + w4 * act) / np.maximum(sw, 1e-3)
    ten = np.clip(0.33 * act + (own - 0.33 * act) * np.clip(sw, 0, 1), 0, 1)
    t = tv + (1.0 - tv) * ten
    if fade is not None: t = t * fade
    a = np.abs(t)[:, None]; r = np.where(t < 0, 1, 4)
    d = np.where((t < 0)[:, None], Lv[1, :n, :3], Lv[4, :n, :3]).astype(np.float64)
    nv = np.where((t < 0)[:, None], Lv[2, :n, :3], Lv[5, :n, :3]).astype(np.float64)
    P2 = P + d * a; N2 = norm(N + (nv - N) * a)
    E = np.stack([Ll[2 + k // 4, :n, k % 4] for k in range(16)], 1).astype(np.float64)
    b = np.clip((E * mus).sum(1), -0.006, 0.012)
    if fade is not None: b = b * fade
    if dirs:                                                   # prenda con datos nuevos: empuja por la normal de la piel de abajo
        D = np.stack([Lv[7, :n, 3], Lv[8, :n, 3], Lv[9, :n, 3]], 1).astype(np.float64); ok = (D * D).sum(1) > 0.25
        N2 = np.where(ok[:, None], norm(D), N2)
    return P2 + b[:, None] * N2

CASOS = [('reposo', 0.0, 0.0, 0.0), ('fisico A (piernas finas)', -1.0, 0.0, 0.0), ('fisico C (marcado)', 1.0, 0.0, 0.0), ('tension al maximo', 0.0, 1.0, 0.0),
         ('16 musculos al maximo', 0.0, 0.0, 1.0), ('tension + musculos', 0.0, 1.0, 1.0), ('A + tension + musculos', -1.0, 1.0, 1.0), ('A + musculos', -1.0, 0.0, 1.0)]

def main(dm, dmed, dn, dt, salida=None):
    S = DR.piel(dm, dt); VB, F, NB = S['VB'], S['F'], S['NB']; out = []
    _, Lv3 = rd(os.path.join(dn, 'pes_var_thigh3.dds'))
    for nom in list(DR.MEDIAS) + list(DR.CALENT):
        media = nom in DR.MEDIAS; largo = DR.MEDIAS[nom][0] if media else {'tights_short': 'long', 'tights_middle': 'middle'}.get(nom, 'short')
        G = meshes(Fmdl(os.path.join(dmed if media else dm, nom + '.fmdl')))[0]
        VG = G['pos'].astype(np.float64); NG = G['nrm'][:, :3].astype(np.float64); FG = G['faces']; FG = FG[(FG[:, 0] != FG[:, 1]) & (FG[:, 1] != FG[:, 2]) & (FG[:, 0] != FG[:, 2])]
        _, Gv = rd(os.path.join(dn, 'pes_ropa_var_%s.dds' % nom)); _, Gl = rd(os.path.join(dn, 'pes_ropa_limb_%s.dds' % nom))
        _, Ll3 = rd(os.path.join(dn, 'pes_limb_thigh3_%s.dds' % largo)); _, Lv2 = rd(os.path.join(dt, 'pes_var_thigh2_%s.dds' % largo)); _, Ll2 = rd(os.path.join(dt, 'pes_limb_thigh2_%s.dds' % largo))
        assert np.array_equal(Gv[0, :, :3], G['pos']), 'la fila de reposo no es la del modelo'
        top = abs(float(Ll3[0, 0, 3])); us = 1.0 - DR.ss(top - 0.035, top - 0.005, VB[:, 1])      # piel de HOY: sin musculo bajo la media
        # piel tapada por la prenda: su punto mas cercano de la prenda cae adentro de un triangulo (no en el borde) y a menos de 2 cm
        t, b, d0 = closest_on_tris(VB, VG, FG); tapada = (b.min(1) > 1e-3) & (d0 < 0.02)
        # cada vertice de piel se mide SIEMPRE contra el mismo punto de la prenda (el que lo tapa en reposo): asi el numero dice si la
        # prenda lo sigue, y no salta a otra capa en el doblez del borde de la media
        tt, bb, _ = closest_on_tris(VB[tapada], VG, FG); tri = FG[tt]
        def sep(Pp, Pg):
            cp = (Pg[tri] * bb[:, :, None]).sum(1)
            n = norm(np.cross(Pg[tri[:, 1]] - Pg[tri[:, 0]], Pg[tri[:, 2]] - Pg[tri[:, 0]]))
            n *= np.sign((n * NG[tri].sum(1)).sum(1))[:, None]          # hacia afuera de la prenda
            return ((cp - Pp[tapada]) * n).sum(1) * 1000                # + = la piel queda adentro
        s0 = sep(VB, VG); base = s0 > 0.3                               # lo que ya venia cruzado en el modelo (doblez del borde) no cuenta
        out.append('%s (con la pierna %s): %d vertices de piel tapados; en reposo la prenda va a p50 %.1f mm (p5 %.1f)' % (nom, largo, int(tapada.sum()), np.median(s0[base]), np.percentile(s0[base], 5)))
        for nc, tv, ac, mu in CASOS[1:]:
            Pp = mover(VB, NB, Lv3, Ll3, tv, ac, mu); Pg = mover(VG, NG, Gv, Gl, tv, ac, mu, dirs=True)
            s = sep(Pp, Pg)[base]; c = s - s0[base]
            Pv = mover(VB, NB, Lv2, Ll2, tv, ac, mu, fade=1.0 - us)      # HOY: la piel con los datos instalados; la prenda quieta (media) o solo con musculo (calentador)
            if media: sv = sep(Pv, VG)[base]
            else:
                Gl0 = rd(os.path.join(dt, 'pes_limb_%s.dds' % nom))[1]; Gq = Gv.copy(); Gq[1:7] = 0; Gq[2] = Gq[5] = Gq[8]
                sv = sep(Pv, mover(VG, NG, Gq, Gl0, 0.0, ac, mu))[base]
            out.append('   %-24s NUEVO: atraviesa %4.1f %% (peor %5.1f mm), cambio de separacion p5 %5.1f p50 %5.1f p95 %5.1f mm | HOY: atraviesa %4.1f %% (peor %5.1f mm), aire p95 %4.1f mm' % (
                nc, 100 * (s < 0).mean(), s.min(), *np.percentile(c, [5, 50, 95]), 100 * (sv < 0).mean(), sv.min(), np.percentile(sv, 95)))
    txt = '\n'.join(out); print(txt)
    if salida: open(salida, 'w').write(txt + '\n')
if __name__ == '__main__':
    main(*sys.argv[1:6])
