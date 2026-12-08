# Unas con mas detalle (08/12 08:55, Agustin: "a las unas les falta algo para mejorar").
# Medido en el visor (vista "Unas izq."): la lunula era una raya blanca dura pegada a la cuticula, el borde libre una sola linea de
# texel, la placa no tenia pliegue de cuticula ni surcos a los costados (se veia pintada) y el brillo de la una era el circulo de la
# una de Konami llevado por 3D (no la forma de nuestra una).
# Referencia anatomica (una de la mano, adulto): placa de 0.5-0.6 mm, borde libre corto (jugador: 0.6-1.3 mm, blanco marfil y algo
# translucido), banda onicodermica justo antes (0.5-1 mm, un poco mas oscura y calida), lecho rosado, lunula blanco lechosa en la base
# (grande en el pulgar, chica o tapada en el menique), eponiquio (piel del pliegue proximal) sobre la base con la cuticula (queratina
# fina y opaca) pegada a la placa, pliegues laterales con un surco. Nada inventado fuera de eso: sin estrias ni ruido nuevos (las estrias
# longitudinales del color que ya estaban se conservan).
# Todo sale de la mascara 3D de las unas (unas_2k.npz: din = distancia con signo al contorno de la placa, medida en 3D) y de un eje por
# una (raiz -> punta = +v en el atlas, verificado en las 10).
# uso: unas_detalle.py <dir bsm> <nrm 2k.npy> <srm 2k.npy> <ao 2k.npy> <dir salida>
import sys, os, numpy as np
from scipy import ndimage
from scipy.ndimage import gaussian_filter
BSM, NRM, SRM, AO, DST = sys.argv[1:6]; os.makedirs(DST, exist_ok=True)
S = 2048
KN = float(os.environ.get('KN', '1.0'))
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def lin2srgb(c): c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
def lum(c): return c @ np.array([0.2126, 0.7152, 0.0722])

din = np.load('/home/user/w/unas/out/unas_2k.npz')['din'].astype(np.float64) * 1000.0     # mm, < 0 adentro de la placa
M = din < 0; lab, n = ndimage.label(M)
# posicion 3D y tangentes por texel (mano out7)
Z = np.load('/home/user/w/tex/bake4k_o7.npz')
key = (Z['ys'].astype(np.int64) // 2) * S + Z['xs'].astype(np.int64) // 2; _, first = np.unique(key, return_index=True)
Py = np.full((S, S, 3), np.nan); Ty = np.full((S, S, 4), np.nan); Ny = np.full((S, S, 3), np.nan)
yy = Z['ys'][first].astype(np.int64) // 2; xx = Z['xs'][first].astype(np.int64) // 2
Py[yy, xx] = Z['P'][first]; Ty[yy, xx] = Z['T'][first]; Ny[yy, xx] = Z['N'][first]

# dedo de cada isla por su lugar en el atlas (u < 0.5 = mano derecha; ver NF_N de pes_nailfix.hlsli)
def finger(u0, v0):
    u = u0 if u0 < 0.5 else 1.0 - u0
    if v0 > 0.85: return 'pinky'
    return min((abs(u - c), f) for c, f in ((0.065, 'ring'), (0.30, 'index'), (0.43, 'thumb'), (0.185, 'middle')))[1]
LUN = dict(thumb=0.30, index=0.20, middle=0.19, ring=0.15, pinky=0.08)       # largo visible de la lunula / largo de la placa
FE = dict(thumb=1.15, index=0.95, middle=1.0, ring=0.95, pinky=0.8)            # borde libre (mm)

H = np.zeros((S, S)); W = {k: np.zeros((S, S)) for k in ('lun', 'fe', 'band', 'cut', 'epo', 'lat', 'plate', 'groove')}
GT = np.zeros((S, S)); GB = np.zeros((S, S)); upd = np.zeros((S, S), bool)
for i, sl in enumerate(ndimage.find_objects(lab)):
    if (lab[sl] == i + 1).sum() < 200: continue
    f = finger(sl[1].start / S, sl[0].start / S)
    y0, y1, x0, x1 = max(sl[0].start - 14, 0), sl[0].stop + 14, max(sl[1].start - 14, 0), sl[1].stop + 14
    yg, xg = np.mgrid[y0:y1, x0:x1]; isl = lab[y0:y1, x0:x1] == i + 1
    py, px = yg[isl].astype(float), xg[isl].astype(float); c = np.array([px.mean(), py.mean()])
    cv = np.cov(np.stack([px - c[0], py - c[1]])); w, V = np.linalg.eigh(cv); e1 = V[:, 1]
    if e1[1] < 0: e1 = -e1
    e2 = np.array([-e1[1], e1[0]])
    A = (xg - c[0]) * e1[0] + (yg - c[1]) * e1[1]; B = (xg - c[0]) * e2[0] + (yg - c[1]) * e2[1]
    a0, a1 = A[isl].min(), A[isl].max(); hw = np.percentile(np.abs(B[isl]), 97)
    # escala y jacobiano imagen -> 3D (ajuste afin en la zona)
    P = Py[y0:y1, x0:x1]; ok = np.isfinite(P[..., 0]) & (din[y0:y1, x0:x1] < 3.0)
    X = np.stack([xg[ok], yg[ok], np.ones(ok.sum())], 1); J = np.linalg.lstsq(X, P[ok] * 1000.0, rcond=None)[0][:2].T   # 3x2, mm por texel
    mmx = np.sqrt(np.abs(np.linalg.det(J.T @ J))) ** 0.5
    L = (a1 - a0) * mmx; nv = (A - a0) / (a1 - a0); nu = B / hw
    d = din[y0:y1, x0:x1]
    # mm hasta el borde de la punta: distancia al tramo distal del contorno (el borde no es perpendicular al eje en el pulgar)
    # mm hasta el borde de la punta, a lo largo del eje: el contorno distal como A_tip(B) (la linea del hiponiquio lo sigue)
    bd = isl & ~ndimage.binary_erosion(isl); nvb = (A - a0) / (a1 - a0)
    sel = bd & (nvb > 0.6); Bb, Ab = B[sel], A[sel]
    bins = np.linspace(-hw, hw, 17); cb = 0.5 * (bins[1:] + bins[:-1]); Atip = np.array([Ab[(Bb >= lo) & (Bb < hi)].max() if ((Bb >= lo) & (Bb < hi)).any() else np.nan for lo, hi in zip(bins[:-1], bins[1:])])
    okb = np.isfinite(Atip); Atip = np.interp(np.clip(B, -hw, hw), cb[okb], gaussian_filter(np.interp(cb, cb[okb], Atip[okb]), 1.0)[okb])
    dtip = np.maximum(Atip - A, 0.0) * mmx
    prox = 1 - ss(0.25, 0.55, nv)                                    # lado de la raiz
    side = ss(0.55, 0.85, np.abs(nu)) * (1 - ss(0.80, 0.97, nv))    # costados (hasta casi la punta)
    inside = np.maximum(ss(0.15, -0.20, d), ss(0.30, 0.0, d) * ss(0.70, 0.85, nv) * (np.abs(nu) < 1.0))   # en la punta se pisa hasta el contorno (la linea blanca vieja)
    # --- color (pesos)
    la = LUN[f] * L; r = np.hypot((A - a0) * mmx / la, nu / 0.62)
    W['lun'][y0:y1, x0:x1] = np.maximum(W['lun'][y0:y1, x0:x1], (1 - ss(0.75, 1.15, r)) * inside * ss(0.05, 0.45, -d))
    W['fe'][y0:y1, x0:x1] = np.maximum(W['fe'][y0:y1, x0:x1], ss(FE[f] + 0.18, FE[f] - 0.18, dtip) * inside)
    W['band'][y0:y1, x0:x1] = np.maximum(W['band'][y0:y1, x0:x1], np.exp(-0.5 * ((dtip - FE[f] - 0.45) / 0.30) ** 2) * inside)
    W['cut'][y0:y1, x0:x1] = np.maximum(W['cut'][y0:y1, x0:x1], np.exp(-0.5 * ((d + 0.18) / 0.14) ** 2) * np.maximum(prox, 0.5 * side) * (dtip > FE[f] + 1.0))
    W['epo'][y0:y1, x0:x1] = np.maximum(W['epo'][y0:y1, x0:x1], ss(-0.05, 0.10, d) * np.exp(-np.maximum(d, 0) / 1.1) * prox * (A < a0 + 0.5 * (a1 - a0)))
    W['lat'][y0:y1, x0:x1] = np.maximum(W['lat'][y0:y1, x0:x1], ss(-0.05, 0.10, d) * np.exp(-np.maximum(d, 0) / 0.6) * side * (1 - prox))
    W['plate'][y0:y1, x0:x1] = np.maximum(W['plate'][y0:y1, x0:x1], inside)
    # --- relieve (mm): la placa entra bajo el pliegue proximal y los laterales; el pliegue sobresale; la punta tiene canto
    wf = np.maximum(prox, side)
    h = 0.11 * np.exp(-np.maximum(d, 0) / 0.55) * ss(-0.05, 0.12, d) * wf                 # pliegue (eponiquio / lateral) un poco alzado
    h += -0.07 * np.exp(-np.maximum(-d, 0) / 0.30) * (d < 0) * wf                          # la placa se mete debajo: surco
    h += 0.05 * (1 - nu ** 2).clip(0, 1) * inside                                        # placa apenas combada a lo ancho
    tipz = (A > a1 - 0.25 * (a1 - a0)) & (np.abs(nu) < 1.1)
    h += -0.18 * ss(0.0, 0.45, d) * tipz                                                   # canto del borde libre (la yema queda mas abajo)
    W['groove'][y0:y1, x0:x1] = np.maximum(W['groove'][y0:y1, x0:x1], np.exp(-np.abs(d + 0.05) / 0.28) * wf * (dtip > 0.8))
    h = gaussian_filter(h, 0.6)
    gy, gx = np.gradient(h)                                                                # mm por texel
    # pendientes en la tangente / bitangente del normal map: d h / d T = grad . pinv(J) t
    T = Ty[y0:y1, x0:x1]; N = Ny[y0:y1, x0:x1]; Ji = np.linalg.pinv(J)                   # 2x3
    t3 = T[..., :3] - N * (T[..., :3] * N).sum(-1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=-1, keepdims=True), 1e-9)
    b3 = np.cross(N, t3) * np.where(T[..., 3:4] < 0, -1.0, 1.0)
    dT = t3 @ Ji.T; dB = b3 @ Ji.T                                                         # texeles por mm en x, y
    sT = gx * dT[..., 0] + gy * dT[..., 1]; sB = gx * dB[..., 0] + gy * dB[..., 1]
    m = np.isfinite(sT) & (d < 3.0)
    GT[y0:y1, x0:x1][m] = -sT[m]; GB[y0:y1, x0:x1][m] = -sB[m]; upd[y0:y1, x0:x1] |= m; H[y0:y1, x0:x1][m] = h[m]
    print('%-6s %s  largo %.1f mm  ancho %.1f mm  %.3f mm/texel' % (f, 'izq' if sl[1].start > S / 2 else 'der', L, 2 * hw * mmx, mmx))
np.savez_compressed(DST + '/unas_campos.npz', H=H.astype(np.float32), **{k: v.astype(np.float32) for k, v in W.items()})

# ---------------- color (6 tonos)
pl = W['plate']; reg = upd
for t in range(1, 7):
    p = BSM + '/arm_%d_bsm_2k.npy' % t
    if not os.path.exists(p): continue
    img = np.load(p); c = srgb2lin(img[..., :3].astype(np.float64) / 255)
    # lecho: tono medio de la placa en su mitad (sin lunula ni borde), la variacion fina que ya estaba (estrias) se conserva x0.6
    out = c.copy()
    for i, sl in enumerate(ndimage.find_objects(lab)):
        if (lab[sl] == i + 1).sum() < 200: continue
        isl = lab == i + 1
        mid = isl & (W['lun'] < 0.05) & (W['fe'] < 0.05) & (W['band'] < 0.3) & (din < -0.35)
        bed = np.median(c[mid], 0)
        y0, y1, x0, x1 = max(sl[0].start - 14, 0), sl[0].stop + 14, max(sl[1].start - 14, 0), sl[1].stop + 14
        cc = c[y0:y1, x0:x1]; w = pl[y0:y1, x0:x1][..., None]
        mk = (din[y0:y1, x0:x1] < -0.2).astype(float); lo = gaussian_filter(cc * mk[..., None], (2.0, 2.0, 0)) / np.maximum(gaussian_filter(mk, 2.0), 1e-4)[..., None]
        det = np.clip(cc / np.maximum(lo, 1e-4), 0.85, 1.15) ** 0.6
        nb = bed * det
        # lunula: blanco lechoso (mas claro y menos saturado que el lecho, apenas frio)
        lb = lum(bed); milky = 0.5 * nb * 1.3 + 0.5 * lb * 1.45 * np.array([1.05, 0.99, 0.96])
        nb = nb + (milky - nb) * (0.55 * W['lun'][y0:y1, x0:x1])[..., None]
        # banda onicodermica: un poco mas oscura y calida
        nb = nb * (1 - 0.22 * W['band'][y0:y1, x0:x1][..., None] * np.array([0.55, 1.0, 0.95]))
        # borde libre: marfil, un poco translucido (toma algo del lecho)
        ivory = np.array([0.72, 0.64, 0.53]) * np.clip(0.55 + 1.6 * lb, 0.7, 1.0)
        nb = nb + (0.65 * ivory + 0.35 * nb - nb) * W['fe'][y0:y1, x0:x1][..., None]
        o = cc * (1 - w) + nb * w
        # cuticula sobre la placa: queratina fina, mas clara y menos saturada
        k = 0.45 * W['cut'][y0:y1, x0:x1][..., None]; o = o + (0.7 * o + 0.3 * lum(o)[..., None] * 1.18 - o) * k
        # eponiquio y pliegues laterales: piel apenas mas oscura y rojiza
        o = o * (1 - 0.10 * W['epo'][y0:y1, x0:x1][..., None] * np.array([0.6, 1.0, 1.0]))
        o = o * (1 - 0.07 * W['lat'][y0:y1, x0:x1][..., None] * np.array([0.7, 1.0, 1.0]))
        out[y0:y1, x0:x1] = o
    img = img.copy(); img[..., :3] = np.clip(np.round(lin2srgb(out) * 255), 0, 255).astype(np.uint8)
    np.save(DST + '/arm_%d_bsm_2k.npy' % t, img)
# ---------------- normal
a = np.load(NRM).copy(); x = a[..., 0].astype(np.float64) / 255 * 2 - 1; y = a[..., 1].astype(np.float64) / 255 * 2 - 1
z = np.sqrt(np.clip(1 - x * x - y * y, 0.04, 1)); sx = x / z + KN * GT; sy = y / z + KN * GB
nn = np.stack([sx, sy, np.ones_like(sx)], -1); nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
a[upd, 0] = np.clip(np.round((nn[upd, 0] * .5 + .5) * 255), 0, 255); a[upd, 1] = np.clip(np.round((nn[upd, 1] * .5 + .5) * 255), 0, 255)
np.save(DST + '/arm_nrm_2k.npy', a)
# ---------------- brillo (srm R detalle de brillo, G rugosidad): la forma de NUESTRA una
s = np.load(SRM).copy().astype(np.float64)
R, G = s[..., 0], s[..., 1]
pw = pl * (1 - W['fe']); R = R + (242 - R) * pw; G = G + (70 - G) * pw                      # placa: lisa y brillante
R = R + (226 - R) * W['fe'] * pl; G = G + (112 - G) * W['fe'] * pl                          # borde libre: algo mas mate
cu = W['cut']; R = R + (205 - R) * cu * 0.8; G = G + (185 - G) * cu * 0.8                   # cuticula: seca, mate
s[..., 0] = R; s[..., 1] = G; np.save(DST + '/srm.npy', np.clip(np.round(s), 0, 255).astype(np.uint8))
# ---------------- oclusion: el surco donde la placa entra bajo el pliegue
ao0 = np.load(AO); ao = ao0.astype(np.float64) * (1 - 0.30 * W['groove']); np.save(DST + '/ao2k.npy', ao.astype(ao0.dtype))   # mismo tipo y escala que la entrada
print('ok', DST)
