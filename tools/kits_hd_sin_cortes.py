"""PES21 FX - saca los CORTES EN DIAGONAL pintados en el dibujo de un kit de franjas verticales (31/12, hilo vcc50i).
Agustin (sobre la remera de Argentina 2026, kit k7a611c691e23): "y estos cortes?", "no se si eso esta bien".

Que pasa: el kit pinta el tejido de la remera real por ZONAS (ojales chicos, ojales grandes, liso) y las separa con bandas rectas en
diagonal y cunas mas claras u oscuras. En la remera real de adidas (fotos de producto) las zonas cambian con borde redondeado y suave,
y las franjas bajan parejas: el corte recto se lee como un error del modelo o de la sombra.

Que hace, solo en los dos paneles del cuerpo (espalda arriba y frente abajo en la UV de shirt_out, donde las franjas son verticales):
  1. perfil de franjas = mediana de cada columna (color puro de la franja, bordes nitidos)
  2. lo demas se parte en "formas grandes" (claros / oscuros superpuestos: la banda diagonal) y "ojales" (dibujo fino)
  3. las formas grandes se sacan; los ojales quedan, pero se apagan de a poco hacia el borde de su zona (borde suave)
  4. NO toca: escudo, marca, parches, etiquetas, puntadas (todo lo que se aparta mucho del color de su columna) ni nada fuera de los paneles
Sin ruido inventado: todo sale del dibujo del kit.

Uso:  python kits_hd_sin_cortes.py "<...>\\PES21FX\\kits_hd" k7a611c691e23 [--salida carpeta]
Deja: k<huella>_bsm_4k.dds (mismo formato y mips) + vistas\\k<huella>_sin_cortes.png ; el anterior queda como *_bsm_4k_antes.dds
OJO:  la textura comun del juego (2048, la que se ve de lejos) NO se toca: de lejos el dibujo sigue como estaba.
      Despues correr kits_hd_tela.py para que el relieve y el material de la tela salgan del dibujo nuevo.
Necesita: numpy pillow scipy etcpak texture2ddecoder
"""
import argparse, os, shutil, struct, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

U0, U1 = 0.344, 0.656                               # ancho de shirt_out en la UV del kit (medido en el modelo de Konami)
PANELES = ((0.030, 0.405), (0.612, 0.893))          # espalda y frente (v), sin la nuca ni el escote
LUM = np.array([0.299, 0.587, 0.114], np.float32)


def suavizar(bsm, zona=110.0, banda=0.0):
    """bsm uint8 HxWx4 (kit en alta). -> (nuevo uint8, mascara protegida 0..1, cambio por pixel)"""
    H, W = bsm.shape[:2]; k = W / 4096.0
    I = bsm[..., :3].astype(np.float32)
    u0, u1 = int(U0 * W), int(U1 * W) + 1
    out = I.copy(); prot_all = np.zeros((H, W), np.float32); camb = np.zeros((H, W), np.float32)
    for (v0, v1) in PANELES:
        r0, r1 = int(v0 * H), int(v1 * H)
        R = I[r0:r1, u0:u1]
        col = np.median(R, axis=0, keepdims=True)                                       # perfil de las franjas
        Rz = R - col                                                                    # ojales, formas superpuestas, estampados
        fuerte = np.abs(Rz).max(-1) > 34                                                # estampados, etiquetas, puntadas
        fuerte = ndi.binary_opening(fuerte, iterations=1) | (ndi.uniform_filter(fuerte.astype(np.float32), max(3, int(9 * k))) > 0.30)
        prot = ndi.gaussian_filter(ndi.binary_dilation(fuerte, iterations=max(1, int(8 * k))).astype(np.float32), 4 * k)
        Rl = np.stack([ndi.gaussian_filter(Rz[..., c], 22 * k) for c in range(3)], -1)  # formas grandes (la banda diagonal)
        Rh = Rz - Rl                                                                    # los ojales
        E = ndi.gaussian_filter(np.abs(Rh @ LUM), 12 * k); Eb = ndi.gaussian_filter(E, zona * k)
        g = np.clip(2.0 * Eb / (E + 0.10) - 1.0, 0, 1)                                  # el dibujo se apaga hacia el borde de su zona
        N = col + Rh * g[..., None] + Rl * banda
        fade = np.ones(r1 - r0, np.float32); n = max(2, int(90 * k))                    # entrada y salida del panel sin escalon
        fade[:n] = np.linspace(0, 1, n); fade[-n:] = np.linspace(1, 0, n)
        wgt = (1 - np.clip(prot, 0, 1)) * fade[:, None]
        out[r0:r1, u0:u1] = R + (N - R) * wgt[..., None]
        prot_all[r0:r1, u0:u1] = prot; camb[r0:r1, u0:u1] = np.abs(N - R).max(-1) * wgt
    o = bsm.copy(); o[..., :3] = np.clip(np.round(out), 0, 255).astype(np.uint8)
    return o, prot_all, camb


def main():
    from caras_hd import read_dds, write_dds
    from kits_hd import mips
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('kit'); ap.add_argument('--salida', default=None)
    ap.add_argument('--zona', type=float, default=110.0, help='ancho del borde suave de las zonas de ojales, en px de 4K')
    a = ap.parse_args()
    src = os.path.join(a.root, a.kit + '_bsm_4k.dds')
    hdr = open(src, 'rb').read(148)
    dxgi = struct.unpack_from('<I', hdr, 128)[0] if hdr[84:88] == b'DX10' else 98
    nmip = struct.unpack_from('<I', hdr, 28)[0]
    bsm = read_dds(src)[0]
    o, prot, camb = suavizar(bsm, a.zona)
    dst = a.salida or a.root
    os.makedirs(os.path.join(dst, 'vistas'), exist_ok=True)
    antes = os.path.join(a.root, a.kit + '_bsm_4k_antes.dds')
    if dst == a.root and not os.path.exists(antes):
        shutil.copy2(src, antes)
    m = mips(o.astype(np.float32) / 255.0)[:max(1, nmip)]
    write_dds(os.path.join(dst, a.kit + '_bsm_4k.dds'), m, dxgi)
    H, W = bsm.shape[:2]
    box = (int(0.33 * W), 0, int(0.67 * W), int(0.92 * H))
    A = Image.fromarray(bsm[..., :3]).crop(box); B = Image.fromarray(o[..., :3]).crop(box)
    S = Image.new('RGB', (A.width * 2 + 16, A.height), (20, 20, 20)); S.paste(A, (0, 0)); S.paste(B, (A.width + 16, 0))
    S.resize((S.width // 2, S.height // 2), Image.LANCZOS).save(os.path.join(dst, 'vistas', a.kit + '_sin_cortes.png'))
    c = camb[camb > 0]
    print('formato %d, %d mips ; cambio medio en los paneles %.2f de 255, p99 %.1f, max %.0f ; protegido %.1f %% del kit' % (
        dxgi, len(m), c.mean() if c.size else 0, np.percentile(c, 99) if c.size else 0, camb.max(), 100 * (prot > 0.5).mean()))


if __name__ == '__main__':
    main()
