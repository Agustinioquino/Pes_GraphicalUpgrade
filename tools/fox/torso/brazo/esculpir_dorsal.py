#!/usr/bin/env python3
"""(14/12 azl302) Dorsal ancho (latissimus dorsi) y pliegue de atras de la axila en el torso del modelo unico (cuerpo_u, mallas 1 2 3).
Pedido de Agustin 14/12: "faltan dorsales reales y una union limpia" (captura de la axila desde abajo).

Medido: en cuerpo_u la espalda es MAS angosta que el pecho a la misma altura (x max atras 0.151 contra 0.159 adelante a y 1.27; 0.125
contra 0.144 a y 1.21): no hay dorsal; la axila baja lisa al costado sin pliegue de atras.
Anatomia de superficie (Goldfinger, Human Anatomy for Artists; kenhub latissimus dorsi): el dorsal nace en las apofisis T7-T12, la
fascia toracolumbar, la cresta iliaca y las costillas de abajo, sube por el costado de atras y entra en el humero por delante: con
el redondo mayor forma el PLIEGUE POSTERIOR DE LA AXILA. Su mayor grosor queda justo debajo de la axila en el costado de atras (la "V"
de la espalda) y su borde lateral baja en diagonal hacia la cresta iliaca, con un escalon suave contra el serrato / oblicuo.
Que hace (los dos lados iguales, espejo en x):
- Abultamiento del dorsal: hasta DORSAL mm por la normal, centrado en el costado de atras, entero de y 1.22 a 1.30, que se apaga hasta
  la cintura (y 1.08) y hacia la axila; cae mas rapido hacia adelante (borde lateral marcado) que hacia la columna.
- Pliegue posterior de la axila: capsula del humero (atras del anillo del brazo) al costado de la espalda, hasta PLIEGUE mm.
- Nada a menos de 2 cm del anillo del brazo ni del anillo del cuello: los bordes soldados no se mueven.
El desplazamiento se suaviza por la malla (sin facetas) y las normales suman el cambio de la normal geometrica. La forma del torso
de cuerpo_u no tiene datos por vertice (pes_var_torso no coincide con este torso): no hay que rehacer nada mas.
uso: esculpir_dorsal.py <cuerpo_u.fmdl> <salida.fmdl> [dorsal_mm=12] [pliegue_mm=7]"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'cuello'))
from soldar_cuello import *
from scipy.sparse import coo_matrix

def ss(e0, e1, x): t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def field(P, dors, plie):
    """mm por la normal para puntos de reposo P (lado x > 0; el llamador espeja)"""
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
    cz = 0.045                                            # eje del torso en z
    phi = np.degrees(np.arctan2(x, -(z - cz)))            # 0 = columna, 90 = costado, 180 = esternon
    # alto: entero 1.22..1.30, cintura 1.08, arriba se apaga hacia la axila (1.30 -> 1.335)
    gy = ss(1.08, 1.22, y) * (1 - ss(1.30, 1.335, y))
    # angulo: sube desde la columna (25 grados) al maximo (70-78) y cae al borde lateral (96 arriba .. 92 en la cintura)
    pk = 72 + 6 * ss(1.10, 1.30, y); border = 92 + 4 * ss(1.10, 1.30, y)
    gphi = ss(25, pk, phi) * (1 - ss(pk + 4, border, phi))
    A = dors * gy * gphi
    # pliegue posterior de la axila: capsula de a (cerca del humero, atras del anillo) a b (costado de la espalda)
    a = np.array([0.215, 1.352, -0.012]); b = np.array([0.150, 1.285, -0.040]); ab = b - a
    Q = np.c_[x, y, z]; t = np.clip(((Q - a) @ ab) / (ab @ ab), 0, 1); d = np.linalg.norm(Q - (a + t[:, None] * ab), axis=1)
    rad = 0.020 + 0.012 * t
    fold = plie * (1 - ss(0.3, 1.0, d / rad)) * ss(0.0, 0.25, t + 0.05) * (1 - 0.3 * t)
    return np.maximum(A, fold) + 0.35 * np.minimum(A, fold)

def main():
    src, dst = sys.argv[1:3]
    dors = float(sys.argv[3]) * 1e-3 if len(sys.argv) > 3 else 0.012
    plie = float(sys.argv[4]) * 1e-3 if len(sys.argv) > 4 else 0.007
    F = Fmdl(src); K = (1, 2, 3, 4)
    Ms = {k: read_mesh(F, k) for k in K}; As = {k: attrs_of(Ms[k]) for k in K}
    off = dict(zip(K, np.cumsum([0] + [Ms[k]['nvert'] for k in K])))
    P0 = np.vstack([As[k][0][1] for k in K]); FF = np.vstack([Ms[k]['faces'] + off[k] for k in K]); FF = FF[FF[:, 0] != FF[:, 1]]
    vm = np.concatenate([np.full(Ms[k]['nvert'], k) for k in K])
    Uw, inv = weld(P0); Fw = inv[FF]
    tor = np.zeros(len(Uw), bool); tor[inv[vm != 4]] = True; arm = np.zeros(len(Uw), bool); arm[inv[vm == 4]] = True
    fixed = arm.copy()                                   # el brazo (y el anillo compartido) no se mueve
    # bordes abiertos del torso (anillo del cuello, cortes de abajo) tampoco
    E = edge_count(Fw); bd = np.unique([v for e, n in E.items() if n == 1 for v in e]); fixed[bd] = True
    s = field(Uw, dors, plie) * tor
    # lejos (2 cm) de lo fijo: distancia por la malla aproximada con la distancia 3D a los vertices fijos
    dfix, _ = cKDTree(Uw[fixed]).query(Uw); s *= ss(0.004, 0.020, dfix)
    # suavizado por la malla (12 pasadas, lo fijo queda en 0)
    ee = np.unique(np.sort(np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]], 1), axis=0)
    W = coo_matrix((np.ones(len(ee) * 2), (np.r_[ee[:, 0], ee[:, 1]], np.r_[ee[:, 1], ee[:, 0]])), shape=(len(Uw),) * 2).tocsr()
    dg = np.maximum(np.asarray(W.sum(1)).ravel(), 1)
    for _ in range(12): s = 0.5 * s + 0.5 * (W @ s) / dg; s[fixed] = 0
    n = vnormals(Uw, Fw)
    Ns = np.zeros_like(Uw); Ns[inv] = np.vstack([As[k][2][1][:, :3] for k in K])
    sg = 1.0 if (n * Ns).sum() > 0 else -1.0; n = sg * n   # el sentido de los triangulos da la normal hacia adentro
    for _ in range(4): n = unit(n + (W @ n) / dg[:, None])   # normal suave para empujar
    U1 = Uw + n * s[:, None]
    g0 = vnormals(Uw, Fw); g1 = vnormals(U1, Fw)
    print('dorsal: max %.1f mm, vertices movidos %d' % (s.max() * 1e3, int((s > 1e-5).sum())))
    new = {}
    for k in (1, 2, 3):
        o = off[k]; V = Ms[k]['nvert']; iv = inv[o:o + V]; out = {u: As[k][u][1].copy() for u in As[k]}
        out[0] = U1[iv]; mv = s[iv] > 1e-6
        out[2][mv, :3] = unit(out[2][mv, :3] + sg * (g1 - g0)[iv][mv])
        tg = out[14][mv, :3]; nn = out[2][mv, :3]; out[14][mv, :3] = unit(tg - nn * (tg * nn).sum(1, keepdims=True))
        streams = [dict(st, raw=st['raw'].copy()) for st in Ms[k]['streams']]
        for u, (vf, _) in As[k].items():
            streams[vf['s']]['raw'][:, vf['voff']:vf['voff'] + {1: 12, 6: 8, 7: 4, 8: 4, 9: 4}[vf['fmt']]] = encode(vf, out[u])
        new[k] = (V, Ms[k]['faces'], streams)
    open(dst, 'wb').write(rebuild(F, new))
    # ancho de atras contra adelante (lado izquierdo, mallas 1 + 3)
    F2 = Fmdl(dst); P = np.vstack([attrs_of(read_mesh(F2, k))[0][1] for k in (1, 3)]); P = P[P[:, 0] > 0]
    for y in (1.30, 1.27, 1.24, 1.21, 1.18, 1.12):
        m = np.abs(P[:, 1] - y) < 0.006; Q = P[m]
        print('   y %.2f: x max atras %.3f, adelante %.3f' % (y, Q[Q[:, 2] < 0, 0].max(), Q[Q[:, 2] > 0.06, 0].max()))
    print('ok', dst)

if __name__ == '__main__':
    main()
