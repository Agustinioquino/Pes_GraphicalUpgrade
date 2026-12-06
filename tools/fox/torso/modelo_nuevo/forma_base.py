# PES21 FX (03/12) - MODELO NUEVO DEL TORSO, pasada 1: forma base (Agustin: 'modelo nuevo, no de Konami', 'uniones limpias y nuevas',
# 'baja la base de MakeHuman pero como referencia').
# La malla del juego se lleva a una forma nueva en tres zonas:
#   - pecho, hombros, trapecio y espalda alta: siguen la referencia anatomica (MakeHuman CC0 ajustada al marco del juego, ajustar_ref.py)
#   - abdomen y cintura: proporciones propias (vientre plano, cintura fina; torso_modelado.proporciones), como en las fotos de Agustin
#   - union con el brazo: el anillo del torso termina en el mismo lugar que el primer anillo del brazo del juego (arm.fmdl) pero era
#     5-13 mm mas ancho (escalon). Ahora el anillo del torso cae SOBRE el anillo del brazo y los ultimos 5 cm se afinan hacia el.
#     Cuello y cintura: anillos exactos.
# La referencia solo guia la forma (se proyecta cada vertice sobre ella, con el movimiento suavizado); no se copia su malla.
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'modelado'), os.path.join(HERE, '..'), os.path.join(HERE, '..', '..')]
import torso_modelado as TM
from torso_mesh import gauss_matrix
from fmdl import Fmdl, meshes
from scipy.spatial import cKDTree
EJE = np.array([0.737, -0.676, 0.0]); EJE /= np.linalg.norm(EJE)

class Superficie:
    """Nube densa con normales; proyecta un punto al plano tangente del punto mas cercano."""
    def __init__(s, P, F, N=None, niveles=2):
        if N is None: N = TM.normales(P, F)
        for _ in range(niveles): P, F, (N,) = TM.subdividir(P, F, (N,))
        s.P = P; s.N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12); s.t = cKDTree(P)
    def proyectar(s, X, fuera=0.0):
        d, i = s.t.query(X); q = s.P[i]; n = s.N[i]; return X - n * (((X - q) * n).sum(1) - fuera)[:, None], d

def anillo_brazo(arm_fmdl):
    """Puntos densos sobre el borde abierto del brazo del lado del hombro (el anillo con el que se une el torso)."""
    m = meshes(Fmdl(arm_fmdl))[0]; P = m["pos"].astype(float); F = m["faces"].reshape(-1, 3)
    _, idx, inv = np.unique(np.round(P / 2e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); Pw = P[idx]; Fw = inv[F]
    e = np.sort(np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True); u = u[c == 1]
    Pa = Pw.copy(); Pa[:, 0] = np.abs(Pa[:, 0]); s = Pa @ EJE; u = u[(s[u[:, 0]] < s.min() + 0.05)]
    t = np.linspace(0, 1, 9)[:, None, None]; return (Pw[u[:, 0]] * (1 - t) + Pw[u[:, 1]] * t).reshape(-1, 3)

def alisar(P, F, vueltas=14):
    """Taubin: redondea las facetas de la referencia subdividida sin achicarla."""
    from scipy.sparse import coo_matrix
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]])
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(P), len(P))).tocsr(); A.data[:] = 1; g = np.asarray(A.sum(1)).ravel()[:, None]
    for _ in range(vueltas):
        P = P + 0.5 * (A @ P / g - P); P = P - 0.53 * (A @ P / g - P)
    return P

def tope_camisetas(K, N0, camisetas, margen=0.004):
    """Cuanto puede salir cada vertice por su normal sin acercarse a menos de `margen` de la tela mas cercana (m)."""
    tope = np.full(len(K), 0.05)
    for f in camisetas:
        for m in meshes(Fmdl(f)):
            if m["pos"] is None: continue
            P = m["pos"].astype(float); F = m["faces"].reshape(-1, 3)
            for _ in range(2): P, F, _ = TM.subdividir(P, F)
            d, i = cKDTree(P).query(K); a = ((P[i] - K) * N0).sum(1); cerca = (d < 0.05) & (a > -0.01)
            tope = np.where(cerca, np.minimum(tope, np.maximum(a - margen, 0)), tope)
    return tope

def forma_base(fmdl, ref_npz, arm_fmdl, neck_fmdl=None, camisetas=(), vueltas=8):
    T = TM.cargar(fmdl); K = T["P"][T["idx"]]; Fw = T["inv"][T["F"]]; Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
    b = TM.bordes(K, Fw); cuello = b[(K[b, 1] > 1.45) & (np.abs(K[b, 0]) < 0.13)]; cint = b[K[b, 1] < 1.06]; manga = b[np.abs(K[b, 0]) > 0.2]
    dist = lambda idx: cKDTree(K[idx]).query(K)[0]
    w_fijo = TM.ss(0.004, 0.035, np.minimum(dist(cuello), dist(cint)))                 # 0 en cuello y cintura (no se mueven)
    d = np.load(ref_npz); Fh = d["Fh"]; Q = alisar(d["Q"].astype(float), Fh); Nq = TM.normales(Q, Fh)
    if (Nq * (Q - Q.mean(0))).sum(1).mean() < 0: Nq = -Nq
    ref = Superficie(Q, Fh, Nq, 0); ani = anillo_brazo(arm_fmdl); ta_ = cKDTree(ani)
    w_ref = TM.ss(1.19, 1.28, K[:, 1])                                                 # arriba manda la referencia, abajo las proporciones propias
    Pp = TM.proporciones(K); Pp = TM.relajar(Pp, Fw, TM.ss(1.035, 1.065, K[:, 1]) * (1 - TM.ss(1.13, 1.17, K[:, 1])))
    G = gauss_matrix(K, Fw, 0.010); P = K.copy(); N0 = TM.normales(K, Fw)
    # zona del cuello: la pieza del cuello (de la cara o neck.fmdl) baja por DENTRO del torso; ahi el torso no puede achicarse
    if neck_fmdl:
        mn = meshes(Fmdl(neck_fmdl))[0]["pos"].astype(float); cubre = 1 - TM.ss(0.008, 0.06, cKDTree(mn).query(K)[0])
        for _ in range(3): cubre = G @ cubre
    else: cubre = np.zeros(len(K))
    for it in range(vueltas):
        tr, _ = ref.proyectar(P); hr = ((tr - K) * N0).sum(1); tr = tr - N0 * (np.minimum(hr, 0) * cubre)[:, None]   # donde tapa al cuello no se achica (se funde suave)
        obj = tr * w_ref[:, None] + Pp * (1 - w_ref[:, None])
        P = P + (G @ (obj - P)) * w_fijo[:, None]
    if len(camisetas):                                                                  # entrar bajo las camisetas del juego
        tope = tope_camisetas(K, N0, camisetas); tope = np.minimum(G @ (G @ tope), tope + 0.002)      # tope suave (la tela tiene pliegues); margen real >= 2 mm
        for it in range(3):
            h = ((P - K) * N0).sum(1); P = P - N0 * (G @ np.maximum(h - tope, 0))[:, None] * w_fijo[:, None]
        h = ((P - K) * N0).sum(1); P = P - N0 * np.maximum(h - tope - 0.0015, 0)[:, None] * w_fijo[:, None]
    for s_ in (1, -1):                                                                  # tetillas: se mueven enteras con la piel de alrededor
        r = np.linalg.norm(K - TM.TETILLA * [s_, 1, 1], axis=1); aro = (r > 0.011) & (r < 0.018); w = 1 - TM.ss(0.007, 0.011, r)
        if aro.any(): P = P + w[:, None] * ((P - K)[aro].mean(0) - (P - K))
    # union con el brazo: el anillo de la manga va sobre el anillo del brazo; el corrimiento se reparte en los ultimos 5 cm
    dm, im = cKDTree(K[manga]).query(K); cae = 1 - TM.ss(0.0, 0.05, dm)
    for it in range(3):
        Dr = ani[ta_.query(P[manga])[1]] - P[manga]; D = Dr[im] * cae[:, None]; D = G @ D; D[manga] = Dr; P = P + D
    return dict(T=T, K=K, Fw=Fw, P=P, w_ref=w_ref, manga=manga, ref=ref, anillo=ta_)

if __name__ == "__main__":
    O = forma_base(*sys.argv[1:4], neck_fmdl=sys.argv[5] if len(sys.argv) > 5 else None, camisetas=sys.argv[6:]); K, P = O["K"], O["P"]; N = TM.normales(K, O["Fw"]); h = ((P - K) * N).sum(1) * 1000
    np.savez(sys.argv[4], P=P[O["T"]["inv"]], Pw=P, Kw=K, Fw=O["Fw"])
    print("movimiento: medio %.1f mm, max %.1f mm | por la normal: %.1f .. %.1f mm" % (np.linalg.norm(P - K, axis=1).mean() * 1000, np.linalg.norm(P - K, axis=1).max() * 1000, h.min(), h.max()))
    print("anillo de la manga: distancia al anillo del brazo %.2f mm (antes %.1f mm)" % (O["anillo"].query(P[O["manga"]])[0].max() * 1000, O["anillo"].query(K[O["manga"]])[0].mean() * 1000))
    y = K[:, 1]; fr = N[:, 2] > 0.5; es = N[:, 2] < -0.5; la = np.abs(N[:, 0]) > 0.7
    for y0, y1 in ((1.03, 1.09), (1.09, 1.15), (1.15, 1.21), (1.21, 1.27), (1.27, 1.33), (1.33, 1.39), (1.39, 1.45), (1.45, 1.52)):
        m = (y > y0) & (y < y1) & (np.abs(K[:, 0]) < 0.19); f = lambda q: ("%+5.1f" % h[m & q].mean()) if (m & q).any() else "  -  "
        print("  y %.2f-%.2f  frente %s  costado %s  espalda %s" % (y0, y1, f(fr), f(la), f(es)))
