#!/usr/bin/env python3
"""(14/12 azl302) Detalle fino REAL del torso desde la piel del brazo de Konami (Agustin 21:55 / 22:02 / 22:18: brillo, rugosidad y relieve
del torso con la calidad del brazo de Konami y del cuello; el brillo del torso de TorsoBody era ruido por pixel + surcos pintados).

Ejemplo: la parte de arriba de los dos brazos del atlas de Konami (arm_nrm / arm_srm / arm_1_bsm 2048, 0.34 mm por texel, igual que el
torso 4096), banda fina (< ~2 mm): pendientes del relieve, R / G del srm y color relativo. Nada inventado: todo sale de esos texeles.

Sintesis en la UV del torso (cuerpo_u mallas 1-3) con mezcla que conserva el histograma (Heitz y Neyret 2018) sobre una grilla de
triangulos: cada vertice de la grilla toma un pedazo del ejemplo con su propio corrimiento y su propio marco 3D:
  - direccion de las lineas finas = lineas de Langer del tronco (alrededor del cuerpo; en el pecho suben hacia la axila, en la espalda
    baja bajan hacia afuera, en el abdomen bajan un poco hacia la ingle); el "alrededor del brazo" del ejemplo va a esa direccion.
  - escala del poro por zona (espalda y pecho alto mas grandes / grasos, abdomen y costados mas finos), cerca del pezon mas suave,
    y junto a la union del hombro igual al brazo (escala 1, fuerza 1) para que la union no se note.
  - el marco se arma con la derivada 3D de la UV (sin estirar aunque la UV no sea pareja).
Salida npz (filas 0..ROWS del atlas 4096): gu, gv (pendiente del relieve fino por texel, convencion de torsob_nrm: n.x = -gu, n.y = +gv),
R, G (delta del srm en 0..255) y C (delta del log del color, 3 canales), y mascara.
El color se queda en la banda fina a proposito: la banda media del brazo de Konami (2 a 8 mm) es casi toda rayado del escaneo a lo
largo del brazo, lunares y venas (probado 14/12: limpiandola queda un rayado en diagonal que no parece piel).
uso: micro_torso.py <cuerpo_u.fmdl> <carpeta texturas Konami (arm_nrm/srm/1_bsm .ftex)> <salida.npz>"""
import sys, os
import numpy as np
from scipy.ndimage import gaussian_filter as gf, map_coordinates
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
from geo_uv import geo
from texio import load_ftex

W = 4096; ROWS = 1984            # el torso usa v 0..0.473 (fila 1938)
MM = 0.34                        # mm por texel (torso 4096 y brazo 2048: medido 1.37 / 0.695 m por uv)
CELL = 96                        # lado de la grilla de triangulos (texeles, ~3.3 cm)
BAND = 6.0                       # banda fina: lo que queda bajo un gauss de 6 texeles (~2 mm)
CBAND = 5.0                      # color: hasta ~2 mm (poros y pecas; sin manchas ni venas)
MEANS = 16.0                     # media local del ejemplo (la mezcla conserva la varianza solo de lo que se aparta de la media)
RECTS = [(213, 549, 1117, 1900), (213, 549, 288, 930)]   # parte de arriba del brazo (t 0.035..0.175 m desde el hombro), sin codo
SHOULDER = np.array([0.2631, 1.3704, 0.0195]); ARMAX = np.array([0.7611, -0.6432, -0.0839])
NIPPLE = np.array([0.10, 1.36, 0.155])

def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def ejemplos(kdir):
    kn = np.asarray(load_ftex(kdir + '/arm_nrm.ftex'), np.float64); ks = np.asarray(load_ftex(kdir + '/arm_srm.ftex'), np.float64)
    kc = np.asarray(load_ftex(kdir + '/arm_1_bsm.ftex'), np.float64)
    out = []
    for y0, y1, x0, x1 in RECTS:
        n = kn[y0:y1, x0:x1, :2] * 2 - 1; nz = np.sqrt(np.clip(1 - (n ** 2).sum(-1), 0.05, 1))
        su = -n[..., 0] / nz; sv = n[..., 1] / nz                        # dh/dcol, dh/drow (verificado: integrable y poros = hoyos)
        su -= gf(su, BAND); sv -= gf(sv, BAND)
        R = ks[y0:y1, x0:x1, 0] * 255; G = ks[y0:y1, x0:x1, 1] * 255; R -= gf(R, BAND); G -= gf(G, BAND)
        L = np.log(kc[y0:y1, x0:x1, :3] + 1 / 255); L -= gf(L, (CBAND, CBAND, 0))
        out.append(np.dstack([su, sv, R, G, L]).astype(np.float32))
    return out

class Gauss:
    """canal -> normal estandar por la distribucion del ejemplo (y vuelta): la mezcla no lava los poros"""
    def __init__(s, x):
        s.q = np.sort(x.ravel())[::max(1, x.size // 4096)]; s.z = np.sqrt(2) * erfinv(np.linspace(-0.999, 0.999, len(s.q)))
    def fwd(s, x): return np.interp(x, s.q, s.z)
    def inv(s, z): return np.interp(z, s.z, s.q)

def erfinv(y):
    from scipy.special import erfinv as e
    return e(y)

def langer(P, N):
    """direccion de las lineas finas (3D, tangente) por punto"""
    Y = np.array([0.0, 1.0, 0.0]); c = P - np.array([0.0, 0.0, 0.045]); c[..., 1] = 0
    C = np.cross(Y, c); C -= N * (C * N).sum(-1, keepdims=True); C /= np.maximum(np.linalg.norm(C, axis=-1, keepdims=True), 1e-9)
    Yt = Y - N * N[..., 1:2]   # sin normalizar: donde la piel mira para arriba (hombro) la inclinacion se apaga sola
    ax = np.abs(P[..., 0]); y = P[..., 1]; wF = ss(-0.02, 0.06, P[..., 2] - 0.045)
    aF = 20 * ss(0.06, 0.16, ax) * ss(1.24, 1.30, y) - 10 * ss(0.05, 0.14, ax) * (1 - ss(1.22, 1.28, y))
    aB = -25 * ss(0.03, 0.12, ax) * (1 - ss(1.20, 1.30, y))
    al = np.radians(wF * aF + (1 - wF) * aB)
    lat = np.sign(C[..., 0] * P[..., 0] + 1e-9)[..., None]
    D = C + np.tan(al)[..., None] * lat * Yt
    return D / np.maximum(np.linalg.norm(D, axis=-1, keepdims=True), 1e-9)

def zona(P, N):
    """escala del poro s y fuerza k por zona (anatomia de la piel del tronco)"""
    ax = np.abs(P[..., 0]); y = P[..., 1]; wF = ss(-0.02, 0.06, P[..., 2] - 0.045); flank = ss(0.6, 0.85, np.abs(N[..., 0]))
    s = wF * (1.05 * ss(1.22, 1.30, y) + 0.95 * (1 - ss(1.22, 1.30, y))) + (1 - wF) * 1.12
    k = wF * (1.0 * ss(1.22, 1.30, y) + 0.92 * (1 - ss(1.22, 1.30, y))) + (1 - wF) * 1.05
    s = s * (1 - flank) + 0.92 * flank; k = k * (1 - flank) + 0.90 * flank
    dn = np.linalg.norm(np.stack([ax, y, P[..., 2]], -1) - NIPPLE, axis=-1); kn = ss(0.012, 0.028, dn)
    k = k * (0.45 + 0.55 * kn); s = s * (0.8 + 0.2 * kn)
    Q = np.stack([ax, y, P[..., 2]], -1) - SHOULDER; t = (Q * ARMAX).sum(-1); ka = ss(-0.07, -0.01, t)   # junto al hombro: como el brazo
    return s * (1 - ka) + ka, k * (1 - ka) + ka

def main(fm, kdir, outp):
    G = geo(fm, [1, 2, 3], W, W)
    msk = G['mask'][:ROWS]; P = G['P'][:ROWS].astype(np.float64); N = G['N'][:ROWS].astype(np.float64)
    # derivada 3D de la UV (mm por texel) con la posicion suavizada dentro de cada isla
    wm = gf(msk.astype(float), 2) + 1e-9; Ps = np.dstack([gf(P[..., i] * msk, 2) / wm for i in range(3)])
    Pc = np.zeros_like(Ps); Pr = np.zeros_like(Ps); Pc[:, 1:-1] = (Ps[:, 2:] - Ps[:, :-2]) / 2 * 1000; Pr[1:-1] = (Ps[2:] - Ps[:-2]) / 2 * 1000
    EX = ejemplos(kdir); allc = np.concatenate([e.reshape(-1, e.shape[-1]) for e in EX])
    GS = [Gauss(allc[:, c]) for c in range(allc.shape[1])]
    EXg = [np.dstack([GS[c].fwd(e[..., c]) if c >= 2 else e[..., c] for c in range(e.shape[-1])]).astype(np.float32) for e in EX]
    EXm = [np.dstack([gf(e[..., c], MEANS) for c in range(e.shape[-1])]).astype(np.float32) for e in EXg]   # media local
    EXg = [e - m for e, m in zip(EXg, EXm)]
    # grilla de triangulos equilateros (lado CELL texeles): p = a e1 + b e2, e1 = (CELL, 0), e2 = (CELL / 2, CELL sqrt(3) / 2)
    hy = CELL * np.sqrt(3) / 2
    NJ = int(ROWS / hy) + 3; I0 = NJ // 2 + 2; NI = int(W / CELL) + I0 + 3
    jj, ii = np.mgrid[0:NJ, 0:NI]; ii = ii - I0
    vx = ii * CELL + jj * CELL / 2; vy = jj * hy
    rng = np.random.default_rng(1214)
    from scipy.ndimage import distance_transform_edt
    ok = msk & (np.linalg.norm(Pc, axis=-1) > 0.05) & (np.linalg.norm(Pr, axis=-1) > 0.05)
    _, (iy, ix) = distance_transform_edt(~ok, return_indices=True)
    cy = np.clip(np.round(vy).astype(int), 0, ROWS - 1); cx = np.clip(np.round(vx).astype(int), 0, W - 1)
    sy_, sx_ = iy[cy, cx], ix[cy, cx]
    Pv = P[sy_, sx_]; Nv = N[sy_, sx_]; Pcv = Pc[sy_, sx_]; Prv = Pr[sy_, sx_]
    Lv = langer(Pv, Nv); jit = np.radians(rng.uniform(-8, 8, Lv.shape[:2]))
    Mv = np.cross(Nv, Lv); c_, s_ = np.cos(jit)[..., None], np.sin(jit)[..., None]; Lv, Mv = c_ * Lv + s_ * Mv, -s_ * Lv + c_ * Mv
    Sv, Kv = zona(Pv, Nv)
    exi = rng.integers(0, len(EX), Lv.shape[:2])
    reach = CELL * 1.2 / 0.85 + 2
    oy = np.zeros(Lv.shape[:2]); ox = np.zeros(Lv.shape[:2])
    for e in range(len(EX)):
        h, w = EX[e].shape[:2]; s = exi == e
        oy[s] = rng.uniform(reach, h - 1 - reach, s.sum()); ox[s] = rng.uniform(reach, w - 1 - reach, s.sum())
    ncan = EX[0].shape[-1]; OUT = np.zeros((ROWS, W, ncan), np.float32)
    for r0 in range(0, ROWS, 64):
        r1 = min(ROWS, r0 + 64); yy, xx = np.mgrid[r0:r1, 0:W].astype(np.float64)
        bb = yy / hy; aa = (xx - bb * CELL / 2) / CELL
        j = np.floor(bb).astype(int); i = np.floor(aa).astype(int); fb = bb - j; fa = aa - i
        lo = fa + fb < 1
        V3 = [(np.where(lo, i, i + 1), np.where(lo, j, j + 1)), (np.where(lo, i + 1, i), j + np.where(lo, 0, 1)), (np.where(lo, i, i + 1), j + np.where(lo, 1, 0))]
        w3 = [np.where(lo, 1 - fa - fb, fa + fb - 1), np.where(lo, fa, 1 - fa), np.where(lo, fb, 1 - fb)]
        acc = np.zeros((r1 - r0, W, ncan)); accm = np.zeros((r1 - r0, W, ncan)); wsum2 = np.zeros((r1 - r0, W)); wsum = np.zeros((r1 - r0, W))
        for (vi_, vj_), w in zip(V3, w3):
            vj = np.clip(vj_, 0, NJ - 1); vi = np.clip(vi_ + I0, 0, NI - 1)
            px = vi_ * CELL + vj_ * CELL / 2; py = vj_ * hy
            dx = xx - px; dy = yy - py
            D3 = dx[..., None] * Pcv[vj, vi] + dy[..., None] * Prv[vj, vi]          # mm
            s = Sv[vj, vi]
            a = (D3 * Lv[vj, vi]).sum(-1) / MM / s; b = (D3 * Mv[vj, vi]).sum(-1) / MM / s
            e = exi[vj, vi]; smp = np.zeros((r1 - r0, W, ncan)); smm = np.zeros((r1 - r0, W, ncan))
            for k in range(len(EX)):
                sel = e == k
                if not sel.any(): continue
                qy = oy[vj, vi][sel] + b[sel]; qx = ox[vj, vi][sel] + a[sel]
                for c in range(ncan):
                    smp[..., c][sel] = map_coordinates(EXg[k][..., c], [qy, qx], order=1, mode='reflect')
                    smm[..., c][sel] = map_coordinates(EXm[k][..., c], [qy, qx], order=1, mode='reflect')
            # pendiente del ejemplo (a lo largo de L y de M) -> pendiente por texel del torso (columna, fila)
            g3 = smp[..., 0:1] * Lv[vj, vi] + smp[..., 1:2] * Mv[vj, vi]
            nc = np.linalg.norm(Pcv[vj, vi], axis=-1); nr = np.linalg.norm(Prv[vj, vi], axis=-1)
            smp[..., 0] = (g3 * Pcv[vj, vi]).sum(-1) / np.maximum(nc, 1e-6); smp[..., 1] = (g3 * Prv[vj, vi]).sum(-1) / np.maximum(nr, 1e-6)
            smp[..., :2] *= Kv[vj, vi][..., None]; smm[..., :2] = 0   # pendientes: media 0 (la banda fina ya la saco)
            wq = w ** 2; acc += wq[..., None] * smp; accm += wq[..., None] * smm; wsum2 += wq ** 2; wsum += wq
        mix = acc / np.sqrt(np.maximum(wsum2, 1e-12))[..., None] + accm / np.maximum(wsum, 1e-12)[..., None]   # varianza conservada + media promediada
        for c in range(2, ncan): mix[..., c] = GS[c].inv(mix[..., c])
        OUT[r0:r1] = mix
        if r1 % 512 == 0: print('filas', r1, flush=True)
    # fuerza por zona tambien en srm / color (k del texel)
    s_t, k_t = zona(P, N); OUT[..., 2:] *= k_t[..., None]
    np.savez_compressed(outp, gu=OUT[..., 0], gv=OUT[..., 1], R=OUT[..., 2], G=OUT[..., 3], C=OUT[..., 4:7], mask=msk)

if __name__ == '__main__':
    main(*sys.argv[1:4])
