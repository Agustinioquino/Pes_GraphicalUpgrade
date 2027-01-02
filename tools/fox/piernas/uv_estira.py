# estirado de la textura del kit (UV1) de la media nueva contra la de Konami: mm de tela por unidad de textura a lo ancho (u) y a lo alto (v)
import sys, numpy as np
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from fmdl import Fmdl, meshes
def jac(m, side=1):
    P = m['pos'].astype(np.float64); U = m['uv'].astype(np.float64); F = m['faces']; F = F[np.sign(P[F].mean(1)[:, 0]) == side]
    e1 = P[F[:, 1]] - P[F[:, 0]]; e2 = P[F[:, 2]] - P[F[:, 0]]; d1 = U[F[:, 1]] - U[F[:, 0]]; d2 = U[F[:, 2]] - U[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; ok = np.abs(det) > 1e-12; det = np.where(ok, det, 1)
    Pu = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]; Pv = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]
    A = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
    return U[F].mean(1)[ok], np.linalg.norm(Pu, axis=1)[ok] * 1000, np.linalg.norm(Pv, axis=1)[ok] * 1000, P[F].mean(1)[ok], A[ok], np.sign(det[ok])
def grid(uv, val, w, nb, lim):
    (u0, u1), (v0, v1) = lim; iu = np.clip(((uv[:, 0] - u0) / (u1 - u0) * nb[0]).astype(int), 0, nb[0] - 1); iv = np.clip(((uv[:, 1] - v0) / (v1 - v0) * nb[1]).astype(int), 0, nb[1] - 1)
    S = np.zeros(nb[::-1]); Wt = np.zeros(nb[::-1]); np.add.at(S, (iv, iu), np.log(val) * w); np.add.at(Wt, (iv, iu), w)
    return np.where(Wt > 0, np.exp(S / np.maximum(Wt, 1e-12)), np.nan)
def comparar(new, kon, tag, nb=(6, 14)):
    mk = meshes(Fmdl(kon))[0]; mn = meshes(Fmdl(new))[0]
    uk, suk, svk, pk, ak, _ = jac(mk); un, sun, svn, pn, an, dn = jac(mn)
    lim = ((uk[:, 0].min(), uk[:, 0].max()), (uk[:, 1].min(), uk[:, 1].max()))
    RU = grid(un, sun, an, nb, lim) / grid(uk, suk, ak, nb, lim); RV = grid(un, svn, an, nb, lim) / grid(uk, svk, ak, nb, lim)
    YN = grid(un, np.maximum(pn[:, 1], 1e-3), an, nb, lim)
    print(tag, 'isla u %.3f-%.3f v %.3f-%.3f | dados vuelta %d' % (lim[0] + lim[1] + ((dn != np.sign(np.median(dn))).sum(),)))
    print('  fila (v)  alto y m | ancho nuevo/Konami por columna (u)           | alto nuevo/Konami por columna')
    for r in range(nb[1]):
        f = lambda a: ' '.join('  -- ' if not np.isfinite(x) else '%5.2f' % x for x in a)
        print('  %2d  y %.3f | %s | %s' % (r, np.nanmean(YN[r]) if np.isfinite(YN[r]).any() else 0, f(RU[r]), f(RV[r])))
    ok = np.isfinite(RU) & np.isfinite(RV); an_ = (RV / RU)[ok]
    print('  proporcion alto/ancho vs Konami: p5 %.2f mediana %.2f p95 %.2f | ancho p5 %.2f p95 %.2f | alto p5 %.2f p95 %.2f' % (np.percentile(an_, 5), np.median(an_), np.percentile(an_, 95), np.nanpercentile(RU, 5), np.nanpercentile(RU, 95), np.nanpercentile(RV, 5), np.nanpercentile(RV, 95)))
    return RU, RV
if __name__ == '__main__':
    d = sys.argv[1]
    for ln in (sys.argv[2:] or ['short', 'middle', 'long']): comparar(d + '/socks_%s.fmdl' % ln, '/home/user/w/piernas/fpk/socks_%s.fmdl' % ln, ln)
