# PES21 FX (14/12 68b8mw) - texturas del GLOBO DEL OJO rehechas sobre las del juego (Agustin 14/12 00:04: "dale hace esos tres cambios"):
#   hgm   cm_eye1_lens_hgm      altura de la cornea (LensHeight, t5 del shader del ojo fccd955f: paralaje + mascara iris / blanco)
#   bsm   cm_eyes0_def_bsm      color del globo (lo blanco, las venas, los lagrimales)
#   nrm   cm_eyes0_v00_def_nrm  normal del globo (la taza del iris y el relieve de las venas)
#   occ   eye_occlusion_alp / EyeOcclusion00..03   sombra de los parpados sobre el ojo (malla de oclusion, solo alfa)
# Regla de modelado de Agustin (13/12): el detalle va en textura, la malla del ojo (eye.fmdl) no se toca.
# Se mantiene lo que el juego necesita igual: medidas (el iris cruza la mitad de la mascara en el mismo radio), canales y sentido de la
# normal (R = 1, G = y, A = x; x = -dh/du, y = +dh/dv con v hacia abajo), rango del alfa de la oclusion.
# Uso:
#   python make_eye_textures.py hgm|bsm|nrm  carpeta_ftex_originales  carpeta_salida
#   python make_eye_textures.py occ  carpeta_o_ftex_de_entrada  carpeta_salida      (recorre subcarpetas: sirve para las 2769 de las caras)
import os, sys, zlib
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftexio

LUM = np.array([0.2126, 0.7152, 0.0722], np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def gb(a, sg):
    """desenfoque gaussiano (pixeles), bordes reflejados"""
    if sg <= 0: return a
    p = int(3 * sg) + 1
    pad = [(p, p), (p, p)] + [(0, 0)] * (a.ndim - 2)
    b = np.pad(a, pad, mode="reflect")
    F = np.fft.rfft2(b, axes=(0, 1))
    ky = np.fft.fftfreq(b.shape[0])[:, None]; kx = np.fft.rfftfreq(b.shape[1])[None, :]
    H = np.exp(-2 * (np.pi ** 2) * sg * sg * (kx * kx + ky * ky)).astype(np.float32)
    if a.ndim == 3: H = H[..., None]
    return np.fft.irfft2(F * H, s=b.shape[:2], axes=(0, 1)).astype(np.float32)[p:-p, p:-p]


def up(a, f):
    """ampliar x f (Lanczos por canal, en float)"""
    if a.ndim == 2: return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((a.shape[1] * f, a.shape[0] * f), Image.LANCZOS))
    return np.stack([up(a[..., c], f) for c in range(a.shape[2])], -1)


def grid(n):
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5
    u = xx / n - 0.5; v = yy / n - 0.5
    return u, v, np.hypot(u, v), np.arctan2(v, u)


def radial_profile(img, r, nb=400, rmax=0.71):
    """media por anillos -> funcion suave de r"""
    e = np.linspace(0, rmax, nb + 1); idx = np.clip(np.digitize(r.ravel(), e) - 1, 0, nb - 1)
    s = np.bincount(idx, img.ravel(), nb); c = np.bincount(idx, None, nb)
    m = s / np.maximum(c, 1); m[c == 0] = np.interp(np.where(c == 0)[0], np.where(c > 0)[0], m[c > 0])
    k = np.exp(-0.5 * (np.arange(-6, 7) / 2.0) ** 2); k /= k.sum()
    m = np.convolve(np.pad(m, 6, mode="edge"), k, "valid")
    ctr = 0.5 * (e[1:] + e[:-1])
    return lambda x: np.interp(x, ctr, m).astype(np.float32)


def noise(rng, n, sg):
    return (lambda z: z / (z.std() + 1e-9))(gb(rng.standard_normal((n, n)).astype(np.float32), sg))


def vessels(rng, n, count, r0, r1, width_px, seed_len):
    """venitas de la esclerotica: caminos que salen de afuera hacia el limbo, finos, que se ramifican y se afinan"""
    acc = np.zeros((n, n), np.float32)
    def walk(x, y, ang, w, steps, depth):
        for _ in range(steps):
            r = np.hypot(x - 0.5, y - 0.5)
            if r < r0 or r > 0.62 or w < 0.25: return
            to_c = np.arctan2(0.5 - y, 0.5 - x)
            d = (to_c - ang + np.pi) % (2 * np.pi) - np.pi
            ang += 0.10 * d + rng.normal(0, 0.11)
            st = 1.2 / n
            xi, yi = int(x * n), int(y * n)
            rr = int(np.ceil(w * 1.5))
            for oy in range(-rr, rr + 1):
                for ox in range(-rr, rr + 1):
                    if 0 <= xi + ox < n and 0 <= yi + oy < n:
                        q = np.exp(-(ox * ox + oy * oy) / max(w * w, 0.2)) * min(1.0, w)
                        if q > acc[yi + oy, xi + ox]: acc[yi + oy, xi + ox] = q
            x += np.cos(ang) * st; y += np.sin(ang) * st
            w *= 0.996
            if depth < 3 and rng.random() < 0.012:
                walk(x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.1), w * 0.7, int(steps * 0.5), depth + 1)
    for _ in range(count):
        th = rng.uniform(0, 2 * np.pi); rr = rng.uniform(r1 * 0.85, r1)
        walk(0.5 + rr * np.cos(th), 0.5 + rr * np.sin(th), th + np.pi + rng.normal(0, 0.4), width_px * rng.uniform(0.6, 1.3), seed_len, 0)
    return acc


def write(tpl, rgba, dst, fmt, hdr19=1, mipcount=None):
    tpl.header[19] = hdr19
    ftexio.save(tpl, rgba, dst, fmt=fmt, mipcount=mipcount)
    chk, back = ftexio.load(dst)
    err = np.abs(back.astype(int) - rgba.astype(int)).mean((0, 1))
    print("%s  %dx%d  %d B  crc %08X  mips %d  error BC por canal %s" % (os.path.basename(dst), rgba.shape[1], rgba.shape[0], os.path.getsize(dst),
          zlib.crc32(open(dst, "rb").read()), chk.mipCount, np.round(err, 2)))


def dither(img, rng):
    return np.clip(img * 255 + rng.uniform(-0.5, 0.5, img.shape), 0, 255).round().astype(np.uint8)


# ---------------------------------------------------------------------------------------------------------------------------------------
def make_hgm(src, out):
    """altura de la cornea. La del juego es radial pero en DXT1 (escalones de 1/32) y muy en punta: 0.95 en el centro, 0.58 a mitad del
    iris. Una cornea real es un casquete (radio 7.8 mm sobre un limbo de 5.85 mm): la camara anterior es mas pareja, cae de a poco y
    se cierra en el limbo. Nueva: mitad la del juego y mitad el casquete adentro (el iris se corre un poco mas parejo al mirar de
    costado y no se estira hacia el centro), y desde 0.19 de la textura EXACTAMENTE la del juego, para que la mascara iris / blanco
    (cruza la mitad en h = 0.159, r ~0.214) y el tamano del iris no cambien. Suave (sin escalones), BC7."""
    tpl, a = ftexio.load(os.path.join(src, "cm_eye1_lens_hgm.ftex"))
    n = a.shape[0]
    u, v, r, _ = grid(n)
    prof = radial_profile(a[..., 1].astype(np.float32) / 255, r)
    h0 = prof(r)
    rl = 0.236; R = rl / 0.75                                              # limbo 5.85 mm, radio de la cornea 7.8 mm
    cap = (np.sqrt(np.maximum(R * R - r * r, 0)) - np.sqrt(R * R - rl * rl)) / (R - np.sqrt(R * R - rl * rl))
    cap = np.clip(cap, 0, 1) * float(prof(np.array([0.0]))[0])
    w = smooth(0.165, 0.195, r)
    h = (0.5 * h0 + 0.5 * cap) * (1 - w) + h0 * w
    h = np.where(r > 0.25, 0, h)
    rr = np.linspace(0, 0.3, 61)
    print("r      juego  nueva")
    for x in rr[::4]:
        m = np.abs(r - x) < 0.6 / n
        if m.any(): print("%.3f  %.3f  %.3f" % (x, float(h0[m].mean()), float(h[m].mean())))
    hc = h[np.abs(r - 0.214) < 1.0 / n].mean(); print("en r 0.214: juego %.3f nueva %.3f (mascara cruza la mitad en 0.159)" % (h0[np.abs(r - 0.214) < 1.0 / n].mean(), hc))
    rng = np.random.default_rng(3)
    g = dither(h, rng)
    rgba = np.stack([g, g, g, np.full_like(g, 255)], -1)
    os.makedirs(out, exist_ok=True)
    Image.fromarray(g).save(os.path.join(out, "cm_eye1_lens_hgm.png"))
    write(tpl, rgba, os.path.join(out, "cm_eye1_lens_hgm.ftex"), 11, mipcount=tpl.mipCount + 0)


# ---------------------------------------------------------------------------------------------------------------------------------------
def make_bsm(src, out, S=1024):
    """color del globo. Se parte de la del juego (su tono, sus venas, el rojo de los lagrimales) ampliada a 1024 sin los bloques del
    DXT1, y se suman venitas finas que a 512 no entraban: pocas cerca del limbo, mas hacia los costados (donde las tapa el parpado y
    el lagrimal), rojas apagadas y muy transparentes, como en los ojos escaneados (MetaHuman / Reallusion: esclerotica casi lisa con
    capilares finos). La zona del iris y el anillo del limbo quedan como estaban (alli manda el color del iris)."""
    tpl, a = ftexio.load(os.path.join(src, "cm_eyes0_def_bsm.ftex"))
    img = a[..., :3].astype(np.float32) / 255
    n = img.shape[0]; f = S // n
    lin = img ** 2.2
    low = gb(lin, 1.2)                                                     # el bloque del DXT1 es de 4 px: se suaviza la base
    det = lin - low
    big = np.clip(up(low, f), 0, 1) + up(gb(det, 0.5), f) * 0.9
    u, v, r, th = grid(S)
    rng = np.random.default_rng(11)
    scl = smooth(0.255, 0.30, r)                                           # solo lo blanco
    vz = vessels(rng, S, 70, 0.255, 0.52, 1.1, 260) * 0.8 + vessels(rng, S, 120, 0.27, 0.50, 0.7, 170) * 0.6
    vz = np.clip(gb(vz, 0.9), 0, 1) * scl * (0.30 + 0.70 * smooth(0.28, 0.46, r))      # bajo la conjuntiva: borrosas
    tint = np.array([0.86, 0.52, 0.50], np.float32)                        # la sangre tine de rojo apagado, no oscurece a gris
    big = big * (1 + (tint[None, None, :] - 1) * 0.55 * vz[..., None])
    mott = noise(rng, S, 6.0) * 0.025 + noise(rng, S, 1.2) * 0.012          # leve manchado de la esclerotica (no es blanco plano)
    big = big * (1 + mott[..., None] * scl[..., None])
    out_img = np.clip(big, 0, 1) ** (1 / 2.2)
    os.makedirs(out, exist_ok=True)
    q = dither(out_img, np.random.default_rng(4))
    Image.fromarray(q).save(os.path.join(out, "cm_eyes0_def_bsm.png"))
    write(tpl, np.concatenate([q, np.full((S, S, 1), 255, np.uint8)], -1), os.path.join(out, "cm_eyes0_def_bsm.ftex"), 11,
          mipcount=tpl.mipCount + 1)


# ---------------------------------------------------------------------------------------------------------------------------------------
def make_nrm(src, out, S=1024):
    """normal del globo. La del juego: la taza del iris (el iris real es concavo, un poco hundido hacia la pupila) en DXT5 con el canal
    G en 6 bits: se ve a escalones. Nueva: la taza se rearma perfectamente redonda y suave con la pendiente media de la original en
    cada radio; afuera queda el relieve original de las venas (ampliado a 1024 y sin bloques). Mismos canales y mismo sentido."""
    tpl, a = ftexio.load(os.path.join(src, "cm_eyes0_v00_def_nrm.ftex"))
    n = a.shape[0]; f = S // n
    x = a[..., 3].astype(np.float32) / 255 * 2 - 1; y = a[..., 1].astype(np.float32) / 255 * 2 - 1
    u, v, r, th = grid(n)
    c, s = np.cos(th), np.sin(th)
    p = -x * c + y * s                                                     # pendiente radial (x = -dh/du, y = +dh/dv)
    prof = radial_profile(p, r)
    pr = prof(r)
    rx = x - (-pr * c); ry = y - (pr * s)                                  # lo que no es la taza (venas, rugosidad)
    rx = gb(rx, 0.7); ry = gb(ry, 0.7)
    U, V, R, TH = grid(S)
    C, Sn = np.cos(TH), np.sin(TH)
    PR = prof(R)
    keep = smooth(0.205, 0.235, R)                                         # adentro del iris: solo la taza suave
    X = -PR * C + up(rx, f) * keep; Y = PR * Sn + up(ry, f) * keep
    L = np.sqrt(np.maximum(X * X + Y * Y, 1.0)); X /= np.maximum(L, 1); Y /= np.maximum(L, 1)
    print("pendiente de la taza: max %.3f en r %.3f" % (float(np.abs(prof(np.linspace(0, 0.3, 300))).max()),
          float(np.linspace(0, 0.3, 300)[np.argmax(np.abs(prof(np.linspace(0, 0.3, 300))))])))
    rng = np.random.default_rng(6)
    G = dither(Y * 0.5 + 0.5, rng); A = dither(X * 0.5 + 0.5, rng)
    rgba = np.stack([np.full_like(G, 255), G, np.zeros_like(G), A], -1)
    os.makedirs(out, exist_ok=True)
    z = np.sqrt(np.maximum(1 - X * X - Y * Y, 0))
    Image.fromarray(np.stack([A, G, (z * 255).astype(np.uint8)], -1)).save(os.path.join(out, "cm_eyes0_v00_def_nrm.png"))  # para mirar: XYZ
    write(tpl, rgba, os.path.join(out, "cm_eyes0_v00_def_nrm.ftex"), 11, mipcount=tpl.mipCount + 1)


# ---------------------------------------------------------------------------------------------------------------------------------------
def make_occ_one(path, dst, f=4):
    """sombra de los parpados (solo alfa, RGB negro). 128 x 64 en DXT5 / BC7: a la distancia de la camara de cerca se ven los
    escalones de 4 px del alfa comprimido y el borde del parpado a dientes. Nueva: 4 veces mas grande (512 x 256), sin bloques,
    mismo dibujo y mismo rango de alfa (la sombra no se oscurece ni se aclara), y con todos los mips (sin brillo de dientes de lejos)."""
    tpl, a = ftexio.load(path)
    al = a[..., 3].astype(np.float32) / 255
    lo, hi = float(al.min()), float(al.max())
    b = gb(al, 0.6)                                                        # saca el bloque de 4 px
    big = up(b, f)
    big = gb(big, 0.8 * f * 0.5)
    big = lo + (big - big.min()) / max(float(big.max() - big.min()), 1e-6) * (hi - lo)
    q = dither(big, np.random.default_rng(zlib.crc32(path.encode()) & 0xffff))
    rgba = np.zeros(q.shape + (4,), np.uint8); rgba[..., 3] = q
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    full = int(np.log2(max(q.shape))) + 1
    write(tpl, rgba, dst, 11, mipcount=full)
    return q


if __name__ == "__main__":
    what, src, out = sys.argv[1:4]
    if what == "hgm": make_hgm(src, out)
    elif what == "bsm": make_bsm(src, out)
    elif what == "nrm": make_nrm(src, out)
    elif what == "occ":
        files = [src] if src.lower().endswith(".ftex") else [os.path.join(dp, fn) for dp, _, fs in os.walk(src) for fn in fs
                                                              if fn.lower() in ("eye_occlusion_alp.ftex",) or fn.lower().startswith("eyeocclusion")]
        base = os.path.dirname(src) if src.lower().endswith(".ftex") else src
        for p in sorted(files):
            q = make_occ_one(p, os.path.join(out, os.path.relpath(p, base)))
            Image.fromarray(q).save(os.path.join(out, os.path.relpath(p, base))[:-5] + ".png")
