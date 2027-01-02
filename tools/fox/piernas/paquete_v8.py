# (19/12) paquete "piernas v8": pierna entera hasta el botin en los tres largos, gemelos, grupos en tension, venas (pes_veins_thigh.dds).
# Lleva TODO lo que depende de la forma de la pierna: 6 piernas, medias, calzas y calentadores (fpk), datos de tension y variantes
# por vertice (pes_limb_thigh2_* / pes_var_thigh2_* en PES21FX\textures), las 9 texturas y las piezas de Messi 7511.
# TODO JUNTO: modelo, datos por vertice y textura van a la par.
#   python3 paquete_v6.py <salida> <fpk vivo> <carpeta 7511\#Win viva> <carpeta piezas Messi nuevas> <PES21FX\textures viva>
import sys, os, shutil, zlib
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import fpk_edit as FE, fmdl as FM
from fmdl import Fmdl
OUT, VIVO, MESSI_VIVO, MESSI_NEW, TEX_VIVO = sys.argv[1:6]
MOD = os.getcwd()   # carpeta de trabajo con out_B/ y tex/
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff)
rd = lambda p: open(p, 'rb').read()
TB = 'livecpk/TorsoBody/Asset/model/character/'; SI = TB + 'common/sourceimages/#windx11/'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/'
LIVE_SI = os.environ.get('VIVO_SI', '')
piernas = ['thigh_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
ropa = ['socks_short', 'socks_middle', 'socks_long', 'socks_noguard', 'spats', 'spats_classic'] + ['tights_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
base = rd(VIVO); f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}
cambian = []; iguales = []
for n in piernas + ropa:
    b = rd(os.path.join(MOD, 'out_B', n + '.fmdl'))
    assert key(n) in antes, n
    if antes[key(n)] == b: iguales.append(n); continue
    assert FE.put(f, key(n), b) == 'cambiada', n; cambian.append(key(n))
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in cambian), 'cambio una entrada que no debia'
L = ['PIERNAS v8: PIERNA ENTERA + GEMELOS + GRUPOS EN TENSION + VENAS (19/12/2026) - CRC (vivo esperado -> nuevo)', '']
def poner(rel, blob, vivo=None):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob)
    L.append('%-9s -> %s   %s' % (vivo or 'NUEVO', crc(blob), rel.replace('/', '\\')))
def vivo(p): return crc(rd(p)) if os.path.exists(p) else ('NUEVO' if 'veins_thigh' in p else '(vivo)')
poner(TB + '#Win/common_package.fpk', new, crc(base))
for t in ['thigh_%d_bsm' % i for i in range(1, 7)] + ['thigh_nrm', 'thigh_srm', 'thigh_trm']:
    poner(SI + t + '.ftex', rd(os.path.join(MOD, 'tex', t + '.ftex')), vivo(os.path.join(LIVE_SI, t + '.ftex')) if LIVE_SI else '(vivo)')
for p in sorted(os.listdir(os.path.join(MOD, 'out_B', 'textures'))):
    if p.endswith('.dds'): poner('PES21FX/textures/' + p, rd(os.path.join(MOD, 'out_B', 'textures', p)), vivo(os.path.join(TEX_VIVO, p)))
for n in piernas + ropa:
    src = os.path.join(MESSI_NEW, n + '.fmdl')
    if not os.path.exists(src):
        if n not in ('socks_middle', 'socks_noguard'): continue      # Messi solo tiene esas dos medias propias
        src = os.path.join(MOD, 'out_B', n + '.fmdl')
    lv = os.path.join(MESSI_VIVO, n + '.fmdl'); assert os.path.exists(lv), lv
    b = rd(src)
    if b == rd(lv): iguales.append('Messi ' + n); continue
    poner(MS + '#Win/' + n + '.fmdl', b, crc(rd(lv)))
poner(MS + 'sourceimages/#windx11/thigh_bsm.ftex', rd(os.path.join(MOD, 'tex', 'thigh_3_bsm.ftex')), '05920A54')
L += ['', 'Dentro del common_package.fpk cambian solo: ' + ', '.join(k.split('/')[-1] for k in cambian),
      'Sin cambio (no van): ' + (', '.join(iguales) or 'nada'), 'NECESITA la DLL nueva (conteos 65292 / 65295 / 54594 / 56841 / 40710 / 25350) que arma el hilo que instala. No cambian: ini, socks_nrm, pants.']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n')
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
