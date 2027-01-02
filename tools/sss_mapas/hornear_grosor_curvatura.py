# Hornea mapas de GROSOR LOCAL y CURVATURA de la piel de la cara en las UV de la cara del PES (face_bsm), a partir de los
# face_high.fmdl del juego (mallas de piel = material fox_skin_mat). Agustin 14/12: "al sss le faltan mapas para un resultado preciso
# y de mayor calidad como un depth map, y otros mapas" -> eligio "grosor y curvatura horneados".
#
# GROSOR LOCAL (como el "thickness" de Substance / el mapa de translucidez local de Frostbite, Barre-Brisebois 2011): desde cada punto
# de la piel se tiran N rayos hacia ADENTRO (cono coseno alrededor de -normal) y se mide la distancia hasta la otra cara de la malla;
# rayo que no choca (la cabeza del PES es abierta atras: el pelo la tapa) = tope. Grosor = media armonica-ish (media de exp(-d/L)
# vuelta a distancia) para que pocos rayos cortos (oreja, aleta de la nariz) manden como en la luz real.
# CURVATURA MEDIA con signo (1/m): por vertice (formula del cotangente), suavizada 1 anillo, interpolada en el triangulo.
#
# Salida (1024 x 1024, PNG legibles + DDS BC7 sin mips para el mod):
#   pes_skin_thick.png / .dds   R = grosor (0..1 = 0..30 mm, raiz cuadrada: mas detalle en lo fino), G = curvatura (0.5 = plana,
#                               +-0.5 = +-100 1/m; convexo > 0.5), B = cavidad (huecos, 1 = hueco), A = 255 donde hay piel horneada
# Uso: python3 hornear_grosor_curvatura.py salida_dir face_high.fmdl [mas face_high.fmdl ...]   (se promedian las caras de la plantilla)
import sys, os, numpy as np, trimesh
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fox"))
import fmdl

RES = int(os.environ.get('PES_RES', 1024)); NRAY = int(os.environ.get('PES_NRAY', 96));   # (14/12 q6o44g) PES_RES=2048 PES_NRAY=160 para el mapa propio de una cara
_ = 0; TMAX = 0.030; LREF = 0.006; CURV_MAX = 100.0
# (v2, 14/12) Probado y DESCARTADO: una esfera por ojo (eye.fmdl va aparte) como obstaculo dejaba los parpados en 1-4 mm, pero el
# grosor se usa para la luz que CRUZA la piel desde atras, y detras del parpado esta el globo del ojo (tejido, no aire): un parpado
# no se trasluce a contraluz. Sin esfera la cuenca da 10-25 mm, que es lo correcto para la contraluz.
# (v2) 96 rayos (antes 64) y solo las caras de la plantilla de Konami (56216, 52836 modelo_v1): la 111009 tiene otra malla.
# Las caras que no son de la plantilla se hornean EN EL JUEGO con su propia malla (src/skinbake.cpp, mismo metodo por vertice).

def skin_mesh(path):
    f = fmdl.Fmdl(path); ms = fmdl.meshes(f)
    import struct
    cnt, off = f.b0[4]; matname = [f.strings[struct.unpack_from('<H', f.d, off + i * 0x10)[0]] for i in range(cnt)]
    P, N, U, F = [], [], [], []; base = 0
    for m in ms:
        if matname[m['mat']] != 'fox_skin_mat' or m['faces'] is None or m['uv'] is None: continue
        P.append(m['pos']); N.append(m['nrm'][:, :3]); U.append(m['uv']); F.append(m['faces'] + base); base += m['nvert']
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(F)

def vertex_curvature(P, F):
    tm = trimesh.Trimesh(P, F, process=False)
    # curvatura media discreta: |laplaciano cotangente| / 2 con signo por la normal
    from trimesh.curvature import discrete_mean_curvature_measure
    # medida en bolas de 6 mm dividida por el area de la bola = curvatura media aproximada (estable en mallas de juego)
    r = 0.006
    H = -discrete_mean_curvature_measure(tm, P, r) / (np.pi * r * r)   # signo: convexo (nariz, pomulo) > 0
    return H

def bake(path):
    P, N, U, F = skin_mesh(path)
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
    tm = trimesh.Trimesh(P, F, process=False)
    inter = trimesh.ray.ray_pyembree.RayMeshIntersector(tm)
    H = vertex_curvature(P, F)
    # rasterizar en UV: por triangulo, los texeles cuyo centro cae adentro
    pos = np.zeros((RES, RES, 3), np.float32); nrm = np.zeros((RES, RES, 3), np.float32); cur = np.zeros((RES, RES), np.float32)
    msk = np.zeros((RES, RES), bool)
    uv = U * RES  # v hacia abajo como en la textura (se verifica contra pes_sss_face)
    for t in F:
        a, b, c = uv[t]
        x0, x1 = int(np.floor(min(a[0], b[0], c[0]))), int(np.ceil(max(a[0], b[0], c[0])))
        y0, y1 = int(np.floor(min(a[1], b[1], c[1]))), int(np.ceil(max(a[1], b[1], c[1])))
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, RES - 1), min(y1, RES - 1)
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12: continue
        l0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        l1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        l2 = 1 - l0 - l1
        ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not ins.any(): continue
        iy = (ys[ins] - 0.5).astype(int); ix = (xs[ins] - 0.5).astype(int)
        L = np.stack([l0[ins], l1[ins], l2[ins]], 1)
        pos[iy, ix] = L @ P[t]; nrm[iy, ix] = L @ N[t]; cur[iy, ix] = L @ H[t]; msk[iy, ix] = True
    idx = np.argwhere(msk); p = pos[msk]; n = nrm[msk]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
    # rayos en cono coseno alrededor de -n (secuencia fija para que no haya ruido entre texeles vecinos: Fibonacci)
    k = np.arange(NRAY) + 0.5; r = np.sqrt(k / NRAY) * 0.92; ph = k * 2.399963
    loc = np.stack([r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - r * r)], 1)  # z = hacia adentro
    t1 = np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, [[1, 0, 0]], [[0, 1, 0]])); t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
    t2 = np.cross(n, t1)
    acc = np.zeros(len(p)); hits = np.zeros(len(p))
    for j in range(NRAY):
        dirs = t1 * loc[j, 0] + t2 * loc[j, 1] - n * loc[j, 2]
        org = p - n * 0.0002   # 0.2 mm hacia adentro para no chocar con el mismo triangulo
        loc_h, ray_i, _ = inter.intersects_location(org, dirs, multiple_hits=False)
        dist = np.full(len(p), TMAX)
        if len(ray_i): dist[ray_i] = np.minimum(np.linalg.norm(loc_h - org[ray_i], axis=1), TMAX); hits[ray_i] += 1
        acc += np.exp(-dist / LREF)
    thick = -LREF * np.log(np.maximum(acc / NRAY, np.exp(-TMAX / LREF)))   # distancia "transmitida" equivalente
    T = np.full((RES, RES), np.nan, np.float32); T[msk] = thick
    C = np.full((RES, RES), np.nan, np.float32); C[msk] = cur[msk]
    print(os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(path)))) or path, 'texeles', msk.sum(), 'grosor mm p5/50/95',
          np.percentile(thick * 1000, [5, 50, 95]).round(1), 'curv 1/m p5/50/95', np.percentile(cur[msk], [5, 50, 95]).round(1))
    return T, C

import struct
def write_dds(path, img):   # RGBA8 sin comprimir con mips (como pes_sss_face.dds / pes_face_pores.dds)
    mips = []; cur = img.astype(np.float32)
    while True:
        mips.append(cur)
        if cur.shape[0] <= 1: break
        cur = (cur[0::2, 0::2] + cur[1::2, 0::2] + cur[0::2, 1::2] + cur[1::2, 1::2]) * 0.25
    hdr = struct.pack('<4sI I I I I I I 11I', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, img.shape[0], img.shape[1], img.shape[1] * 4, 0, len(mips), *([0] * 11))
    pf = struct.pack('<I I 4s I I I I I', 32, 0x41, b'\0\0\0\0', 32, 0x000000ff, 0x0000ff00, 0x00ff0000, 0xff000000)
    caps = struct.pack('<I I I I I', 0x1000 | 0x400000 | 0x8, 0, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(hdr + pf + caps)
        for mm in mips: f.write((np.clip(mm, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())

def dilate(img, m, it=8):
    img = img.copy(); m = m.copy()
    for _ in range(it):
        acc = np.zeros_like(img); cnt = np.zeros(img.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(np.where(m, img, 0), (dy, dx), (0, 1)); cnt += np.roll(m, (dy, dx), (0, 1))
        nm = (~m) & (cnt > 0); img[nm] = acc[nm] / cnt[nm]; m |= nm
    return img, m

def blur(img, m, s=2):
    from scipy.ndimage import gaussian_filter
    w = gaussian_filter(m.astype(np.float32), s); v = gaussian_filter(np.where(m, img, 0).astype(np.float32), s)
    return np.where(w > 1e-3, v / np.maximum(w, 1e-3), 0)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    Ts, Cs = [], []
    for p in sys.argv[2:]:
        T, C = bake(p); Ts.append(T); Cs.append(C)
    T = np.nanmean(np.stack(Ts), 0); C = np.nanmean(np.stack(Cs), 0); m = ~np.isnan(T)
    T = np.where(m, T, 0); C = np.where(m, C, 0)
    T = blur(T, m, 1.5); C = blur(C, m, 2.5)
    cav = np.clip(-C / 60.0, 0, 1)
    T, m2 = dilate(T, m, 12); C, _ = dilate(C, m, 12); cav, _ = dilate(cav, m, 12)
    R = np.sqrt(np.clip(T / TMAX, 0, 1)); G = np.clip(0.5 + 0.5 * C / CURV_MAX, 0, 1)
    img = np.stack([R, G, cav, m2.astype(np.float32)], -1)   # A = piel horneada + 12 texeles de borde (costuras de UV)
    np.save(os.path.join(out, 'grosor_curvatura_crudo.npy'), np.stack([T, C], -1).astype(np.float32))
    from PIL import Image
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), 'RGBA').save(os.path.join(out, 'pes_skin_thick.png'))
    write_dds(os.path.join(out, 'pes_skin_thick.dds'), img)
    # copias legibles: grosor en color (azul fino .. rojo grueso, linea blanca cada 5 mm) y curvatura en gris
    t = np.clip(T * 1000 / 30, 0, 1)
    heat = np.stack([np.clip(1.5 - np.abs(4 * t - 3), 0, 1), np.clip(1.5 - np.abs(4 * t - 2), 0, 1), np.clip(1.5 - np.abs(4 * t - 1), 0, 1)], -1)
    heat[(np.abs(T * 1000 / 5 - np.round(T * 1000 / 5)) < 0.04) & (T * 1000 < 29)] = 1; heat[~m2] = 0
    Image.fromarray((heat * 255).astype(np.uint8)).save(os.path.join(out, 'grosor_mm_colores.png'))
    Image.fromarray((np.stack([G] * 3, -1) * 255).astype(np.uint8)).save(os.path.join(out, 'curvatura_gris.png'))
    print('listo', out)
