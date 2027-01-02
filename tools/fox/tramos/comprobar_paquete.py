# PES21 FX (02/01/2027 vcc50i) - segunda lectura del paquete de tramos, con codigo aparte del que lo arma:
#   1) cada modelo nuevo tiene los mismos vertices (posicion, normal, tangente, uv, huesos, pesos) y los mismos triangulos que
#      el vivo; solo cambia el orden de los triangulos. El fpk nuevo solo difiere en las 6 piernas.
#   2) cada tabla coincide con su modelo (indices, CRC) y, haciendo lo que hara la DLL, un intervalo [a, b] dibuja TODOS los
#      triangulos con el centro adentro y NINGUNO con el centro a mas de una banda afuera; el intervalo entero dibuja todo.
# Uso: python3 comprobar_paquete.py <common_package.fpk vivo> <carpeta cuerpo_u vivos> <paquete>
import sys, os, zlib, glob, tempfile, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
import fpk_edit, tramos as T
from fmdl import Fmdl, meshes

FPK, CU, PK = sys.argv[1:4]
tmp = tempfile.mkdtemp(); rng = np.random.default_rng(7)


def clave(F):
    return np.sort(F[:, 0].astype(np.int64) << 40 | F[:, 1].astype(np.int64) << 20 | F[:, 2].astype(np.int64))


def par(viejo, nuevo, nombre_tabla):
    A, B = meshes(Fmdl(viejo)), meshes(Fmdl(nuevo)); assert len(A) == len(B)
    tocadas = 0
    for k, (a, b) in enumerate(zip(A, B)):
        for c in ('pos', 'nrm', 'tan', 'uv', 'idx', 'w'):
            assert (a[c] is None) == (b[c] is None) and (a[c] is None or np.array_equal(a[c], b[c])), (nombre_tabla, k, c)
        if a['faces'] is None: continue
        assert np.array_equal(clave(a['faces']), clave(b['faces'])), 'triangulos distintos'
        tab = '%s/tablas/tramos_%s_m%d.txt' % (PK, nombre_tabla, k)
        if not os.path.exists(tab):
            assert np.array_equal(a['faces'], b['faces']), 'malla sin tabla pero cambiada'; continue
        tocadas += 1
        t = T.leer_tabla(tab); F = b['faces']
        assert t['indices'] == F.size and t['vertices'] == b['nvert'] and t['crc'] == (zlib.crc32(F.astype('<u2').tobytes()) & 0xffffffff)
        real = ~((F[:, 0] == F[:, 1]) & (F[:, 1] == F[:, 2])); tr = t['tramos'][0]
        assert len(t['tramos']) == 1 and tr['inicio'] == 0 and tr['cantidad'] == 3 * real.sum() and t['resto'] == 3 * (~real).sum()
        assert real[: real.sum()].all() and tr['acum'][0] == 0 and tr['acum'][-1] == tr['cantidad'] and len(tr['acum']) == tr['bandas'] + 1
        P = b['pos'].astype(np.float64); s = (T.coord_brazo(P) if tr['coord'].startswith('largo') else P[:, 1])[F].mean(1)
        ini, cnt = T.rango(t, 0, -9, 9); assert (ini, cnt) == (0, tr['cantidad'])
        lo, hi = s[real].min(), s[real].max()
        for _ in range(300):
            x, y = np.sort(rng.uniform(lo - 0.05, hi + 0.05, 2)); ini, cnt = T.rango(t, 0, x, y)
            dib = np.zeros(len(F), bool); dib[ini // 3: (ini + cnt) // 3] = True
            assert ini % 3 == 0 and cnt % 3 == 0 and not (dib & ~real).any()
            assert dib[real & (s >= x) & (s <= y)].all(), 'falta un triangulo del intervalo'
            assert not dib[real & ((s < x - t['paso']) | (s > y + t['paso']))].any(), 'sobra un triangulo lejos del intervalo'
    return tocadas


d0 = open(FPK, 'rb').read(); d1 = open(PK + '/common_package.fpk', 'rb').read()
f0, f1 = fpk_edit.read(d0), fpk_edit.read(d1)
assert [e[0] for e in f0['ents']] == [e[0] for e in f1['ents']] and f0['refs'] == f1['refs'] and len(d0) == len(d1)
n = 0; cambiadas = []
for a, b in zip(f0['ents'], f1['ents']):
    if a[1] == b[1]: continue
    base = a[0].rsplit('/', 1)[1]; cambiadas.append(base); assert len(a[1]) == len(b[1])
    open(tmp + '/a.fmdl', 'wb').write(a[1]); open(tmp + '/b.fmdl', 'wb').write(b[1])
    n += par(tmp + '/a.fmdl', tmp + '/b.fmdl', base.rsplit('.', 1)[0])
assert sorted(cambiadas) == sorted(x + '.fmdl' for x in ('thigh_short', 'thigh_middle', 'thigh_long', 'thigh_short_classic', 'thigh_middle_classic', 'thigh_long_classic')), cambiadas
print('common_package.fpk: %d entradas, cambian solo %s; %d mallas con tabla comprobadas' % (len(f0['ents']), ', '.join(sorted(cambiadas)), n))
m = 0
for i in range(1, 7):
    m += par('%s/cuerpo_u_%d.fmdl' % (CU, i), '%s/cuerpo/cuerpo_u_%d.fmdl' % (PK, i), 'cuerpo_u')
print('cuerpo_u_1..6: mismos vertices y triangulos; %d mallas con tabla comprobadas' % m)
for l in open(PK + '/crc.txt'):
    p = l.split()
    if len(p) < 4 or p[0].startswith('#') or 'dentro' in l: continue
    ruta = PK + '/' + (p[0] if p[0].endswith('.fpk') else 'cuerpo/' + p[0])
    assert '%08X' % (zlib.crc32(open(ruta, 'rb').read()) & 0xffffffff) == p[3], p[0]
print('crc.txt coincide con los archivos del paquete. TODO BIEN')
