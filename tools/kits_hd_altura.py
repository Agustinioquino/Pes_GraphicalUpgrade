"""(14/12) ALTURA (mapa de desplazamiento) en el canal B de las normales de kits_hd (_escudo, _detalle, n<huella>_nrm).

Los archivos de kits_hd.py traen RG = normal de tangente armada desde una altura (normal_from_height) y B vacio. Aca se recupera esa
altura integrando la normal (Frankot-Chellappa: la altura cuyo gradiente mas se parece al de la normal, por FFT), se apoya en 0 donde
no hay estampado (alfa = cobertura) y se guarda en B: 0 = tela, 1 = estampado mas alto (la DLL / shader la escala en mm, fila 644).
RG y A no cambian. Mips de nuevo con kits_hd.mips (float32).

  python kits_hd_altura.py <carpeta con los dds> <carpeta de salida>
"""
import os, sys, struct, glob
import numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kits_hd import mips
from caras_hd import write_dds

ESCALA = 1.2   # altura de kits_hd.py (bevel 0.8 + capas + hilo) que va a B = 1


def leer_mip0(p):
    import texture2ddecoder as t
    b = open(p, 'rb').read(); h, w = struct.unpack('<II', b[12:20])
    if b[84:88] != b'DX10' or struct.unpack('<I', b[128:132])[0] not in (98, 99):
        raise ValueError('se espera BC7: ' + p)
    px = t.decode_bc7(b[148:148 + ((w + 3) // 4) * ((h + 3) // 4) * 16], max(4, w), max(4, h))
    return np.frombuffer(px, np.uint8).reshape(max(4, h), max(4, w), 4)[:h, :w, [2, 1, 0, 3]].astype(np.float32) / 255.0


def integrar(gx, gy):
    """Frankot-Chellappa (con espejo para no envolver los bordes)"""
    h, w = gx.shape
    GX = np.concatenate([np.concatenate([gx, -gx[:, ::-1]], 1), np.concatenate([gx[::-1], -gx[::-1, ::-1]], 1)], 0)
    GY = np.concatenate([np.concatenate([gy, gy[:, ::-1]], 1), np.concatenate([-gy[::-1], -gy[::-1, ::-1]], 1)], 0)
    H, W = GX.shape
    u = np.fft.fftfreq(W) * 2 * np.pi; v = np.fft.fftfreq(H) * 2 * np.pi
    U, V = np.meshgrid(u, v)
    d = U ** 2 + V ** 2; d[0, 0] = 1
    Z = (-1j * U * np.fft.fft2(GX) - 1j * V * np.fft.fft2(GY)) / d; Z[0, 0] = 0
    return np.real(np.fft.ifft2(Z))[:h, :w]


def altura(img):
    n = img[..., :2] * 2 - 1
    nz = np.sqrt(np.clip(1 - (n ** 2).sum(-1), 0.02, 1))
    # normal_from_height: n = (-gx s, -gy s, 1) / |.|  ->  gx s = -nx / nz  (la fuerza s se cancela con ESCALA de abajo:
    # 6 escudo, 5 detalle / dorsal; se usa 5.5 para todos, la diferencia la pone la fila 644)
    gx = -n[..., 0] / nz / 5.5; gy = -n[..., 1] / nz / 5.5
    # el sobel / 8 de kits_hd es la derivada por texel con eje y hacia abajo (como las filas de la imagen): igual que aca
    z = integrar(gx, gy)
    cov = img[..., 3]
    fuera = ndimage.binary_dilation(cov > 0.03, iterations=4) == 0
    base = np.median(z[fuera]) if fuera.any() else z.min()
    # deriva de la integracion: se saca un plano lento ajustado afuera de los estampados
    lento = ndimage.gaussian_filter(np.where(fuera, z - base, 0), 24) / np.maximum(ndimage.gaussian_filter(fuera.astype(np.float32), 24), 1e-3)
    z = z - base - lento
    m = np.clip(ndimage.gaussian_filter(cov, 1.0) / 0.3, 0, 1)
    return np.clip(z / ESCALA, 0, 1) * m


def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    for p in sorted(glob.glob(os.path.join(src, '*.dds'))):
        nm = os.path.basename(p)
        if not nm.endswith(('_escudo.dds', '_detalle.dds', '_nrm.dds')):
            continue
        img = leer_mip0(p)
        img[..., 2] = altura(img)
        write_dds(os.path.join(dst, nm), mips(img), 98)
        b = img[..., 2]
        print('%-28s %5dx%-5d  altura max %.2f  media en estampado %.2f' % (nm, img.shape[1], img.shape[0], b.max(), b[img[..., 3] > 0.3].mean() if (img[..., 3] > 0.3).any() else 0))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
