# (15/12) detalle fino REAL de la piel de Konami en la pierna nueva (Agustin: "en el original se percibe cierto efecto de lineas en la
# piel o poros, se podria crear algo similar?"). Ejemplo = thigh_nrm / thigh_srm / thigh_3_bsm de TorsoBody (4096), banda fina (< ~1.2 mm):
# pendientes del relieve (las lineas cruzadas de la piel), brillo / rugosidad (poros) y color relativo. Nada inventado: sale de esos texeles.
# Sintesis por mezcla que conserva el histograma (Heitz y Neyret 2018) sobre una grilla de triangulos en la UV nueva; cada vertice toma
# un pedazo del ejemplo con su corrimiento y un giro chico. Escala: en la UV de Konami 1 texel = 0.28 mm alrededor de la pierna (u) y
# 0.14 mm a lo largo (v, hacia abajo); en la nueva 0.214 mm en las dos direcciones (u alrededor, v hacia arriba).
# Salida micro_4096.npz: gu, gv (pendiente por texel de la UV nueva, misma convencion que texturas.py: gx = dh/dcol, gy = dh/drow),
# R, G (delta del srm, 0..1) y C (delta del log del color).
import sys, numpy as np
from scipy.ndimage import gaussian_filter as gf, map_coordinates
from scipy.special import erfinv
N = 4096
from exportar import leg_parts
MM_NEW = 1000.0 / (N * leg_parts('B')[1])     # mm por texel de la UV nueva (19/12: escala real de uvs.py)
MM_EXC, MM_EXR = 0.28, 0.14                   # mm por texel del ejemplo (columna = alrededor, fila = a lo largo, hacia abajo)
BAND = 5.0; CBAND = 4.0; MEANS = 16.0; CELL = 96
RECTS = [(532, 1679, 1065, 1761), (2662, 3563, 1310, 1802), (737, 1884, 696, 1351)]   # frente del muslo, canilla, muslo afuera (filas, columnas)
class Gauss:
    def __init__(s, x):
        s.q = np.sort(x.ravel())[::max(1, x.size // 4096)]; s.z = np.sqrt(2) * erfinv(np.linspace(-0.999, 0.999, len(s.q)))
    def fwd(s, x): return np.interp(x, s.q, s.z)
    def inv(s, z): return np.interp(z, s.z, s.q)
def ejemplos():
    kn = np.load('/tmp/k_nrm.npy').astype(np.float64); ks = np.load('/tmp/k_srm.npy').astype(np.float64); kc = np.load('/tmp/k_bsm.npy').astype(np.float64)
    out = []
    for y0, y1, x0, x1 in RECTS:
        n = kn[y0:y1, x0:x1] * 2 - 1; nz = np.sqrt(np.clip(1 - (n ** 2).sum(-1), 0.05, 1))
        su = -n[..., 0] / nz; sv = n[..., 1] / nz                  # dh/dcol, dh/drow del ejemplo
        su -= gf(su, BAND); sv -= gf(sv, BAND)
        R = ks[y0:y1, x0:x1, 0]; G = ks[y0:y1, x0:x1, 1]; R = R - gf(R, BAND); G = G - gf(G, BAND)
        L = np.log(kc[y0:y1, x0:x1] + 1 / 255); L -= gf(L, (CBAND, CBAND, 0))
        out.append(np.dstack([su, sv, R, G, L]).astype(np.float32))
    return out
def main(mask_path='bake_4096.npz', outp='micro_4096.npz', seed=1215):
    mask = np.load(mask_path)['mask']
    rows = np.where(mask.any(1))[0]; R0, R1 = rows.min(), rows.max() + 1
    EX = ejemplos(); allc = np.concatenate([e.reshape(-1, e.shape[-1]) for e in EX]); nc_ = allc.shape[1]
    GS = [Gauss(allc[:, c]) for c in range(nc_)]
    EXg = [np.dstack([GS[c].fwd(e[..., c]) if c >= 2 else e[..., c] for c in range(nc_)]).astype(np.float32) for e in EX]
    EXm = [np.dstack([gf(e[..., c], MEANS) for c in range(nc_)]).astype(np.float32) for e in EXg]
    EXg = [e - m for e, m in zip(EXg, EXm)]
    hy = CELL * np.sqrt(3) / 2; NJ = int(N / hy) + 3; I0 = NJ // 2 + 2; NI = int(N / CELL) + I0 + 3
    rng = np.random.default_rng(seed)
    ang = np.radians(rng.uniform(-10, 10, (NJ, NI))); exi = rng.integers(0, len(EX), (NJ, NI))
    sc = MM_NEW / np.array([MM_EXC, MM_EXR]); reach = CELL * 1.3 * max(sc) + 4
    oy = np.zeros((NJ, NI)); ox = np.zeros((NJ, NI))
    for e in range(len(EX)):
        h, w = EX[e].shape[:2]; s = exi == e
        oy[s] = rng.uniform(reach, h - 1 - reach, s.sum()); ox[s] = rng.uniform(reach, w - 1 - reach, s.sum())
    OUT = np.zeros((N, N, nc_), np.float32)
    for r0 in range(R0, R1, 64):
        r1 = min(R1, r0 + 64); yy, xx = np.mgrid[r0:r1, 0:N].astype(np.float64)
        bb = yy / hy; aa = (xx - bb * CELL / 2) / CELL
        j = np.floor(bb).astype(int); i = np.floor(aa).astype(int); fb = bb - j; fa = aa - i; lo = fa + fb < 1
        V3 = [(np.where(lo, i, i + 1), np.where(lo, j, j + 1)), (np.where(lo, i + 1, i), j + np.where(lo, 0, 1)), (np.where(lo, i, i + 1), j + np.where(lo, 1, 0))]
        w3 = [np.where(lo, 1 - fa - fb, fa + fb - 1), np.where(lo, fa, 1 - fa), np.where(lo, fb, 1 - fb)]
        acc = np.zeros((r1 - r0, N, nc_)); accm = np.zeros_like(acc); ws2 = np.zeros((r1 - r0, N)); ws = np.zeros((r1 - r0, N))
        for (vi_, vj_), w in zip(V3, w3):
            vj = np.clip(vj_, 0, NJ - 1); vi = np.clip(vi_ + I0, 0, NI - 1)
            dx = xx - (vi_ * CELL + vj_ * CELL / 2); dy = yy - vj_ * hy
            ca, sa = np.cos(ang[vj, vi]), np.sin(ang[vj, vi])
            rx = ca * dx - sa * dy; ry = sa * dx + ca * dy                    # giro chico en la UV nueva
            ex = rx * sc[0]; ey = -ry * sc[1]                                 # columna del ejemplo, fila del ejemplo (v al reves)
            e = exi[vj, vi]; smp = np.zeros((r1 - r0, N, nc_)); smm = np.zeros_like(smp)
            for k in range(len(EX)):
                sel = e == k
                if not sel.any(): continue
                qy = oy[vj, vi][sel] + ey[sel]; qx = ox[vj, vi][sel] + ex[sel]
                for c in range(nc_):
                    smp[..., c][sel] = map_coordinates(EXg[k][..., c], [qy, qx], order=1, mode='reflect')
                    smm[..., c][sel] = map_coordinates(EXm[k][..., c], [qy, qx], order=1, mode='reflect')
            # pendiente del ejemplo -> pendiente por texel nuevo (escala por eje, v al reves, deshacer el giro)
            gxe = smp[..., 0]; gye = -smp[..., 1]   # el normal guarda la pendiente fisica (sin escala); v al reves
            smp[..., 0] = ca * gxe + sa * gye; smp[..., 1] = -sa * gxe + ca * gye
            smm[..., :2] = 0
            wq = w ** 2; acc += wq[..., None] * smp; accm += wq[..., None] * smm; ws2 += wq ** 2; ws += wq
        mix = acc / np.sqrt(np.maximum(ws2, 1e-12))[..., None] + accm / np.maximum(ws, 1e-12)[..., None]
        for c in range(2, nc_): mix[..., c] = GS[c].inv(mix[..., c])
        OUT[r0:r1] = mix
    OUT[~mask] = 0
    np.savez_compressed(outp, gu=OUT[..., 0], gv=OUT[..., 1], R=OUT[..., 2], G=OUT[..., 3], C=OUT[..., 4:7])
    print('listo', 'std gu %.4f gv %.4f R %.4f' % (OUT[..., 0][mask].std(), OUT[..., 1][mask].std(), OUT[..., 2][mask].std()))
if __name__ == '__main__':
    main()
