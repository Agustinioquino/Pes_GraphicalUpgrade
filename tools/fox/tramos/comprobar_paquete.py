# PES21 FX (02/01/2027 vcc50i) - segunda lectura del paquete de tramos, con codigo aparte del que lo arma:
#   1) cada modelo nuevo tiene los mismos vertices (posicion, normal, tangente, uv, huesos, pesos) y los mismos triangulos que
#      el vivo; solo cambia el orden de los triangulos. El fpk nuevo solo difiere en las 6 piernas.
#   2) cada tabla coincide con su modelo (indices, CRC) y, haciendo lo que hara la DLL, un intervalo [a, b] dibuja TODOS los
#      triangulos que lo tocan y NINGUNO a mas de una banda de distancia; el intervalo entero dibuja todo.
#   3) el borde entre bandas es parejo: en pierna y brazo menos del 5 % del largo del borde va en punta (corte por triangulos
#      sueltos: mas del 50 %).
# Uso: python3 comprobar_paquete.py <common_package.fpk vivo> <carpeta cuerpo_u vivos> <paquete>
import sys, os, zlib, glob, tempfile, numpy as np
sys.path[:0] = [__file__.rsplit('/', 1)[0], __file__.rsplit('/', 2)[0]]
import fpk_edit, tramos as T
from fmdl import Fmdl, meshes

FPK, CU, PK = sys.argv[1:4]
tmp = tempfile.mkdtemp(); rng = np.random.default_rng(7); bordes = []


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
        assert len(tr['min']) == len(tr['max']) == tr['bandas'] and all(x <= y for x, y in zip(tr['min'], tr['max'])) and all(x <= y for x, y in zip(tr['acum'], tr['acum'][1:]))
        P = b['pos'].astype(np.float64); sv = T.COORD[tr['coord']](P)[F]; smin, smax = sv.min(1), sv.max(1)
        banda = np.repeat(np.arange(tr['bandas']), np.diff(tr['acum']) // 3)
        for i in range(tr['bandas']):                      # el min / max de la tabla encierra a todos los triangulos de su banda
            q = np.nonzero(banda == i)[0]; assert smin[q].min() >= tr['min'][i] - 1e-6 and smax[q].max() <= tr['max'][i] + 1e-6
        H = max(y - x for x, y in zip(tr['min'], tr['max']))
        ini, cnt = T.rango(t, 0, -9, 9); assert (ini, cnt) == (0, tr['cantidad'])
        assert T.rango(t, 0, 9, 10)[1] == 0 and T.rango(t, 0, -10, -9)[1] == 0
        lo, hi = smin[real].min(), smax[real].max()
        for _ in range(300):
            x, y = np.sort(rng.uniform(lo - 0.05, hi + 0.05, 2)); ini, cnt = T.rango(t, 0, x, y)
            dib = np.zeros(len(F), bool); dib[ini // 3: (ini + cnt) // 3] = True
            assert ini % 3 == 0 and cnt % 3 == 0 and not (dib & ~real).any()
            assert dib[real & (smax > x) & (smin < y)].all(), 'falta un triangulo que toca el intervalo'
            assert not dib[real & ((smax < x - H) | (smin > y + H))].any(), 'sobra un triangulo lejos del intervalo'
        # borde entre bandas: aristas compartidas por dos bandas distintas, con los vertices soldados por posicion
        _, inv = np.unique(np.round(P * 20000).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1)
        s1 = T.COORD[tr['coord']](P); largo = punta = 0.0; dueno = {}
        for tri, bd in zip(F[: tr['cantidad'] // 3], banda):
            for u, v in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                k = (min(inv[u], inv[v]), max(inv[u], inv[v])); otro = dueno.setdefault(k, (bd, u, v))
                if otro[0] != bd:
                    ln = float(np.linalg.norm(P[u] - P[v])); largo += ln
                    if abs(s1[u] - s1[v]) > 0.5 * ln: punta += ln
        pc = 100 * punta / max(largo, 1e-9); bordes.append('%s %.1f %%' % (tr['nombre'], pc))
        assert pc < {'pierna': 5, 'brazo': 5, 'abdomen': 8}.get(tr['nombre'], 100), (nombre_tabla, k, pc)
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
print('borde en punta por malla:', ', '.join(bordes))
print('crc.txt coincide con los archivos del paquete. TODO BIEN')
