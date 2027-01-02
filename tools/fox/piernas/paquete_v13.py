# (30/12 vcc50i, Agustin: "las piernas tienen muchos errores") paquete "medias, puno cerrado" sobre el v12 instalado el 24/12: SOLO la cara de
# adentro del puno de socks_short / socks_middle / socks_long (puno_media.py) y la socks_middle propia de Messi 7511 (es la comun).
#   python3 paquete_v13.py <salida> <common_package.fpk vivo (v12)> <medias arregladas>
import sys, os, zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import fpk_edit as FE
OUT, VIVO, NEW = sys.argv[1:4]
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff); rd = lambda p: open(p, 'rb').read()
TB = 'Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/#Win/common_package.fpk'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/#Win/socks_middle.fmdl'
V12 = dict(socks_short='35C1762F', socks_middle='16C4E6E3', socks_long='276EC9FB')
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
base = rd(VIVO); assert crc(base) == '48F86163', 'el common_package vivo no es el del v12: ' + crc(base)
f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}; cam = []
for n, c in V12.items():
    assert crc(antes[key(n)]) == c; b = rd(os.path.join(NEW, n + '.fmdl')); assert b != antes[key(n)] and len(b) == len(antes[key(n)])
    assert FE.put(f, key(n), b) == 'cambiada'; cam.append((n, c, crc(b)))
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in [key(n) for n in V12])
L = ['CRC (vivo esperado -> nuevo)', '']
for rel, blob, v in ((TB, new, crc(base)), (MS, rd(os.path.join(NEW, 'socks_middle.fmdl')), V12['socks_middle'])):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob); L.append('%s -> %s   %s' % (v, crc(blob), rel.replace('/', '\\')))
L += ['', 'Dentro del common_package.fpk cambian solo:'] + ['  %-14s %s -> %s' % t for t in cam] + ['El resto queda byte a byte igual (comprobado).']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n'); print('\n'.join(L))
