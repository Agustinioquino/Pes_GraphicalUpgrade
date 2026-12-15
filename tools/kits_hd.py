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
    # (14/12) float32 siempre: con float64 (normales de ndimage) Image.fromarray(..., 'F') leia mal los bytes y los mips 1+ salian
    # basura (normal torcida al alejarse: kit gris y con bloques de luz)
    out, cur = [], np.ascontiguousarray(img, np.float32)
    while True:
        out.append((np.clip(np.nan_to_num(cur), 0, 1) * 255 + 0.5).astype(np.uint8))
        if cur.shape[0] == 1 and cur.shape[1] == 1:
            return out
        s = (max(1, cur.shape[1] // 2), max(1, cur.shape[0] // 2))
        cur = np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(cur[..., c], np.float32), 'F').resize(s, Image.BOX)) for c in range(4)], -1)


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


def box_mask(h, w, box):
    x0, y0, x1, y1 = box
    m = np.zeros((h, w), bool); m[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
    return m


def paste_photo(rgb, foto, fbox, kbox):
    """(15/12) estampado desde una FOTO del kit real (ej. el parche de campeon): recorta fbox de la foto, lo calza en el contorno
    del mismo estampado del kit (kbox), iguala color y brillo con el del kit y lo pega con borde suave. rgb = kit en 4K (0..1)."""
    h, w = rgb.shape[:2]
    km = print_mask_in_box(rgb, kbox)
    if km.sum() < 50: print('   foto: estampado no encontrado en', kbox); return rgb
    ys, xs = np.nonzero(km); ky0, ky1, kx0, kx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    fh, fw = foto.shape[:2]
    fm = print_mask_in_box(foto, fbox)
    if fm.sum() < 50: print('   foto: estampado no encontrado en la foto', fbox); return rgb
    ys, xs = np.nonzero(fm); fy0, fy1, fx0, fx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    size = (kx1 - kx0, ky1 - ky0)
    crop = np.asarray(Image.fromarray((foto[fy0:fy1, fx0:fx1] * 255).astype(np.uint8)).resize(size, Image.LANCZOS), np.float32) / 255
    cm = np.asarray(Image.fromarray(fm[fy0:fy1, fx0:fx1].astype(np.uint8) * 255).resize(size, Image.BILINEAR), np.float32) / 255
    kk = km[ky0:ky1, kx0:kx1]
    dst = rgb[ky0:ky1, kx0:kx1]
    sel = (cm > 0.5) & kk
    if sel.sum() > 20:   # mismo color medio y contraste que el estampado del kit (la foto tiene otra luz)
        for c in range(3):
            fs, ks = crop[..., c][sel], dst[..., c][sel]
            crop[..., c] = (crop[..., c] - fs.mean()) / max(fs.std(), 1e-3) * ks.std() * 0.9 + ks.mean()
        # el tono lo manda el kit (la foto viene mas saturada): luminancia de la foto con el color medio del kit
        lum = crop @ np.array([0.299, 0.587, 0.114], np.float32)
        kc = dst[sel].mean(0); kl = float(kc @ np.array([0.299, 0.587, 0.114], np.float32))
        crop = np.clip(crop * 0.35 + (lum[..., None] / max(kl, 1e-3)) * kc * 0.65, 0, 1)
    def solido(m):   # la pieza mas grande con los agujeros rellenos = la silueta del parche (sin manchas sueltas del fondo)
        lab, n = ndimage.label(m)
        if n > 1: m = lab == (np.argmax(ndimage.sum(m, lab, range(1, n + 1))) + 1)
        return ndimage.binary_fill_holes(m)
    kk = solido(kk)
    cmb = ndimage.binary_erosion(solido(cm > 0.5), iterations=2)   # sin el borde con el fondo de la foto
    # donde el contorno del kit es mas grande que el de la foto: se rellena con el pixel de la foto mas cercano (no asoma el viejo)
    _, (iy, ix) = ndimage.distance_transform_edt(~cmb, return_indices=True)
    crop = crop[iy, ix]
    alpha = ndimage.gaussian_filter(ndimage.binary_dilation(kk, iterations=1).astype(np.float32), 0.8)[..., None]   # silueta del kit: nada de la foto fuera de ella
    out = rgb.copy(); out[ky0:ky1, kx0:kx1] = np.clip(dst * (1 - alpha) + crop * alpha, 0, 1)
    print('   foto pegada en %d x %d px' % size)
    return out


def paste_vector(rgb, png, kbox):
    """(15/12) estampado REDIBUJADO (png RGBA + <png>_altura.png, ej. tools/parche_copa_2024.py) en el lugar del estampado del kit
    (kbox): se calza a la caja de la silueta vieja y se pega con su alfa tal cual. Devuelve (rgb, mascara, altura 0..1) del kit 4K.
    Agustin 15/12: pegar la foto quedaba mal ("el metodo de plasmarlo es bastante malo") -> dibujo limpio + su propia altura."""
    h, w = rgb.shape[:2]
    km = print_mask_in_box(rgb, kbox)
    if km.sum() < 50: print('   dibujo: estampado no encontrado en', kbox); return rgb, None, None, None
    ys, xs = np.nonzero(km); ky0, ky1, kx0, kx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    size = (kx1 - kx0, ky1 - ky0)
    im = Image.open(png).convert('RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox()   # solo el parche (sin el margen vacio del dibujo)
    crop = lambda x: x.crop(bb) if bb else x
    im = crop(im)
    art = np.asarray(im.resize(size, Image.LANCZOS), np.float32) / 255
    hp = png[:-4] + '_altura.png'
    hg = np.asarray(crop(Image.open(hp).convert('L')).resize(size, Image.LANCZOS), np.float32) / 255 if os.path.exists(hp) else art[..., 3] * 0.5
    mp = png[:-4] + '_mat.png'   # material por pixel (formato del _mat: R rough, G spec, B tipo, A peso), si el dibujo lo trae
    mt = np.asarray(crop(Image.open(mp).convert('RGBA')).resize(size, Image.NEAREST), np.float32) / 255 if os.path.exists(mp) else None
    al = art[..., 3:4]
    # tono del kit: el dibujo se lleva al color medio del parche viejo (misma luz / mismo oro que el resto de la textura del kit)
    # (solo el oro: lo crema queda crema)
    def sat(c): return (c.max(-1) - c.min(-1)) / np.maximum(c.max(-1), 1e-3)
    kd = rgb[ky0:ky1, kx0:kx1]
    sk = km[ky0:ky1, kx0:kx1] & (sat(kd) > 0.3); sa = (al[..., 0] > 0.5) & (sat(art[..., :3]) > 0.3)
    if mt is None and sk.sum() > 20 and sa.sum() > 20:   # con material propio el color ya viene medido de la foto
        g = kd[sk].mean(0) / np.maximum(art[..., :3][sa].mean(0), 1e-3)
        wgt = np.clip((sat(art[..., :3]) - 0.15) / 0.2, 0, 1)[..., None]
        art[..., :3] = np.clip(art[..., :3] * (1 + wgt * (0.55 * (g - 1))), 0, 1)
    P = 4   # margen: el canto del parche viejo puede quedar justo fuera de la caja
    Y0, Y1, X0, X1 = max(0, ky0 - P), min(h, ky1 + P), max(0, kx0 - P), min(w, kx1 + P)
    out = rgb.copy(); win = out[Y0:Y1, X0:X1]
    A = np.zeros(win.shape[:2], np.float32); A[ky0 - Y0:ky1 - Y0, kx0 - X0:kx1 - X0] = al[..., 0]
    old_all = ndimage.binary_dilation(km, iterations=4)
    old = old_all[Y0:Y1, X0:X1] & (A < 0.98)
    # lo que quedaba del estampado viejo fuera de la silueta nueva: tela de alrededor (pixel de tela limpia mas cercano)
    cl = ~ndimage.binary_dilation(km, iterations=7)[Y0:Y1, X0:X1]
    if old.any() and cl.any():
        # misma columna (arriba o abajo, el mas cercano): las rayas del kit son verticales y siguen sin cortes
        _, (iy, ix) = ndimage.distance_transform_edt(~cl, sampling=(1.0, 50.0), return_indices=True)
        win[old] = win[iy, ix][old]
    ART = np.zeros(win.shape, np.float32); ART[ky0 - Y0:ky1 - Y0, kx0 - X0:kx1 - X0] = art[..., :3]
    out[Y0:Y1, X0:X1] = np.clip(win * (1 - A[..., None]) + ART * A[..., None], 0, 1)
    m = np.zeros((h, w), bool); m[ky0:ky1, kx0:kx1] = al[..., 0] > 0.5
    H = np.zeros((h, w), np.float32); H[ky0:ky1, kx0:kx1] = hg * al[..., 0]
    M = None
    if mt is not None: M = np.zeros((h, w, 4), np.float32); M[ky0:ky1, kx0:kx1] = mt
    print('   dibujo pegado en %d x %d px' % size)
    return out, m, H, M


def print_mask_in_box(rgb, box):
    """estampado sin alfa (kits de Dream Patch: escudo pintado en el color) dentro de la caja --escudo: lo que se separa del color de
    fondo de alrededor. Sin caja no se adivina: en estos kits la trama y las rayas tienen tanto borde como un escudo (probado 14/12)."""
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = box
    ys, ye, xs, xe = int(y0 * h), int(y1 * h), int(x0 * w), int(x1 * w)
    pad = max(8, (ye - ys) // 2)
    Y0, Y1, X0, X1 = max(0, ys - pad), min(h, ye + pad), max(0, xs - pad), min(w, xe + pad)
    win = rgb[Y0:Y1, X0:X1]
    ring = np.ones(win.shape[:2], bool); ring[ys - Y0:ye - Y0, xs - X0:xe - X0] = False
    sm = np.stack([ndimage.gaussian_filter(win[..., c], 1.5) for c in range(3)], -1)
    # colores de la tela alrededor (rayas incluidas): 4 centros por k-medias; estampado = lejos de todos
    pts = sm[ring][:: max(1, int(ring.sum()) // 4000)]
    cen = pts[np.linspace(0, len(pts) - 1, 4).astype(int)].copy()
    for _ in range(12):
        lab = np.argmin(((pts[:, None] - cen[None]) ** 2).sum(-1), 1)
        for k in range(len(cen)):
            if (lab == k).any(): cen[k] = pts[lab == k].mean(0)
    dist = np.sqrt(((sm[..., None, :] - cen[None, None]) ** 2).sum(-1)).min(-1)
    d = dist > 0.12
    d = ndimage.binary_closing(ndimage.binary_opening(d, iterations=1), iterations=2)
    lab, n = ndimage.label(d)   # fuera las lineas finas largas (borde de una raya de la tela, no es estampado)
    for i, ss in enumerate(ndimage.find_objects(lab)):
        if ss is None: continue
        bh, bw = ss[0].stop - ss[0].start, ss[1].stop - ss[1].start
        if max(bh, bw) / max(1, min(bh, bw)) > 6: d[lab == i + 1] = False
    m = np.zeros((h, w), bool); m[Y0:Y1, X0:X1] = d
    inb = np.zeros((h, w), bool); inb[ys:ye, xs:xe] = True
    return m & inb


# (15/12) tipos de tela de cada estampado (B del material; el shader pes_prints.hlsli les da relieve y brillo propios)
TIPOS = {'vinilo': 0.2, 'metal': 0.5, 'termo': 0.66, 'bordado': 1.0}   # termo y bordado = valores del 14/12 (kits ya instalados)
MAT_TIPO = {   # factor de rugosidad (R), factor de brillo (G): 0.5 = como el juego
    'vinilo': (0.40, 0.75), 'termo': (0.42, 0.68), 'metal': (0.28, 0.95), 'bordado': (0.62, 0.30)}


def kit_maps(bsm, scale, escudo_box, zonas=None, extra=None):
    """-> (escudo RGBA, detalle RGBA, material RGBA, vista RGB) en la resolucion de bsm. zonas = [(tipo, caja)] para kits sin alfa"""
    h, w = bsm.shape[:2]
    a = bsm[..., 3]
    mask = ndimage.binary_opening(a > 0.5, iterations=1)
    ztipo = None
    if zonas:   # (15/12) cada zona marcada a mano con su tipo de tela
        ztipo = np.full((h, w), '', object)
        zm = np.zeros((h, w), bool)
        for t, bx in zonas:
            m = print_mask_in_box(bsm[..., :3], bx) if mask.mean() < 0.0005 else (mask & box_mask(h, w, bx))
            ztipo[m] = t; zm |= m
        mask = zm
        escudo_box = None
    elif mask.mean() < 0.0005 and escudo_box:   # (14/12) kits de Dream Patch: alfa vacia, el escudo viene pintado en el color
        mask = print_mask_in_box(bsm[..., :3], escudo_box)
    for t, em, eh, emt in (extra or []):   # (15/12) estampados redibujados: su silueta y su tipo exactos
        if ztipo is None: ztipo = np.full((h, w), '', object)
        mask = mask | em; ztipo[em] = t
        escudo_box = None
    lab, n = ndimage.label(mask)
    rgb = bsm[..., :3]
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    detail = np.abs(lum - ndimage.uniform_filter(lum, 3))      # hilo / detalle fino
    crest = np.zeros((h, w), bool)
    if escudo_box:
        x0, y0, x1, y1 = escudo_box
        box = np.zeros((h, w), bool); box[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
        crest = mask & box
    if ztipo is not None:
        crest = ztipo == 'bordado'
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
    for t, em, eh, emt in (extra or []):   # altura propia del dibujo: cada capa es una almohadilla de hilo (bordado) o un escalon (resto)
        hh = ndimage.gaussian_filter(eh, 0.9 * scale) * 1.1 + bevel(em, 2.0 * scale) * 0.35
        if t == 'bordado': hc = np.where(em, hh, hc)
        else: hd = np.where(em, hh, hd)
    ex, ey = normal_from_height(hc, 6.0); dx, dy = normal_from_height(hd, 5.0)
    cov_c = ndimage.gaussian_filter(crest.astype(np.float32), 0.7) * 0.9
    cov_d = ndimage.gaussian_filter(rest.astype(np.float32), 0.7) * 0.85
    esc = np.stack([ex, ey, np.clip(hc / 1.2, 0, 1) * crest, cov_c], -1)   # (14/12) B = altura (fila 644)
    det = np.stack([dx, dy, np.clip(hd / 1.2, 0, 1) * rest, cov_d], -1)
    # material: bordado aspero y sin brillo; impreso / silicona algo mas liso y con brillo; tela sin cambio (A = 0)
    m = np.zeros((h, w, 4), np.float32); m[..., 0] = 0.5; m[..., 1] = 0.5
    m[crest, 0] = 0.62; m[crest, 1] = 0.30; m[crest, 2] = 1.0; m[crest, 3] = 0.9
    m[rest, 0] = 0.42; m[rest, 1] = 0.68; m[rest, 2] = TIPOS['termo']; m[rest, 3] = 0.8
    if ztipo is not None:
        for t, (r, g) in MAT_TIPO.items():
            zz = ztipo == t
            if zz.any(): m[zz, 0] = r; m[zz, 1] = g; m[zz, 2] = TIPOS[t]; m[zz, 3] = 0.9
    for t, em, eh, emt in (extra or []):   # material por pixel del dibujo (flock / hilo metalizado...)
        if emt is not None: m[em] = emt[em]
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
    nrm = np.stack([nx, ny, np.clip(hgt / 1.2, 0, 1) * mask, cov], -1)   # (14/12) B = altura
    m = np.zeros(atl.shape[:2] + (4,), np.float32); m[..., 0] = 0.5; m[..., 1] = 0.5
    m[mask, 0] = 0.40; m[mask, 1] = 0.75; m[mask, 2] = TIPOS['vinilo']; m[mask, 3] = 0.9   # vinilo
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


# ------------------------------------------------------------------ carpetas por equipo y kit (pedido de Agustin 13/12)
def parse_match(txt):
    d = {}
    for part in txt.split('|'):
        if '=' in part:
            k, v = part.split('=', 1); d[k.strip()] = v.strip()
    return d


def hexcol(s):
    s = (s or '').lstrip('#')
    if len(s) < 6: return None
    try: return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0
    except ValueError: return None


def link(src, dst):
    if not os.path.exists(src): return False
    if os.path.exists(dst): os.remove(dst)
    try: os.link(src, dst)               # mismo disco: no ocupa lugar de mas
    except OSError:
        import shutil; shutil.copyfile(src, dst)
    return True


def organize(root):
    """kits_hd\\equipos\\<id equipo> <nombre>\\kit<N> <KitFile> (jugador|arquero)\\: kit, srm, normales, material, escudo y dorsal
    con nombres claros + ficha.txt con todos los ids. De que equipo y kit es cada huella sale del catalogo (Sider) y del color del
    pecho del kit contra ShirtColor1/2 de cada lado y del arquero; el dorsal sale de la pareja kit + atlas vista en el mismo dibujo."""
    org = os.path.join(root, 'originales'); p = os.path.join(org, 'catalogo.txt')
    if not os.path.exists(p): print('sin catalogo.txt: nada que ordenar'); return
    kits, pairs = {}, {}
    for line in open(p, encoding='latin-1'):
        f = [x.strip() for x in line.split(';')]
        if len(f) >= 6 and f[1] == 'kit': kits.setdefault(f[2], parse_match(f[-1]))
        elif len(f) >= 4 and f[1] == 'pareja':
            a = f[2].split(' usa el atlas ')
            if len(a) == 2: pairs.setdefault(a[0], a[1])
    crests = {}
    ep = os.path.join(root, '..', '..', 'Dream Patch Sider', 'modules', 'PES21FX_escudos.txt')
    for kid, m in kits.items():
        bp = os.path.join(org, kid + '_bsm.dds')
        if not os.path.exists(bp): continue
        b = read_dds(bp)[0].astype(np.float32) / 255.0
        h, w = b.shape[:2]
        chest = np.concatenate([b[int(h * .25):int(h * .35), int(w * .2):int(w * .3), :3].reshape(-1, 3),
                                b[int(h * .25):int(h * .35), int(w * .7):int(w * .8), :3].reshape(-1, 3)]).mean(0)
        best = None
        for side in ('home', 'away'):
            for role, k1, k2 in (('jugador', side + '_color1', side + '_color2'), ('arquero', side + '_gk_color1', side + '_gk_color2')):
                for k in (k1, k2):
                    c = hexcol(m.get(k))
                    if c is None: continue
                    dist = float(np.linalg.norm(chest - c))
                    if best is None or dist < best[0]: best = (dist, side, role)
        if best is None: print('%s: sin datos de Sider para ubicarlo' % kid); continue
        _, side, role = best
        tid = m.get(side, '?'); name = (m.get(side + '_name') or 'sin nombre').replace('\\', '_').replace('/', '_')
        kfile = m.get(side + ('_gk_kitfile' if role == 'arquero' else '_kitfile'), '')
        knum = m.get(side + '_kit', '?') if role == 'jugador' else 'gk'
        d = os.path.join(root, 'equipos', '%s %s' % (tid, name), 'kit%s %s (%s)' % (knum, kfile or kid, role))
        os.makedirs(d, exist_ok=True)
        got = []
        for src, dst in ((os.path.join(org, kid + '_bsm.dds'), 'kit.dds'), (os.path.join(root, kid + '_bsm_4k.dds'), 'kit_4k.dds'),
                         (os.path.join(org, kid + '_srm.dds'), 'srm.dds'), (os.path.join(root, kid + '_srm_4k.dds'), 'srm_4k.dds'),
                         (os.path.join(org, kid + '_trama_nrm.dds'), 'normal_trama_del_juego.dds'),
                         (os.path.join(root, kid + '_escudo.dds'), 'normal_escudo.dds'), (os.path.join(root, kid + '_detalle.dds'), 'normal_detalles.dds'),
                         (os.path.join(root, kid + '_mat.dds'), 'material.dds')):
            if link(src, os.path.join(d, dst)): got.append(dst)
        for nm, dst in (('_escudo', 'normal_escudo'), ('_detalle', 'normal_detalles'), ('_mat', 'material')):
            link(os.path.join(root, 'vistas', kid + nm + '.png'), os.path.join(d, dst + '.png'))
            link(os.path.join(root, 'fox', kid + nm + '.ftex'), os.path.join(d, dst + '.ftex'))
        Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8)).save(os.path.join(d, 'kit.png'))
        # escudo del equipo: recorte de la mancha que el generador tomo como escudo
        try:
            esc = read_dds(os.path.join(root, kid + '_escudo.dds'))[0]
            cov = esc[..., 3] > 40
            if cov.any():
                ys, xs = np.where(cov); s2 = esc.shape[0] / h
                y0, y1, x0, x1 = int(ys.min() / s2), int(ys.max() / s2) + 1, int(xs.min() / s2), int(xs.max() / s2) + 1
                Image.fromarray((b[y0:y1, x0:x1] * 255).astype(np.uint8)).save(os.path.join(d, 'escudo.png')); got.append('escudo.png')
        except Exception:
            pass
        aid = pairs.get(kid, '')
        if aid:
            for src, dst in ((os.path.join(org, aid + '_atlas.dds'), 'dorsal_atlas.dds'), (os.path.join(root, aid + '_nrm.dds'), 'normal_dorsal.dds'),
                             (os.path.join(root, aid + '_mat.dds'), 'material_dorsal.dds'), (os.path.join(root, 'vistas', aid + '_nrm.png'), 'normal_dorsal.png'),
                             (os.path.join(root, 'fox', aid + '_nrm.ftex'), 'normal_dorsal.ftex')):
                if link(src, os.path.join(d, dst)): got.append(dst)
            try: Image.fromarray(read_dds(os.path.join(org, aid + '_atlas.dds'))[0]).save(os.path.join(d, 'dorsal_atlas.png'))
            except Exception: pass
        crest = m.get(side + '_crest', '-1')
        ficha = ['FICHA DEL KIT (tools/kits_hd.py, datos de Sider + huellas de la DLL)',
                 'equipo: id %s, %s (%s)' % (tid, m.get(side + '_name', ''), 'local' if side == 'home' else 'visitante'),
                 'kit: numero %s de kitserver, %s, KitFile %s' % (knum, role, kfile),
                 'dorsales: espalda %s, pecho %s, pierna / nombre %s' % (m.get(side + ('_gk_backnumbers' if role == 'arquero' else '_backnumbers'), ''),
                                                                       m.get(side + '_chestnumbers', ''), m.get(side + '_namefont', '')),
                 'escudo del equipo: %s' % {'1': 'bordado', '0': 'impreso / termoaplicado'}.get(crest, 'sin dato'),
                 'colores: camiseta %s / %s, arquero %s / %s, short %s' % (m.get(side + '_color1', ''), m.get(side + '_color2', ''),
                                                                      m.get(side + '_gk_color1', ''), m.get(side + '_gk_color2', ''), m.get(side + '_shorts_color', '')),
                 'huella del kit (archivos que carga la DLL en kits_hd\\): %s   atlas del dorsal: %s' % (kid, aid or 'no visto todavia'),
                 'archivos: ' + ', '.join(got),
                 'Para cambiar algo: editar el .dds de kits_hd\\ con el nombre de la huella (estos son enlaces / copias para ver).']
        open(os.path.join(d, 'ficha.txt'), 'w', encoding='utf-8').write('\r\n'.join(ficha) + '\r\n')
        print('ordenado: %s' % d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('--solo', default=''); ap.add_argument('--rehacer', action='store_true')
    ap.add_argument('--modelo', default=''); ap.add_argument('--tile', type=int, default=256); ap.add_argument('--sin-4k', action='store_true')
    ap.add_argument('--escudo', default='', help='x0,y0,x1,y1 (0..1) zona del escudo, para --solo con un kit')
    ap.add_argument('--solo-ordenar', action='store_true', help='solo arma las carpetas por equipo y kit')
    ap.add_argument('--zonas', default='', help='tipo:x0,y0,x1,y1;... (tipo = bordado / metal / termo / vinilo), para --solo con un kit')
    ap.add_argument('--foto', default='', help='foto del kit real; --foto-zonas fx0,fy0,fx1,fy1>x0,y0,x1,y1;... (caja en la foto > caja en el kit)')
    ap.add_argument('--foto-zonas', default='')
    ap.add_argument('--dibujo', default='', help='png>x0,y0,x1,y1>tipo;... estampado redibujado (RGBA + _altura.png) en esa caja del kit')
    o = ap.parse_args()
    org = os.path.join(o.root, 'originales'); os.makedirs(os.path.join(o.root, 'vistas'), exist_ok=True)
    solo = set(x for x in o.solo.split(',') if x)
    box = tuple(float(v) for v in o.escudo.split(',')) if o.escudo else None
    zonas = [(z.split(':')[0], tuple(float(v) for v in z.split(':')[1].split(','))) for z in o.zonas.split(';') if z] or None
    foto = np.asarray(Image.open(o.foto).convert('RGB'), np.float32) / 255 if o.foto else None
    dib = [tuple(z.split('>')) for z in o.dibujo.split(';') if z]
    fz = [tuple(tuple(float(v) for v in p.split(',')) for p in z.split('>')) for z in o.foto_zonas.split(';') if z]
    ia = Ia(o.modelo, o.tile) if o.modelo else None
    cat = catalog(o.root)
    if o.solo_ordenar:
        organize(o.root); return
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
                if foto is not None:
                    for fb, kb in fz: rgb = paste_photo(rgb, foto, fb, kb)
                extra = []
                for dp, kb, dt in dib:
                    rgb, em, eh, emt = paste_vector(rgb, dp, tuple(float(v) for v in kb.split(',')))
                    if em is not None: extra.append((dt, em, eh, emt))
                big = np.concatenate([rgb, up_alpha(b[..., 3:4], size)], -1)
                write_dds(out(kid + '_bsm_4k.dds'), mips(big), 99 if srgb else 98)
                sp = os.path.join(org, kid + '_srm.dds')
                if os.path.exists(sp):
                    srm, sf, ss = read_dds(sp); s = srm.astype(np.float32) / 255.0
                    write_dds(out(kid + '_srm_4k.dds'), mips(np.clip(lanczos(s, (s.shape[1] * 2, s.shape[0] * 2)), 0, 1)), 98)
                src, scale = big, 2.0
            else:
                src, scale = b, 1.0
            esc, det, mat, vista, nc, n = kit_maps(src, scale, box, zonas, extra if not o.sin_4k else None)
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


    organize(o.root)


if __name__ == '__main__':
    main()
