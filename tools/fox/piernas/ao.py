# oclusion ambiental y curvatura media de la pierna nueva (malla B, las dos piernas juntas), horneadas a la UV de la piel.
# Sirven para que el color tenga el sombreado de los musculos y pliegues "pintado", como hace Konami (se ve bien sin shader).
import sys, numpy as np, trimesh
from scipy.sparse import coo_matrix
from geom import vnormals, weld_index
from exportar import leg_parts, Y0_LEG
from bake import uv_raster
def ao_mesh(V, F, Nn, nray=160, dmax=0.20, seed=1):
    mesh = trimesh.Trimesh(V, F, process=False)
    rng = np.random.default_rng(seed); ao = np.zeros(len(V))
    for k in range(nray):
        u1, u2 = rng.random(len(V)), rng.random(len(V))     # direccion con peso coseno alrededor de la normal
        r = np.sqrt(u1); ph = 2 * np.pi * u2
        a = np.where(np.abs(Nn[:, :1]) < 0.9, [[1, 0, 0]], [[0, 1, 0]])
        t = np.cross(Nn, a); t /= np.linalg.norm(t, axis=1, keepdims=True); b = np.cross(Nn, t)
        d = t * (r * np.cos(ph))[:, None] + b * (r * np.sin(ph))[:, None] + Nn * np.sqrt(1 - u1)[:, None]
        o = V + Nn * 0.0015
        loc, ir, _ = mesh.ray.intersects_location(o, d, multiple_hits=False)
        hit = np.zeros(len(V), bool)
        if len(ir):
            dist = np.linalg.norm(loc - o[ir], axis=1); hit[ir[dist < dmax]] = True
        ao += ~hit
    return ao / nray
def mean_curv(V, F, Nn, weld, it=25):
    """curvatura media aproximada: laplaciano uniforme suavizado, positivo = convexo (vientre del musculo)"""
    W = weld; n = W.max() + 1; Vl = np.zeros((n, 3)); Vl[W] = V; Nl = np.zeros((n, 3)); Nl[W] = Nn
    i = np.concatenate([F[:, 0], F[:, 1], F[:, 2], F[:, 1], F[:, 2], F[:, 0]]); j = np.concatenate([F[:, 1], F[:, 2], F[:, 0], F[:, 0], F[:, 1], F[:, 2]])
    i, j = W[i], W[j]
    A = coo_matrix((np.ones(len(i)), (i, j)), shape=(n, n)).tocsr(); A.data[:] = 1; deg = np.asarray(A.sum(1)).ravel()
    lap = Vl - (A @ Vl) / np.maximum(deg, 1)[:, None]
    h = (lap * Nl).sum(1)
    sm = lambda x, k: [x := 0.5 * x + 0.5 * (A @ x) / np.maximum(deg, 1) for _ in range(k)][-1]
    h1 = sm(h, it); h2 = sm(h1, 150)
    return (h1 - h2)[W]
if __name__ == '__main__':
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 4096
    parts, sc = leg_parts('B')
    Vs, Fs, o = [], [], 0
    for P, uv, D in parts:
        Vs.append(P.reshape(-1, 3)); Fs.append(D['F'] + o); o += P.shape[0] * P.shape[1]
    V = np.concatenate(Vs); F = np.concatenate(Fs); weld = weld_index(V, 1e-7)
    Nn = vnormals(V, F, weld)
    rad = np.concatenate([(P - P[:, :-1].mean(1, keepdims=True)).reshape(-1, 3) for P, uv, D in parts]); rad[:, 1] = 0
    print('normales hacia afuera', ((Nn * rad).sum(1) > 0).mean())
    for m in (V[:, 0] > 0, V[:, 0] < 0):
        if ((Nn[m] * rad[m]).sum(1) < 0).mean() > 0.5: Nn[m] = -Nn[m]
    print('normales hacia afuera (arreglado)', ((Nn * rad).sum(1) > 0).mean())
    ao = np.zeros(len(V))
    for m in (V[:, 0] > 0, V[:, 0] < 0):          # cada pierna sola: la sombra de la otra pierna depende de la pose, la pone el juego
        ii = np.where(m)[0]; ff = F[m[F].all(1)]; mp = np.full(len(V), -1); mp[ii] = np.arange(len(ii)); ao[ii] = ao_mesh(V[ii], mp[ff], Nn[ii])
    S_ = np.zeros(weld.max() + 1); C_ = np.zeros(weld.max() + 1); np.add.at(S_, weld, ao); np.add.at(C_, weld, 1); ao = (S_ / C_)[weld]
    hc = mean_curv(V, F, Nn, weld)
    print('ao p5/p50/p95', np.percentile(ao, [5, 50, 95]).round(3), 'curv p5/p95', np.percentile(hc, [5, 95]))
    # angulo alrededor de la pierna: 0 = frente, +90 = afuera (lateral), -90 = adentro, 180 = atras (igual en las dos piernas)
    TH = np.zeros(len(V))
    for (P, uv, D), sgn, o_ in zip(parts, (1, -1), (0, parts[0][0].shape[0] * parts[0][0].shape[1])):
        c = P[:, :-1].mean(1, keepdims=True); r = (P - c).reshape(-1, 3)
        TH[o_:o_ + len(r)] = np.arctan2(sgn * r[:, 0], r[:, 2])
    CS = np.zeros((N, N), np.float32); SN = np.zeros((N, N), np.float32)
    AO = np.zeros((N, N), np.float32); HC = np.zeros((N, N), np.float32); Y = np.zeros((N, N), np.float32); o = 0
    for P, uv, D in parts:
        nr, W = P.shape[:2]; k0 = np.argmax(D['y'] >= Y0_LEG)
        UV = uv[k0:].reshape(-1, 2); Ff = D['F'] - k0 * W; Ff = Ff[(Ff >= 0).all(1)]
        idx = o + k0 * W + np.arange(len(UV))
        tid, bar = uv_raster(UV, Ff, N); sel = tid >= 0; T3 = Ff[tid[sel]]; b = bar[sel]
        AO[sel] = (ao[idx][T3] * b).sum(1); HC[sel] = (hc[idx][T3] * b).sum(1); Y[sel] = (V[idx][T3][:, :, 1] * b).sum(1)
        CS[sel] = (np.cos(TH[idx])[T3] * b).sum(1); SN[sel] = (np.sin(TH[idx])[T3] * b).sum(1)
        o += nr * W
    np.savez_compressed('ao_%d.npz' % N, ao=AO.astype(np.float16), hc=HC.astype(np.float32), y=Y.astype(np.float32), th=np.arctan2(SN, CS).astype(np.float32))
    from PIL import Image
    Image.fromarray((np.clip(AO, 0, 1) * 255).astype(np.uint8)).resize((1024, 1024)).save('ao_vista.png')
    s = np.percentile(np.abs(hc), 95)
    Image.fromarray((np.clip(HC / s * 0.5 + 0.5, 0, 1) * 255).astype(np.uint8)).resize((1024, 1024)).save('curv_vista.png')
