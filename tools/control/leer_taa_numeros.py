#!/usr/bin/env python3
"""PES21 FX (27/12) - lee de una o varias fotos los numeros que dibuja e44826863f298e9d con w641 = 1 (bits blancos y negros).
Uso: leer_taa_numeros.py foto1 [foto2 ...]   (el ancho de dibujo sale de la propia foto; si no coincide, --ancho 1920)"""
import struct, sys
from PIL import Image
NOM = ['uno'] + ['cb5[%d].%s' % (9 + i // 4, 'xyzw'[i % 4]) for i in range(16)] + ['cb0[2].' + c for c in 'xyzw'] + [
    'velocidad.x', 'velocidad.y', 'bloque.x', 'bloque.y', 'mascara', 'alfa_prev', 'hist.r', 'hist.g', 'hist.b', 'act.r', 'act.g', 'act.b', 'prof',
    'w331', 'w332', 'cb5[8].x', 'menos2.5']
a = sys.argv[1:]; W = None
if '--ancho' in a: i = a.index('--ancho'); W = int(a[i + 1]); del a[i:i + 2]
cols = []
for f in a:
    im = Image.open(f).convert('L'); w, h = im.size; k = w / float(W or w); H = h / k
    x0 = int(0.60 * w / k); y0 = int(0.30 * H); v = []
    for y in range(38):
        n = 0
        for x in range(32):
            n = n << 1 | (im.getpixel((min(w - 1, int((x0 + x * 8 + 4) * k)), min(h - 1, int((y0 + y * 8 + 4) * k)))) > 127)
        v.append(struct.unpack('<f', struct.pack('<I', n))[0])
    print(f, w, h, 'marcas bien' if v[0] == 1.0 and v[37] == -2.5 else 'MARCAS MAL: %r %r' % (v[0], v[37])); cols.append(v)
for i, n in enumerate(NOM): print('%-12s' % n, '  '.join('%14.7g' % c[i] for c in cols))
