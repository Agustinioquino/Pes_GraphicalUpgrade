# PES21 FX (03/12) - TORSO REHECHO, paso 3: HORNEAR el detalle fino al normal map (torsob_nrm) y verlo como lo dibuja el juego.
# Convencion medida en el normal map de Konami (tetilla = bulto, ombligo = pozo, campo sin rotor):
#   rojo = -dh/du (T = +u), verde = +dh/dv (el eje verde es cross(N, T) = -dP/dv); 0.334 x 0.339 mm por texel a 4096.
# El normal map nuevo = grano fino de Konami (poros, menos de ~3 mm; sus musculos grandes se quitan para que no queden dobles)
#   + pendientes del relieve fino nuevo (torso_modelado.relieve) ; tetillas y ombligo de Konami se conservan enteros.
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import torso_modelado as TM
from scipy.ndimage import gaussian_filter, distance_transform_edt, zoom, binary_dilation

MM_U, MM_V = 0.334, 0.339                                       # mm por texel a 4096
MARCAS = ((720, 788), (1320, 788), (1012, 1480))                # tetillas y ombligo en la textura (4096)

def rasterizar(UV, F, attrs, R):
    """Pinta por triangulo los atributos por vertice en el espacio UV. -> mascara (R, R) y lista de mapas."""
    out = [np.zeros((R, R) + a.shape[1:], np.float32) for a in attrs]; mask = np.zeros((R, R), bool)
    X = UV[:, 0] * R - 0.5; Y = UV[:, 1] * R - 0.5
    for f in F:
        x, y = X[f], Y[f]; x0, x1 = int(np.floor(x.min())), int(np.ceil(x.max())); y0, y1 = int(np.floor(y.min())), int(np.ceil(y.max()))
        x0 = max(x0, 0); y0 = max(y0, 0); x1 = min(x1, R - 1); y1 = min(y1, R - 1)
        if x1 < x0 or y1 < y0: continue
        d = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if abs(d) < 1e-12: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        w1 = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / d; w2 = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / d; w0 = 1 - w1 - w2
        m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not m.any(): continue
        iy, ix = gy[m], gx[m]; w = np.stack([w0[m], w1[m], w2[m]], 1); mask[iy, ix] = True
        for o, a in zip(out, attrs): o[iy, ix] = w @ a[f]
    return mask, out

def hornear(fmdl, nrm_konami, R=2048, definicion=1.0, corte_mm=3.0, konami_macro=0.0, propio=1.0):
    """nrm_konami: (4096, 4096, 2) en 0..1. -> normal map nuevo igual formato, mascara del torso y la altura fina horneada (m).
    konami_macro: cuanto queda de los musculos grandes esculpidos por Konami (0 = nada, 1 = todo); propio: cuanto del relieve fino nuevo."""
    T = TM.cargar(fmdl); P0, F, inv, idx = T["P"], T["F"], T["inv"], T["idx"]
    Pw = P0[idx]; Fw = inv[F]; Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
    N0 = TM.normales(Pw, Fw); wb = TM.peso_bordes(Pw, Fw, Pw)
    mask, (Pm, Nm, Wm) = rasterizar(T["UV"], F, (P0, N0[inv], wb[inv][:, None]), R)
    h = np.zeros((R, R), np.float32); sel = np.nonzero(mask.ravel())[0]
    Pf = Pm.reshape(-1, 3); Nf = Nm.reshape(-1, 3); Wf = Wm.ravel()
    for lo in range(0, len(sel), 400000):
        s = sel[lo:lo + 400000]; n = Nf[s].astype(np.float64); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        h.ravel()[s] = TM.relieve(Pf[s].astype(np.float64), n, Wf[s].astype(np.float64), definicion)[1]
    _, (iy, ix) = distance_transform_edt(~mask, return_indices=True); h = h[iy, ix]          # fuera de las islas: el valor mas cercano (sin escalon)
    S = nrm_konami.shape[0]; k = S // R
    hS = zoom(h, k, order=1) if k > 1 else h; mS = zoom(mask.astype(np.float32), k, order=1) > 0.5 if k > 1 else mask
    p = np.gradient(hS, axis=1) / (MM_U * 1e-3 * 4096 / S); q = np.gradient(hS, axis=0) / (MM_V * 1e-3 * 4096 / S)   # dh/du, dh/dv (metros por metro)
    # Konami: a pendientes, quedarse con el grano fino (convolucion normalizada dentro de las islas)
    c = nrm_konami.astype(np.float32) * 2 - 1; z = np.sqrt(np.clip(1 - c[..., 0] ** 2 - c[..., 1] ** 2, 0.04, 1)); pk = -c[..., 0] / z; qk = c[..., 1] / z
    sg = corte_mm / MM_U * S / 4096; mf = mS.astype(np.float32); den = gaussian_filter(mf, sg) + 1e-6
    conserva = np.zeros((S, S), np.float32); yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    for cx, cy in MARCAS: conserva = np.maximum(conserva, np.exp(-0.5 * ((xx - cx * S / 4096) ** 2 + (yy - cy * S / 4096) ** 2) / (34 * S / 4096) ** 2))
    conserva = TM.ss(0.15, 0.6, conserva)
    quita = (1 - conserva) * (1 - konami_macro)
    pf = pk - quita * gaussian_filter(pk * mf, sg) / den; qf = qk - quita * gaussian_filter(qk * mf, sg) / den
    pn = pf + propio * p; qn = qf + propio * q; L = np.sqrt(1 + pn * pn + qn * qn)
    nuevo = np.stack([-pn / L, qn / L], -1) * 0.5 + 0.5
    borde = gaussian_filter(binary_dilation(mS, iterations=4).astype(np.float32), 2.0)[..., None]     # fuera del torso la textura queda igual
    return (nrm_konami * (1 - borde) + nuevo * borde).astype(np.float32), mS, h

def como_el_juego(P, F, UV, N, Tg, nrm, niveles=3):
    """Malla de juego (orden de archivo, sin soldar) + normal map -> malla subdividida y normales de mundo, para dibujar como el juego."""
    Ph, Fh, (UVh, Nh, Th) = P, F, (UV, N, Tg)
    for _ in range(niveles): Ph, Fh, (UVh, Nh, Th) = TM.subdividir(Ph, Fh, (UVh, Nh, Th))
    Nh = Nh / np.linalg.norm(Nh, axis=1, keepdims=True); Th = Th - Nh * (Th * Nh).sum(1, keepdims=True); Th /= np.linalg.norm(Th, axis=1, keepdims=True) + 1e-12
    Bh = np.cross(Nh, Th); S = nrm.shape[0]
    x = np.clip(UVh[:, 0] * S - 0.5, 0, S - 1.001); y = np.clip(UVh[:, 1] * S - 0.5, 0, S - 1.001); x0 = x.astype(int); y0 = y.astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    c = (nrm[y0, x0] * (1 - fx) + nrm[y0, x0 + 1] * fx) * (1 - fy) + (nrm[y0 + 1, x0] * (1 - fx) + nrm[y0 + 1, x0 + 1] * fx) * fy
    c = c * 2 - 1; z = np.sqrt(np.clip(1 - (c ** 2).sum(1), 0, 1))
    W = Th * c[:, [0]] + Bh * c[:, [1]] + Nh * z[:, None]
    return Ph, Fh, W / np.linalg.norm(W, axis=1, keepdims=True)

def tangentes_nuevas(T, P1, N_arch, Tg_arch):
    """Normales lisas de la malla nueva (soldada) y la tangente del archivo re-ortogonalizada contra ellas."""
    F, inv, idx = T["F"], T["inv"], T["idx"]; Fw = inv[F]; Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
    N1 = TM.normales(P1[idx], Fw)[inv]; Tg = Tg_arch - N1 * (Tg_arch * N1).sum(1, keepdims=True)
    return N1, Tg / (np.linalg.norm(Tg, axis=1, keepdims=True) + 1e-12)
