# (31/12 vcc50i, Agustin: "a las venas en tension le falta algo ademas de venas") LA LUZ SIGUE AL MUSCULO.
# El empuje de los musculos (pes_limbs.hlsli PesLegBulge / PesLeg16Push) mueve cada vertice por su normal, pero la normal quedaba la de
# la pierna relajada: el bulto cambiaba la silueta y no la luz. MEDIDO en thigh_short con los 16 a tope: la normal deberia girar
# 2.3 grados de mediana, 6.6 en el 10 % mas marcado y hasta ~11 en los bordes de los vientres; giraba 0.
# Para inclinar la normal hace falta la PENDIENTE del empuje sobre la piel, y el VS solo ve un vertice. Este programa le deja a cada
# vertice DOS VECINOS (a ~8 mm, uno hacia cada eje de una base fija sobre la piel): el VS calcula el empuje en los tres y saca la
# pendiente por diferencia (PesLegTilt). Sirve para todo lo que empuja: los 16 musculos, la capa profunda, la rodilla, el contacto.
#
# Formato: el mismo pes_limb_thigh2_<largo>[_classic].dds de 7 filas (NO se puede pasar de 7: pes_hands.hlsli), 16 columnas mas ancho.
#   fila 0, columna 11            marca: x = 16 (corrimiento), y = 1 (version)
#   fila 0, columna 16 + vertice  x = vecino A, y = vecino B, z = distancia a A sobre e1 (m, con signo), w = distancia a B sobre e2
#                                 (0 = sin vecino en esa direccion: borde de la malla)
#   base sobre la piel (igual en el shader, PLT_A): e1 = normalizar(normal x A), e2 = normal x e1, A = normalizar(0.3, 1, 0.2)
#   (ninguna normal de la pierna queda a menos de 22 grados de A)
# Uso: python3 datos_luz_musculo.py <carpeta con thigh_*.fmdl> <carpeta con los dds de 7 filas> <salida>
#   Se puede correr sobre un dds ya ensanchado: lo rehace.
import sys, os, struct, numpy as np
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI)); sys.path.insert(0, AQUI)
from fmdl import Fmdl, meshes
from geom import vnormals, weld_index
from scipy.spatial import cKDTree
A = np.array([0.3, 1.0, 0.2]); A /= np.linalg.norm(A)
EXTRA, D0, DMIN, DMAX = 16, 0.008, 0.004, 0.014
def rd(p):
    b = open(p, 'rb').read(); h, w = struct.unpack_from('<II', b, 12)
    return b[:148], np.frombuffer(b, np.float32, count=h * w * 4, offset=148).reshape(h, w, 4).copy()
def wr(p, hdr, D):
    h = bytearray(hdr); struct.pack_into('<I', h, 12, D.shape[0]); struct.pack_into('<I', h, 16, D.shape[1]); struct.pack_into('<I', h, 20, D.shape[1] * 16)
    open(p, 'wb').write(bytes(h) + np.ascontiguousarray(D, np.float32).tobytes())
def base(N):
    n = N / np.linalg.norm(N, axis=1, keepdims=True); e1 = np.cross(n, A); e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
    return n, e1, np.cross(n, e1)
def vecinos(P, N):
    n, e1, e2 = base(N); nv = len(P); K = min(160, nv)
    dd, ii = cKDTree(P).query(P, k=K)
    d = P[ii] - P[:, None, :]; dn = (d * n[:, None, :]).sum(2); t = d - dn[:, :, None] * n[:, None, :]; ln = np.linalg.norm(t, axis=2) + 1e-12
    ok = (np.sign(P[ii][:, :, 0]) == np.sign(P[:, None, 0])) & ((N[ii] * n[:, None, :]).sum(2) > 0.5) & (np.abs(dn) < 0.5 * ln)
    out_i = np.tile(np.arange(nv)[:, None], (1, 2)); out_l = np.zeros((nv, 2)); cal = np.zeros((nv, 2))
    for j, e in enumerate((e1, e2)):
        u = (t * e[:, None, :]).sum(2); al = np.abs(u) / ln
        for (a, b) in ((DMIN, DMAX), (0.002, 0.025)):      # primero a la distancia buena; si no hay (malla rala o borde), mas amplio
            # siempre hacia el lado POSITIVO del eje si hay (el negativo solo en un borde): con vecinos a un lado u otro segun el vertice
            # el error de la diferencia cambiaba de signo de un vertice al siguiente y la luz salia con granitos
            sc = np.where(ok & (ln >= a) & (ln <= b) & (al > 0.94), al - 0.02 * np.abs(ln - D0) / 0.001 - np.where(u < 0, 2.0, 0.0), -9.0)
            k = sc.argmax(1); hay = (sc[np.arange(nv), k] > -8.0) & (out_l[:, j] == 0.0)
            out_i[hay, j] = ii[np.arange(nv), k][hay]; out_l[hay, j] = u[np.arange(nv), k][hay]; cal[hay, j] = al[np.arange(nv), k][hay]
    return out_i, out_l, cal
def probar(P, N, F, E, VI, VL):
    """compara el giro pedido por diferencia de vecinos con el giro de verdad de la malla empujada (solo los 16 musculos, sin el resto)"""
    n, e1, e2 = base(N); w = weld_index(P, 1e-5); n0 = vnormals(P, F, w); sg = np.sign((n0 * n).sum()); n0 = n0 * sg   # en Fox el orden de las caras da la normal hacia adentro
    rng = np.random.default_rng(3); out = []
    for nm, ten in (('cuadriceps', np.eye(16)[[0, 1, 2]].sum(0)), ('pantorrilla', np.eye(16)[[6, 7, 8]].sum(0)), ('los 16', np.ones(16)), ('al azar', rng.random(16))):
        b = E @ ten; n1 = vnormals(P + n * b[:, None], F, w) * sg
        g = np.zeros((len(P), 3))
        for j, e in enumerate((e1, e2)):
            hay = VL[:, j] != 0.0; ga = np.where(hay, (b[VI[:, j]] - b) / np.where(hay, VL[:, j], 1.0), 0.0); g += ga[:, None] * e
        np_ = n - g; np_ /= np.linalg.norm(np_, axis=1, keepdims=True)
        real = n + (n1 - n0); real /= np.linalg.norm(real, axis=1, keepdims=True)
        k = (np.abs(b) > 0.0003) & (np.linalg.norm(n1 - n0, axis=1) < 0.5)
        if k.sum() < 20: continue
        a0 = np.degrees(np.arccos(np.clip((n * real).sum(1), -1, 1)))[k]; a1 = np.degrees(np.arccos(np.clip((np_ * real).sum(1), -1, 1)))[k]
        out.append('%s: sin arreglo le erraba %.1f / %.1f grados (mediana / 10 %% peor), con el arreglo %.1f / %.1f' % (nm, np.median(a0), np.percentile(a0, 90), np.median(a1), np.percentile(a1, 90)))
    return out
def main(dm, dt, do):
    os.makedirs(do, exist_ok=True); rep = []
    for largo in ('short', 'middle', 'long'):
        for cl in ('', '_classic'):
            suf = largo + cl; hdr, L = rd(os.path.join(dt, 'pes_limb_thigh2_%s.dds' % suf)); assert L.shape[0] == 7, (suf, L.shape)
            M = meshes(Fmdl(os.path.join(dm, 'thigh_%s.fmdl' % suf)))[0]; P = M['pos'].astype(np.float64); N = M['nrm'][:, :3].astype(np.float64); nv = len(P)
            F = np.asarray(M['faces']).reshape(-1, 3)
            if L.shape[1] == nv + EXTRA: L = L[:, :nv].copy(); L[0, 11:] = 0.0
            assert L.shape[1] == nv and int(round(L[0, 0, 2])) == nv and int(round(L[0, 0, 0])) in (4, 5), (suf, L.shape, nv, L[0, 0])
            assert np.abs(L[0, 11:]).sum() == 0.0, 'la fila 0 ya trae algo despues de la columna 10'
            assert np.abs(base(N)[0] @ A).max() < 0.95, 'una normal queda casi paralela al eje A'
            VI, VL, cal = vecinos(P, N)
            O = np.zeros((7, nv + EXTRA, 4), np.float32); O[:, :nv] = L
            O[0, 11] = (EXTRA, 1.0, 0.0, 0.0); O[0, EXTRA:, 0] = VI[:, 0]; O[0, EXTRA:, 1] = VI[:, 1]; O[0, EXTRA:, 2] = VL[:, 0]; O[0, EXTRA:, 3] = VL[:, 1]
            wr(os.path.join(do, 'pes_limb_thigh2_%s.dds' % suf), hdr, O)
            E = L[2:6].transpose(1, 0, 2).reshape(nv, 16).astype(np.float64); hay = VL != 0.0
            rep.append('%-14s %5d v -> ancho %5d | sin vecino: %d en e1, %d en e2 | distancia mediana %.1f mm | alineacion mediana %.3f, minima %.3f' % (
                suf, nv, nv + EXTRA, int((~hay[:, 0]).sum()), int((~hay[:, 1]).sum()), 1000 * np.median(np.abs(VL[hay])), np.median(cal[hay]), cal[hay].min()))
            rep += ['    ' + x for x in probar(P, N, F, E, VI, VL)]
    print('\n'.join(rep)); return rep
if __name__ == '__main__':
    main(*sys.argv[1:4])
