"""(15/12) Parche de campeon COPA AMERICA 2024 desde la GRAFICA LIMPIA que paso Agustin (640x640, fondo blanco) + los materiales
de la FOTO REAL del parche (tambien suya): las partes en relieve son FLOCK (fieltro aterciopelado, mate) dorado y blanco; el fondo es
BORDADO con hilo METALIZADO (dorado palido verdoso, con el dibujo de chevrones). La grafica viene saturada (naranja / amarillo):
se reemplazan los colores por los medidos en la foto.
Salida (para kits_hd.py --dibujo): <out>.png RGBA, <out>_altura.png, <out>_mat.png (material por pixel en el formato del _mat de
kits_hd: R rough, G spec (0.5 = juego), B tipo (0.66 termo / flock, 1 bordado), A peso).
uso: python3 parche_desde_grafica.py grafica.png salida.png"""
import sys, numpy as np
from PIL import Image
from scipy import ndimage

# colores medidos en la foto real (promedio 8x8): flock dorado, flock blanco, fondo metalizado (claro / oscuro del chevron)
FLOCK_ORO = np.array([214, 172, 100]) / 255.0
FLOCK_BL = np.array([240, 237, 230]) / 255.0
MET_CL = np.array([192, 181, 146]) / 255.0
MET_OS = np.array([158, 150, 118]) / 255.0


def main(src, out):
    a = np.asarray(Image.open(src).convert('RGB'), np.float32) / 255.0
    h, w = a.shape[:2]
    mx, mn = a.max(-1), a.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    lum = a @ np.array([0.299, 0.587, 0.114])
    # fondo de la imagen (y la sombra gris del render): claro y sin color, pegado a los bordes
    bgc = (sat < 0.18) & (lum > 0.55)
    lab, n = ndimage.label(bgc)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(edge))
    sil = ndimage.binary_fill_holes(~bg)
    sil = ndimage.binary_opening(sil, iterations=2)
    white = (sat < 0.18) & (lum > 0.80) & sil
    # naranja (relieve de flock) vs amarillo (fondo metalizado con chevrones): por la diferencia R - G
    rg = a[..., 0] - a[..., 1]
    # el fondo de la grafica tambien vira a naranja hacia la derecha (degrade), pero es naranja PURO (B ~ 0); el flock trae algo de
    # azul (203, 128, 27): se separan por B. Se limpia con apertura / cierre (los bordes con antialias quedan del lado correcto)
    orange = sil & ~white & (rg > 0.22) & (a[..., 2] > 0.045) & (a[..., 1] < 0.60)
    orange = ndimage.binary_closing(ndimage.binary_opening(orange, iterations=1), iterations=1) & sil & ~white
    # canto de afuera (fuera del filete blanco): en la grafica es un degrade amarillo de render 3D; en la foto es flock dorado
    rim = sil & ~ndimage.binary_erosion(sil, iterations=max(2, int(w * 0.018))) & ~white
    orange |= rim
    metal = sil & ~white & ~orange
    # chevron: en el fondo, amarillo claro = hilo claro, oliva = hilo oscuro
    t = np.clip((lum - 0.55) / 0.25, 0, 1)
    col = np.zeros((h, w, 3), np.float32)
    col[orange] = FLOCK_ORO; col[white] = FLOCK_BL
    col[metal] = (MET_OS + (MET_CL - MET_OS) * t[..., None])[metal]
    # borde suave entre zonas (la grafica tiene antialias)
    for c in range(3): col[..., c] = np.where(sil, ndimage.gaussian_filter(col[..., c], 0.6), 0)
    alpha = ndimage.gaussian_filter(sil.astype(np.float32), 0.7)
    Image.fromarray((np.dstack([col, alpha]) * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(out)
    # altura: flock levantado y redondeado (almohadilla), fondo bordado bajo con el chevron apenas marcado
    felt = (orange | white).astype(np.float32)
    dist = ndimage.distance_transform_edt(felt > 0.5)
    pill = np.clip(dist / (w * 0.006), 0, 1) ** 0.5
    hgt = felt * (0.55 + 0.35 * pill) + metal * (0.12 + 0.06 * t)
    hgt = ndimage.gaussian_filter(hgt, 0.8) * sil
    Image.fromarray((hgt * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(out[:-4] + '_altura.png')
    # material: flock = muy aspero y sin brillo (terciopelo), tipo termo (relieve desde el dibujo); fondo = bordado metalizado
    mat = np.zeros((h, w, 4), np.float32); mat[..., 0] = 0.5; mat[..., 1] = 0.5
    fl = orange | white
    mat[fl] = (0.85, 0.18, 0.66, 0.95)
    mat[metal] = (0.30, 0.95, 1.0, 0.95)
    mat[~sil] = (0.5, 0.5, 0, 0)
    Image.fromarray((mat * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(out[:-4] + '_mat.png')
    print('parche %dx%d: flock %.0f %%, metal %.0f %%' % (w, h, 100 * fl.sum() / sil.sum(), 100 * metal.sum() / sil.sum()))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
