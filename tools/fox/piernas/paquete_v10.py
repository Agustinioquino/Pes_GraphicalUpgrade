# (20/12, Agustin: "ok arregla eso y empezemos a pasarlo in game", "el short tiene distintos modelos pants tambien", "modelos que se
# cambia con kitser pant 000, 01") paquete "piernas v10" sobre el v8 instalado (mismos conteos: la DLL del v8 sirve, sin DLL nueva).
# Lleva: 6 piernas (cadera 8 mm adentro, rodilla / gemelo / soleo v9-v10), medias / calzas / calentadores con pesos de pierna hasta
# 0.125, los 4 shorts de cintura del common_package y los pants del kitserver (uniform/cloth 001-014, uniform/nocloth 001-017 menos 016)
# ensanchados SOLO donde la pierna los atraviesa en las 55 animaciones (ajustar_short.py), datos por vertice (pes_limb / pes_var),
# las 9 texturas y las piezas de Messi 7511 (sus shorts propios NO se tocan).
#   python3 paquete_v10.py <salida> <fpk vivo> <carpeta 7511\#Win viva> <carpeta piezas Messi nuevas> <PES21FX\textures viva> <uniform vivo>
import sys, os, shutil, zlib
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import fpk_edit as FE, fmdl as FM
from fmdl import Fmdl
OUT, VIVO, MESSI_VIVO, MESSI_NEW, TEX_VIVO, UNI_VIVO = sys.argv[1:7]
MOD = os.getcwd()   # carpeta de trabajo con out_B/ y tex/
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff)
rd = lambda p: open(p, 'rb').read()
TB = 'livecpk/TorsoBody/Asset/model/character/'; SI = TB + 'common/sourceimages/#windx11/'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/'
LIVE_SI = os.environ.get('VIVO_SI', '')
piernas = ['thigh_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
shorts = ['pants_out_sub', 'pants_in_sub', 'pants_out_sub_tight', 'pants_out_inner_sub']
ropa = ['socks_short', 'socks_middle', 'socks_long', 'socks_noguard', 'spats', 'spats_classic'] + ['tights_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
base = rd(VIVO); f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}
cambian = []; iguales = []
for n in piernas + ropa + shorts:
    b = rd(os.path.join(MOD, 'out_B', n + '.fmdl'))
    assert key(n) in antes, n
    if antes[key(n)] == b: iguales.append(n); continue
    assert FE.put(f, key(n), b) == 'cambiada', n; cambian.append(key(n))
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in cambian), 'cambio una entrada que no debia'
L = ['PIERNAS v10: PIERNA + SHORTS Y PANTS DEL KITSERVER AJUSTADOS (20/12/2026) - CRC (vivo esperado -> nuevo)', '']
def poner(rel, blob, vivo=None):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob)
    L.append('%-9s -> %s   %s' % (vivo or 'NUEVO', crc(blob), rel.replace('/', '\\')))
def vivo(p): return crc(rd(p)) if os.path.exists(p) else '(vivo)'
poner(TB + '#Win/common_package.fpk', new, crc(base))
for t in ['thigh_%d_bsm' % i for i in range(1, 7)] + ['thigh_nrm', 'thigh_srm', 'thigh_trm']:
    b, lv = rd(os.path.join(MOD, 'tex', t + '.ftex')), os.path.join(LIVE_SI, t + '.ftex')
    if LIVE_SI and os.path.exists(lv) and rd(lv) == b: iguales.append(t); continue
    poner(SI + t + '.ftex', b, vivo(lv) if LIVE_SI else '(vivo)')
for p in sorted(os.listdir(os.path.join(MOD, 'out_B', 'textures'))):
    if not p.endswith('.dds'): continue
    b, lv = rd(os.path.join(MOD, 'out_B', 'textures', p)), os.path.join(TEX_VIVO, p)
    if os.path.exists(lv) and rd(lv) == b: iguales.append(p); continue
    poner('PES21FX/textures/' + p, b, vivo(lv))
for n in piernas + ropa:
    src = os.path.join(MESSI_NEW, n + '.fmdl')
    if not os.path.exists(src):
        if n not in ('socks_middle', 'socks_noguard'): continue      # Messi solo tiene esas dos medias propias
        src = os.path.join(MOD, 'out_B', n + '.fmdl')
    lv = os.path.join(MESSI_VIVO, n + '.fmdl'); assert os.path.exists(lv), lv
    b = rd(src)
    if b == rd(lv): iguales.append('Messi ' + n); continue
    poner(MS + '#Win/' + n + '.fmdl', b, crc(rd(lv)))
poner(MS + 'sourceimages/#windx11/thigh_bsm.ftex', rd(os.path.join(MOD, 'tex', 'thigh_3_bsm.ftex')), vivo(os.path.join(MESSI_VIVO, '..', 'sourceimages', '#windx11', 'thigh_bsm.ftex')))
# pants del kitserver (ShortsModel): uniform/cloth (con tela de cloth-mod) y uniform/nocloth (sin tela)
for sub in ('cloth', 'nocloth'):
    for p in sorted(os.listdir(os.path.join(MOD, 'out_B', sub))):
        lv = os.path.join(UNI_VIVO, sub, '#Win', p); assert os.path.exists(lv), lv
        poner(TB + 'uniform/%s/#Win/%s' % (sub, p), rd(os.path.join(MOD, 'out_B', sub, p)), crc(rd(lv)))
L += ['', 'Dentro del common_package.fpk cambian solo: ' + ', '.join(k.split('/')[-1] for k in cambian),
      'Sin cambio (no van): ' + (', '.join(iguales) or 'nada'), 'NO necesita DLL nueva: mismos conteos que el v8 (65283 / 65292 / 65295 / 54594 / 56841 / 40710 / 25350). No cambian: ini, shaders, socks_nrm, pants_016 sin tela, shorts propios de Messi.']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n')
lg = os.path.join(OUT, 'legible'); os.makedirs(lg, exist_ok=True)
for n in ('thigh_short', 'thigh_middle', 'thigh_long', 'pants_out_sub', 'cloth/pants_001'):
    m = FM.meshes(Fmdl(os.path.join(MOD, 'out_B', n + '.fmdl')))[0 if 'cloth' not in n else 1]
    n = n.replace('/', '_')
    with open(lg + '/%s.obj' % n, 'w') as o:
        for p in m['pos']: o.write('v %.5f %.5f %.5f\n' % tuple(p))
        for t in m['uv']: o.write('vt %.5f %.5f\n' % (t[0], 1 - t[1]))
        for a, b2, c in m['faces'] + 1: o.write('f %d/%d %d/%d %d/%d\n' % (a, a, b2, b2, c, c))
for p in sorted(os.listdir(os.path.join(MOD, 'tex'))):
    if p.startswith('vista_thigh') and p.endswith('.png'): shutil.copy(os.path.join(MOD, 'tex', p), lg + '/' + p)
print('\n'.join(L))
