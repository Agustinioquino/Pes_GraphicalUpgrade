import sys, os, zlib, shutil
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import fpk_edit as FE, fmdl as FM
from fmdl import Fmdl
OUT = '/mnt/project-files/instalar/20261221_medias_uv'
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff); rd = lambda p: open(p, 'rb').read()
I = '/mnt/project-files/instalar/'
VIVO = I + '20261220_pants_originales/livecpk/TorsoBody/Asset/model/character/#Win/common_package.fpk'
MSV = I + '20261220_piernas_v10/Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/#Win/socks_middle.fmdl'
TB = 'livecpk/TorsoBody/Asset/model/character/'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/'
base = rd(VIVO); f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
L = ['MEDIAS: UV ARREGLADA (21/12/2026) - CRC (vivo esperado -> nuevo)', '']
cnt = []
for n in ('socks_short', 'socks_middle', 'socks_long'):
    b = rd('/tmp/uvm/o1/%s.fmdl' % n)
    a = FM.meshes(Fmdl('/tmp/uvm/o1/%s.fmdl' % n)); 
    open('/tmp/uvm/pk/old.fmdl','wb').write(antes[key(n)]); o = FM.meshes(Fmdl('/tmp/uvm/pk/old.fmdl'))
    cnt.append((n, [len(m['faces'])*3 for m in o], [len(m['faces'])*3 for m in a], [len(m['pos']) for m in o], [len(m['pos']) for m in a]))
    assert FE.put(f, key(n), b) == 'cambiada', n
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
ch = [key(n) for n in ('socks_short', 'socks_middle', 'socks_long')]
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in ch)
def poner(rel, blob, vivo):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob)
    L.append('%-9s -> %s   %s' % (vivo, crc(blob), rel.replace('/', '\\')))
poner(TB + '#Win/common_package.fpk', new, crc(base))
poner(MS + '#Win/socks_middle.fmdl', rd('/tmp/uvm/o1/socks_middle.fmdl'), crc(rd(MSV)))
poner(TB + 'common/sourceimages/#windx11/socks_nrm.ftex', rd('/tmp/uvm/tex1/socks_nrm.ftex'), 'FCEF6BDA')
L += ['', 'Dentro del common_package.fpk cambian solo socks_short, socks_middle, socks_long; el resto de las entradas queda byte a byte igual.',
      'Conteos de indices / vertices (antes -> despues):'] + ['  %s: %s -> %s / %s -> %s' % c for c in cnt]
L += ['NO necesita DLL, ini ni shaders. No cambian: socks_noguard, socks_noguard de Messi, piernas, shorts.']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n')
print('\n'.join(L))
