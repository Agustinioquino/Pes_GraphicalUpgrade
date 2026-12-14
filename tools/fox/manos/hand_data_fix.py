"""(07/12) Datos de la mano (t126, pes_hand_X.dds) coherentes con la mano nueva.
Medido en la simulacion del VS (scripts/sim_vs_mano.py): las filas de CAMBIO DE NORMAL venian de la mano de TorsoBody (llevadas por
punto mas cercano) y no corresponden a esta superficie: fila 2 (nudillos) hasta 0.41 y fila 4 (contacto) hasta 1.23, con saltos entre
vecinos del mismo tamano -> manchas oscuras al cerrar. La fila 5 (venas al cerrar) eran 93 vertices sueltos (pozos de 0.3 mm).
Arreglo: filas 1 y 3 (desplazamientos) suavizadas 3 pasadas en la malla soldada; filas 2 y 4 = cambio REAL de la normal de la malla
desplazada por la fila 1 / 3 (n(P + d) - n(P)); fila 5 = 0 (las venas de la mano ya estan en el normal del escaneo).
Filas 0 y 6..10 sin tocar.  uso: hand_data_fix.py <hand_X.fmdl> <pes_hand_X.dds> <salida.dds>"""
import sys; sys.path.insert(0, '/home/user/repo/tools/fox')
import numpy as np
from fmdl import Fmdl, meshes
fm, src, out = sys.argv[1:4]
m = meshes(Fmdl(fm))[0]; nv = m['nvert']; P = m['pos'].astype(float); Fc = m['faces']
raw = bytearray(open(src, 'rb').read()); hdr = 148 if raw[84:88] == b'DX10' else 128
w_ = int.from_bytes(raw[16:20], 'little'); h_ = int.from_bytes(raw[12:16], 'little')
D = np.frombuffer(bytes(raw), np.float32, count=w_ * h_ * 4, offset=hdr).reshape(h_, w_, 4).astype(np.float64).copy()
_, wid = np.unique(np.round(P, 5), axis=0, return_inverse=True); wid = wid.ravel(); nW = wid.max() + 1
E = np.unique(np.sort(wid[np.concatenate([Fc[:, [0, 1]], Fc[:, [1, 2]], Fc[:, [2, 0]]])], 1), axis=0); E = E[E[:, 0] != E[:, 1]]
deg = np.bincount(E.ravel(), minlength=nW).astype(float)
cnt = np.bincount(wid, minlength=nW).astype(float)
def wavg(A): return np.stack([np.bincount(wid, A[:, i], minlength=nW) for i in range(A.shape[1])], 1) / cnt[:, None]
def smooth(Aw, it=3, lam=0.5):
    for _ in range(it):
        acc = np.zeros_like(Aw); np.add.at(acc, E[:, 0], Aw[E[:, 1]]); np.add.at(acc, E[:, 1], Aw[E[:, 0]])
        Aw = Aw + lam * (acc / np.maximum(deg, 1)[:, None] - Aw)
    return Aw
N0 = m['nrm'][:, :3].astype(float)
def vnorm(X):
    Xw = wavg(X); f = wid[Fc]; fnr = np.cross(Xw[f[:, 1]] - Xw[f[:, 0]], Xw[f[:, 2]] - Xw[f[:, 0]]); nw = np.zeros((nW, 3))
    for k in range(3): np.add.at(nw, f[:, k], fnr)
    n = nw[wid]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return n * np.sign((n * N0).sum())   # misma orientacion que la normal del archivo (la de Konami sale por orden de caras al reves)
n0 = vnorm(P)
for rd, rn in ((1, 2), (3, 4)):
    d = smooth(wavg(D[rd, :nv, :3]))[wid]
    n1 = vnorm(P + d); dn = n1 - n0
    print('fila %d: max %.2f mm -> %.2f mm | fila %d: antes max %.3f, ahora max %.3f' % (rd, np.abs(D[rd, :nv, :3]).max() * 1e3, np.linalg.norm(d, axis=1).max() * 1e3, rn, np.linalg.norm(D[rn, :nv, :3], axis=1).max(), np.linalg.norm(dn, axis=1).max()))
    D[rd, :nv, :3] = d; D[rn, :nv, :3] = dn
D[5, :nv, :] = 0
raw[hdr:hdr + w_ * h_ * 16] = D.astype(np.float32).tobytes()
open(out, 'wb').write(bytes(raw))
