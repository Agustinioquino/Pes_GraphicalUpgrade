# (31/12 vcc50i, Agustin: "revisar los calentadores para que no atraviesen las piernas") PEOR CASO: piel y calentador empujados por los 16 musculos
# (filas 2..5 de sus datos pes_limb_*.dds, a tension 1); cuanto asoma la piel por el calentador. Uso: carpeta actual con vivo3112/ ; MARGEN=0.03 saca el borde de abajo.
import sys, os, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
from datos_musculos16 import rd
from geom import closest_on_tris
T = os.path.join(AQUI, '..', '..', '..', 'package', 'PES21FX', 'textures') + os.sep
BC = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1/3, 1/3, 1/3], [.5, .5, 0], [0, .5, .5], [.5, 0, .5]])
def carga(fm, dds):
    m = meshes(Fmdl(fm))[0]; P = m['pos'].astype(np.float64); N = m['nrm'][:, :3].astype(np.float64); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    F = np.asarray(m['faces']).reshape(-1, 3); hdr, L = rd(dds); E = L[2:6, :len(P), :].transpose(1, 0, 2).reshape(len(P), 16).astype(np.float64)
    return P, N, F, E
for prenda, piel in (('tights_long', 'long'), ('spats', 'short_classic'), ('spats', 'short'), ('spats_classic', 'short_classic'), ('tights_long_classic', 'long_classic')):
    gP, gN, gF, gE = carga('vivo3112/%s.fmdl' % prenda, T + 'pes_limb_%s.dds' % prenda)
    sP, sN, sF, sE = carga('vivo3112/thigh_%s.fmdl' % piel, T + 'pes_limb_thigh2_%s.dds' % piel)
    y0, y1 = gP[:, 1].min() + float(os.environ.get('MARGEN', '0.01')), gP[:, 1].max() - 0.01
    selF = (sP[sF][:, :, 1].min(1) > y0) & (sP[sF][:, :, 1].max(1) < y1); sFs = sF[selF]
    def asoma(ten):
        g = gP + gN * (gE @ ten)[:, None]; s = sP + sN * (sE @ ten)[:, None]
        S = (s[sFs][:, None, :, :] * BC[None, :, :, None]).sum(2).reshape(-1, 3)
        t, b, d = closest_on_tris(S, g, gF); cp = (g[gF[t]] * b[:, :, None]).sum(1); n = (gN[gF[t]] * b[:, :, None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        sd = ((S - cp) * n).sum(1) * 1000; k = np.linalg.norm(S - cp, axis=1) < 0.02
        return sd[k], S[k]
    sd0, S0 = asoma(np.zeros(16)); peor = (0, -1, None)
    out = ['%-14s reposo: piel afuera %.2f %% (max %.1f mm)' % (prenda, 100 * (sd0 > 0).mean(), sd0.max())]
    for k in range(16):
        ten = np.zeros(16); ten[k] = 1.0; sd, S = asoma(ten)
        if sd.max() > peor[0]: peor = (sd.max(), k, S[np.argmax(sd)])
    ten = np.ones(16); sdA, SA = asoma(ten)
    out.append('un musculo a tope: peor asoma %.1f mm (musculo %d, y %.2f)' % (peor[0], peor[1] + 1, peor[2][1] if peor[2] is not None else 0))
    out.append('los 16 a tope: piel afuera %.2f %% (p99 %.1f, max %.1f mm en y %.2f)' % (100 * (sdA > 0).mean(), np.percentile(sdA, 99), sdA.max(), SA[np.argmax(sdA), 1]))
    print(' | '.join(out))
