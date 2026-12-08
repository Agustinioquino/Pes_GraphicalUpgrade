# PES21 FX (06/12 azl302) - MICRODETALLE DE BRAZOS Y MANOS en mosaico (como los poros de la cara, tools/make_skin_micro_zones.py, y el
# "micro normal" de la piel de UE5 / MetaHuman: un relieve fino de tamano real fijo que se mezcla con RNM sobre el normal del atlas y
# que con la distancia pasa a rugosidad). Dos mosaicos de 20 mm de piel (1024 px = 0.02 mm por pixel, calculados al doble):
#   pes_limb_micro_d.dds  dorso de la mano, antebrazo y brazo: red de surcos en rombos (dos familias de lineas cruzadas + red
#                         poligonal fina, la que se ve en el dorso de la mano), foliculos de vello y poros de sudor chicos
#   pes_limb_micro_v.dds  palma y yemas: crestas papilares (huellas: cada ~0.48 mm, con bifurcaciones y cortes), poros de sudor sobre
#                         las crestas y pliegues blancos finos que cruzan las crestas
# Formato igual al de la cara: RGB = normal tangente (x = +columna, y = +fila), A = cavidad (0..1). Mips sin renormalizar (Toksvig).
# Referencias: microrrelieve cutaneo (lineas primarias 20-100 um de hondo, mesetas poligonales de 0.3-1.5 mm), densidad de vello del
# antebrazo (~20-40 por cm2), crestas palmares (0.4-0.5 mm, ~400-600 poros por cm2 en la palma).
#   python tools/make_limb_micro.py <carpeta de salida> [N]
import numpy as np, struct, sys, os
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter

out = sys.argv[1] if len(sys.argv) > 1 else '.'
NO = int(sys.argv[2]) if len(sys.argv) > 2 else 1024     # resolucion de salida
SS = 2                                                    # supermuestreo
N = NO * SS
TILE_MM = 20.0
PX = N / TILE_MM                                          # pixeles (de calculo) por mm
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)


def write_dds(path, img):
    mips = []; cur = img.astype(np.float32)
    while True:
        mips.append(cur)
        if cur.shape[0] <= 1: break
        # (v6) filtro gaussiano antes de bajar a la mitad (no solo caja 2x2): con la caja un poro de ~1 texel quedaba como un punto
        # blanco / negro suelto segun cayera en el borde del texel (granito, "baja calidad" a la distancia del editor)
        if cur.shape[0] >= 8: cur = gaussian_filter(cur, (0.75, 0.75, 0), mode='wrap')
        cur = (cur[0::2, 0::2] + cur[1::2, 0::2] + cur[0::2, 1::2] + cur[1::2, 1::2]) * 0.25
        # la normal promediada NO se renormaliza: su largo < 1 es la varianza (Toksvig) que el shader convierte en rugosidad
    hdr = struct.pack('<4sI I I I I I I 11I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, img.shape[0], img.shape[1], img.shape[1] * 4, 0, len(mips), *([0] * 11))
    pf = struct.pack('<I I 4s I I I I I', 32, 0x41, b'\0\0\0\0', 32, 0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000)
    caps = struct.pack('<I I I I I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(hdr + pf + caps)
        for m in mips: f.write((np.clip(m, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())


def to_normal(h_mm, cav):
    """h en mm (negativo = hundido). Pendiente con diferencias centrales de 4o orden al doble de resolucion, normal promediada a
    la resolucion de salida (cada texel guarda el promedio de 4 normales: el borde duro del poro queda antialiaseado)"""
    def d(a, ax):
        return (8.0 * (np.roll(a, -1, ax) - np.roll(a, 1, ax)) - (np.roll(a, -2, ax) - np.roll(a, 2, ax))) / 12.0 * PX
    sx = d(h_mm, 1); sy = d(h_mm, 0)
    nn = np.stack([-sx, -sy, np.ones_like(sx)], -1); nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    img = np.concatenate([nn * 0.5 + 0.5, np.clip(cav, 0, 1)[..., None]], -1).astype(np.float32)
    for _ in range(int(np.log2(SS))):
        img = (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2]) * 0.25
    return img


def band_noise(rng, f0_mm, bw, theta=None, ang_bw=0.25):
    """ruido periodico de banda angosta: frecuencia f0 (ciclos por mm), ancho relativo bw; con theta solo esa direccion de
    FRECUENCIA (rad; las lineas quedan perpendiculares a ella)"""
    w = rng.standard_normal((N, N)).astype(np.float32)
    F = np.fft.fft2(w)
    fy = np.fft.fftfreq(N)[:, None] * PX; fx = np.fft.fftfreq(N)[None, :] * PX
    fr = np.sqrt(fx * fx + fy * fy) + 1e-6
    H = np.exp(-((fr - f0_mm) / (bw * f0_mm)) ** 2)
    if theta is not None:
        a = np.arctan2(fy, fx)
        dd = np.angle(np.exp(1j * (a - theta)))
        dd = np.minimum(np.abs(dd), np.pi - np.abs(dd))
        H = H * np.exp(-(dd / ang_bw) ** 2)
    r = np.real(np.fft.ifft2(F * H)).astype(np.float32)
    return r / (r.std() + 1e-6)


def line_dist(b, width_mm, soft=False):
    """lineas de ancho parejo en los cruces por cero de b. Perfil duro (gauss angosto) o suave (valle redondeado ancho)"""
    gx = (np.roll(b, -1, 1) - np.roll(b, 1, 1)) * 0.5 * PX; gy = (np.roll(b, -1, 0) - np.roll(b, 1, 0)) * 0.5 * PX
    dmm = np.abs(b) / (np.sqrt(gx * gx + gy * gy) + 1e-3)
    if soft: return 1.0 / (1.0 + (dmm / width_mm) ** 2) ** 1.5     # valle redondeado con faldas largas: sombreado suave
    return np.exp(-(dmm / width_mm) ** 2)


def low_noise(rng, scale_mm):
    w = rng.standard_normal((N, N)).astype(np.float32)
    r = gaussian_filter(w, scale_mm * PX, mode='wrap')
    return (r - r.mean()) / (r.std() + 1e-6)


def voronoi_furrows(rng, cell_mm, width_mm, stretch=1.0):
    """red poligonal de surcos de la piel (periodica): distancia al borde de celda = (F2 - F1) / 2. stretch > 1 estira las
    celdas en horizontal (frente: lineas de tension). Perfil suave (valle redondeado)"""
    n = int((TILE_MM / cell_mm) ** 2)
    p = rng.random((n, 2)) * N
    tiles = np.concatenate([p + np.array([dy, dx]) * N for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    sc = np.array([stretch ** 0.5, 1.0 / stretch ** 0.5], np.float32)   # (y, x): x se comprime en la metrica = celdas anchas
    tree = cKDTree(tiles * sc)
    q = np.stack([yy.ravel(), xx.ravel()], -1) * sc
    d, _ = tree.query(q, k=2, workers=-1)
    e = (d[:, 1] - d[:, 0]).reshape(N, N).astype(np.float32) * 0.5 / PX
    prof = 1.0 / (1.0 + (e / width_mm) ** 2) ** 1.5
    var = 0.55 + 0.45 * np.clip(low_noise(rng, cell_mm * 1.5) * 0.5 + 0.5, 0, 1)
    return prof * var


def poisson(rng, count, min_mm):
    pts = []; tries = 0; cs = min_mm * PX; md2 = cs * cs
    grid = {}; G = int(np.ceil(N / cs))
    while len(pts) < count and tries < count * 40:
        tries += 1; c = rng.random(2) * N
        gi = (int(c[0] // cs), int(c[1] // cs)); ok = True
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for p in grid.get(((gi[0] + a) % G, (gi[1] + b) % G), ()):
                    dy = abs(c[0] - p[0]); dx = abs(c[1] - p[1]); dy = min(dy, N - dy); dx = min(dx, N - dx)
                    if dy * dy + dx * dx < md2: ok = False; break
                if not ok: break
            if not ok: break
        if ok: pts.append(c); grid.setdefault(gi, []).append(c)
    return np.array(pts).reshape(-1, 2)


def pits(rng, pts, rad_mm, depth_mm, aspect, angle, wall=3.0, collar=0.0, rim=0.0):
    """poros: cuenco de fondo redondeado y pared empinada (wall alto = borde duro); collar = embudo suave alrededor (poros
    sebaceos grandes de la nariz); rim = labio apenas levantado"""
    h = np.zeros((N, N), np.float32); cav = np.zeros((N, N), np.float32)
    for (py, px), r, dmm, asp, ang in zip(pts, rad_mm, depth_mm, aspect, angle):
        R = r * PX; W = int(R * (2.6 if collar > 0 else 1.6) * asp) + 3
        oy, ox = py - int(py), px - int(px)
        dy = np.arange(-W, W + 1, dtype=np.float32)[:, None] - oy; dx = np.arange(-W, W + 1, dtype=np.float32)[None, :] - ox
        c, s = np.cos(ang), np.sin(ang)
        u = (dx * c + dy * s) / asp; v = -dx * s + dy * c
        rr = np.sqrt(u * u + v * v) / max(R, 0.5)
        bowl = np.where(rr < 1.0, 1.0 - np.clip(rr, 0, 1) ** wall, 0.0)                 # duro: casi plano abajo, pared al borde
        fun = collar * np.exp(-((rr - 1.0) / 0.55) ** 2) * (rr >= 1.0) + collar * (rr < 1.0)   # embudo suave
        hh = -dmm * np.maximum(bowl, 0) - dmm * 0.35 * fun + dmm * rim * np.exp(-((rr - 1.12) / 0.2) ** 2)
        ys = (np.arange(int(py) - W, int(py) + W + 1)) % N; xs = (np.arange(int(px) - W, int(px) + W + 1)) % N
        blk = np.ix_(ys, xs)
        h[blk] = np.minimum(h[blk], hh)
        cav[blk] = np.maximum(cav[blk], np.clip(bowl, 0, 1) ** 0.5 + 0.35 * fun * (rr >= 1.0))
    return h, cav


def lognorm(rng, n, med_mm, sig, lo, hi):
    return np.exp(rng.normal(np.log(med_mm), sig, n)).clip(lo, hi)


def pore_set(rng, density_cm2, min_mm, med_r, sig, lo, hi, depth_k, asp_hi, wall, collar=0.0, rim=0.0):
    pts = poisson(rng, int(density_cm2 * TILE_MM * TILE_MM / 100.0), min_mm)
    n = len(pts)
    rad = lognorm(rng, n, med_r, sig, lo, hi)
    dep = rad * rng.uniform(depth_k[0], depth_k[1], n)
    asp = rng.uniform(1.0, asp_hi, n); ang = rng.uniform(0, np.pi, n)
    h, c = pits(rng, pts, rad, dep, asp, ang, wall, collar, rim)
    return h, c, n


def surface(rng, amp_mm, f=5.0):
    """textura fina de la superficie (la piel no es plastico): suave"""
    return band_noise(rng, f, 0.6) * amp_mm



results = {}

# ------------------------------------------------------------------ 1) dorso / antebrazo / brazo
rng = np.random.default_rng(81)
diam = np.zeros((N, N), np.float32)
for th, k in ((np.deg2rad(90 + 32), 1.0), (np.deg2rad(90 - 38), 0.9), (np.deg2rad(5), 0.45)):   # dos familias cruzadas + una floja
    b = band_noise(rng, 1.5, 0.30, theta=th, ang_bw=0.16)               # lineas rectas cada ~0.67 mm, cortadas en tramos cortos:
    seg = np.clip(low_noise(rng, 0.35) * 1.5 + 0.1, 0, 1)                # al cruzarse arman los rombos del dorso de la mano (tramos de 1-3 mm)
    diam = np.maximum(diam, line_dist(b, 0.030, soft=True) * seg * k)
fine = voronoi_furrows(rng, 0.42, 0.016) * np.clip(low_noise(rng, 0.4) * 0.8 + 0.45, 0, 1)        # lineas secundarias
meso = voronoi_furrows(rng, 1.6, 0.06, stretch=1.4) * np.clip(low_noise(rng, 1.2) * 0.5 + 0.6, 0, 1)
h = -0.040 * diam - 0.010 * fine - 0.026 * meso + surface(rng, 0.0025, 4.0)   # (v2) meso y ondulacion al doble: se ven de 0.2-0.5 mm por pixel
hv, cv, nv = pore_set(rng, 32, 1.1, 0.032, 0.25, 0.022, 0.05, (0.7, 1.0), 1.3, wall=2.6, collar=0.12)   # foliculos de vello
hs, cs, ns = pore_set(rng, 150, 0.5, 0.013, 0.2, 0.009, 0.02, (0.5, 0.8), 1.1, wall=2.2)               # poros de sudor
h = np.minimum(np.minimum(h, hv), hs)
cav = np.clip(np.maximum(cv, cs * 0.5) + diam * 0.35 + fine * 0.12 + meso * 0.15, 0, 1)
results['pes_limb_micro_d.dds'] = to_normal(h, cav)
print('dorso: foliculos', nv, 'poros', ns)

# ------------------------------------------------------------------ 2) palma y yemas: crestas papilares
rng = np.random.default_rng(82)
# campo de crestas: ruido de banda angosta casi en una direccion (las crestas siguen un flujo suave, con bifurcaciones y finales)
b = band_noise(rng, 2.08, 0.10, theta=np.deg2rad(90 + 12), ang_bw=0.42)
warp = low_noise(rng, 2.5) * 0.25
b = b + warp
ridge = np.tanh(1.6 * (b + 0.35))                                      # cresta ancha y redondeada, surco angosto (~1/3)
h = 0.020 * ridge
# poros de sudor sobre las crestas (una fila por cresta, ~cada 0.45 mm)
pts = poisson(rng, int(520 * TILE_MM * TILE_MM / 100.0), 0.32)
yi = pts[:, 0].astype(int) % N; xi = pts[:, 1].astype(int) % N
pts = pts[b[yi, xi] > 0.45]
rad = lognorm(rng, len(pts), 0.035, 0.2, 0.025, 0.05)
hp, cp = pits(rng, pts, rad, rad * 0.6, np.ones(len(pts)), np.zeros(len(pts)), wall=2.4)
# pliegues blancos finos que cruzan las crestas (lineas de flexion secundarias)
cr = np.zeros((N, N), np.float32)
for th in (np.deg2rad(10), np.deg2rad(-25)):
    bb = band_noise(rng, 0.35, 0.5, theta=th, ang_bw=0.25)
    seg = np.clip(low_noise(rng, 1.5) * 1.1 - 0.2, 0, 1)
    cr = np.maximum(cr, line_dist(bb, 0.035, soft=True) * seg)
h = np.minimum(h + hp, h) - 0.022 * cr + surface(rng, 0.0008, 6.0)
cav = np.clip(np.clip(-ridge, 0, 1) * 0.55 + cp * 0.8 + cr * 0.3, 0, 1)
results['pes_limb_micro_v.dds'] = to_normal(h, cav)
print('palma: poros sobre las crestas', len(pts))

for k, im in results.items():
    write_dds(os.path.join(out, k), im)
try:
    from PIL import Image
    S = 400   # 7.8 mm de piel
    def shade(im):
        n = im[:S, :S, :3] * 2 - 1
        L = np.array([-0.55, -0.45, 0.70]); L /= np.linalg.norm(L)
        d = np.clip((n * L).sum(-1) / np.maximum(np.linalg.norm(n, axis=-1), 1e-3), 0, 1)
        return np.repeat(d[..., None], 3, -1) * np.array([0.95, 0.78, 0.68])
    order = ['pes_limb_micro_d.dds', 'pes_limb_micro_v.dds']
    prev = np.concatenate([np.concatenate([shade(results[k]), np.repeat(results[k][:S, :S, 3:], 3, -1)], 0) for k in order], 1)
    Image.fromarray((np.clip(prev, 0, 1) * 255).astype(np.uint8)).save(os.path.join(out, 'pes_limb_micro_preview.png'))
except Exception as e:
    print('sin vista previa:', e)
