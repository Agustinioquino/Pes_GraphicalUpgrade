#!/usr/bin/env python3
r"""Agrega la seccion [clima] (con sus comentarios) del PES21FX_redes.ini del build al ini VIVO de Sider\modules,
justo antes de la primera seccion [..] del vivo, respetando su fin de linea. No toca ninguna otra linea.
Si el vivo ya tiene [clima], no hace nada.   python add_redes_clima.py <build redes.ini> <vivo redes.ini>"""
import sys, zlib, shutil
b = open(sys.argv[1], 'rb').read(); v = open(sys.argv[2], 'rb').read()
crc = lambda d: '%08X' % (zlib.crc32(d) & 0xffffffff)
eol = b'\r\n' if b'\r\n' in v else b'\n'
bl = b.replace(b'\r\n', b'\n').split(b'\n'); vl = v.replace(b'\r\n', b'\n').split(b'\n')
if any(l.strip().lower() == b'[clima]' for l in vl): print('ya tiene [clima]; nada que hacer', crc(v)); sys.exit(0)
i = [k for k, l in enumerate(bl) if l.strip().lower() == b'[clima]'][0]
j = i + 1
while j < len(bl) and not bl[j].lstrip().startswith(b'['): j += 1
blk = bl[i:j]
while blk and blk[-1].strip() == b'': blk.pop()
blk += [b'']
k = next((n for n, l in enumerate(vl) if l.lstrip().startswith(b'[')), len(vl))
out = eol.join(vl[:k] + blk + vl[k:])
shutil.copyfile(sys.argv[2], sys.argv[2] + '.antes_clima_20261129')
open(sys.argv[2], 'wb').write(out)
print('+ [clima] (%d lineas) antes de la linea %d; %s (%d B) -> %s (%d B)' % (len(blk), k + 1, crc(v), len(v), crc(out), len(out)))
