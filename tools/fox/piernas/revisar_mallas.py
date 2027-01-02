# (22/12 08:08, Agustin: "comprueba que los modelos no tengan normales mal o problemas de vertices que se vean mal en el juego como paso
# antes") Revision de los .fmdl tal como los lee el juego. "Como paso antes" = 16/12: una pierna oscura (normales hacia adentro) y la otra
# con la media transparente (triangulos al reves). Uso: python3 revisar_mallas.py <a.fmdl> [b.fmdl ...]
# Regla medida en Konami: normal guardada hacia AFUERA y cross(b-a, c-a) hacia ADENTRO. Por malla y por pierna mira:
#   caras      % de triangulos cuyo sentido no coincide con la normal guardada (se verian transparentes)
#   hacia ad.  % de vertices con la normal apuntando al eje de la pierna (se verian oscuros); el labio de adentro del puno es normal
#   suave      vertices cuya normal se aparta mas de 60 grados de la de sus triangulos (manchas de luz)
#   costura    mayor diferencia de normal entre vertices que estan en el mismo punto (raya)
#   tangente   largo, angulo con la normal y signo w contra la UV del relieve (relieve al reves)
#   triangulos sin area, repetidos, aristas con mas de dos caras, bordes abiertos; vertices sueltos; pesos; indices < 65535
import sys, os, numpy as np
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'), os.path.dirname(os.path.abspath(__file__))]
from fmdl import Fmdl
import fmdl as FM, caras
import subdividir_publico as SP
def revisar(path):
    f = Fmdl(path); res = []
    for k, m in enumerate(FM.meshes(f)):
        P = m['pos'].astype(np.float64); F = m['faces'].astype(np.int64); Nr = m['nrm'][:, :3].astype(np.float64); M = SP.read_mesh(f, k); at = {v['usage']: SP.decode(v, SP.get_attr(M, v)) for v in M['vfs']}
        ln = np.linalg.norm(Nr, axis=1); N = Nr / np.maximum(ln, 1e-9)[:, None]; e = []
        if not np.isfinite(P).all() or not np.isfinite(Nr).all(): e.append('NaN')
        if np.abs(ln - 1).max() > 0.02: e.append('normal sin largo 1 (%.3f)' % np.abs(ln - 1).max())
        deg = (F[:, 0] == F[:, 1]) | (F[:, 1] == F[:, 2]) | (F[:, 0] == F[:, 2]); G = F[~deg]
        a, b, c = P[G[:, 0]], P[G[:, 1]], P[G[:, 2]]; fn = -np.cross(b - a, c - a); ar = np.linalg.norm(fn, axis=1); fu = fn / np.maximum(ar, 1e-15)[:, None]
        fina = ar < 2e-9; dt = (fu * N[G].mean(1)).sum(1); mal = (dt < 0) & ~fina
        _, w = np.unique(np.round(P * 2e5).astype(np.int64), axis=0, return_inverse=True); w = w.ravel()
        VN = np.zeros((w.max() + 1, 3))
        for j in range(3): np.add.at(VN, w[G[:, j]], fn)
        VN = VN[w]; VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-15)[:, None]; usado = np.zeros(len(P), bool); usado[G] = True
        sua = usado & ((VN * N).sum(1) < 0.5)
        o = np.argsort(w); cs = 1.0; mn = np.full((w.max() + 1, 3), 0.0); cnt = np.bincount(w); np.add.at(mn, w, N); mu = mn / np.maximum(np.linalg.norm(mn, axis=1), 1e-9)[:, None]; cs = (N * mu[w]).sum(1); cs[~usado] = 1
        Ts = at.get(14); tx = ''
        if Ts is not None:
            T = Ts[:, :3]; lt = np.linalg.norm(T, axis=1); ort = np.abs((T * N).sum(1)); UV = at.get(9) if ('sock' in os.path.basename(path) and 9 in at) else at.get(8)
            u = UV[:, :2].astype(np.float64); d1, d2 = u[G[:, 1]] - u[G[:, 0]], u[G[:, 2]] - u[G[:, 0]]; r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; ok = np.abs(r) > 1e-12
            Tf = ((b - a) * d2[:, 1:2] - (c - a) * d1[:, 1:2]) / np.where(ok, r, 1)[:, None]; Bf = ((c - a) * d1[:, 0:1] - (b - a) * d2[:, 0:1]) / np.where(ok, r, 1)[:, None]
            ct = (Tf * T[G].mean(1)).sum(1) / np.maximum(np.linalg.norm(Tf, axis=1) * np.linalg.norm(T[G].mean(1), axis=1), 1e-9)
            hb = (np.cross(N[G].mean(1), T[G].mean(1)) * Bf).sum(1) * np.sign(Ts[G][:, :, 3].mean(1)); tx = 'tangente: contra la UV %.1f %%, w: %+d en %.1f %%' % (100 * (ct[ok & ~fina] < 0).mean(), np.sign(np.median(hb[ok])), 100 * (np.sign(hb[ok & ~fina]) == np.sign(np.median(hb[ok]))).mean())
            if np.abs(lt - 1).max() > 0.03 or ort.max() > 0.12: tx += ' (largo %.2f, angulo %.2f)' % (np.abs(lt - 1).max(), ort.max())
        Wd = w[G]; Wd = Wd[(Wd[:, 0] != Wd[:, 1]) & (Wd[:, 1] != Wd[:, 2]) & (Wd[:, 0] != Wd[:, 2])]
        E = np.sort(np.concatenate([Wd[:, [0, 1]], Wd[:, [1, 2]], Wd[:, [2, 0]]]), 1); _, ce = np.unique(E, axis=0, return_counts=True); _, cf = np.unique(np.sort(Wd, 1), axis=0, return_counts=True)
        W = m['w'].astype(np.float64); W = W * 255 if W.max() <= 1.001 else W; sw = W.sum(1); nb = len(f.groups[M['bgroup']]) if hasattr(f, 'groups') else 999
        lado = {s: (100 * mal[(np.sign(a[:, 0]) == s)].mean() if (np.sign(a[:, 0]) == s).any() else 0) for s in (1, -1)}
        rd = caras.medir(m); adn = {s: 100 * (1 - v[3]) for s, v in rd.items()}
        res.append(dict(malla=k, nv=len(P), ni=F.size, mal=lado, adn=adn, suave=int(sua.sum()), costura=float(np.degrees(np.arccos(np.clip(cs.min(), -1, 1)))), tang=tx, sin_area=int(fina.sum()), relleno=int(deg.sum()), rep=int((cf > 1).sum()), multi=int((ce > 2).sum()), borde=int((ce == 1).sum()), sueltos=int((~usado).sum()), pesos=float(np.abs(sw - 255).max()), hueso=int(M_idx(m).max()), nb=nb, err=e, _sua=np.where(sua)[0], _mal=G[mal], P=P))
    return res
def M_idx(m): return np.where(m['w'] > 0, m['idx'], 0)
if __name__ == '__main__':
    for p in sys.argv[1:]:
        print(os.path.basename(p))
        for r in revisar(p):
            print('  malla %d: %d v %d ind | caras al reves izq %.2f %% der %.2f %% | normal hacia adentro %s | bruscas %d | costura %.0f gr | %s' % (r['malla'], r['nv'], r['ni'], r['mal'][1], r['mal'][-1], ' / '.join('%.1f %%' % v for v in r['adn'].values()), r['suave'], r['costura'], r['tang']))
            print('           sin area %d, relleno %d, repetidas %d, aristas de 3 caras %d, borde abierto %d, sueltos %d, pesos +-%.0f, hueso max %d de %d %s' % (r['sin_area'], r['relleno'], r['rep'], r['multi'], r['borde'], r['sueltos'], r['pesos'], r['hueso'], r['nb'], ' '.join(r['err'])))
