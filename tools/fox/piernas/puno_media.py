# (30/12 vcc50i, Agustin: "las piernas tienen muchos errores") PUNO DE LAS MEDIAS NUEVAS: se veia el pasto entre la media y la pierna
# (captura 205938 del 26/12). El doblez de adentro del puno termina en un borde abierto que quedaba a 2..5 mm de la piel (hasta 10 mm
# en los jugadores de pierna fina, variante A): por ese aro abierto se ve lo que hay detras.
# Aca NO se toca lo que se ve por fuera (la forma que eligio Agustin): solo la cara de ADENTRO del puno, desde la cresta hasta el borde
# abierto, se acerca a la piel hasta quedar metida HUNDE m. Mismos vertices, indices, UV y pesos.
# Uso: python3 puno_media.py <media.fmdl> <thigh del mismo largo.fmdl> <salida.fmdl>
import sys, os, zlib, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); sys.path.insert(0, os.path.dirname(AQUI))
import trimesh
from exportar import SP, fill_streams
from fmdl import Fmdl, meshes
from geom import vnormals, weld_index
HUNDE = 0.0070          # la piel de las piernas finas (variante A) entra hasta 6.7 mm ahi
def main(src, pierna, dst):
    F0 = Fmdl(src); M0 = SP.read_mesh(F0, 0); m = meshes(F0)[0]; P = m['pos'].astype(np.float64); Fc = np.asarray(m['faces']).astype(np.int64)
    attrs = {vf['usage']: SP.decode(vf, SP.get_attr(M0, vf)) for vf in M0['vfs']}
    L = meshes(Fmdl(pierna))[0]; T = trimesh.Trimesh(L['pos'].astype(np.float64), np.asarray(L['faces']).astype(np.int64), process=False)
    LN = np.asarray(L['nrm'], float)[:, :3]; Lf = np.asarray(L['faces']).astype(np.int64)      # normal de la piel hacia AFUERA: la de los vertices (el orden de los triangulos de Fox da la contraria)
    def piel(X):
        cp, d, tri = trimesh.proximity.closest_point(T, X); n = LN[Lf[tri]].mean(1); n /= np.linalg.norm(n, axis=1, keepdims=True); return n, ((X - cp) * n).sum(1)
    # puntos unidos, vecinos y borde abierto de arriba
    U, inv = np.unique(np.round(P, 5), axis=0, return_inverse=True); inv = inv.ravel(); t = inv[Fc]
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); q, c = np.unique(e, axis=0, return_counts=True)
    borde = np.unique(q[c == 1]); borde = borde[U[borde, 1] > 0.2]
    # anillos desde el borde (la malla del puno es una grilla: cada paso es un anillo)
    nv = [[] for _ in U]
    for a, b in q: nv[a].append(b); nv[b].append(a)
    an = np.full(len(U), -1); an[borde] = 0; fr = list(borde); k = 0; padre = {b: b for b in borde}
    while fr and k < 40:
        k += 1; nx = []
        for a in fr:
            for b in nv[a]:
                if an[b] < 0: an[b] = k; padre[b] = padre[a]; nx.append(b)
        fr = nx
    # cresta: por cada columna (borde de origen) el anillo mas alto
    col = {}
    for i in np.where(an >= 0)[0]: col.setdefault(padre[i], []).append(i)
    ny = {k_: np.mean([U[i, 1] for i in np.where(an == k_)[0]]) for k_ in range(k + 1) if (an == k_).any()}
    cresta = max(ny, key=lambda z: ny[z]); print('  anillos hasta la cresta:', cresta, ' alturas', ' '.join('%.4f' % ny[z] for z in range(min(cresta + 3, len(ny)))))
    ad = np.where((an >= 0) & (an < cresta))[0]
    n, sg = piel(U[ad])
    # el borde va a -HUNDE; hacia la cresta el corrimiento se apaga (suave: pendiente 0 en la cresta)
    s = 1 - an[ad] / cresta; w = s * s * (3 - 2 * s); w = np.where(an[ad] == 0, 1.0, w)
    corr = (sg + HUNDE) * w; Un = U.copy(); Un[ad] = U[ad] - n * corr[:, None]
    # direccion pareja entre vecinos del anillo (la normal del triangulo mas cercano puede saltar)
    D = np.zeros_like(U); D[ad] = Un[ad] - U[ad]
    for _ in range(2):
        D2 = D.copy()
        for i in ad:
            v = [j for j in nv[i] if an[j] == an[i]]
            if v: D2[i] = 0.5 * D[i] + 0.5 * D[v].mean(0)
        D = D2
    Un = U + D; Pn = P + D[inv]
    weld = weld_index(Pn); N = vnormals(Pn, Fc, weld); N0 = np.asarray(attrs[2], float)[:, :3]
    if (N * N0).sum(1).mean() < 0: N = -N
    mal = np.linalg.norm(N, axis=1) < 0.5; N[mal] = N0[mal]
    toca = np.zeros(len(P), bool); mv = np.linalg.norm(Pn - P, axis=1) > 1e-7; toca[Fc[mv[Fc].any(1)].ravel()] = True
    Nf = N0.copy(); Nf[toca] = N[toca]; T0 = np.asarray(attrs[14], float); Tn = T0[:, :3] - Nf * (T0[:, :3] * Nf).sum(1, keepdims=True); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True) + 1e-12
    Tn[~toca] = T0[~toca, :3]
    attrs[0] = Pn; attrs[2] = np.concatenate([Nf, np.asarray(attrs[2], float)[:, 3:]], 1); attrs[14] = np.concatenate([Tn, T0[:, 3:]], 1)
    out = SP.rebuild(F0, {0: (len(Pn), Fc, fill_streams(M0, len(Pn), attrs))}); open(dst, 'wb').write(out)
    a = meshes(Fmdl(dst))[0]; assert np.array_equal(np.asarray(a['faces']), np.asarray(m['faces'])) and np.abs(a['uv'] - m['uv']).max() < 1e-6
    fuera = np.ones(len(P), bool); fuera[np.isin(inv, ad)] = False; assert np.abs(a['pos'] - P)[fuera].max() < 2e-5, 'se movio algo de afuera'
    sb = piel(Un[borde])[1] * 1000; sa = sg[an[ad] == 0] * 1000
    print('%s %08X -> %08X  %d v movidos (max %.1f mm)  borde a la piel mm: antes %.1f..%.1f  ahora %.1f..%.1f' % (os.path.basename(src), zlib.crc32(open(src, 'rb').read()), zlib.crc32(out), mv.sum(), np.linalg.norm(D, axis=1).max() * 1000, sa.min(), sa.max(), sb.min(), sb.max()))
if __name__ == '__main__': main(*sys.argv[1:4])
