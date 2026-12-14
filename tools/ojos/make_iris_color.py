# PES21 FX (14/12 68b8mw) - texturas de COLOR DE IRIS rehechas: eye_color_sub_00 .. 10 (Base2 del material pes_3ddf_eye).
# Agustin 14/12 00:05: "rehacer las texturas de los colores para que se apliquen mejor al sombreado, a los colores de forma mas
# natural y a reaccionar el iris sin perder el tamano de la cornea"; 00:06: "inspirate en otros modelos y juegos".
#
# Que tenian las del juego (256 x 256 DXT1, medidas): el iris visible ocupa solo ~125 px (radio 0.245 de la textura, pupila 0.088);
# traen LUZ HORNEADA (mitad de arriba a la mitad de brillo = sombra del parpado pintada, mitad de abajo aclarada), borde poligonal,
# el mismo dibujo para los 11 colores y los grises son gris puro (R = G = B).
#
# Como se arman las nuevas (como en los ojos de Unreal / MetaHuman, Unity HDRP y Reallusion: el mapa del iris es SOLO color, sin
# luz, sin sombra, sin esclerotica; pupila, limbo, sombra y caustica los pone el shader) con la anatomia del iris real:
#   - zona pupilar (de la pupila al collarete) de fibras finas, con el pigmento del centro (heterocromia central) que sale en puntas;
#   - collarete: anillo en zigzag a ~1/3 del iris, mas claro;
#   - zona ciliar: fibras radiales mas gruesas y onduladas, criptas (huecos oscuros en rombo junto al collarete), y surcos de
#     contraccion (2-3 arcos concentricos hacia afuera, mas visibles en los marrones);
#   - limbo apenas mas oscuro (el shader lo oscurece una vez: no se repite);
#   - ribete pupilar: borde fino marron oscuro alrededor de la pupila.
# Para la pupila reactiva: pupila perfectamente redonda en 0.36 del radio del iris y borde del iris en 0.245 exacto (lo que supone el
# shader fccd955f), fibras radiales continuas (al abrirse o cerrarse la pupila se estiran sin romperse) y nada horneado que gire mal.
# Color: el de cada textura del juego medido en su mitad iluminada (cada jugador conserva su color); los grises pasan a gris azulado
# con el centro apenas calido (un iris gris real no es gris puro).
# Salida: 512 x 512 (iris de ~250 px), BC7 con mips en .ftex (cabecera de la original) + PNG para mirar.
# Uso: python make_iris_color.py carpeta_ftex_originales carpeta_salida
import os, sys, zlib
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftexio

R_IRIS = 0.245      # radio del iris en UV (shader fccd955f)
R_PUP = 0.36        # pupila / iris
RHO_MAX = 1.5
NT, NR = 4096, 768
S = 512             # tamano de salida

#        nombre            centro (zona pupilar)     afuera (zona ciliar)      fibras  blanq. collar. cript. surcos manchas puntas limbo
COLORS = [
    ("00_darkbrown",  (0.152, 0.088, 0.056), (0.146, 0.090, 0.068), 0.24, 0.00, 0.07, 0.12, 0.16, 0.10, 0.08, 0.06),
    ("01_brown",      (0.226, 0.146, 0.090), (0.208, 0.140, 0.094), 0.26, 0.00, 0.08, 0.14, 0.15, 0.10, 0.09, 0.07),
    ("02_lightbrown", (0.272, 0.184, 0.104), (0.258, 0.180, 0.114), 0.28, 0.03, 0.08, 0.16, 0.13, 0.10, 0.10, 0.08),
    ("03_amber",      (0.338, 0.228, 0.102), (0.322, 0.232, 0.120), 0.28, 0.04, 0.08, 0.17, 0.10, 0.09, 0.12, 0.08),
    ("04_darkgray",   (0.160, 0.157, 0.150), (0.142, 0.154, 0.166), 0.34, 0.14, 0.09, 0.24, 0.05, 0.08, 0.06, 0.13),
    ("05_gray",       (0.226, 0.221, 0.208), (0.204, 0.221, 0.238), 0.36, 0.16, 0.10, 0.26, 0.05, 0.08, 0.06, 0.14),
    ("06_lightgray",  (0.288, 0.283, 0.264), (0.258, 0.279, 0.296), 0.38, 0.17, 0.10, 0.27, 0.04, 0.08, 0.06, 0.15),
    ("07_blue",       (0.250, 0.300, 0.312), (0.222, 0.308, 0.352), 0.40, 0.18, 0.11, 0.28, 0.04, 0.08, 0.06, 0.17),
    ("08_hazel",      (0.322, 0.210, 0.070), (0.272, 0.276, 0.132), 0.32, 0.08, 0.08, 0.22, 0.07, 0.09, 0.19, 0.12),
    ("09_green",      (0.288, 0.236, 0.118), (0.268, 0.286, 0.172), 0.34, 0.10, 0.09, 0.24, 0.06, 0.08, 0.15, 0.13),
    ("10_violet",     (0.236, 0.240, 0.272), (0.260, 0.268, 0.316), 0.38, 0.16, 0.10, 0.26, 0.04, 0.08, 0.06, 0.15),
]


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def bandnoise(rng, kt0, kts, krs, kr0=0.0):
    """ruido periodico en polares (filas = radio, columnas = angulo) con el espectro pedido: kt ciclos por vuelta, kr ciclos en RHO_MAX"""
    w = rng.standard_normal((NR, NT)).astype(np.float32)
    F = np.fft.rfft2(w)
    kt = np.fft.rfftfreq(NT, 1.0 / NT)[None, :]
    kr = np.abs(np.fft.fftfreq(NR, 1.0 / NR))[:, None]
    H = np.exp(-((kt - kt0) / kts) ** 2) * np.exp(-((kr - kr0) / krs) ** 2)
    n = np.fft.irfft2(F * H, s=(NR, NT)).astype(np.float32)
    return n / (n.std() + 1e-9)


def shift_theta(a, sh):
    """a(rho, theta + sh) con interpolacion lineal (sh en columnas, puede variar por pixel)"""
    j = np.arange(NT, dtype=np.float32)[None, :] + sh
    j0 = np.floor(j).astype(np.int64); f = (j - j0).astype(np.float32)
    rows = np.arange(NR)[:, None]
    return a[rows, j0 % NT] * (1 - f) + a[rows, (j0 + 1) % NT] * f


def make_polar(spec, seed):
    name, c_in, c_out, cf, ds, cc, cd, cfu, mott, spread, lim = spec
    rng = np.random.default_rng(seed)
    rho = (np.arange(NR, dtype=np.float32) + 0.5)[:, None] / NR * RHO_MAX
    th = (np.arange(NT, dtype=np.float32) + 0.5)[None, :] / NT * 2 * np.pi
    c_in = np.array(c_in, np.float32); c_out = np.array(c_out, np.float32)

    # ondulacion suave de las fibras (no son rayos de bicicleta): desvio de pocos grados, lento a lo largo del radio
    warp = bandnoise(rng, 0, 8, 3.0) * 9.0 + bandnoise(rng, 0, 26, 7.0) * 4.5
    # fibras = suma fractal de ruidos estirados a lo largo del radio (de haces anchos a hebras finas; las finas son mas cortas).
    # Sin una frecuencia dominante: un iris real no tiene un numero fijo de rayos.
    def fractal(octs, wk):
        acc = np.zeros((NR, NT), np.float32); tot = 0.0
        for (k0, krs, amp) in octs:
            acc += amp * shift_theta(bandnoise(rng, k0, 0.5 * k0, krs), warp * wk); tot += amp * amp
        return acc / np.sqrt(tot)
    f_cil = fractal([(20, 3.0, 0.40), (48, 4.0, 0.65), (100, 6.0, 1.0), (200, 9.0, 0.95), (360, 14.0, 0.70)], 1.0)
    f_pup = fractal([(60, 6.0, 0.5), (130, 9.0, 0.9), (260, 13.0, 1.0), (460, 18.0, 0.7)], 0.5)
    n_fine = shift_theta(bandnoise(rng, 230, 110, 8.0), warp)
    n_bund = shift_theta(bandnoise(rng, 14, 9, 2.0), warp)
    n_mott = bandnoise(rng, 0, 9, 7) * 0.7 + bandnoise(rng, 0, 40, 30) * 0.3
    n_grain = bandnoise(rng, 0, 700, 200)
    n_streak = shift_theta(bandnoise(rng, 26, 16, 1.6), warp) * 0.7 + shift_theta(bandnoise(rng, 80, 40, 2.5), warp) * 0.5
    # collarete en zigzag, mas marcado en unos tramos que en otros
    n_col = bandnoise(rng, 0, 10, 0.01)[0:1, :] * 0.6 + bandnoise(rng, 30, 14, 0.01)[0:1, :] * 0.4
    col_amp = 0.35 + 0.65 * smooth(-0.8, 0.9, bandnoise(rng, 0, 5, 0.01)[0:1, :])
    rho_c = R_PUP + (1 - R_PUP) * (0.29 + 0.04 * n_col)                       # ~0.55
    pupz = 1 - smooth(-0.035, 0.035, rho - rho_c)                             # 1 = zona pupilar
    strand = np.tanh(0.8 * (f_cil * (1 - pupz) + 0.6 * f_pup * pupz)) * 0.5 + 0.5

    # criptas (huecos en rombo junto al collarete, bordes irregulares)
    crypt = np.zeros((NR, NT), np.float32); rim = np.zeros((NR, NT), np.float32)
    for _ in range(int(rng.integers(16, 26))):
        t0 = rng.uniform(0, 2 * np.pi); j0 = int(t0 / (2 * np.pi) * NT)
        rc = float(rho_c[0, j0 % NT]); r0 = rc + 0.03 + 0.24 * rng.uniform(0, 1) ** 1.6
        a = rng.uniform(0.010, 0.024) * (0.7 + 0.6 * (r0 - rc) / 0.27); b = rng.uniform(0.045, 0.11)
        dth = (th - t0 + np.pi) % (2 * np.pi) - np.pi
        sel_r = (np.abs(rho[:, 0] - r0) < b * 1.6)
        sel_t = (np.abs(dth[0]) * r0 < a * 1.8)
        if not sel_r.any() or not sel_t.any(): continue
        rr = rho[sel_r][:, :1]; tt = dth[:, sel_t]
        d = (np.abs(tt) * r0 / a) ** 1.3 + (np.abs(rr - r0) / b) ** 1.3 + 0.30 * n_fine[np.ix_(sel_r, sel_t)]
        dep = smooth(0.0, 0.8, 1 - d) * rng.uniform(0.45, 0.9)
        sub = crypt[np.ix_(sel_r, sel_t)]; crypt[np.ix_(sel_r, sel_t)] = np.maximum(sub, dep)
        rm = np.exp(-((d - 1.05) / 0.22) ** 2) * 0.5
        sub = rim[np.ix_(sel_r, sel_t)]; rim[np.ix_(sel_r, sel_t)] = np.maximum(sub, rm)

    # surcos de contraccion: arcos concentricos cortados
    fur = np.zeros((NR, NT), np.float32)
    for k, r0 in enumerate((0.72, 0.81, 0.895)):
        wob = bandnoise(rng, 0, 5, 0.01)[0:1, :] * 0.012
        msk = smooth(-0.2, 0.7, bandnoise(rng, 0, 4, 0.01)[0:1, :])
        fur = np.maximum(fur, np.exp(-((rho - r0 - wob) / 0.022) ** 2) * msk * (0.6 + 0.4 * k / 2))

    # color de fondo: del centro hacia afuera, con el pigmento del centro saliendo en puntas a lo largo de las fibras
    edge = rho_c - 0.03 + spread * (0.6 + 0.5 * np.clip(n_streak, -1.6, 1.6))
    w_in = 1 - smooth(0.0, 1.0, (rho - edge) / (0.16 + 0.9 * spread))
    w_in = w_in * (0.90 + 0.10 * smooth(0.2, 0.8, strand))
    ground = c_out[None, None, :] * (1 - w_in[..., None]) + c_in[None, None, :] * w_in[..., None]

    # perfil radial: mas grueso (claro) en el collarete, algo mas oscuro junto a la pupila y hacia el limbo
    prof = 1.0 - 0.10 * smooth(rho_c + 0.05, 1.0, rho) - 0.14 * (1 - smooth(R_PUP, R_PUP + 0.09, rho))
    crest = np.exp(-((rho - rho_c) / 0.022) ** 2) * (0.35 + 0.65 * strand) * col_amp
    zone = smooth(R_PUP - 0.01, R_PUP + 0.05, rho)
    hazy = 1 - 0.80 * smooth(0.90, 1.02, rho)                                  # hacia el limbo el dibujo se vela (cornea / esclerotica encima)
    det = zone * hazy
    tone = prof * (1 + cf * (strand - 0.5) * 2.0 * det * (0.55 + 0.45 * (1 - pupz)))
    tone = tone * (1 + mott * 0.55 * n_mott * det) * (1 + 0.035 * n_grain * zone)
    tone = tone * (1 - cd * 2.1 * crypt * det) * (1 - cfu * fur * det) + cc * crest * det + 0.05 * rim * det * (cd / 0.2)
    col = ground * np.clip(tone, 0.05, 3.0)[..., None]
    # las fibras de un ojo claro son blanquecinas (colageno) sobre un fondo mas saturado
    if ds > 0:
        lum = (col @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
        wht = lum * np.array([1.02, 1.02, 1.0], np.float32)
        kf = (ds * smooth(0.5, 0.95, strand) * det * (1 - 0.6 * w_in))[..., None]
        col = col * (1 - kf) + wht * 1.06 * kf
    # limbo: apenas mas oscuro y mas gris azulado (una sola vez; el shader hace el resto)
    lk = smooth(0.84, 1.0, rho)
    col = col * (1 - lim * lk)[..., None]
    lumo = float(c_out @ np.array([0.2126, 0.7152, 0.0722], np.float32))
    c_lim = c_out * 0.55 + np.array([0.9, 1.0, 1.08], np.float32) * lumo * 0.25
    kl = (smooth(0.92, 1.06, rho) * 0.55)[..., None]
    col = col * (1 - kl) + c_lim[None, None, :] * (1 - lim) * kl
    # fuera del iris (se ve solo en la mezcla del borde): color del limbo que baja parejo
    ko = smooth(0.99, 1.10, rho)[..., None]
    col = col * (1 - ko) + (c_lim * (1 - lim) * 0.92)[None, None, :] * ko
    # ribete pupilar (borde fino marron oscuro, festoneado) y pupila
    ruffw = 0.011 + 0.005 * n_col * np.sin(th * 23 + 2.0 * n_col) + 0.004 * n_fine[NR // 3:NR // 3 + 1, :]
    ruff = smooth(R_PUP - 0.004, R_PUP + 0.004, rho) * (1 - smooth(R_PUP + ruffw - 0.006, R_PUP + ruffw + 0.006, rho))
    c_ruff = np.minimum(c_in * 0.30, np.array([0.10, 0.06, 0.04], np.float32)) + np.array([0.02, 0.012, 0.008], np.float32)
    col = col * (1 - 0.7 * ruff[..., None]) + c_ruff[None, None, :] * 0.7 * ruff[..., None]
    pup = 1 - smooth(R_PUP - 0.012, R_PUP + 0.004, rho)
    col = col * (1 - pup[..., None])
    return np.clip(col, 0, 1)


def polar_to_cart(pol, size, ss=2):
    n = size * ss
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    u = xx / n - 0.5; v = yy / n - 0.5
    rho = np.hypot(u, v) / R_IRIS
    th = np.arctan2(v, u) % (2 * np.pi)
    fr = np.clip(rho / RHO_MAX * NR - 0.5, 0, NR - 1.001); ft = (th / (2 * np.pi) * NT - 0.5) % NT
    r0 = np.floor(fr).astype(np.int64); t0 = np.floor(ft).astype(np.int64); a = (fr - r0)[..., None]; b = (ft - t0)[..., None]
    t1 = (t0 + 1) % NT; r1 = np.minimum(r0 + 1, NR - 1)
    img = (pol[r0, t0] * (1 - a) + pol[r1, t0] * a) * (1 - b) + (pol[r0, t1] * (1 - a) + pol[r1, t1] * a) * b
    img = img.reshape(size, ss, size, ss, 3).mean((1, 3))
    return img


if __name__ == "__main__":
    src, out = sys.argv[1:3]
    os.makedirs(os.path.join(out, "png"), exist_ok=True); os.makedirs(os.path.join(out, "ftex"), exist_ok=True)
    only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    for i, spec in enumerate(COLORS):
        name = "eye_color_sub_" + spec[0]
        if only and spec[0][:2] not in only: continue
        pol = make_polar(spec, 9100 + 37 * i)
        img = polar_to_cart(pol, S)
        rng = np.random.default_rng(5 + i)
        q = np.clip(img * 255 + rng.uniform(-0.5, 0.5, img.shape), 0, 255).round().astype(np.uint8)   # tramado: sin bandas en lo oscuro
        rgba = np.concatenate([q, np.full((S, S, 1), 255, np.uint8)], -1)
        Image.fromarray(q).save(os.path.join(out, "png", name + ".png"))
        tp = os.path.join(src, name + ".ftex")
        if os.path.exists(tp):
            tpl, _ = ftexio.load(tp)
            tpl.header[19] = 1                       # como las ftex BC7 del juego (texturas propias de las caras)
            dst = os.path.join(out, "ftex", name + ".ftex")
            ftexio.save(tpl, rgba, dst, fmt=11, mipcount=8)
            chk, back = ftexio.load(dst)
            err = np.abs(back[..., :3].astype(int) - q.astype(int)).mean()
            print("%s  %d B  crc %08X  mips %d  error BC7 medio %.2f / 255" % (name, os.path.getsize(dst), zlib.crc32(open(dst, "rb").read()), chk.mipCount, err))
        else:
            print(name, "sin ftex original (solo PNG)")
