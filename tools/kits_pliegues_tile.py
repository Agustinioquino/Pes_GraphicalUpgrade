"""(31/12 vcc50i) Tile nuevo de las arrugas dinamicas de la ropa: textures\\pes_cloth_folds.dds (t28 de los PS de kit).

POR QUE: el tile del 18/10 tenia crestas cortas y filosas (pocas, con picos de inclinacion de 0.4 a 0.64) y grano fino.
En el juego (capturas del 27/12) cada cresta sale como una raya oscura corta = "manchas de suciedad" (Agustin 31/12:
"hay muchas cosas que funcionan mal como ... los pliegues").
QUE CAMBIA: pliegues LARGOS y blandos como los de una remera de poliester comprimida (referencia: 2.5 a 4 cm entre crestas,
2 mm de alto, lomo redondo y valle un poco mas angosto), que entran y salen de a poco a lo largo. SIN grano ni ruido:
todo sale de senos con fases fijas (el tile es identico cada vez que se genera).
FORMATO (igual que antes, el shader no cambia de lectura): RGBA8 1024x1024 con mips, crestas a lo largo de X,
R,G = normal x,y (n = -gradiente de la altura), B = normal z, A = altura (1 lomo, 0 valle).

Uso: python kits_pliegues_tile.py salida.dds [vista.png]"""
import sys, struct, zlib
import numpy as np

N = 1024
PLIEGUES = 5            # crestas por tile (tile ~16 cm en la remera -> ~3.2 cm entre crestas)
PICO = 0.34             # inclinacion maxima del normal del tile (el viejo llegaba a 0.64 en rayas sueltas)


def altura():
    v, u = np.mgrid[0:N, 0:N].astype(np.float64) / N
    s = lambda k, m, p: np.sin(2 * np.pi * (k * u + m * v) + p)
    # ondulacion: las crestas serpentean despacio (numeros enteros = el tile empalma sin costura)
    w = 0.16 * s(1, 0, 0.7) + 0.09 * s(1, -1, 2.1) + 0.07 * s(2, 1, 4.0) + 0.035 * s(3, 0, 5.3) + 0.08 * s(0, 1, 1.2) + 0.06 * s(0, 2, 2.6) + 0.04 * s(1, 2, 0.3)
    th = 2 * np.pi * (PLIEGUES * v + w)
    c = 0.5 + 0.5 * np.cos(th)
    perfil = 1.0 - (1.0 - c) ** 1.5                      # lomo redondo, valle mas angosto
    # cada pliegue nace y muere de a poco a lo largo (8 a 16 cm), nunca de golpe
    e = 0.62 + 0.22 * s(1, 2, 0.4) + 0.17 * s(2, -1, 3.3) + 0.14 * s(1, 1, 5.0) + 0.08 * s(3, 2, 1.9)
    e = np.clip(e, 0.15, 1.0)
    return perfil * e


def normal(H):
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5
    gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5
    k = PICO / np.hypot(gx, gy).max()
    nx, ny = -gx * k, -gy * k
    return nx, ny


def mips_rgba(H):
    """cadena de mips: se promedia la ALTURA y el normal se recalcula en cada nivel con la misma escala fisica"""
    nx0, ny0 = normal(H)
    k0 = PICO / np.hypot((np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5, (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5).max()
    out = []; h = H.copy(); lvl = 0
    while True:
        n = h.shape[0]
        if n >= 4:
            gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
            nx, ny = -gx * k0 * (2 ** lvl), -gy * k0 * (2 ** lvl)   # pendiente por texel crece 2x por nivel
            nx = np.clip(nx, -PICO, PICO); ny = np.clip(ny, -PICO, PICO)
        else:
            nx = np.zeros_like(h); ny = np.zeros_like(h)
        nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
        px = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz, h / max(H.max(), 1e-6)], -1)
        out.append(np.clip(np.round(px * 255), 0, 255).astype(np.uint8))
        if n == 1: break
        h = 0.25 * (h[0::2, 0::2] + h[1::2, 0::2] + h[0::2, 1::2] + h[1::2, 1::2]); lvl += 1
    return out


def dds(mips):
    w = h = N
    hdr = struct.pack('<4sIIIIIII44x', b'DDS ', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x8, h, w, w * 4, 0, len(mips))
    pf = struct.pack('<II4sIIIII', 32, 0x4, b'DX10', 0, 0, 0, 0, 0)
    caps = struct.pack('<IIIII', 0x1000 | 0x8 | 0x400000, 0, 0, 0, 0)
    dx10 = struct.pack('<IIIII', 28, 3, 0, 1, 0)        # R8G8B8A8_UNORM, textura 2D
    return hdr + pf + caps + dx10 + b''.join(m.tobytes() for m in mips)


if __name__ == '__main__':
    H = altura()
    m = mips_rgba(H)
    d = dds(m)
    open(sys.argv[1], 'wb').write(d)
    nx = m[0][..., 0] / 127.5 - 1; ny = m[0][..., 1] / 127.5 - 1; t = np.hypot(nx, ny)
    print('pes_cloth_folds.dds %d bytes, %d mips, crc %08X' % (len(d), len(m), zlib.crc32(d)))
    print('inclinacion p50 %.3f p90 %.3f p99 %.3f max %.3f' % tuple(np.percentile(t, [50, 90, 99, 100])))
    if len(sys.argv) > 2:
        from PIL import Image
        im = np.concatenate([m[0][..., :3], np.repeat(m[0][..., 3:], 3, -1)], 1)
        Image.fromarray(im).save(sys.argv[2])
