# (19/12) paquete "pierna con UV pareja": las 6 piernas comunes y las 6 de Messi 7511 con la UV nueva (uvs.py), todas las texturas de
# la pierna horneadas sobre esa UV (texturas.py v5) y las medias normal / larga con el acanalado solo en el doblez (medias.py 16/12).
# TODO JUNTO: modelo y textura comparten la UV; uno sin el otro deja la piel revuelta.
#   python3 paquete_uv.py <salida> <fpk vivo> <fpk con medias acanaladas> <carpeta 7511\#Win viva> <carpeta piernas Messi con UV nueva>
import sys, os, shutil, zlib
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import fpk_edit as FE, fmdl as FM
from fmdl import Fmdl
OUT, VIVO, ACAN, MESSI_VIVO, MESSI_NEW = sys.argv[1:6]
MOD = os.getcwd()   # carpeta de trabajo con out_B/ y tex/
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff)
TB = 'livecpk/TorsoBody/Asset/model/character/'; SI = TB + 'common/sourceimages/#windx11/'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/'
LIVE_SI = os.environ.get('VIVO_SI', '')   # carpeta viva de texturas (opcional, para anotar el CRC esperado)
piernas = ['thigh_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
base = open(VIVO, 'rb').read(); f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}
acan = {e[0]: e[1] for e in FE.read(open(ACAN, 'rb').read())['ents']}
cambian = []
for n in piernas:
    assert FE.put(f, key(n), open(os.path.join(MOD, 'out_B', n + '.fmdl'), 'rb').read()) == 'cambiada', n; cambian.append(key(n))
for n in ('socks_middle', 'socks_long'):
    assert FE.put(f, key(n), acan[key(n)]) == 'cambiada'; cambian.append(key(n))
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in cambian), 'cambio una entrada que no debia'
assert all(chk[k] != antes[k] for k in cambian)
L = ['PIERNA CON UV PAREJA + TEXTURAS v5 + MEDIAS ACANALADAS (19/12/2026) - CRC (vivo esperado -> nuevo)', '']
def poner(rel, blob, vivo=None):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob)
    L.append('%-9s -> %s   %s' % (vivo or 'NUEVO', crc(blob), rel.replace('/', '\\')))
poner(TB + '#Win/common_package.fpk', new, crc(base))
for t in ['thigh_%d_bsm' % i for i in range(1, 7)] + ['thigh_nrm', 'thigh_srm', 'thigh_trm']:
    b = open(os.path.join(MOD, 'tex', t + '.ftex'), 'rb').read()
    lv = os.path.join(LIVE_SI, t + '.ftex'); poner(SI + t + '.ftex', b, crc(open(lv, 'rb').read()) if LIVE_SI and os.path.exists(lv) else '(vivo)')
for n in piernas:
    poner(MS + '#Win/' + n + '.fmdl', open(os.path.join(MESSI_NEW, n + '.fmdl'), 'rb').read(), crc(open(os.path.join(MESSI_VIVO, n + '.fmdl'), 'rb').read()))
poner(MS + '#Win/socks_middle.fmdl', open(os.environ['MESSI_SOCKS'], 'rb').read(), crc(open(os.path.join(MESSI_VIVO, 'socks_middle.fmdl'), 'rb').read()))
poner(MS + 'sourceimages/#windx11/thigh_bsm.ftex', open(os.path.join(MOD, 'tex', 'thigh_3_bsm.ftex'), 'rb').read(), '05920A54')
L += ['', 'Dentro del common_package.fpk cambian solo: ' + ', '.join(k.split('/')[-1] for k in cambian),
      'No cambian: DLL, shaders, ini, pes_limb_thigh2_*.dds, pes_var_thigh2_*.dds, medias cortas, calzas.']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n')
# legible: OBJ con la UV nueva y PNG de las texturas
lg = os.path.join(OUT, 'legible'); os.makedirs(lg, exist_ok=True)
for n in ('thigh_short', 'thigh_middle', 'thigh_long'):
    m = FM.meshes(Fmdl(os.path.join(MOD, 'out_B', n + '.fmdl')))[0]
    with open(lg + '/%s.obj' % n, 'w') as o:
        for p in m['pos']: o.write('v %.5f %.5f %.5f\n' % tuple(p))
        for t in m['uv']: o.write('vt %.5f %.5f\n' % (t[0], 1 - t[1]))
        for a, b2, c in m['faces'] + 1: o.write('f %d/%d %d/%d %d/%d\n' % (a, a, b2, b2, c, c))
for p in sorted(os.listdir(os.path.join(MOD, 'tex'))):
    if p.startswith('vista_thigh') and p.endswith('.png'): shutil.copy(os.path.join(MOD, 'tex', p), lg + '/' + p)
print('\n'.join(L))
