# PES21 FX (14/12 68b8mw) - texturas de COLOR DE IRIS rehechas: eye_color_sub_00 .. 10 (Base2 del material pes_3ddf_eye).
# Agustin 14/12 00:05: "rehacer las texturas de los colores para que se apliquen mejor al sombreado, a los colores de forma mas
# natural y a reaccionar el iris sin perder el tamano de la cornea". 00:22, sobre la primera version (dibujada desde cero):
# "le falta detalle y me gusta como plasma la original la textura"; 00:24: "el color un poco mas real para cada uno".
# Esta version PARTE DE LA TEXTURA ORIGINAL de cada color (su dibujo fotografico: la red del collarete, las fibras, las manchas) y:
#   1. le saca la LUZ PINTADA: las del juego traen la mitad de arriba a ~0.45 del brillo (sombra del parpado horneada) y la de
#      abajo aclarada. Las 11 texturas del juego son EL MISMO dibujo con otro color (correlacion 0.9), asi que la sombra pintada es
#      una sola: se mide una vez con las 11 (mapa suave S) y se divide; el dibujo no se toca.
#      La luz, la sombra del parpado, el limbo y la media luna los pone el shader (fccd955f) segun de donde viene la luz de verdad
#      (como en los ojos de Unreal / MetaHuman, Unity HDRP y Reallusion: el mapa del iris es solo color).
#      Como el dibujo es comun, tambien se limpia el ruido de bloques del DXT1 (que al aclarar la mitad oscura se veria el doble):
#      el dibujo de cada color = dibujo comun promediado entre las 11 + lo propio de ese color apenas suavizado.
#   2. la lleva de 256 a 1024 (iris de ~125 px a ~500 px) y le suma el detalle que a 256 no entraba: nitidez del dibujo original
#      (la red del collarete y las fibras quedan definidas) + hebras finas radiales y grano del estroma, mas fuertes donde el
#      original tiene dibujo y casi nada donde es liso. Capas semitransparentes una sobre otra, como pinta un iris un ocularista
#      (Lefohn et al., "An Ocularist's Approach to Human Iris Synthesis": 12 capas un marron, 30 un verde, 50 un celeste).
#   3. COLOR mas real por tipo (tabla COLOR): el tono de cada zona se lleva al de un iris real de ese color (centro = zona pupilar,
#      afuera = zona ciliar) multiplicando, sin tocar el dibujo: marrones mas calidos (el del juego tira a morado), celeste menos
#      verdoso, verde con el verde por encima del rojo y el centro ambar, avellana de ambar a verde musgo, grises azulados.
#   4. pupila perfectamente redonda del MISMO tamano que la original (medido en cada textura) con ribete pupilar fino, y sin el
#      borde poligonal de afuera: la pupila reactiva abre y cierra sin que cambie el tamano del iris ni de la cornea.
#   5. BC7 en lugar de DXT1 (sin escalones en lo oscuro).
# Uso: python make_iris_color.py carpeta_ftex_originales carpeta_salida [00,07,...]
import os, sys, zlib
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftexio

R_IRIS = 0.245      # radio del iris en UV (shader fccd955f)
RHO_MAX = 2.0       # hasta donde se trabaja en polares (en radios de iris)
RHO_FOLD = 1.62     # mas afuera la original es el borde poligonal: se repite hacia adentro (no se ve en el juego)
NT, NR = 4096, 1024
S = 1024            # tamano de salida
LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)
NAMES = ["00_darkbrown", "01_brown", "02_lightbrown", "03_amber", "04_darkgray", "05_gray", "06_lightgray", "07_blue", "08_hazel",
         "09_green", "10_violet"]
#   nombre: (detalle fino, tono del centro, tono de afuera, brillo, cuanto del tono nuevo)  - tonos = proporcion R G B (el brillo sale
#   de la textura original sin la luz pintada, por 'brillo')
COLOR = {
    "00_darkbrown":  (0.85, (0.60, 0.330, 0.165), (0.56, 0.330, 0.200), 1.10, 0.85),   # chocolate (el del juego tira a morado)
    "01_brown":      (0.90, (0.62, 0.370, 0.170), (0.58, 0.365, 0.200), 1.05, 0.85),
    "02_lightbrown": (0.95, (0.64, 0.410, 0.180), (0.60, 0.405, 0.215), 1.04, 0.85),   # miel
    "03_amber":      (0.95, (0.68, 0.440, 0.140), (0.66, 0.455, 0.185), 1.04, 0.85),   # dorado / cobre
    "04_darkgray":   (1.10, (0.40, 0.400, 0.385), (0.365, 0.385, 0.410), 1.00, 0.90),   # gris pizarra apenas azulado, centro apenas calido
    "05_gray":       (1.15, (0.41, 0.405, 0.380), (0.370, 0.390, 0.410), 1.00, 0.90),
    "06_lightgray":  (1.20, (0.42, 0.410, 0.375), (0.375, 0.395, 0.410), 1.00, 0.90),
    "07_blue":       (1.25, (0.40, 0.430, 0.450), (0.30, 0.410, 0.520), 1.04, 0.85),   # azul acero, centro gris claro (el del juego tira a verde petroleo)
    "08_hazel":      (1.05, (0.62, 0.400, 0.140), (0.47, 0.440, 0.200), 0.98, 0.80),   # ambar en el centro, oliva afuera
    "09_green":      (1.10, (0.55, 0.450, 0.200), (0.40, 0.455, 0.290), 1.00, 0.80),   # verde gris con el centro ambar
    "10_violet":     (0.90, (0.39, 0.385, 0.450), (0.365, 0.360, 0.480), 0.96, 0.65),   # gris azulado tirando a violeta (el color no existe: suave)
}


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def gblur(a, sr, st):
    """desenfoque gaussiano en polares: filas = radio (reflejado en los bordes), columnas = angulo (periodico)"""
    pad = int(3 * sr) + 1
    b = np.concatenate([a[pad:0:-1], a, a[-2:-pad - 2:-1]], 0) if sr > 0 else a
    F = np.fft.rfft2(b, axes=(0, 1))
    kr = np.fft.fftfreq(b.shape[0])[:, None]; kt = np.fft.rfftfreq(b.shape[1])[None, :]
    H = np.exp(-2 * (np.pi ** 2) * ((sr * kr) ** 2 + (st * kt) ** 2)).astype(np.float32)
    if a.ndim == 3: H = H[..., None]
    o = np.fft.irfft2(F * H, s=b.shape[:2], axes=(0, 1)).astype(np.float32)
    return o[pad:pad + a.shape[0]] if sr > 0 else o


def bandnoise(rng, kt0, kts, krs):
    """ruido periodico en polares con el espectro pedido: kt ciclos por vuelta, kr ciclos en RHO_MAX"""
    w = rng.standard_normal((NR, NT)).astype(np.float32)
    F = np.fft.rfft2(w)
    kt = np.fft.rfftfreq(NT, 1.0 / NT)[None, :]
    kr = np.abs(np.fft.fftfreq(NR, 1.0 / NR))[:, None]
    n = np.fft.irfft2(F * (np.exp(-((kt - kt0) / kts) ** 2) * np.exp(-(kr / krs) ** 2)), s=(NR, NT)).astype(np.float32)
    return n / (n.std() + 1e-9)


def shift_theta(a, sh):
    j = np.arange(NT, dtype=np.float32)[None, :] + sh
    j0 = np.floor(j).astype(np.int64); f = (j - j0).astype(np.float32)
    rows = np.arange(NR)[:, None]
    return a[rows, j0 % NT] * (1 - f) + a[rows, (j0 + 1) % NT] * f


def to_polar(img):
    """textura del juego (HxWx3 0..1) -> polares [NR, NT, 3] (ampliacion Lanczos x4 + bilineal)"""
    n = img.shape[0]; up = 4
    big = np.asarray(Image.fromarray((img * 255 + 0.5).astype(np.uint8)).resize((n * up, n * up), Image.LANCZOS)).astype(np.float32) / 255
    rho = (np.arange(NR, dtype=np.float32) + 0.5)[:, None] / NR * RHO_MAX; th = (np.arange(NT, dtype=np.float32) + 0.5)[None, :] / NT * 2 * np.pi
    x = np.clip((0.5 + rho * R_IRIS * np.cos(th)) * n * up - 0.5, 0, n * up - 1.001)
    y = np.clip((0.5 + rho * R_IRIS * np.sin(th)) * n * up - 0.5, 0, n * up - 1.001)
    x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64); a = (x - x0)[..., None]; b = (y - y0)[..., None]
    return (big[y0, x0] * (1 - a) + big[y0, x0 + 1] * a) * (1 - b) + (big[y0 + 1, x0] * (1 - a) + big[y0 + 1, x0 + 1] * a) * b


def polar_to_cart(pol, size, ss=2):
    n = size * ss
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    u = xx / n - 0.5; v = yy / n - 0.5
    rho = np.hypot(u, v) / R_IRIS
    w = RHO_FOLD - 1.22                                                    # afuera se repite el anillo 1.22 .. 1.62 ida y vuelta
    t = np.maximum(rho - RHO_FOLD, 0) / w; tri = np.abs((t % 2.0) - 1.0)   # 1 en el doblez, baja a 0 y vuelve
    rho = np.where(rho > RHO_FOLD, 1.22 + w * tri, rho)
    th = np.arctan2(v, u) % (2 * np.pi)
    fr = np.clip(rho / RHO_MAX * NR - 0.5, 0, NR - 1.001); ft = (th / (2 * np.pi) * NT - 0.5) % NT
    r0 = np.floor(fr).astype(np.int64); t0 = np.floor(ft).astype(np.int64); a = (fr - r0)[..., None]; b = (ft - t0)[..., None]
    t1 = (t0 + 1) % NT; r1 = np.minimum(r0 + 1, NR - 1)
    img = (pol[r0, t0] * (1 - a) + pol[r1, t0] * a) * (1 - b) + (pol[r0, t1] * (1 - a) + pol[r1, t1] * a) * b
    return img.reshape(size, ss, size, ss, 3).mean((1, 3))


def gb2(a, sg):
    """desenfoque gaussiano en la textura (pixeles)"""
    F = np.fft.rfft2(a, axes=(0, 1))
    ky = np.fft.fftfreq(a.shape[0])[:, None]; kx = np.fft.rfftfreq(a.shape[1])[None, :]
    H = np.exp(-2 * (np.pi ** 2) * sg * sg * (kx * kx + ky * ky)).astype(np.float32)
    if a.ndim == 3: H = H[..., None]
    return np.fft.irfft2(F * H, s=a.shape[:2], axes=(0, 1)).astype(np.float32)


SHADE_KEEP = 0.40    # (14/12 00:59, Agustin: "un poco de esa sombra pintada no esta mal, lo hace ver mas realista") parte de la luz pintada que queda
EDGE_A, EDGE_B = 0.74, 0.96   # (01:00, "en el original el detalle se va perdiendo en los bordes") el iris que se ve termina en 0.87
R_PUP = 0.375       # borde de la pupila de las originales, en radios de iris (0.092 UV; es el mismo en las 11)


def clean_all(imgs):
    """imgs: {nombre: HxWx3 0..1} las 11 originales. Devuelve {nombre: imagen sin la luz pintada y sin ruido de bloques}, S."""
    n = next(iter(imgs.values())).shape[0]
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    u = xx / n - 0.5; v = yy / n - 0.5; r = np.hypot(u, v)
    ann = (r > 0.105) & (r < 0.300)                                       # hasta pasado el limbo (el iris termina en 0.245)
    # mapa de la luz pintada: brillo de cada pixel contra el de su anillo en la parte iluminada (abajo), mediana de las 11
    rat = []
    for im in imgs.values():
        L = im @ LUM; ref = np.ones_like(L)
        for a in np.arange(0.100, 0.304, 0.004):
            m = (r >= a) & (r < a + 0.004); ref[m] = L[m & (v > 0.05)].mean()
        rat.append(L / np.maximum(ref, 1e-4))
    rat = np.median(np.array(rat), 0) * ann
    def nc(sg): return gb2(rat, sg) / np.maximum(gb2(ann.astype(np.float32), sg), 1e-3), gb2(ann.astype(np.float32), sg)
    s5, w5 = nc(4.0 * n / 256); s20, _ = nc(16.0 * n / 256)
    w = np.clip(w5 / 0.25, 0, 1)
    Smap = np.clip(s5 * w + s20 * (1 - w), 0.36, 1.25)
    edge = smooth(R_PUP * R_IRIS - 0.004, R_PUP * R_IRIS + 0.012, r)      # la pupila no se toca
    Smap = 1 + (Smap - 1) * edge
    # dibujo (contraste local de la luminancia) de cada una ya sin la luz pintada, y dibujo comun
    d = {}; lo = {}; st = {}
    for k, im in imgs.items():
        L = np.maximum((im @ LUM) / Smap, 1e-4)
        lo[k] = np.maximum(gb2(L, 3.0 * n / 256), 1e-4); d[k] = L / lo[k] - 1; st[k] = float(d[k][ann].std())
    good = [k for k in imgs if k[:2] not in ("01", "08")]                 # 01 y 08 traen manchas propias: no entran al promedio
    Dbar = np.mean([d[k] / st[k] for k in good], 0)
    out = {}
    for k, im in imgs.items():
        a = float((d[k][ann] * Dbar[ann]).sum() / (Dbar[ann] ** 2).sum())
        res = d[k] - a * Dbar
        dn = a * Dbar + 0.85 * gb2(res, 0.8 * n / 256)                    # lo propio, apenas suavizado (ahi vive el ruido de bloques)
        Lnew = lo[k] * (1 + dn)
        imd = im / Smap[..., None]
        chroma = gb2(imd, 1.5 * n / 256) / np.maximum(gb2(imd @ LUM, 1.5 * n / 256), 1e-4)[..., None]
        wz = smooth(R_PUP * R_IRIS + 0.002, R_PUP * R_IRIS + 0.016, r)[..., None]
        out[k] = np.clip(imd * (1 - wz) + chroma * Lnew[..., None] * wz, 0, 1)
    return out, Smap


def remake(img, name, seed, info=None):
    amt, t_in, t_out, bri, kcol = COLOR[name]
    rng = np.random.default_rng(seed)
    P = to_polar(img)
    rho = (np.arange(NR, dtype=np.float32) + 0.5)[:, None] / NR * RHO_MAX
    rr = rho[:, 0]
    L = P @ LUM
    rp = R_PUP
    # --- 2. color mas real: el tono medio de la zona pupilar y de la ciliar se lleva al de la tabla (ganancia por canal que cambia
    #        con el radio; el dibujo y sus manchas de color quedan)
    def zone_mean(a, b): return P[(rr > a) & (rr < b)].reshape(-1, 3).mean(0)
    m_in = zone_mean(rp + 0.04, rp + 0.20); m_out = zone_mean(0.62, 0.95)
    def want(m, t):
        t = np.array(t, np.float32); t = t / float(t @ LUM) * float(m @ LUM) * bri
        return 1 + (t / np.maximum(m, 1e-4) - 1) * kcol
    g_in = want(m_in, t_in); g_out = want(m_out, t_out)
    wz = smooth(rp + 0.10, 0.62, rho)[..., None]
    P = P * (g_in[None, None, :] * (1 - wz) + g_out[None, None, :] * wz)
    L = P @ LUM
    # --- 3. nitidez del dibujo original (2 escalas: 1 px y 3 px de la textura de 256) y contraste local
    px_r = (1 / 256.0) / R_IRIS / RHO_MAX * NR                            # 1 px de la original en filas
    px_t = (1 / 256.0) / (0.65 * R_IRIS) / (2 * np.pi) * NT               # y en columnas (a 0.65 del radio del iris)
    b1 = gblur(P, 0.9 * px_r, 0.9 * px_t); b3 = gblur(P, 3.0 * px_r, 3.0 * px_t)
    zone = smooth(rp + 0.005, rp + 0.06, rho)
    efade = 1 - 0.70 * smooth(EDGE_A, EDGE_B, rho)                         # hacia el borde el detalle se pierde, como en la original
    P = P + (0.75 * (P - b1) + 0.35 * (b1 - b3)) * (zone * efade)[..., None]
    # --- 4. detalle que a 256 no entraba, guiado por el dibujo original (donde hay fibras se suman hebras; donde es liso, casi nada)
    Lb = np.maximum(gblur(L, 2.5 * px_r, 2.5 * px_t), 1e-4)
    env = np.sqrt(np.maximum(gblur((L / Lb - 1) ** 2, 5 * px_r, 5 * px_t), 0))        # contraste local del original
    env = np.clip(env / (np.median(env[(rr > rp + 0.1) & (rr < 1.0)]) + 1e-6), 0.35, 2.2)
    warp = bandnoise(rng, 0, 8, 3.0) * 8.0 + bandnoise(rng, 0, 26, 8.0) * 5.0 + bandnoise(rng, 0, 70, 20.0) * 2.5
    fine = np.zeros((NR, NT), np.float32); tot = 0.0
    for (k0, krs, a) in ((120, 10.0, 0.8), (210, 16.0, 1.0), (360, 26.0, 0.8), (600, 40.0, 0.45)):    # hebras radiales finas, onduladas
        fine += a * shift_theta(bandnoise(rng, k0, 0.5 * k0, krs), warp); tot += a * a
    fine /= np.sqrt(tot)
    clump = np.clip(0.75 + 0.45 * bandnoise(rng, 0, 14, 4.0), 0.15, 1.5)   # por zonas: mechones con mas hebras y zonas lisas
    lace = bandnoise(rng, 0, 420, 90.0)                                    # red fina sin direccion (estroma) junto al collarete
    grain = bandnoise(rng, 0, 1400, 320.0)
    colz = np.exp(-((rho - (rp + 0.20)) / 0.14) ** 2)                      # zona del collarete
    limb = 1 - 0.7 * smooth(0.90, 1.05, rho)                               # hacia el limbo el dibujo se vela
    # surcos de contraccion: 3 o 4 arcos finos concentricos en la zona ciliar (se ven en casi todo iris real, mas en los oscuros)
    ph = rho * 8.5 + 0.35 * bandnoise(rng, 0, 5, 2.0)
    fur = np.exp(-((ph % 1.0) - 0.5) ** 2 / 0.012) * smooth(0.58, 0.68, rho) * (1 - smooth(0.88, 0.96, rho)) * smooth(-0.2, 0.9, bandnoise(rng, 0, 4, 1.5))
    det = (0.085 * fine * clump * (0.45 + 0.55 * env) + 0.06 * lace * colz * env + 0.020 * grain - 0.045 * fur) * amt * zone * limb * efade
    # las hebras claras tiran a blanquecinas y los huecos al color saturado del fondo (capas semitransparentes)
    Lp = (P @ LUM)[..., None]
    up_ = np.clip(det, 0, None)[..., None]; dn = np.clip(-det, 0, None)[..., None]
    P = P * (1 - 0.9 * dn) + (0.55 * P + 0.45 * Lp) * 1.9 * up_
    # borde difuminado: el dibujo se va velando hacia el limbo (no termina en un corte nitido)
    soft = gblur(P, 2.2 * px_r, 2.2 * px_t)
    P = P + (soft - P) * (0.60 * smooth(EDGE_A + 0.04, EDGE_B + 0.06, rho))[..., None]
    # --- 5. pupila redonda del mismo tamano + ribete pupilar
    n_r = bandnoise(rng, 0, 40, 0.01)[0:1, :]
    ruffw = 0.010 + 0.004 * n_r
    ruff = smooth(rp - 0.004, rp + 0.006, rho) * (1 - smooth(rp + 0.012 + ruffw - 0.006, rp + 0.012 + ruffw + 0.006, rho))
    c_in = zone_mean(rp + 0.05, rp + 0.15)
    c_ruff = np.minimum(c_in * 0.30, np.array([0.10, 0.06, 0.04], np.float32)) + np.array([0.015, 0.009, 0.006], np.float32)
    P = P * (1 - 0.6 * ruff[..., None]) + c_ruff[None, None, :] * 0.6 * ruff[..., None]
    pup = 1 - smooth(rp - 0.014, rp + 0.012, rho)
    P = P * (1 - pup[..., None])
    if info is not None: info.update(rp=rp, m_in=m_in, m_out=m_out, n_in=m_in * g_in, n_out=m_out * g_out)
    return np.clip(P, 0, 1)


if __name__ == "__main__":
    src, out = sys.argv[1:3]
    os.makedirs(os.path.join(out, "png"), exist_ok=True); os.makedirs(os.path.join(out, "ftex"), exist_ok=True)
    only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    tpls = {}; imgs = {}
    for nm in NAMES:
        tpls[nm], rgba0 = ftexio.load(os.path.join(src, "eye_color_sub_" + nm + ".ftex"))
        imgs[nm] = rgba0[..., :3].astype(np.float32) / 255
    clean, Smap = clean_all(imgs)
    Image.fromarray(np.clip(Smap * 200, 0, 255).astype(np.uint8)).save(os.path.join(out, "png", "_luz_pintada_que_se_saca.png"))
    print("luz pintada: de x%.2f a x%.2f" % (Smap.min(), Smap.max()))
    for i, nm in enumerate(NAMES):
        name = "eye_color_sub_" + nm
        if only and nm[:2] not in only: continue
        tpl = tpls[nm]; info = {}
        pol = remake(clean[nm] * (Smap ** SHADE_KEEP)[..., None], nm, 9100 + 37 * i, info)
        img = polar_to_cart(pol, S)
        rng = np.random.default_rng(5 + i)
        q = np.clip(img * 255 + rng.uniform(-0.5, 0.5, img.shape), 0, 255).round().astype(np.uint8)   # tramado: sin bandas en lo oscuro
        rgba = np.concatenate([q, np.full((S, S, 1), 255, np.uint8)], -1)
        Image.fromarray(q).save(os.path.join(out, "png", name + ".png"))
        tpl.header[19] = 1                           # como las ftex BC7 del juego (texturas propias de las caras)
        dst = os.path.join(out, "ftex", name + ".ftex")
        ftexio.save(tpl, rgba, dst, fmt=11, mipcount=9)
        chk, back = ftexio.load(dst)
        err = np.abs(back[..., :3].astype(int) - q.astype(int)).mean()
        f3 = lambda c: "(%.3f %.3f %.3f)" % tuple(c)
        print("%s  %d B  crc %08X  mips %d  afuera %s -> %s  centro %s -> %s  BC7 %.2f" % (
            name, os.path.getsize(dst), zlib.crc32(open(dst, "rb").read()), chk.mipCount,
            f3(info["m_out"]), f3(info["n_out"]), f3(info["m_in"]), f3(info["n_in"]), err))
