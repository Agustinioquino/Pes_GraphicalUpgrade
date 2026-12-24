# (24/12 vcc50i, Agustin: "en algunos botines tambien se ve como la media atraviesa el botin" / "me gustaba la forma")
# paquete "piernas v12" sobre el v11 instalado el 23/12: SOLO el tobillo.
#   - socks_short / socks_middle / socks_long: pesos del tobillo de la media de Konami y ancho de Konami dentro del botin
#     (tobillo_pie.py). De y 0.15 para arriba no cambia ningun vertice.
#   - thigh_short / thigh_middle / thigh_long: se anulan los triangulos de piel (y de la malla de barro) por debajo de y 0.205
#     (pierna_sin_tobillo.py). Mismos vertices y mismos conteos de indices: no cambian DLL, dds ni cloth-mod.
#   - Messi 7511: sus tres piernas propias con el mismo recorte y su socks_middle (es la comun).
# Sin DLL, sin shaders, sin ini, sin texturas.
#   python3 paquete_v12.py <salida> <common_package.fpk vivo (v11)> <medias y piernas arregladas> <piernas de Messi arregladas>
import sys, os, zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import fpk_edit as FE
OUT, VIVO, NEW, MESSI_NEW = sys.argv[1:5]
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff); rd = lambda p: open(p, 'rb').read()
TB = 'Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/'
# CRC vivos esperados = los que dejo el paquete v11 (crc.txt de /mnt/project-files/instalar/20261223_piernas_v11)
V11 = dict(socks_short='B743CD88', socks_middle='3683931A', socks_long='FE672C7F', thigh_short='15679DEF', thigh_middle='1332E28A', thigh_long='2D7E3396')
V11_MESSI = dict(thigh_short='A48CBCBA', thigh_middle='E9EA308C', thigh_long='03C1F72D', socks_middle='3683931A')
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
base = rd(VIVO); assert crc(base) == '03635FF5', 'el common_package vivo no es el del v11: ' + crc(base)
f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}; cambian = []
for n, c in V11.items():
    assert crc(antes[key(n)]) == c, (n, crc(antes[key(n)]), c)
    b = rd(os.path.join(NEW, n + '.fmdl')); assert b != antes[key(n)], n
    assert FE.put(f, key(n), b) == 'cambiada', n; cambian.append((n, c, crc(b)))
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in [key(n) for n, _, _ in cambian]), 'cambio una entrada que no debia'
L = ['PIERNAS v12: TOBILLO DE LAS MEDIAS Y PIEL BAJO LA MEDIA (24/12/2026) - CRC (vivo esperado -> nuevo)', '']
def poner(rel, blob, vivo):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob)
    L.append('%-9s -> %s   %s' % (vivo, crc(blob), rel.replace('/', '\\')))
poner(TB + '#Win/common_package.fpk', new, crc(base))
for n, c in V11_MESSI.items():
    poner(MS + '#Win/' + n + '.fmdl', rd(os.path.join(NEW if n.startswith('socks') else MESSI_NEW, n + '.fmdl')), c)
L += ['', 'Dentro del common_package.fpk cambian solo (antes -> despues):'] + ['  %-14s %s -> %s' % t for t in cambian]
L += ['El resto de las entradas queda byte a byte igual (comprobado).', '',
      'NO necesita DLL ni dds nuevos: las piernas conservan vertices y conteos (65283 / 65292 / 65295 y 54594 de barro); los triangulos sacados quedan anulados (a,a,a).',
      'No cambian: thigh_*_classic, socks_noguard, calzas, calentadores, vendas, texturas, ini, shaders, cloth.ini.',
      'Para volver atras: copiar encima los mismos archivos del paquete 20261223_piernas_v11.']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n')
print('\n'.join(L))
