# arma el paquete de instalacion de piernas y medias (fpk + ftex + dds + crc + legible)
import sys, os, shutil, zlib, numpy as np
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import fpk_edit as FE, fmdl as FM
from fmdl import Fmdl
OUT = sys.argv[1] if len(sys.argv) > 1 else '/mnt/project-files/instalar/20261215_piernas_medias'
LIVE = '/mnt/user-data/uploads/eFootball PES 2021/Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/'
SI = 'common/sourceimages/#windx11/'
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff)
MOD = os.path.dirname(os.path.abspath(__file__))
names = ['thigh_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')] + \
        ['socks_short', 'socks_middle', 'socks_long', 'socks_noguard', 'spats', 'spats_classic'] + \
        ['tights_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
base = open(LIVE + '#Win/common_package.fpk', 'rb').read(); f = FE.read(base)
for n in names: assert FE.put(f, '/Assets/pes16/model/character/common/%s.fmdl' % n, open(os.path.join(MOD, 'out_B', n + '.fmdl'), 'rb').read()) == 'cambiada', n
new = FE.write(f)
os.makedirs(OUT + '/livecpk/TorsoBody/Asset/model/character/#Win', exist_ok=True); os.makedirs(OUT + '/livecpk/TorsoBody/Asset/model/character/' + SI, exist_ok=True)
open(OUT + '/livecpk/TorsoBody/Asset/model/character/#Win/common_package.fpk', 'wb').write(new)
L = ['common_package.fpk  base (vivo de la PC al subirlo) %s  nuevo %s' % (crc(base), crc(new))]
for t in ['thigh_%d_bsm' % i for i in range(1, 7)] + ['thigh_nrm', 'thigh_srm', 'thigh_trm', 'socks_nrm']:
    b = open(os.path.join(MOD, 'tex', t + '.ftex'), 'rb').read(); open(OUT + '/livecpk/TorsoBody/Asset/model/character/' + SI + t + '.ftex', 'wb').write(b)
    L.append('%-18s base %s  nuevo %s' % (t + '.ftex', crc(open(LIVE + SI + t + '.ftex', 'rb').read()), crc(b)))
os.makedirs(OUT + '/PES21FX/textures', exist_ok=True)
for d in sorted(os.listdir(os.path.join(MOD, 'out_B/textures'))):
    if d.endswith('.dds'):
        b = open(os.path.join(MOD, 'out_B/textures', d), 'rb').read(); open(OUT + '/PES21FX/textures/' + d, 'wb').write(b); L.append('%-38s nuevo %s' % (d, crc(b)))
open(OUT + '/crc.txt', 'w').write('\n'.join(L) + '\n')
# legible: OBJ de piernas y medias, PNG de texturas
lg = OUT + '/legible'; os.makedirs(lg, exist_ok=True)
for n in ['thigh_short', 'thigh_middle', 'thigh_long', 'socks_short', 'socks_middle', 'socks_long', 'tights_long']:
    m = FM.meshes(Fmdl(os.path.join(MOD, 'out_B', n + '.fmdl')))[0]
    with open(lg + '/%s.obj' % n, 'w') as o:
        for p in m['pos']: o.write('v %.5f %.5f %.5f\n' % tuple(p))
        for t in m['uv']: o.write('vt %.5f %.5f\n' % (t[0], 1 - t[1]))
        for a, b2, c in m['faces'] + 1: o.write('f %d/%d %d/%d %d/%d\n' % (a, a, b2, b2, c, c))
for p in os.listdir(os.path.join(MOD, 'tex')):
    if p.startswith('vista_') and p.endswith('.png'): shutil.copy(os.path.join(MOD, 'tex', p), lg + '/' + p)
print('\n'.join(L))
