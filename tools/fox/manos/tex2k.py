# Texturas del brazo / mano a 2048 en el atlas de Konami (06/12; Agustin: "todo a 2k", 4096 es mucho para su PC).
# Se arma a 4096 (el horneado de la malla nueva esta a 4096) y se baja a 2048 al final (caja 2 x 2 en lineal; normales promediadas).
#  - Brazo: el de TorsoBody (mismo UV que Konami) + codo (arrugas sobre el olecranon, pliegue de adelante, pigmento).
#  - Manos: la mano de TorsoBody llevada por el punto mas cercano (3D) al UV de Konami de la mano nueva; encima pliegues de la palma y
#    los dedos, yemas mas rosadas, palmas mas claras segun el tono, y las UNAS pintadas sobre las caras de la placa (plates.npz): lecho,
#    lunula, cuticula, banda del final y borde libre, exactas con los poligonos. Alrededor de la placa la piel con la sombra del pliegue.
#  - Normal (convencion de Konami / TorsoBody: x = -dh/dT, y = -dh/dB, B = cross(N, T) * w): el de TorsoBody llevado al marco de la
#    malla nueva + relieve propio; la placa de la una lisa (su forma ya esta en la malla).
#  - SRM (x = brillo, y = rugosidad; el PS lo usa en las manos con la piel real, retoque de aa7d1833): piel 0.80 / 0.66 como el valor
#    por defecto de la piel real; palma y yemas mas mates; unas brillantes y lisas.
#  - TRM (y = translucidez, relativa a 0.143): dedos y membranas pasan mas luz, centro de la palma y unas menos.
# uso: python3 tex2k.py <salida> [tonos=123456]
import sys, os, numpy as np
sys.path.insert(0, '/home/user/w/tex/scripts'); sys.path.insert(0, '/home/user/w/scripts')
from detalle import MM, LUN, FING, ss, vnoise3
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt, gaussian_filter
W = '/home/user/w/tex/'; OUT = sys.argv[1]; TONES = sys.argv[2] if len(sys.argv) > 2 else '123456'
PLIEGUE = float(os.environ.get('PLIEGUE', '0.10')); LINEAS = float(os.environ.get('LINEAS', '0.45'))
NAILS = os.environ.get('UNAS', '0') == '1'   # (06/12 13:46 Agustin: 'regresalas a como estaban') 0 = sin placa: la una pintada de TorsoBody
os.makedirs(OUT, exist_ok=True)
S = 4096
Z = np.load(W + 'bake4k.npz'); C = np.load(W + 'hc.npz'); X = np.load(W + 'tb_xfer.npz'); K = np.load(W + 'det_cache.npz'); PL = np.load(W + 'plates.npz')
ys = Z['ys'].astype(np.int64); xs = Z['xs'].astype(np.int64); ow = Z['owner']; P = Z['P'].astype(np.float64)
N = Z['N'].astype(np.float64); Tg = Z['T'].astype(np.float64)
t3 = Tg[:, :3] - N * (Tg[:, :3] * N).sum(1, keepdims=True); t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-9)
b3 = np.cross(N, t3) * np.where(Tg[:, 3:4] < 0, -1.0, 1.0)
IDX = np.full((S, S), -1, np.int64); IDX[ys, xs] = np.arange(len(ys))
def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def lin2srgb(c): c = np.clip(c, 0, 1); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
def lum(c): return c @ np.array([0.2126, 0.7152, 0.0722])
def bil(img, uv):
    Hh, Ww = img.shape[:2]; x = uv[:, 0] * Ww - 0.5; y = uv[:, 1] * Hh - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    def gg(yy, xx): return img[np.clip(yy, 0, Hh - 1), np.clip(xx, 0, Ww - 1)].astype(np.float64)
    return (gg(y0, x0) * (1 - fx) + gg(y0, x0 + 1) * fx) * (1 - fy) + (gg(y0 + 1, x0) * (1 - fx) + gg(y0 + 1, x0 + 1) * fx) * fy
def down2(a): return 0.25 * (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2])

# ---------------------------------------------------------------- geometria comun por mano
HANDS = {}
pin = IDX[PL['ys'], PL['xs']]                                   # texel de piel bajo cada texel de placa (mismo UV)
for o in (1, 2):
    sel = K['sel%d' % o]
    m = (PL['owner'] == o) & (pin >= 0)
    pp = P[pin[m]]
    d_pl = cKDTree(pp[::2]).query(P[sel], distance_upper_bound=0.006)[0]; d_pl[~np.isfinite(d_pl)] = 0.006
    inplate = np.zeros(len(ys), bool); inplate[pin[m]] = True
    ip = inplate[sel]
    # relieve guardado sin lo que tenia de la una vieja (cuticula y estrias con el contorno de antes): se apaga cerca de la placa
    kz = ss((d_pl - 1.5 * MM) / (1.5 * MM)); kz[ip] = 0
    h = K['h%d' % o] * kz; hT = K['hT%d' % o] * kz; hB = K['hB%d' % o] * kz
    fi = K['fi%d' % o]; fw = K['fw%d' % o]; pal = K['pal%d' % o]; web = K['web%d' % o]
    Sm = C['S'][sel].astype(float)
    Lmax = np.array([np.percentile(Sm[(fi == k) & (fw > 0.5)], 99.5) if ((fi == k) & (fw > 0.5)).any() else 1 for k in range(5)])
    tip = ss((Sm - (Lmax[np.clip(fi, 0, 4)] - 14 * MM)) / (10 * MM)) * ss((fw - 0.4) / 0.3)
    # coordenadas de la placa por texel de piel (u, v, dedo)
    pu = np.zeros(len(ys), np.float32); pv = np.zeros(len(ys), np.float32); pf = np.full(len(ys), -1, np.int8)
    pu[pin[m]] = PL['u'][m]; pv[pin[m]] = PL['v'][m]; pf[pin[m]] = PL['finger'][m]
    HANDS[o] = dict(sel=sel, d=d_pl, ip=ip, h=h, hT=hT, hB=hB, fi=fi, fw=fw, pal=pal, web=web, tip=tip,
                    pu=pu[sel], pv=pv[sel], pf=pf[sel])
    print('mano %d: %d texeles, placa %d, cerca de la placa (< 1.5 mm) %d' % (o, len(sel), ip.sum(), ((d_pl < 1.5 * MM) & ~ip).sum()))
ESEL = {sd: (K['esel' + sd], K['eh' + sd], K['ehT' + sd], K['ehB' + sd], K['epig' + sd]) for sd in 'lr'}
ANY = np.zeros((S, S), bool); ANY[ys, xs] = True
HANDMASK = np.zeros((S, S), bool)
for o in (1, 2): HANDMASK[ys[HANDS[o]['sel']], xs[HANDS[o]['sel']]] = True
# relleno de los bordes de las islas de las manos (la textura de TorsoBody tiene otra cosa alrededor): texel cubierto mas cercano
near_hand = distance_transform_edt(~HANDMASK) < 24
_, (fy_, fx_) = distance_transform_edt(~ANY, return_indices=True)
FILL = near_hand & ~ANY
def dilate(img):
    img[FILL] = img[fy_[FILL], fx_[FILL]]; return img

def nail_paint(c, H, skin_ref, dark, Pn):
    """c: color lineal de la mano (n, 3) -> con las unas pintadas en los texeles de la placa (Pn: posicion de esos texeles)"""
    ip = H['ip']; u = H['pu'][ip].astype(float); v = H['pv'][ip].astype(float); f = H['pf'][ip].astype(int)
    ref = skin_ref[f]
    a = 0.22 + 0.18 * dark
    bed = ref * (1 - a) + np.array([0.78, 0.46, 0.42]) * a * (0.35 + 0.65 * (1 - dark))
    # el lecho: mas palido cerca de la lunula, mas rosado hacia la punta (sangre bajo la placa)
    red = ss((v - 0.25) / 0.5)
    col = bed * (1.03 - 0.06 * red)[:, None] * (1 - red[:, None] * np.array([0.0, 0.05, 0.05]))
    # lunula chica y suave (se ve sobre todo en el pulgar; en el menique casi nada)
    lunv = np.array([0.16 * LUN[g] for g in FING])[f]
    lu = ss((lunv * np.sqrt(np.clip(1 - (u / 0.75) ** 2, 0, 1)) - v) / 0.05) * ss((lunv - 0.05) / 0.04)
    gl = lum(bed)[:, None] * 1.35
    col = col * (1 - 0.30 * lu[:, None]) + (0.5 * bed * 1.3 + 0.5 * gl) * 0.30 * lu[:, None]
    # vetas finas a lo largo y manchitas
    nz = np.sin(u * 9.0 + f * 1.7) * 0.5 + np.sin(u * 23.0 + f * 3.1) * 0.25
    col *= (1 + 0.03 * nz + 0.05 * vnoise3(Pn, 0.0015, 61))[:, None]
    # costados en sombra del pliegue lateral
    col *= (1 - 0.12 * ss((np.abs(u) - 0.80) / 0.20))[:, None]
    # junto a los pliegues (atras y a los costados) la placa deja ver la piel: transicion sin recorte
    edge = np.maximum(1 - ss(v / 0.14), ss((np.abs(u) - 0.82) / 0.18))
    col = col * (1 - 0.30 * edge[:, None]) + ref * 0.30 * edge[:, None]
    # cuticula (tejido fino pegado a la placa)
    cu = 1 - ss(v / 0.04)
    col = col * (1 - 0.35 * cu[:, None]) + (ref * 1.04) * 0.35 * cu[:, None]
    # banda del final (onicodermica) y borde libre (v 0.94 .. 1: la misma franja la usa el borde libre de la malla)
    band = np.exp(-0.5 * ((v - 0.92) / 0.015) ** 2)
    col *= (1 - band[:, None] * np.array([0.04, 0.12, 0.11]))
    fr = ss((v - 0.94) / 0.03)
    ivory = np.array([0.74, 0.68, 0.58]) * (0.72 + 0.28 * (1 - dark))
    free = bed * 0.45 + ivory * 0.55
    col = col * (1 - fr[:, None]) + free * fr[:, None]
    c[ip] = col
    # piel junto al borde de la placa: sombra del pliegue (un poco mas rojiza)
    rim = (~ip) & (H['d'] < 0.7 * MM)
    k = (1 - H['d'][rim] / (0.7 * MM))
    c[rim] *= (1 - k[:, None] * np.array([0.14, 0.18, 0.18]))
    return c

# ---------------------------------------------------------------- color por tono
lums = {}
for t in TONES:
    tb = srgb2lin(np.load(W + 'tb_arm_%s_bsm.npy' % t)[..., :3].astype(np.float32) / 255.0).astype(np.float32)
    alpha = np.load(W + 'tb_arm_%s_bsm.npy' % t)[..., 3].astype(np.float32) / 255.0
    img = tb.copy()
    dorsal_l = None
    for o in (1, 2):
        H = HANDS[o]; sel = H['sel']
        c = bil(tb, X['uv%d' % o])
        # tono: oscuridad relativa (luminancia lineal mediana del dorso de la mano)
        dors = (H['pal'] < 0.2) & (H['fw'] < 0.3) & (H['d'] > 4 * MM)
        ld = np.median(lum(c[dors])); dark = float(np.clip((0.235 - ld) / 0.19, 0, 0.9))   # 0 = tono 2 (el mas claro) .. 0.84 = tono 6
        # palma mas clara segun el tono (piel oscura: mucho mas clara y rosada)
        palm = (H['pal'] > 0.75) & (H['fw'] < 0.3)
        lp = np.median(lum(c[palm])); target = 1.04 + 0.95 * dark
        gain = max(target / (lp / ld), 1.0)
        wpal = ss((H['pal'] - 0.35) / 0.4)
        g3 = np.array([gain, gain ** 0.93, gain ** 0.90])
        c *= (1 + (g3[None] - 1) * wpal[:, None])
        # yemas mas rosadas
        c *= (1 - H['tip'][:, None] * np.array([0.0, 0.07, 0.06]))
        # pliegues: mas oscuros en la parte honda (h < 0) y un poco en las arrugas del dorso
        # (06/12 b, Agustin: 'se marcan mucho las marcas de las falanges ... y en la palma tambien') casi nada: el pliegue lo da el
        # normal del escaneo y la oclusion con rebote del shader, no una linea oscura pintada
        c *= np.clip(1 + PLIEGUE * H['h'] / MM, 0.92, 1.02)[:, None]
        # color de piel de referencia de cada dedo (anillo de 2-4 mm alrededor de la una, en el dorso)
        ring = (H['d'] > 2 * MM) & (H['d'] < 4 * MM) & (H['pal'] < 0.3)
        ref = np.array([np.median(c[ring & (H['fi'] == k)], 0) if (ring & (H['fi'] == k)).sum() > 20 else np.median(c[ring], 0) for k in range(5)])
        if NAILS: c = nail_paint(c, H, ref, dark, P[sel[H['ip']]])
        img[ys[sel], xs[sel]] = c.astype(np.float32)
        print('tono %s mano %d: oscuridad %.2f, palma / dorso %.2f -> %.2f' % (t, o, dark, lp / ld, lp / ld * gain))
    # (06/12 b) lineas oscuras finas pintadas en la textura de TorsoBody (pliegues de las falanges y de la palma): se aclaran. Se mide
    # la luminancia contra su promedio local (~1.2 mm, sin mezclar con lo de afuera de la isla) y lo mas oscuro que el entorno queda
    # a LINEAS de su contraste (0.45 = algo menos de la mitad); lo claro y el tono general no cambian
    hm = HANDMASK.astype(np.float32); L_ = (img @ np.array([0.2126, 0.7152, 0.0722], np.float32)) * hm
    lp_ = gaussian_filter(L_, 12.0) / np.maximum(gaussian_filter(hm, 12.0), 1e-4)
    r_ = np.where(HANDMASK, L_ / np.maximum(lp_, 1e-4), 1.0); fac = np.where(r_ < 1.0, np.maximum(r_, 0.3) ** (LINEAS - 1.0), 1.0)
    fac = np.where(HANDMASK, gaussian_filter(fac.astype(np.float32), 0.8), 1.0)
    img *= fac[..., None].astype(np.float32); del L_, lp_, r_, fac, hm
    # codo
    for sd in 'lr':
        es, eh, ehT, ehB, ep = ESEL[sd]
        c = img[ys[es], xs[es]].astype(np.float64)
        c *= np.clip(1 + 0.30 * eh / MM, 0.8, 1.03)[:, None]
        c *= (1 - ep[:, None] * np.array([0.07, 0.09, 0.09]))
        img[ys[es], xs[es]] = c.astype(np.float32)
    img = dilate(img)
    lo = down2(img); al = down2(alpha)
    rgba = np.concatenate([lin2srgb(lo), al[..., None]], -1).astype(np.float32)
    np.save(OUT + '/arm_%s_bsm_2k.npy' % t, (rgba * 255 + 0.5).astype(np.uint8))
    print('tono', t, 'listo'); del tb, img

# ---------------------------------------------------------------- normal
def dec(a): x = a[..., 0].astype(np.float64) / 255 * 2 - 1; y = a[..., 1].astype(np.float64) / 255 * 2 - 1; return x, y
tbn = np.load(W + 'tb_arm_nrm.npy')
x, y = dec(tbn); z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
NM = np.stack([x, y, z], -1).astype(np.float32); del x, y, z
for o in (1, 2):
    H = HANDS[o]; sel = H['sel']
    a = bil(tbn[..., :2], X['uv%d' % o]); tx = a[:, 0] / 255 * 2 - 1; ty = a[:, 1] / 255 * 2 - 1; tz = np.sqrt(np.clip(1 - tx * tx - ty * ty, 0, 1))
    wv = tx[:, None] * X['t%d' % o] + ty[:, None] * X['b%d' % o] + tz[:, None] * X['n%d' % o]
    nx = (wv * t3[sel]).sum(1); ny = (wv * b3[sel]).sum(1); nz = (wv * N[sel]).sum(1)
    nz = np.maximum(nz, 0.2)
    # relieve propio de los pliegues (60 %: la textura de TorsoBody ya trae los suyos)
    nx += -0.6 * H['hT']; ny += -0.6 * H['hB']
    # placa de la una: lisa
    if NAILS: nx[H['ip']] = 0; ny[H['ip']] = 0; nz[H['ip']] = 1
    v = np.stack([nx, ny, nz], 1); v /= np.linalg.norm(v, axis=1, keepdims=True)
    NM[ys[sel], xs[sel]] = v.astype(np.float32)
for sd in 'lr':
    es, eh, ehT, ehB, ep = ESEL[sd]
    v = NM[ys[es], xs[es]].astype(np.float64); v[:, 0] += -ehT; v[:, 1] += -ehB
    NM[ys[es], xs[es]] = (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)
NM = dilate(NM)
lo = down2(NM); lo /= np.maximum(np.linalg.norm(lo, axis=-1, keepdims=True), 1e-6)
nrm = np.zeros(lo.shape[:2] + (4,), np.uint8); nrm[..., 0] = np.round((lo[..., 0] * 0.5 + 0.5) * 255); nrm[..., 1] = np.round((lo[..., 1] * 0.5 + 0.5) * 255); nrm[..., 3] = 255
np.save(OUT + '/arm_nrm_2k.npy', nrm); del NM, tbn
print('normal listo')

# ---------------------------------------------------------------- SRM / TRM
srm = np.load(W + 'tb_arm_srm.npy').astype(np.float32) / 255.0
GR = np.load('/home/user/w/scan/grosor.npz')
trm_tb = np.load(W + 'tb_arm_trm.npy').astype(np.float32) / 255.0
trm = np.repeat(np.repeat(trm_tb, 2, 0), 2, 1)
for o in (1, 2):
    H = HANDS[o]; sel = H['sel']; n = len(sel)
    br = np.full(n, 0.80); ro = np.full(n, 0.66)
    mate = np.maximum(ss((H['pal'] - 0.4) / 0.4), H['tip'] * 0.8)
    br -= 0.10 * mate; ro += 0.07 * mate
    ro += 0.05 * np.clip(-H['h'] / (0.2 * MM), 0, 1)                 # adentro de los pliegues, mas mate
    ip = H['ip'] if NAILS else np.zeros(n, bool); v = H['pv'][ip].astype(float)
    fr = ss((v - 0.94) / 0.03)
    br[ip] = 0.95 - 0.15 * fr; ro[ip] = 0.36 + 0.20 * fr
    if NAILS: rim = (~ip) & (H['d'] < 0.7 * MM); ro[rim] += 0.04
    srm[ys[sel], xs[sel], 0] = br; srm[ys[sel], xs[sel], 1] = ro; srm[ys[sel], xs[sel], 2] = 0
    tr = bil(trm_tb[..., 1:2], X['uv%d' % o])[:, 0]
    # (06/12 b) grosor real (scan/grosor.py: rayo hacia adentro en la malla): dedos ~15 mm pasan el doble de luz, palma y dorso
    # (25-35 mm) menos; las membranas entre los dedos, lo que mas. El PS (x558) usa esto para el piso de translucidez de la mano
    sd_ = 'l' if o == 1 else 'r'; dq, iq = cKDTree(GR['P' + sd_]).query(P[sel], k=3); wq = 1 / (dq ** 2 + 1e-8); wq /= wq.sum(1, keepdims=True)
    th = (GR['T' + sd_][iq] * wq).sum(1)
    k = 2.0 - 1.3 * ss((th - 12 * MM) / (22 * MM)) + 0.5 * H['web'] + 0.10 * H['tip']; k = np.clip(k, 0.6, 2.6)
    if NAILS: k[ip] = 0.9
    tr = np.clip(tr * k, 0, 1)
    trm[ys[sel], xs[sel], 0] = tr; trm[ys[sel], xs[sel], 1] = tr; trm[ys[sel], xs[sel], 2] = tr
srm = dilate(srm); trm = dilate(trm)
np.save(OUT + '/arm_srm_2k.npy', (np.clip(down2(srm), 0, 1) * 255 + 0.5).astype(np.uint8))
np.save(OUT + '/arm_trm_2k.npy', (np.clip(down2(trm), 0, 1) * 255 + 0.5).astype(np.uint8))
print('srm / trm listos')
