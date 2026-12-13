"""PES21 FX - kits en alta y normales propios por separado (13/12, hilo 359zia).

Lee lo que la DLL (kits_hd.cpp) volco en PES21FX\\kits_hd\\originales\\ y escribe en PES21FX\\kits_hd\\ lo que la DLL carga:
  por kit   k<huella>_bsm_4k.dds   kit al doble (IA si se pasa --modelo, si no Lanczos + realce; el alfa sin IA, borde nitido)
            k<huella>_srm_4k.dds   brillo al doble (datos: Lanczos)
            k<huella>_escudo.dds   normal del ESCUDO     (RG normal de tangente, A cobertura)
            k<huella>_detalle.dds  normal de los DETALLES (sponsor, marca, parches; mismo formato)
            k<huella>_mat.dds      material: R factor del valor 1 del G-buffer, G factor del valor 2 (0.5 = igual), B tipo, A cuanto
  por atlas n<huella>_nrm.dds      normal del DORSAL (numero y nombre: vinilo con canto + escalon del filete)
            n<huella>_mat.dds      material del dorsal (vinilo: menos aspero y algo mas de brillo)
  + vistas\\<id>.png: que se tomo como escudo (rojo) y como detalle (azul), y vistas\\<id>_<mapa>.png: cada archivo en PNG para
    abrir con cualquier visor (regla de Agustin 13/12: lo que se entrega tiene que poder verlo el tambien), y fox\\<id>_<mapa>.ftex:
    la misma textura en FTEX (formato del Fox Engine) para las herramientas de PES.

Como separa escudo de detalles (las mascaras salen del alfa del kit: con ese alfa Konami saca la trama debajo del estampado):
  cada mancha conexa del alfa es un estampado. ESCUDO = la mancha con mas detalle interno (muchos colores / hilo) de tamano de escudo;
  el resto (sponsor, marca, parches, ribetes) = DETALLES. Con --escudo x0,y0,x1,y1 (0..1 en la textura) se fuerza la zona del escudo.
Relieve (tecnica de horneado de normales de cualquier motor: altura -> Sobel -> normal de tangente):
  vinilo / impreso: meseta con canto redondeado (distancia al borde, ~2-3 texeles); bordado: almohadilla mas alta + capas por color.
  El catalogo (originales\\catalogo.txt, equipo y kit segun Sider) se usa para nombrar las vistas y avisar lo que falta.

Uso:  python kits_hd.py "<...>\\PES21FX\\kits_hd" [--solo k1234,n5678] [--rehacer] [--modelo 4xNomos8kDAT.pth] [--sin-4k]
Necesita: numpy pillow scipy etcpak texture2ddecoder (+ torch y spandrel para la IA)
"""
import argparse, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caras_hd import read_dds, write_dds, lanczos, blur, up_alpha, Ia, up_rgb   # mismo lector / escritor DDS que las caras


def mips(img):
    """float32 HxWx4 0..1 -> lista uint8 hasta 1x1; la normal (RG) se promedia tal cual (BC7 RGBA)"""
    out, cur = [], img
    while True:
        out.append((np.clip(np.nan_to_num(cur), 0, 1) * 255 + 0.5).astype(np.uint8))
        if cur.shape[0] == 1 and cur.shape[1] == 1:
            return out
        s = (max(1, cur.shape[1] // 2), max(1, cur.shape[0] // 2))
        cur = np.stack([np.asarray(Image.fromarray(cur[..., c], 'F').resize(s, Image.BOX)) for c in range(4)], -1)


def normal_from_height(h, strength):
    """altura 0..1 (en texeles) -> RG de normal de tangente 0..1 (+u derecha, +v abajo como la UV del kit)"""
    gx = ndimage.sobel(h, axis=1) / 8.0
    gy = ndimage.sobel(h, axis=0) / 8.0
    n = np.stack([-gx * strength, -gy * strength, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5


def bevel(mask, width):
    """meseta con canto redondeado: distancia al borde (texeles) suavizada"""
    d = ndimage.distance_transform_edt(mask > 0.5)
    return np.clip(d / max(width, 1e-3), 0, 1) ** 0.6 * (mask > 0.5)


def color_layers(rgb, mask):
    """capas de bordado / filetes: cada cambio fuerte de color dentro del estampado sube o baja un escalon"""
    lum = rgb[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
    q = np.round(ndimage.median_filter(lum, 3) * 4) / 4      # 5 niveles de color
    return q * mask


def kit_maps(bsm, scale, escudo_box):
    """-> (escudo RGBA, detalle RGBA, material RGBA, vista RGB) en la resolucion de bsm"""
    h, w = bsm.shape[:2]
    a = bsm[..., 3]
    mask = ndimage.binary_opening(a > 0.5, iterations=1)
    lab, n = ndimage.label(mask)
    rgb = bsm[..., :3]
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    detail = np.abs(lum - ndimage.uniform_filter(lum, 3))      # hilo / detalle fino
    crest = np.zeros((h, w), bool)
    if escudo_box:
        x0, y0, x1, y1 = escudo_box
        box = np.zeros((h, w), bool); box[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
        crest = mask & box
    elif n:
        best, bs = 0, -1.0
        sizes = ndimage.sum(np.ones_like(lum), lab, range(1, n + 1))
        dets = ndimage.mean(detail, lab, range(1, n + 1))
        cols = ndimage.standard_deviation(lum, lab, range(1, n + 1))
        area = h * w
        for i in range(n):
            fr = sizes[i] / area
            if fr < 0.0008 or fr > 0.03:            # ni migas ni zonas grandes (sponsor grande / alfa en todo)
                continue
            sc = dets[i] * 4 + cols[i]
            if sc > bs:
                bs, best = sc, i + 1
        if best:
            crest = lab == best
    rest = mask & ~crest
    # escudo: bordado (almohadilla + capas + hilo); detalles: impreso (canto fino)
    hc = bevel(crest, 3.0 * scale) * 0.8 + color_layers(rgb, crest) * 0.35 + detail * crest * 2.0
    hd = bevel(rest, 1.5 * scale) * 0.6 + color_layers(rgb, rest) * 0.12
    hc = ndimage.gaussian_filter(hc, 0.6 * scale); hd = ndimage.gaussian_filter(hd, 0.5 * scale)
    ex, ey = normal_from_height(hc, 6.0); dx, dy = normal_from_height(hd, 5.0)
    cov_c = ndimage.gaussian_filter(crest.astype(np.float32), 0.7) * 0.9
    cov_d = ndimage.gaussian_filter(rest.astype(np.float32), 0.7) * 0.85
    esc = np.stack([ex, ey, np.zeros_like(ex), cov_c], -1)
    det = np.stack([dx, dy, np.zeros_like(dx), cov_d], -1)
    # material: bordado aspero y sin brillo; impreso / silicona algo mas liso y con brillo; tela sin cambio (A = 0)
    m = np.zeros((h, w, 4), np.float32); m[..., 0] = 0.5; m[..., 1] = 0.5
    m[crest, 0] = 0.62; m[crest, 1] = 0.30; m[crest, 2] = 1.0; m[crest, 3] = 0.9
    m[rest, 0] = 0.38; m[rest, 1] = 0.70; m[rest, 2] = 0.66; m[rest, 3] = 0.8
    m[..., 3] = ndimage.gaussian_filter(m[..., 3], 0.7)
    vista = rgb.copy() * 0.5
    vista[crest] = vista[crest] * 0.4 + np.array([0.9, 0.1, 0.1]) * 0.6
    vista[rest] = vista[rest] * 0.4 + np.array([0.1, 0.3, 0.9]) * 0.6
    return esc, det, m, vista, int(crest.sum()), int(n)


def atlas_maps(atl):
    """atlas de numeros / nombre: vinilo con canto redondeado y escalon del filete (borde de color dentro del numero)"""
    a = atl[..., 3]
    mask = a > 0.5
    hgt = bevel(mask, 2.5) * 0.85 + color_layers(atl, mask) * 0.25
    hgt = ndimage.gaussian_filter(hgt, 0.6)
    nx, ny = normal_from_height(hgt, 5.0)
    cov = ndimage.gaussian_filter(mask.astype(np.float32), 0.7) * 0.95
    nrm = np.stack([nx, ny, np.zeros_like(nx), cov], -1)
    m = np.zeros(atl.shape[:2] + (4,), np.float32); m[..., 0] = 0.5; m[..., 1] = 0.5
    m[mask, 0] = 0.40; m[mask, 1] = 0.75; m[mask, 2] = 0.33; m[mask, 3] = 0.9   # vinilo
    return nrm, m


def png(root, name, img):
    """copia legible de cada mapa (PNG RGBA, la normal se ve violeta como en cualquier programa)"""
    a = img.copy()
    if a.shape[-1] == 4 and name.endswith(('_escudo', '_detalle', '_nrm')):
        a[..., 2] = 1.0                       # azul lleno: se ve como un normal map comun
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    if im.width > 2048: im = im.resize((2048, int(2048 * im.height / im.width)), Image.LANCZOS)
    im.save(os.path.join(root, 'vistas', name + '.png'))


_TPL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'package', 'Publico', 'Asset', 'model', 'bg', 'common', 'audi',
                    'sourceimages', '#windx11', 'au_h_parts_bsm.ftex')


def fox(root, name, img):
    """copia en FTEX (Fox Engine, DXT5 con mips) en kits_hd\\fox\\, para abrir con FtexTool / las herramientas de PES de siempre.
    La cabecera sale de una ftex del juego (tools/ftex.py); la DLL sigue cargando los .dds."""
    import etcpak, ftex
    try:
        f = ftex.Ftex(open(_TPL, 'rb').read())
    except Exception as e:
        print('   (sin plantilla ftex: %s)' % e); return
    ms = mips(img)
    data = []
    for m in ms:
        h, w = m.shape[:2]; ph, pw = max(4, (h + 3) // 4 * 4), max(4, (w + 3) // 4 * 4)
        if (ph, pw) != (h, w): m = np.pad(m, ((0, ph - h), (0, pw - w), (0, 0)), mode='edge')
        data.append(etcpak.compress_bc3(np.ascontiguousarray(m).tobytes(), pw, ph))
    f.fmt, f.w, f.h, f.d = 4, img.shape[1], img.shape[0], 1
    f.mips = data
    os.makedirs(os.path.join(root, 'fox'), exist_ok=True)
    open(os.path.join(root, 'fox', name + '.ftex'), 'wb').write(f.to_bytes(chunk=65536, small_first=True))


def catalog(root):
    names = {}
    p = os.path.join(root, 'originales', 'catalogo.txt')
    if os.path.exists(p):
        for line in open(p, encoding='latin-1'):
            f = [x.strip() for x in line.split(';')]
            if len(f) >= 4 and f[1] in ('kit', 'atlas de dorsales', 'atlas de parches'):
                names.setdefault(f[2], f[-1][:160])
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('--solo', default=''); ap.add_argument('--rehacer', action='store_true')
    ap.add_argument('--modelo', default=''); ap.add_argument('--tile', type=int, default=256); ap.add_argument('--sin-4k', action='store_true')
    ap.add_argument('--escudo', default='', help='x0,y0,x1,y1 (0..1) zona del escudo, para --solo con un kit')
    o = ap.parse_args()
    org = os.path.join(o.root, 'originales'); os.makedirs(os.path.join(o.root, 'vistas'), exist_ok=True)
    solo = set(x for x in o.solo.split(',') if x)
    box = tuple(float(v) for v in o.escudo.split(',')) if o.escudo else None
    ia = Ia(o.modelo, o.tile) if o.modelo else None
    cat = catalog(o.root)
    out = lambda name: os.path.join(o.root, name)
    for f in sorted(os.listdir(org)):
        if f.endswith('_bsm.dds') and f.startswith('k'):
            kid = f[:-8]
            if solo and kid not in solo: continue
            if os.path.exists(out(kid + '_escudo.dds')) and not o.rehacer: continue
            bsm, fmt, srgb = read_dds(os.path.join(org, f))
            b = bsm.astype(np.float32) / 255.0
            h, w = b.shape[:2]
            print('%s  %dx%d %s  %s' % (kid, w, h, fmt, cat.get(kid, '(sin dato de Sider)')))
            if not o.sin_4k:
                size = (w * 2, h * 2)
                rgb = up_rgb(b[..., :3], size, ia) if ia else np.clip(lanczos(b[..., :3], size) * 1.25 - blur(lanczos(b[..., :3], size), 1.5) * 0.25, 0, 1)
                big = np.concatenate([rgb, up_alpha(b[..., 3:4], size)], -1)
                write_dds(out(kid + '_bsm_4k.dds'), mips(big), 99 if srgb else 98)
                sp = os.path.join(org, kid + '_srm.dds')
                if os.path.exists(sp):
                    srm, sf, ss = read_dds(sp); s = srm.astype(np.float32) / 255.0
                    write_dds(out(kid + '_srm_4k.dds'), mips(np.clip(lanczos(s, (s.shape[1] * 2, s.shape[0] * 2)), 0, 1)), 98)
                src, scale = big, 2.0
            else:
                src, scale = b, 1.0
            esc, det, mat, vista, nc, n = kit_maps(src, scale, box)
            write_dds(out(kid + '_escudo.dds'), mips(esc), 98)
            write_dds(out(kid + '_detalle.dds'), mips(det), 98)
            write_dds(out(kid + '_mat.dds'), mips(mat), 98)
            for nm, im in (('_escudo', esc), ('_detalle', det), ('_mat', mat)): png(o.root, kid + nm, im); fox(o.root, kid + nm, im)
            Image.fromarray((np.clip(vista, 0, 1) * 255).astype(np.uint8)).resize((1024, int(1024 * vista.shape[0] / vista.shape[1]))).save(os.path.join(o.root, 'vistas', kid + '.png'))
            print('   %d estampados; escudo %s' % (n, '%d texeles' % nc if nc else 'NO encontrado (usar --escudo)'))
        elif f.endswith('_atlas.dds') and f[0] in 'nb':
            aid = f[:-10]
            if solo and aid not in solo: continue
            if os.path.exists(out(aid + '_nrm.dds')) and not o.rehacer: continue
            atl, fmt, srgb = read_dds(os.path.join(org, f))
            nrm, mat = atlas_maps(atl.astype(np.float32) / 255.0)
            write_dds(out(aid + '_nrm.dds'), mips(nrm), 98)
            write_dds(out(aid + '_mat.dds'), mips(mat), 98)
            png(o.root, aid + '_nrm', nrm); png(o.root, aid + '_mat', mat); fox(o.root, aid + '_nrm', nrm); fox(o.root, aid + '_mat', mat)
            print('%s  atlas %dx%d  %s' % (aid, atl.shape[1], atl.shape[0], cat.get(aid, '')))


if __name__ == '__main__':
    main()
