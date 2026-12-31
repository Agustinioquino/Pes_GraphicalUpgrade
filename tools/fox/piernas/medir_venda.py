# (31/12 vcc50i, Agustin: "revisar ... las vendas de las piernas") cuanto asoma la MEDIA por fuera de la venda del tobillo (taping.fmdl), en reposo.
# Uso: carpeta actual con vivo3112/ (modelos vivos sacados de common_package.fpk) y konami/ (los originales): python3 medir_venda.py
import sys, os, zlib, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
from geom import closest_on_tris
def m0(p, i=0):
    m = meshes(Fmdl(p))[i]; return m['pos'].astype(np.float64), m['nrm'][:, :3].astype(np.float64), np.asarray(m['faces']).reshape(-1, 3)
BC = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1/3, 1/3, 1/3], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6]])
def medir(tape, sock, verb=True):
    P, PN, PF = tape; V, N, F = sock
    # puntos de la media en la banda de la venda: cuanto asoman por FUERA de la venda (normal de la venda de sus vertices)
    S = (V[F][:, None, :, :] * BC[None, :, :, None]).sum(2).reshape(-1, 3)
    S = S[(S[:, 1] > P[:, 1].min() + 0.004) & (S[:, 1] < P[:, 1].max() - 0.004)]
    t, b, d = closest_on_tris(S, P, PF); cp = (P[PF[t]] * b[:, :, None]).sum(1); n = (PN[PF[t]] * b[:, :, None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    s = ((S - cp) * n).sum(1) * 1000; k = np.linalg.norm(S - cp, axis=1) < 0.012
    # solo cuenta si el punto mas cercano esta en el interior de la venda (no en su borde: ahi la media sigue de largo, es normal)
    inner = b.min(1) > -1 
    return S[k], s[k]
tapes = {'venda viva': m0('vivo3112/taping.fmdl'), 'venda Konami': m0('konami/taping.fmdl')}
print('venda viva == Konami:', zlib.crc32(open('vivo3112/taping.fmdl','rb').read()) == zlib.crc32(open('konami/taping.fmdl','rb').read()))
for nm, d in (('Konami', 'konami'), ('nuestra', 'vivo3112')):
    for sk in ('socks_short', 'socks_middle', 'socks_long'):
        S, s = medir(tapes['venda viva'], m0('%s/%s.fmdl' % (d, sk)))
        out = s > 0
        # angulo alrededor del tobillo (lado +x): 0 = adelante (+z)
        c = np.array([np.sign(S[:, 0]) * 0.2, S[:, 1] * 0, 0.04 + 0 * S[:, 0]]).T; ang = np.degrees(np.arctan2(np.abs(S[:, 0]) - 0.2, S[:, 2] - 0.04))
        print('%-8s %-13s puntos %5d | asoma %5.1f %% | p90 %5.1f p99 %5.1f max %5.1f mm | donde asoma > 1 mm: y %s, angulo %s' % (nm, sk, len(s), 100 * out.mean(), np.percentile(s, 90), np.percentile(s, 99), s.max(),
              ('%.3f..%.3f' % (S[s > 1, 1].min(), S[s > 1, 1].max())) if (s > 1).any() else '-', ('%.0f..%.0f' % (np.percentile(ang[s > 1], 5), np.percentile(ang[s > 1], 95))) if (s > 1).any() else '-'))
