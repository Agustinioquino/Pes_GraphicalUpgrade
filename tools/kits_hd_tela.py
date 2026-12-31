"""PES21 FX - relieve de la TELA de un kit sacado del dibujo del propio kit (31/12, hilo vcc50i).
Agustin: "deberias hacer un nuevo tipo de material y relieve para las remeras y collar mirando la remera original y su material para
la de argentina por ejemplo".

Idea: los kits buenos ya PINTAN el tejido de la remera real (en la Argentina 2026: canaletas dobles en bloques y grilla de puntos del
jacquard de adidas). Ese dibujo es plano: aca se lo convierte en relieve y se lo guarda en k<huella>_detalle.dds (RG normal, B altura,
A cobertura), el mismo archivo que la DLL ya carga en t41 y que los shaders de la camiseta ya suman a la normal (PesKitHdNormals,
fuerza y644). Como sale del dibujo, queda alineado con el color sin tocar UV ni shaders, y solo se carga de cerca (fila 634).

  altura = dibujo fino del kit (luminancia menos su promedio local): lo oscuro es el hueco / la canaleta
  se deja AFUERA: escudo, sponsor, marca y bordes de las franjas (cambios grandes de color), lo que _mat ya marca como estampado,
                  lo que el _detalle ya traia, y la tira del cuello (UV v > 0.905: su acanalado lo hace el shader, fila 911)
  B = 0 (sin desplazamiento: no corre la UV) y A = 0 (no tapa la trama fina del mod: se suma a ella)

Uso:  python kits_hd_tela.py "<...>\\PES21FX\\kits_hd" k7a611c691e23 [--fuerza 3] [--salida carpeta]
Deja:  k<huella>_detalle.dds (BC7 con mips) + vistas\\k<huella>_tela.png (para mirar) ; el anterior queda como *_detalle_antes.dds
Necesita: numpy pillow scipy etcpak texture2ddecoder
"""
import argparse, os, shutil, sys
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caras_hd import read_dds, write_dds
from kits_hd import mips, normal_from_height

CUELLO_V = 0.905      # desde aca para arriba es la tira del cuello (medido: remera hasta 0.90625, tiras desde 0.9126)


def relieve(bsm, mat, det, fuerza=3.0):
    """bsm / mat / det: uint8 HxWx4 del kit en alta. -> (detalle float32 HxWx4 0..1, mascara de tela 0..1, altura)"""
    H, W = bsm.shape[:2]
    lum = (bsm[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)) / 255.0
    k = W / 4096.0
    fino = lum - ndimage.gaussian_filter(lum, 10.0 * k)                 # dibujo fino: canaletas y puntos (2 a 20 px en 4K)
    # cambios GRANDES de color (escudo, sponsor, numeros, borde de franja): no son tejido
    grueso = np.abs(ndimage.gaussian_filter(lum, 2.5 * k) - ndimage.gaussian_filter(lum, 14.0 * k))
    amp = ndimage.maximum_filter(np.abs(fino), int(round(9 * k)) | 1)
    fuera = np.clip((grueso - 0.045) / 0.03, 0, 1)
    fuera = np.maximum(fuera, np.clip((amp - 0.16) / 0.06, 0, 1))        # trazos de mucho contraste = estampado
    if mat is not None:
        fuera = np.maximum(fuera, (mat[..., 3] > 2).astype(np.float32))
    viejo = np.zeros((H, W), bool)
    if det is not None:
        viejo = (np.abs(det[..., 0].astype(int) - 128) > 2) | (np.abs(det[..., 1].astype(int) - 128) > 2) | (det[..., 3] > 2) | (det[..., 2] > 2)
        fuera = np.maximum(fuera, viejo.astype(np.float32))
    fuera[int(CUELLO_V * H):] = np.maximum(fuera[int(CUELLO_V * H):], 0)  # (el cuello se corta abajo, por v)
    fuera = ndimage.gaussian_filter(ndimage.maximum_filter(fuera, int(round(13 * k)) | 1), 3.0 * k)
    tela = 1.0 - np.clip(fuera, 0, 1)
    v = (np.arange(H, dtype=np.float32) + 0.5) / H
    tela *= np.clip((CUELLO_V - v) / 0.004, 0, 1)[:, None]               # tira del cuello: nada (fila 911)
    alt = ndimage.gaussian_filter(np.clip(fino / (ndimage.gaussian_filter(lum, 10.0 * k) + 0.30), -0.12, 0.12), 0.8 * k) * tela
    nx, ny = normal_from_height(alt.astype(np.float32), fuerza * 4.0 / k)
    out = np.zeros((H, W, 4), np.float32)
    out[..., 0], out[..., 1] = nx, ny
    if det is not None:                                                  # lo que ya traia (sponsor, marca) queda igual
        d = det.astype(np.float32) / 255.0
        m = ndimage.gaussian_filter(ndimage.maximum_filter(viejo.astype(np.float32), int(round(7 * k)) | 1), 1.5 * k)[..., None]
        out = out * (1 - m) + d * m
    return out, tela, alt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('kit'); ap.add_argument('--fuerza', type=float, default=3.0); ap.add_argument('--salida', default=None)
    a = ap.parse_args()
    f = lambda s: os.path.join(a.root, a.kit + s)
    bsm = read_dds(f('_bsm_4k.dds'))[0]
    mat = read_dds(f('_mat.dds'))[0] if os.path.exists(f('_mat.dds')) else None
    det = read_dds(f('_detalle.dds'))[0] if os.path.exists(f('_detalle.dds')) else None
    for t in (mat, det):
        assert t is None or t.shape == bsm.shape, 'mapas de distinto tamano'
    out, tela, alt = relieve(bsm, mat, det, a.fuerza)
    dst = a.salida or a.root
    os.makedirs(os.path.join(dst, 'vistas'), exist_ok=True)
    if det is not None and dst == a.root and not os.path.exists(f('_detalle_antes.dds')):
        shutil.copy2(f('_detalle.dds'), f('_detalle_antes.dds'))
    write_dds(os.path.join(dst, a.kit + '_detalle.dds'), mips(out), 98)
    v = out.copy(); v[..., 2] = 1.0; v[..., 3] = 1.0
    im = Image.fromarray((np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8))
    im.resize((2048, 2048), Image.LANCZOS).save(os.path.join(dst, 'vistas', a.kit + '_tela.png'))
    print('tela con relieve: %.1f %% del kit ; inclinacion media %.3f, p99 %.3f' % (
        100 * tela.mean(), np.abs(out[..., :2] * 2 - 1)[tela > 0.5].mean(), np.percentile(np.abs(out[..., :2] * 2 - 1)[tela > 0.5], 99)))


if __name__ == '__main__':
    main()
