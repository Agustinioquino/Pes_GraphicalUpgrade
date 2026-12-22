# (15/12 q6o44g) OCLUSION POR DIRECCION (paso 2 del orden que Agustin aprobo 12:20: "me gusta lo q me propusiste").
# Medido antes (8000 vertices, 48 direcciones, sin contar la propia hebra, la cabeza tapa lo que va hacia adentro):
#   - la direccion por donde cada punto ve el cielo ("normal doblada") esta a 16 grados (mediana) de la radial, pero la normal de la
#     cinta calcada esta a 38 grados (p90 76) de esa direccion: la luz de ambiente sobre el pelo sale con ruido de "tarjeta plana";
#   - cielo de arriba contra todo el hemisferio de afuera: 0.86 / 0.98 / 1.05 (p10 / 50 / 90): la parte de "arriba / abajo" es chica
#     (+-10 %) y ya la cubre casi toda la oclusion G.
# Por eso lo util es la NORMAL DOBLADA (como el SH por vertice de "Fast Real-Time Shading for Polygonal Hair", 2023, reducido a su
# direccion principal): la normal de cada cinta se inclina hacia donde el punto ve afuera, a medias (PES_BENT, 0.5), sin tocar el
# costado (sigue siendo N = nr +- 0.55 T, asi el lado que lee pes_hairpx.hlsli no cambia).
# Por par izquierda / derecha (comparten la normal base). 24 direcciones x 5 distancias (2-13 mm), esferas de 1.5 mm, sin la propia hebra.
import sys, os, numpy as np
from scipy.spatial import cKDTree

nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def doblar(R, k=0.5, centro=(0.0, 1.74, 0.05), seed=11):
    V = R['V']; N = R['N'].copy(); T = R['T'][:, :3]; sid = R['sid']
    C = (V[0::2] + V[1::2]) / 2; s2 = sid[0::2]; n = len(C)
    out = nz(C - np.array(centro))
    rng = np.random.default_rng(seed); D = nz(rng.normal(size=(24, 3)))
    KT = cKDTree(C)                                                      # nodos (centro de cada par): 1 punto por par
    ini = np.r_[0, np.flatnonzero(np.diff(s2)) + 1]; fin = np.r_[ini[1:], n]; cnt = fin - ini; K = cnt.max()
    own = np.full((len(ini), K, 3), 1e3); rows = np.repeat(np.arange(len(ini)), cnt); cols = np.arange(n) - np.repeat(ini, cnt)
    own[rows, cols] = C; strand = np.repeat(np.arange(len(ini)), cnt)
    tau = np.zeros((n, len(D)), np.float32)
    for j, d in enumerate(D):
        for t in (0.002, 0.004, 0.006, 0.009, 0.013):
            q = C + d * t
            a = KT.query_ball_point(q, 0.0015, return_length=True, workers=-1).astype(np.float32)
            for b in range(0, n, 60000):                                 # restar los nodos de la propia hebra
                e = min(b + 60000, n)
                a[b:e] -= (np.linalg.norm(own[strand[b:e]] - q[b:e, None], axis=2) < 0.0015).sum(1)
            tau[:, j] += np.maximum(a, 0)
    vis = np.exp(-tau / max(np.percentile(tau, 60) / 0.3, 1.0))
    cs = out @ D.T; vis[cs < -0.2] = 0.0                                 # la cabeza tapa lo que va hacia adentro
    bent = nz((vis[:, :, None] * D[None]).sum(1))
    bad = np.linalg.norm((vis[:, :, None] * D[None]).sum(1), axis=1) < 1e-3; bent[bad] = out[bad]
    srn = T[0::2]
    nr = nz(N[0::2] + N[1::2]); b2 = bent - srn * np.sum(bent * srn, 1, keepdims=True)   # sin componente de costado
    flip = np.sum(nr * b2, 1) < 0; b2[flip] = -b2[flip]                  # misma cara de la cinta (no darla vuelta)
    nr2 = nr + k * (nz(b2) - nr); nr2 = nz(nr2 - srn * np.sum(nr2 * srn, 1, keepdims=True))   # perpendicular al costado: el lado
    # (signo de N . T) queda exacto en todos los vertices
    N[0::2] = nz(nr2 - 0.55 * srn); N[1::2] = nz(nr2 + 0.55 * srn)
    ang = np.degrees(np.arccos(np.clip(np.sum(nr * nr2, 1), -1, 1)))
    o = dict(R); o['N'] = N
    return o, ang


if __name__ == '__main__':
    R = dict(np.load(sys.argv[1])); k = float(os.environ.get('PES_BENT', '0.5'))
    o, ang = doblar(R, k)
    print('normal doblada (k = %.2f): giro de la normal p10 / 50 / 90 = %.0f / %.0f / %.0f grados' % (k, *np.percentile(ang, [10, 50, 90])))
    np.savez(sys.argv[2], **o)
