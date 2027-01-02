# PES21 FX (02/01/2027 vcc50i) - arma el paquete del recorte por tramos desde los archivos VIVOS (copias de solo lectura):
#   common_package.fpk con las 6 piernas ordenadas, cuerpo_u_1..6.fmdl ordenados, una tabla por malla, prendas.txt y crc.txt.
# No cambia vertices ni cantidades de indices: la imagen es la misma con o sin la parte de la DLL (ver tramos.py).
# Tablas version 2: bandas que terminan en una fila entera de la malla (borde parejo), con minimo y maximo por banda.
# Uso: python3 armar_paquete.py <common_package.fpk vivo> <carpeta de cuerpo_u vivos> <salida>
import sys, os, zlib, tempfile
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
import fpk_edit, tramos as T, planes

FPK, CU, OUT = sys.argv[1:4]
PIERNAS = ('thigh_short', 'thigh_middle', 'thigh_long', 'thigh_short_classic', 'thigh_middle_classic', 'thigh_long_classic')
crc = lambda b: zlib.crc32(b) & 0xffffffff
os.makedirs(OUT + '/tablas', exist_ok=True); os.makedirs(OUT + '/cuerpo', exist_ok=True)
tmp = tempfile.mkdtemp(); L = []

d = open(FPK, 'rb').read(); f = fpk_edit.read(d)
assert fpk_edit.write(f) == d, 'el fpk no se rearma igual'
hechas = 0
for e in f['ents']:
    n = e[0].rsplit('/', 1)[1].rsplit('.', 1)
    if n[0] not in PIERNAS or n[1] != 'fmdl': continue
    a, b = tmp + '/' + n[0] + '.fmdl', tmp + '/n_' + n[0] + '.fmdl'
    open(a, 'wb').write(e[1]); print(n[0])
    T.aplicar(a, b, planes.plan, OUT + '/tablas', nombre=n[0] + '.fmdl')
    nb = open(b, 'rb').read(); assert len(nb) == len(e[1])
    L.append('%-28s %08X -> %08X  (%d bytes, dentro de common_package.fpk)' % (n[0] + '.fmdl', crc(e[1]), crc(nb), len(nb)))
    e[1] = nb; hechas += 1
assert hechas == len(PIERNAS), 'faltan piernas en el fpk'
o = fpk_edit.write(f); assert len(o) == len(d)
open(OUT + '/common_package.fpk', 'wb').write(o)
L.append('%-28s %08X -> %08X  (%d bytes)' % ('common_package.fpk', crc(d), crc(o), len(o)))

ib = None
for i in range(1, 7):
    n = 'cuerpo_u_%d.fmdl' % i; a = CU + '/' + n; print(n)
    r = T.aplicar(a, OUT + '/cuerpo/' + n, planes.plan, tmp if i > 1 else OUT + '/tablas', nombre='cuerpo_u.fmdl', ver=(i == 1))
    c = [x['crc'] for x in r] if i == 1 else [zlib.crc32(x['G'].astype('<u2').tobytes()) & 0xffffffff for x in r]
    if ib is None: ib = c
    assert c == ib, 'los 6 cuerpo_u ya no tienen los mismos indices: hace falta una tabla por cuerpo'
    L.append('%-28s %08X -> %08X  (%d bytes)' % (n, crc(open(a, 'rb').read()), crc(open(OUT + '/cuerpo/' + n, 'rb').read()), os.path.getsize(a)))
open(OUT + '/crc.txt', 'w', newline='\n').write('# vivo (leido 02/01/2027) -> nuevo\n' + '\n'.join(L) + '\n')
print('\n'.join(L))
