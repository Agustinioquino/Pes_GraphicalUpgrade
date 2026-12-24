# (23/12, Agustin: "tenemos que pasar las piernas nuevas las ultimas del visor" / "ahora") paquete "piernas v11" sobre lo instalado
# (v10 del 20/12 + medias UV del 21/12 + pierna_media del padre). Sin DLL, sin shaders, sin ini.
# Lleva: 6 piernas (forma desde la anatomia interna, mismos conteos), medias corta / normal / larga nuevas (alturas 0.300 / 0.480 /
# 0.625, tobillo, canillera, puno), socks_noguard, calzas y calentadores movidos a la pierna nueva, datos por vertice (pes_limb con
# el alto de la media nuevo, pes_var), venas, las 9 texturas con la forma de reposo y la costura igualada (texturas_juego.py),
# socks_nrm rehorneado y las piezas de Messi 7511. NO lleva shorts ni pants (Agustin 20/12: "volver los pants a la version normal").
#   cwd = carpeta de trabajo (out_B/, tex_juego/, tex_socks/)
#   python3 paquete_v11.py <salida> <fpk vivo> <7511\#Win vivo> <piezas Messi nuevas> <PES21FX\textures vivo>
import sys, os, shutil, zlib
sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0, '/home/user/Pes_GraphicalUpgrade/tools')
import fpk_edit as FE, fmdl as FM
from fmdl import Fmdl
OUT, VIVO, MESSI_VIVO, MESSI_NEW, TEX_VIVO = sys.argv[1:6]
MOD = os.getcwd()
crc = lambda b: '%08X' % (zlib.crc32(b) & 0xffffffff); rd = lambda p: open(p, 'rb').read()
TB = 'Dream Patch Sider/livecpk/TorsoBody/Asset/model/character/'; SI = TB + 'common/sourceimages/#windx11/'
MS = 'Dream Patch Sider/livecpk/Dream Patch 21 Faces/Asset/model/character/face/real/7511/'
# CRC de las texturas vivas (= las del paquete v10 y medias UV; en la PC tienen el mismo tamano y fecha de instalacion)
CRC_V10 = dict(thigh_1_bsm='291F3E01', thigh_2_bsm='59F619C7', thigh_3_bsm='1FF998FF', thigh_4_bsm='85572D6F', thigh_5_bsm='2296ABA7', thigh_6_bsm='7C692114',
               thigh_nrm='12A79F61', thigh_srm='B9282F1E', thigh_trm='2876F659', socks_nrm='0974ABDB')
piernas = ['thigh_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
ropa = ['socks_short', 'socks_middle', 'socks_long', 'socks_noguard', 'spats', 'spats_classic'] + ['tights_%s%s' % (l, c) for l in ('short', 'middle', 'long') for c in ('', '_classic')]
key = lambda n: '/Assets/pes16/model/character/common/%s.fmdl' % n
base = rd(VIVO); assert crc(base) == '34379D05', 'el common_package vivo no es el esperado: ' + crc(base)
f = FE.read(base); antes = {e[0]: e[1] for e in f['ents']}
cambian, iguales, cnt = [], [], []
os.makedirs('/tmp/pk11', exist_ok=True)
for n in piernas + ropa:
    b = rd(os.path.join(MOD, 'out_B', n + '.fmdl')); assert key(n) in antes, n
    if antes[key(n)] == b: iguales.append(n); continue
    open('/tmp/pk11/o.fmdl', 'wb').write(antes[key(n)]); o = FM.meshes(Fmdl('/tmp/pk11/o.fmdl')); a = FM.meshes(Fmdl(os.path.join(MOD, 'out_B', n + '.fmdl')))
    cnt.append('  %-22s indices %s -> %s   vertices %s -> %s' % (n, [len(m['faces']) * 3 for m in o], [len(m['faces']) * 3 for m in a], [len(m['pos']) for m in o], [len(m['pos']) for m in a]))
    assert FE.put(f, key(n), b) == 'cambiada', n; cambian.append(key(n))
new = FE.write(f); chk = {e[0]: e[1] for e in FE.read(new)['ents']}
assert set(chk) == set(antes) and all(chk[k] == antes[k] for k in antes if k not in cambian), 'cambio una entrada que no debia'
L = ['PIERNAS v11: LAS DEL ULTIMO VISOR (23/12/2026) - CRC (vivo esperado -> nuevo)', '']
def poner(rel, blob, vivo):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(blob)
    L.append('%-9s -> %s   %s' % (vivo, crc(blob), rel.replace('/', '\\')))
poner(TB + '#Win/common_package.fpk', new, crc(base))
for t in ['thigh_%d_bsm' % i for i in range(1, 7)] + ['thigh_nrm', 'thigh_srm', 'thigh_trm']:
    poner(SI + t + '.ftex', rd(os.path.join(MOD, 'tex_juego', t + '.ftex')), CRC_V10[t])
poner(SI + 'socks_nrm.ftex', rd(os.path.join(MOD, 'tex_socks', 'socks_nrm.ftex')), CRC_V10['socks_nrm'])
for p in sorted(os.listdir(os.path.join(MOD, 'out_B', 'textures'))):
    if not p.endswith('.dds'): continue
    b = rd(os.path.join(MOD, 'tex_juego' if p == 'pes_veins_thigh.dds' else 'out_B/textures', p)); lv = rd(os.path.join(TEX_VIVO, p))
    if lv == b: iguales.append(p); continue
    poner('PES21FX/textures/' + p, b, crc(lv))
for n in piernas + ropa:
    lv = os.path.join(MESSI_VIVO, n + '.fmdl')
    if not os.path.exists(lv): continue                    # Messi no tiene socks_short / socks_long propias
    src = os.path.join(MESSI_NEW, n + '.fmdl')
    if not os.path.exists(src): assert n in ('socks_middle', 'socks_noguard'), n; src = os.path.join(MOD, 'out_B', n + '.fmdl')
    b = rd(src)
    if b == rd(lv): iguales.append('Messi ' + n); continue
    poner(MS + '#Win/' + n + '.fmdl', b, crc(rd(lv)))
poner(MS + 'sourceimages/#windx11/thigh_bsm.ftex', rd(os.path.join(MOD, 'tex_juego', 'thigh_3_bsm.ftex')), CRC_V10['thigh_3_bsm'])
L += ['', 'Dentro del common_package.fpk cambian solo: ' + ', '.join(k.split('/')[-1] for k in cambian), 'El resto de las entradas queda byte a byte igual (comprobado).',
      'Sin cambio (no van): ' + (', '.join(iguales) or 'nada'), '', 'Conteos (antes -> despues):'] + cnt
L += ['', 'NO necesita DLL: las piernas tienen los mismos conteos (65283 / 65292 / 65295 / 54594 / 56841 / 40710 / 25350) y la DLL no busca las medias por conteo.',
      'No cambian: ini, shaders, cloth.ini, shorts y pants (quedan los de Konami), shorts propios de Messi, face.fpk de Messi.',
      'Los CRC "vivo esperado" de los .ftex son los de los paquetes v10 y medias UV (en la PC coinciden tamano y fecha); el resto se leyo de la PC el 23/12.']
open(os.path.join(OUT, 'crc.txt'), 'w').write('\r\n'.join(L) + '\r\n')
print('\n'.join(L))
